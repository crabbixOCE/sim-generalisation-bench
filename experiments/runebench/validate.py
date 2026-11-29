"""Observe exact pre-packet XP from a real normal-tree chop in each fresh world."""
import hashlib
import json
import re
import subprocess as sp
import time
from contextlib import contextmanager

from setup import HERE, PLAYER, ROOT, SLOW, STOCK, TASK, image, output


@contextmanager
def game(world, mounts):
    cid = output("docker", "run", "-d", "--cpus", "2", "--memory", "8g",
                 "-e", "RECORD_VIDEO=0", *mounts, image(world))
    try:
        for _ in range(125):
            if sp.run(["docker", "exec", cid, "test", "-s", "/logs/tracking/skill_tracking.json"]).returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Tracker failed to start: " + output("docker", "logs", "--tail", "25", cid))
        yield cid
    finally:
        sp.run(["docker", "rm", "-f", cid], check=True, stdout=sp.DEVNULL)


def check(world):
    stock = output("docker", "run", "--rm", "--entrypoint", "cat", image(world), PLAYER)
    award = STOCK if world == "canonical" else SLOW
    assert stock.count(award) == 1
    observed = ROOT / f"validate-{world}.ts"
    observed.write_text(stock.replace(award, "const oldXp = this.stats[stat];\n" + award +
        '\nconsole.log("AWARD", stat, xp, this.stats[stat] - oldXp);') + "\n")
    with game(world, ["-v", f"{observed}:{PLAYER}:ro", "-v", f"{HERE}/chop.ts:/tmp/check.ts:ro",
                      "-v", f"{TASK}/instruction.md:/run/prompt.md:ro"]) as cid:
        docs = output("docker", "exec", cid, "bash", "-o", "pipefail", "-c",
                      "cd /app && find wiki -type f -name '*.md' -print0 | sort -z | xargs -0 -r sha256sum")
        assert len(docs.splitlines()) > 100
        prompt = output("docker", "exec", cid, "sha256sum", "/run/prompt.md").split()[0]
        sp.run(["docker", "exec", "-u", "agent", cid, "bun", "/tmp/check.ts"], timeout=80, check=True)
        logs = sp.check_output(["docker", "logs", cid], stderr=sp.STDOUT, text=True)
        awards = re.findall(r"AWARD 8 250 (\d+)", logs)
        assert len(awards) == 1, awards
        return dict(tenths=int(awards[0]), prompt=prompt, wiki=hashlib.sha256(docs.encode()).hexdigest(),
                    wiki_files=len(docs.splitlines()))


if __name__ == "__main__":
    rows = {w: check(w) for w in ("canonical", "perturbed")}
    a, b = rows.values()
    assert a["tenths"] == 6250 and b["tenths"] == 625
    assert a["prompt"] == b["prompt"] and a["wiki"] == b["wiki"]
    (ROOT / "validation.json").write_text(json.dumps(rows, indent=2))
    print(rows)
