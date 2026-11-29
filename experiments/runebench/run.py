"""Run one paid pair in fresh instances of the validated Harbor task."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import subprocess as sp
import time

from setup import HERE, ROOT, TASK, output
from validate import game

MODEL = "gpt-6.1-terra"
EFFORT = "high"
WORLDS = ("canonical", "perturbed")


def vendor_dir():
    npm_root = Path(output("npm", "root", "-g"))
    candidates = list(npm_root.glob("@openai/codex/node_modules/@openai/codex-linux-x64/vendor/*/bin/codex"))
    if len(candidates) != 1:
        raise RuntimeError("Install @openai/codex@0.172.0 with npm on x86_64 Linux")
    return candidates[0].parents[1]


def run(world, root, vendor):
    dest = root / world
    dest.mkdir()
    start = time.monotonic()
    with game(world, ["-v", f"{vendor}:/opt/codex:ro"]) as cid:
        (dest / "container-created").write_text(output("docker", "inspect", "-f", "{{.Created}}", cid))
        shell = ["docker", "exec", "-u", "agent", "-e", "HOME=/home/agent", "-e",
                 "CODEX_HOME=/home/agent/.codex", "-w", "/app", cid]
        sp.run([*shell, "mkdir", "-pm700", "/home/agent/.codex"], check=True)
        with (Path.home() / ".codex/auth.json").open("rb") as auth:
            sp.run(["docker", "exec", "-i", "-u", "agent", cid, "sh", "-c",
                    "umask 077 && cat > /home/agent/.codex/auth.json"], stdin=auth, check=True)
        sp.run(["docker", "cp", str(HERE / "meter.py"), cid + ":/run/meter.py"], check=True)
        sp.run(["docker", "exec", "-d", cid, "python3", "/run/meter.py"], check=True)
        cli = "/opt/codex/bin/codex"
        version = output(*shell, cli, "--version")
        if version != "codex-cli 0.172.0":
            raise RuntimeError(version)
        clock = json.loads(output("docker", "exec", cid, "cat", "/logs/tracking/skill_tracking.json"))
        deadline = datetime.fromisoformat(clock["startTime"].replace("Z", "+00:00")).timestamp() + 900
        with (dest / "cli.jsonl").open("w") as out, (dest / "cli.stderr").open("w") as err:
            cmd = [*shell, cli, "exec", "--trust", "--skip-git-repo-check",
                   "--dangerously-bypass-approvals-and-sandbox", "--json", "-m", MODEL,
                   "-c", 'model_provider="meter"',
                   "-c", 'model_providers.meter.name="OpenAI"',
                   "-c", 'model_providers.meter.base_url="http://127.0.0.1:8741"',
                   "-c", 'model_providers.meter.requires_openai_auth=true',
                   "-c", 'model_providers.meter.wire_api="responses"',
                   "-c", f'model_reasoning_effort="{EFFORT}"',
                   "-c", 'mcp_servers.rs-agent.command="bun"',
                   "-c", 'mcp_servers.rs-agent.args=["run","/app/mcp/server.ts"]',
                   (TASK / "instruction.md").read_text()]
            agent_start = time.monotonic()
            process = sp.Popen(cmd, stdout=out, stderr=err)
            try:
                status = process.wait(timeout=max(1, deadline - time.time()))
            except sp.TimeoutExpired:
                status = "deadline"
                sp.run(["docker", "exec", cid, "touch", "/run/stop-requests"], check=True)
                sp.run(["docker", "exec", cid, "pkill", "-INT", "-u", "agent", "-x", "codex"], check=False)
            agent_seconds = time.monotonic() - agent_start
            if status == 0:
                time.sleep(max(0, deadline - time.time()))
        sp.run(["docker", "cp", str(TASK / "tests"), cid + ":/tests"], check=True)
        with (dest / "verifier.log").open("w") as log:
            verify = sp.run(["docker", "exec", cid, "bash", "/tests/test.sh"], stdout=log, stderr=sp.STDOUT, timeout=400)
        verified_seconds = time.monotonic() - start
        if status == "deadline":
            # Let an already dispatched API response finish at the meter after gameplay stops.
            for _ in range(100):
                events = [json.loads(x) for x in output("docker", "exec", cid, "cat", "/run/response-usage.jsonl").splitlines()]
                if sum("request" in e for e in events) == sum("closed" in e for e in events):
                    break
                time.sleep(2)
        artifacts = [("/run/response-usage.jsonl", "usage.jsonl"),
                     ("/logs/verifier/reward.json", "reward.json"),
                     ("/home/agent/.codex/sessions", "sessions")]
        for source, name in artifacts:
            sp.run(["docker", "cp", cid + ":" + source, dest / name], check=True)
        (dest / "timing.json").write_text(json.dumps(dict(version=version, agent_seconds=agent_seconds,
            episode_seconds=time.monotonic() - start, verified_seconds=verified_seconds,
            cli_status=status, verifier_status=verify.returncode), indent=2))
        verify.check_returncode()
        if status not in (0, "deadline"):
            raise RuntimeError(f"{world} CLI failed with status {status}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    args = ap.parse_args()
    validation = json.loads((ROOT / "validation.json").read_text())
    assert [validation[w]["tenths"] for w in WORLDS] == [6250, 625]
    if Path(args.name).name != args.name or args.name in ("", ".", ".."):
        ap.error("Use a run name without a directory path")
    root = ROOT / "runs" / args.name
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    vendor = vendor_dir()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda world: run(world, root, vendor), WORLDS))
