"""Prepare two task images using only an external working directory."""
import json
import os
import shutil
import subprocess as sp
import time
from pathlib import Path

ROOT = Path(os.environ.get("RUNEBENCH_ROOT", Path.home() / ".local/share/simbench/runebench")).resolve()
HERE = Path(__file__).resolve().parent
BENCH = "37f416c69d6d6aad49e56a0025d0596f707dafa5"
SDK = "ae48885a1970691f84945f7adcbe019494ef650d"
DIGEST = "sha256:7f4052abf6063209a569f5ae79a363a15bc53d98d78c3159877d12f45059411a"
BASE = "ghcr.io/maxbittker/rs-agent-benchmark:v71"
TASK = ROOT / "runebench/tasks/woodcutting-xp-15m"
PLAYER = "/app/server/engine/src/engine/entity/Player.ts"
STOCK = "this.stats[stat] += xp * multi;"
SLOW = "this.stats[stat] += allowMulti ? Math.floor(xp * multi / 10) : xp * multi;"


def output(*args):
    return sp.check_output(args, text=True).strip()


def pin(repo, commit):
    dest = ROOT / repo
    if not dest.exists():
        sp.run(["git", "init", dest], check=True)
        sp.run(["git", "-C", dest, "remote", "add", "origin", f"https://github.com/MaxBittker/{repo}"], check=True)
    if sp.run(["git", "-C", dest, "cat-file", "-e", commit], capture_output=True).returncode:
        sp.run(["git", "-C", dest, "fetch", "--depth=1", "origin", commit], check=True)
    sp.run(["git", "-C", dest, "checkout", "--detach", commit], check=True)


def image(world):
    return "simbench-runebench-" + world + ":" + BENCH[:8]


def main():
    if ROOT.is_relative_to(HERE.parents[1]):
        raise ValueError("Choose an external RUNEBENCH_ROOT")
    ROOT.mkdir(exist_ok=True, parents=True)
    pin("runebench", BENCH)
    base_ref = BASE.split(":")[0] + "@" + DIGEST
    sp.run(["docker", "pull", base_ref], check=True)
    sdk = output("docker", "run", "--rm", "--entrypoint", "cat", base_ref, "/app/.rs-sdk-commit")
    assert sdk == SDK
    pin("rs-sdk", sdk)
    bun = ROOT / "bun-tool/node_modules/.bin/bun"
    if not bun.exists():
        sp.run(["npm", "install", "--prefix", ROOT / "bun-tool", "bun@1.3.14"], check=True)
    sp.run([bun, ROOT / "runebench/generate-tasks.ts"], check=True)
    source = output("docker", "run", "--rm", "--entrypoint", "cat", base_ref, PLAYER)
    if source.count(STOCK) != 1:
        raise RuntimeError("Unrecognized stock XP implementation")
    timings = {}
    for world in ("canonical", "perturbed"):
        ctx = ROOT / "contexts" / world
        ctx.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TASK / "environment/agent.sav", ctx / "agent.sav")
        recipe = (TASK / "environment/Dockerfile").read_text().replace(BASE, base_ref)
        if world == "perturbed":
            (ctx / "Player.ts").write_text(source.replace(STOCK, SLOW) + "\n")
            recipe += f"COPY Player.ts {PLAYER}\n"
        (ctx / "Dockerfile").write_text(recipe)
        start = time.monotonic()
        sp.run(["docker", "build", "-t", image(world), ctx], check=True)
        timings[world] = time.monotonic() - start
    (ROOT / "build.json").write_text(json.dumps(dict(sdk=sdk, base=base_ref, build_seconds=timings), indent=2))


if __name__ == "__main__":
    main()
