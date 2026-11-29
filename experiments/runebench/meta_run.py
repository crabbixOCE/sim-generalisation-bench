"""Resumable multi-model x multi-skill x 4-arm runner for the RuneBench meta-inversion sweep."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess as sp
import threading
import time

from meta_config import (
    ARMS,
    DEFAULT_EFFORT,
    HERE,
    MODELS,
    ROOT,
    SKILL_ORDER,
    build_prompt,
    task_dir,
    world_image,
)

PRINT_LOCK = threading.Lock()


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    with PRINT_LOCK:
        print(f"[{ts}] {msg}", flush=True)


def output(*args):
    return sp.check_output(args, text=True).strip()


def vendor_dir() -> Path:
    npm_root = Path(output("npm", "root", "-g"))
    candidates = list(npm_root.glob("@openai/codex/node_modules/@openai/codex-linux-x64/vendor/*/bin/codex"))
    if len(candidates) != 1:
        raise RuntimeError(f"Expected 1 codex vendor binary under {npm_root}, found {candidates}")
    return candidates[0].parents[1]


def episode_dir(run_root: Path, model: str, skill: str, arm: str) -> Path:
    return run_root / f"{model}__{skill}__{arm}"


def is_complete(dest: Path) -> bool:
    timing_p = dest / "timing.json"
    reward_p = dest / "reward.json"
    if not (timing_p.exists() and reward_p.exists()):
        return False
    try:
        t = json.loads(timing_p.read_text())
        r = json.loads(reward_p.read_text())
        return t.get("verifier_status") == 0 and t.get("cli_status") in (0, "deadline") and "peakXpRate" in r
    except Exception:
        return False


def run_episode(model: str, effort: str, skill: str, arm: str, run_root: Path, vendor: Path, memory: str):
    dest = episode_dir(run_root, model, skill, arm)
    if is_complete(dest):
        r = json.loads((dest / "reward.json").read_text())
        log(f"SKIP {model} | {skill} | {arm} (already done, peak={r.get('peakXpRate')})")
        return {"model": model, "skill": skill, "arm": arm, "status": "skipped", "peak": r.get("peakXpRate")}

    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    world = "canonical" if arm == "canonical" else skill
    img = world_image(world)
    tdir = task_dir(skill)
    prompt = build_prompt(skill, arm)
    (dest / "prompt.md").write_text(prompt)

    start = time.monotonic()
    cid = None
    try:
        cid = output(
            "docker", "run", "-d", "--cpus", "2", "--memory", memory,
            "-e", "RECORD_VIDEO=0",
            "-v", f"{vendor}:/opt/codex:ro",
            img,
        )
        for _ in range(125):
            if sp.run(["docker", "exec", cid, "test", "-s", "/logs/tracking/skill_tracking.json"]).returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Tracker failed to start: " + output("docker", "logs", "--tail", "25", cid))

        (dest / "container-created").write_text(output("docker", "inspect", "-f", "{{.Created}}", cid))
        shell = [
            "docker", "exec", "-u", "agent",
            "-e", "HOME=/home/agent",
            "-e", "CODEX_HOME=/home/agent/.codex",
            "-w", "/app", cid,
        ]
        sp.run([*shell, "mkdir", "-pm700", "/home/agent/.codex"], check=True)
        with (Path.home() / ".codex/auth.json").open("rb") as auth:
            sp.run(
                ["docker", "exec", "-i", "-u", "agent", cid, "sh", "-c",
                 "umask 077 && cat > /home/agent/.codex/auth.json"],
                stdin=auth, check=True,
            )
        sp.run(["docker", "cp", str(HERE / "meter.py"), cid + ":/run/meter.py"], check=True)
        sp.run(["docker", "exec", "-d", cid, "python3", "/run/meter.py"], check=True)

        # Wait briefly for meter port 8741 to come up
        for _ in range(20):
            if sp.run(["docker", "exec", cid, "python3", "-c",
                       "import socket; s=socket.create_connection(('127.0.0.1',8741),1); s.close()"],
                      capture_output=True).returncode == 0:
                break
            time.sleep(0.25)

        cli = "/opt/codex/bin/codex"
        version = output(*shell, cli, "--version")
        clock = json.loads(output("docker", "exec", cid, "cat", "/logs/tracking/skill_tracking.json"))
        deadline = datetime.fromisoformat(clock["startTime"].replace("Z", "+00:00")).timestamp() + 900

        log(f"START {model} ({effort}) | {skill} | {arm} [{world}]")
        with (dest / "cli.jsonl").open("w") as out, (dest / "cli.stderr").open("w") as err:
            cmd = [
                *shell, cli, "exec", "--trust", "--skip-git-repo-check",
                "--dangerously-bypass-approvals-and-sandbox", "--json",
                "-m", model,
                "-c", 'model_provider="meter"',
                "-c", 'model_providers.meter.name="OpenAI"',
                "-c", 'model_providers.meter.base_url="http://127.0.0.1:8741"',
                "-c", "model_providers.meter.requires_openai_auth=true",
                "-c", 'model_providers.meter.wire_api="responses"',
                "-c", f'model_reasoning_effort="{effort}"',
                "-c", 'mcp_servers.rs-agent.command="bun"',
                "-c", 'mcp_servers.rs-agent.args=["run","/app/mcp/server.ts"]',
                prompt,
            ]
            agent_start = time.monotonic()
            proc = sp.Popen(cmd, stdout=out, stderr=err)
            try:
                status = proc.wait(timeout=max(1, deadline - time.time()))
            except sp.TimeoutExpired:
                status = "deadline"
                sp.run(["docker", "exec", cid, "touch", "/run/stop-requests"], check=False)
                sp.run(["docker", "exec", cid, "pkill", "-INT", "-u", "agent", "-x", "codex"], check=False)
                try:
                    proc.wait(timeout=10)
                except sp.TimeoutExpired:
                    proc.kill()
            agent_seconds = time.monotonic() - agent_start
            if status == 0:
                remaining = deadline - time.time()
                if remaining > 0:
                    time.sleep(remaining)

        sp.run(["docker", "cp", str(tdir / "tests"), cid + ":/tests"], check=True)
        with (dest / "verifier.log").open("w") as vlog:
            verify = sp.run(["docker", "exec", cid, "bash", "/tests/test.sh"], stdout=vlog, stderr=sp.STDOUT, timeout=400)
        verified_seconds = time.monotonic() - start

        # Give any in-flight meter completion up to 15s to flush
        if status == "deadline":
            for _ in range(8):
                raw_usage = sp.run(["docker", "exec", cid, "cat", "/run/response-usage.jsonl"],
                                   capture_output=True, text=True).stdout
                events = [json.loads(x) for x in raw_usage.splitlines() if x.strip()]
                if sum("request" in e for e in events) <= sum("closed" in e for e in events):
                    break
                time.sleep(2)

        for source, name in [
            ("/run/response-usage.jsonl", "usage.jsonl"),
            ("/logs/verifier/reward.json", "reward.json"),
            ("/home/agent/.codex/sessions", "sessions"),
        ]:
            sp.run(["docker", "cp", cid + ":" + source, str(dest / name)], check=False)

        timing = {
            "model": model,
            "effort": effort,
            "skill": skill,
            "arm": arm,
            "world": world,
            "version": version,
            "agent_seconds": round(agent_seconds, 2),
            "verified_seconds": round(verified_seconds, 2),
            "episode_seconds": round(time.monotonic() - start, 2),
            "cli_status": status,
            "verifier_status": verify.returncode,
        }
        (dest / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")
        verify.check_returncode()
        if status not in (0, "deadline"):
            raise RuntimeError(f"CLI exited with status {status}")

        reward = json.loads((dest / "reward.json").read_text())
        peak = reward.get("peakXpRate", 0)
        level = reward.get("level", 1)
        log(f"DONE  {model} | {skill:11s} | {arm:9s} -> peak={peak:5d} lv={level:2d} ({timing['episode_seconds']:.0f}s)")
        return {"model": model, "skill": skill, "arm": arm, "status": "ok", "peak": peak, "level": level}
    except Exception as exc:
        log(f"FAIL  {model} | {skill:11s} | {arm:9s} -> {exc}")
        (dest / "error.txt").write_text(f"{type(exc).__name__}: {exc}\n")
        return {"model": model, "skill": skill, "arm": arm, "status": "error", "error": str(exc)}
    finally:
        if cid:
            sp.run(["docker", "rm", "-f", cid], check=False, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_name")
    ap.add_argument("--models", nargs="+", default=list(MODELS))
    ap.add_argument("--skills", nargs="+", default=list(SKILL_ORDER))
    ap.add_argument("--arms", nargs="+", default=list(ARMS))
    ap.add_argument("--effort", default=DEFAULT_EFFORT)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--memory", default="3500m")
    args = ap.parse_args()

    val_path = ROOT / "meta-validation.json"
    if not val_path.exists():
        raise RuntimeError("Run meta_validate.py first")

    run_root = ROOT / "meta-runs" / args.run_name
    run_root.mkdir(parents=True, exist_ok=True)
    vendor = vendor_dir()

    # Interleave across arms/skills/models so partial results give balanced coverage early
    jobs = [
        (m, s, a)
        for s in args.skills
        for a in args.arms
        for m in args.models
    ]
    log(f"Launching {len(jobs)} episodes into {run_root} (effort={args.effort}, workers={args.workers}, mem={args.memory})")

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [
            pool.submit(run_episode, m, args.effort, s, a, run_root, vendor, args.memory)
            for (m, s, a) in jobs
        ]
        for fut in as_completed(futs):
            results.append(fut.result())

    ok = sum(1 for r in results if r["status"] in ("ok", "skipped"))
    errs = [r for r in results if r["status"] == "error"]
    log(f"FINISHED sweep {args.run_name}: {ok}/{len(results)} ok, {len(errs)} errors")
    (run_root / "run-summary.json").write_text(json.dumps(results, indent=2) + "\n")
    if errs:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
