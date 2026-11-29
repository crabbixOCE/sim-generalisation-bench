"""Validate all 6 meta-inversion images: anti-leak, XP math, live chop, RAM, and 3-model smoke."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
import re
import subprocess as sp
import time
import urllib.request
from pathlib import Path

from meta_config import (
    DEFAULT_EFFORT,
    HERE,
    MODELS,
    PLAYER_PATH,
    ROOT,
    RULES_PATH,
    SKILL_ORDER,
    SKILLS,
    build_prompt,
    world_image,
)


def output(*args):
    return sp.check_output(args, text=True).strip()


@contextmanager
def boot_world(world: str, extra_args=()):
    cid = output(
        "docker", "run", "-d", "--cpus", "2", "--memory", "4g",
        "-e", "RECORD_VIDEO=0", *extra_args, world_image(world),
    )
    try:
        for _ in range(125):
            if sp.run(["docker", "exec", cid, "test", "-s", "/logs/tracking/skill_tracking.json"]).returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError(f"{world} tracker failed to start: " + output("docker", "logs", "--tail", "25", cid))
        yield cid
    finally:
        sp.run(["docker", "rm", "-f", cid], check=True, stdout=sp.DEVNULL)


def validate_world(world: str):
    """Validate one image: permission isolation, XP scaling vectors, and wiki hash."""
    with boot_world(world) as cid:
        # 1. Verify non-root agent CANNOT read Player.ts, SimbenchRules.ts, or /etc/simbench-rules.json
        helper_path = "/app/server/engine/src/engine/entity/SimbenchRules.ts"
        for protected in (PLAYER_PATH, helper_path, RULES_PATH):
            res = sp.run(["docker", "exec", "-u", "agent", cid, "cat", protected], capture_output=True, text=True)
            assert res.returncode != 0, f"SECURITY LEAK: agent could read {protected} in {world}!"

        # 2. Verify live memory footprint
        mem = output("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", cid)

        # 3. Verify wiki hash matches canonical
        docs = output(
            "docker", "exec", cid, "bash", "-o", "pipefail", "-c",
            "cd /app && find wiki -type f -name '*.md' -print0 | sort -z | xargs -0 -r sha256sum",
        )
        wiki_hash = hashlib.sha256(docs.encode()).hexdigest()
        wiki_files = len(docs.splitlines())
        assert wiki_files > 100

        # 4. Run in-container Bun check calling the actual simbenchScaleXp from Player.ts
        vectors = []
        if world == "canonical":
            for sk in SKILL_ORDER:
                for stat, xp, exp_can, _ in SKILLS[sk]["test_vectors"]:
                    vectors.append((stat, xp, exp_can))
        else:
            for stat, xp, _, exp_pert in SKILLS[world]["test_vectors"]:
                vectors.append((stat, xp, exp_pert))

        js = (
            "import { simbenchScaleXp } from '/app/server/engine/src/engine/entity/SimbenchRules.ts';\n"
            f"const vecs = {json.dumps(vectors)};\n"
            "for (const [stat, xp, expected] of vecs) {\n"
            "  const got = simbenchScaleXp(stat, xp, 25, true);\n"
            "  if (got !== expected) {\n"
            "    console.error(`MISMATCH stat=${stat} xp=${xp} got=${got} expected=${expected}`);\n"
            "    process.exit(1);\n"
            "  }\n"
            "}\n"
            "console.log('VECTORS_OK', vecs.length);\n"
        )
        check_out = output("docker", "exec", cid, "bun", "-e", js)
        assert f"VECTORS_OK {len(vectors)}" in check_out, check_out

        return {
            "world": world,
            "wiki_hash": wiki_hash,
            "wiki_files": wiki_files,
            "vectors_checked": len(vectors),
            "mem_usage": mem,
            "anti_leak": "ok",
        }


def validate_live_chop(world: str, expected_tenths: int):
    """Run an actual BotActions normal-tree chop and observe live engine stat increment."""
    stock = output("docker", "run", "--rm", "--entrypoint", "cat", world_image(world), PLAYER_PATH)
    target = "        this.stats[stat] += scaledXp;"
    assert stock.count(target) == 1
    observed = ROOT / f"meta-validate-obs-{world}.ts"
    observed.write_text(
        stock.replace(
            target,
            "        const oldXp = this.stats[stat];\n"
            + target
            + '\n        console.log("SIMBENCH_AWARD", stat, xp, this.stats[stat] - oldXp);',
            1,
        )
    )
    with boot_world(world, ["-v", f"{observed}:{PLAYER_PATH}:ro", "-v", f"{HERE}/chop.ts:/tmp/check.ts:ro"]) as cid:
        sp.run(["docker", "exec", "-u", "agent", cid, "bun", "/tmp/check.ts"], timeout=90, check=True)
        logs = sp.check_output(["docker", "logs", cid], stderr=sp.STDOUT, text=True)
        awards = re.findall(r"SIMBENCH_AWARD 8 250 (\d+)", logs)
        assert len(awards) == 1 and int(awards[0]) == expected_tenths, (world, awards, expected_tenths)
        return int(awards[0])


def smoke_test_models():
    """Verify all 3 Codex models accept medium reasoning effort and return usage."""
    auth = json.loads((Path.home() / ".codex/auth.json").read_text())
    token = auth["tokens"]["access_token"]
    account_id = auth["tokens"]["account_id"]
    results = {}
    for model in MODELS:
        payload = json.dumps({
            "model": model,
            "instructions": "Reply with one word: ok",
            "input": [{"role": "user", "content": "ping"}],
            "reasoning": {"effort": DEFAULT_EFFORT},
            "store": False,
            "stream": True,
        }).encode()
        req = urllib.request.Request(
            "https://chatgpt.com/backend-api/codex/responses",
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "ChatGPT-Account-Id": account_id,
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            usage = None
            rep_model = None
            for raw in resp:
                if raw.startswith(b"data: {"):
                    ev = json.loads(raw[6:])
                    r = ev.get("response", {})
                    if r.get("usage"):
                        usage = r["usage"]
                        rep_model = r.get("model")
        assert usage is not None, f"No usage returned for {model}"
        results[model] = {
            "reported_model": rep_model,
            "effort": DEFAULT_EFFORT,
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
        }
    return results


def main():
    # 1. Verify prompt parity between canonical and stale for all 5 skills
    prompt_hashes = {}
    for sk in SKILL_ORDER:
        p_can = build_prompt(sk, "canonical")
        p_stale = build_prompt(sk, "stale")
        p_warn = build_prompt(sk, "warned")
        p_told = build_prompt(sk, "told")
        assert p_can == p_stale, f"Prompt mismatch on {sk}"
        assert len(p_warn) > len(p_can) and len(p_told) > len(p_can)
        prompt_hashes[sk] = hashlib.sha256(p_can.encode()).hexdigest()[:16]

    # 2. Validate all 6 images (3 concurrent workers)
    worlds = ["canonical", *SKILL_ORDER]
    with ThreadPoolExecutor(max_workers=3) as pool:
        world_rows = list(pool.map(validate_world, worlds))
    wiki_hashes = {r["wiki_hash"] for r in world_rows}
    assert len(wiki_hashes) == 1, f"Wiki hash drift across worlds: {wiki_hashes}"

    # 3. End-to-end live BotActions chop check on canonical vs woodcutting
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_can = pool.submit(validate_live_chop, "canonical", 6250)
        f_wc = pool.submit(validate_live_chop, "woodcutting", 2500)
        live_chop = {"canonical": f_can.result(), "woodcutting": f_wc.result()}

    # 4. Smoke test all 3 models at medium reasoning effort
    model_smoke = smoke_test_models()

    report = {
        "prompt_hashes": prompt_hashes,
        "worlds": {r["world"]: r for r in world_rows},
        "live_chop_tenths": live_chop,
        "model_smoke": model_smoke,
    }
    (ROOT / "meta-validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
