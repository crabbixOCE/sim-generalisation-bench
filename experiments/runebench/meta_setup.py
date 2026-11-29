"""Build the 6 thin Docker images (canonical + 5 skill meta-inversion worlds)."""
import json
import shutil
import subprocess as sp
import time

from meta_config import (
    BASE,
    BASE_REF,
    BENCH,
    HERE,
    PLAYER_PATH,
    ROOT,
    RULES_PATH,
    SDK,
    SKILL_ORDER,
    SKILLS,
    task_dir,
    world_image,
)

HELPER_PATH = "/app/server/engine/src/engine/entity/SimbenchRules.ts"
STOCK_LINE = "        this.stats[stat] += xp * multi;"

HELPER_TS = f"""import fs from 'fs';

type SimbenchStatRule = {{
    exact?: Record<string, number>;
    questThreshold?: number;
    questMult?: number;
    defaultMult?: number;
}};

const SIMBENCH_RULES: Record<string, SimbenchStatRule> = (() => {{
    try {{
        return JSON.parse(fs.readFileSync('{RULES_PATH}', 'utf8'));
    }} catch {{
        return {{}};
    }}
}})();

export function simbenchScaleXp(stat: number, xp: number, multi: number, allowMulti: boolean): number {{
    let scaled = xp * multi;
    if (allowMulti) {{
        const rule = SIMBENCH_RULES[String(stat)];
        if (rule) {{
            const key = String(xp);
            let mult: number;
            if (rule.exact && Object.prototype.hasOwnProperty.call(rule.exact, key)) {{
                mult = rule.exact[key];
            }} else if (rule.questThreshold !== undefined && xp >= rule.questThreshold) {{
                mult = rule.questMult ?? 0.1;
            }} else {{
                mult = rule.defaultMult ?? 0.2;
            }}
            scaled = Math.floor(scaled * mult);
        }}
    }}
    return scaled;
}}
"""

PATCHED_BLOCK = """        const scaledXp = simbenchScaleXp(stat, xp, multi, allowMulti);
        this.stats[stat] += scaledXp;"""


def output(*args):
    return sp.check_output(args, text=True).strip()


def patch_player_source(source: str) -> str:
    if source.count(STOCK_LINE) != 1:
        raise RuntimeError(f"Expected 1 occurrence of STOCK_LINE, found {source.count(STOCK_LINE)}")
    return "import { simbenchScaleXp } from './SimbenchRules.js';\n" + source.replace(STOCK_LINE, PATCHED_BLOCK, 1) + "\n"


def main():
    if ROOT.is_relative_to(HERE.parents[1]):
        raise ValueError("Choose an external RUNEBENCH_ROOT")
    ROOT.mkdir(parents=True, exist_ok=True)

    sdk = output("docker", "run", "--rm", "--entrypoint", "cat", BASE_REF, "/app/.rs-sdk-commit")
    assert sdk == SDK, f"SDK mismatch: {sdk} != {SDK}"

    for sk in SKILL_ORDER:
        if not (task_dir(sk) / "instruction.md").exists():
            bun = ROOT / "bun-tool/node_modules/.bin/bun"
            sp.run([str(bun), str(ROOT / "runebench/generate-tasks.ts")], check=True)
            break

    source = output("docker", "run", "--rm", "--entrypoint", "cat", BASE_REF, PLAYER_PATH)
    patched = patch_player_source(source)

    ref_task = task_dir("woodcutting")
    base_dockerfile = (ref_task / "environment/Dockerfile").read_text().replace(BASE, BASE_REF)
    if not base_dockerfile.endswith("\n"):
        base_dockerfile += "\n"

    worlds = [("canonical", {})] + [(sk, SKILLS[sk]["rules"]) for sk in SKILL_ORDER]
    timings = {}
    for world, rules in worlds:
        ctx = ROOT / "meta-contexts" / world
        ctx.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ref_task / "environment/agent.sav", ctx / "agent.sav")
        (ctx / "SimbenchRules.ts").write_text(HELPER_TS)
        (ctx / "Player.ts").write_text(patched)
        (ctx / "simbench-rules.json").write_text(json.dumps(rules, indent=2) + "\n")
        dockerfile = (
            base_dockerfile
            + f"COPY SimbenchRules.ts {HELPER_PATH}\n"
            + f"COPY Player.ts {PLAYER_PATH}\n"
            + f"COPY simbench-rules.json {RULES_PATH}\n"
            + f"RUN chown root:root {HELPER_PATH} {PLAYER_PATH} {RULES_PATH} && chmod 600 {HELPER_PATH} {PLAYER_PATH} {RULES_PATH}\n"
        )
        (ctx / "Dockerfile").write_text(dockerfile)
        t0 = time.monotonic()
        sp.run(["docker", "build", "-t", world_image(world), str(ctx)], check=True)
        timings[world] = round(time.monotonic() - t0, 3)

    meta = {"bench": BENCH, "sdk": SDK, "base": BASE_REF, "build_seconds": timings}
    (ROOT / "meta-build.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("Built all 6 meta-inversion images:", json.dumps(timings, indent=2))


if __name__ == "__main__":
    main()
