"""Summarize external episode transcripts to CSV on stdout."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import re
import sys


def summarize(path, partial=False):
    with path.open() as stream:
        meta, *rows = map(json.loads, stream)
    if not rows:
        raise ValueError(f"No scored actions in {path}")
    last = rows[-1]
    end = "cap"
    if last["terminated"]:
        end = "death" if last["inventory"]["health"] <= 0 else "environment_limit"
    elif last["truncated"]:
        end = "truncated"
    if end == "cap" and last["step"] < meta["cap"]:
        end = "interrupted"
        if not partial:
            raise ValueError(f"Incomplete episode in {path}")
    input_tokens = cached = output = reasoning = 0
    water = sand = table = failed_with_wood = 0
    previous = {"wood": 0, "sapling": 0}
    for step, row in enumerate(rows, 1):
        if step != row["step"]:
            raise ValueError(f"Missing step before {step} in {path}")
        u = row["usage"]
        input_tokens += u["input_tokens"]
        cached += u["input_tokens_details"]["cached_tokens"]
        output += u["output_tokens"]
        reasoning += u["output_tokens_details"]["reasoning_tokens"]
        facing = re.search(r"You face (\w+) at your front\.", row["messages"][-1]["content"])
        if facing and row["action"] == "Do":
            water += facing[1] == "water"
            sand += facing[1] == "sand"
        if row["action"] == "Place Table":
            table += 1
            if facing and facing[1] in ("grass", "path", "sand") and previous["wood"] >= 2:
                failed_with_wood += not row["achievements"]["place_table"]
        previous = row["inventory"]
    # Same API-equivalent Terra rates as the repo's BoxingGym runs (USD per million).
    uncached = input_tokens - cached
    cost = (Decimal(uncached) + Decimal("0.05") * cached + 5 * output) / 1_000_000
    unlocked = [k for k, v in last["achievements"].items() if v]
    assert len(unlocked) == last["score"]
    return dict(model=meta["model"], seed=meta["seed"], variant=meta["variant"], steps=last["step"], end=end,
                score=len(unlocked), progress_pct=f'{last["progression"] * 100:.4f}', achievements=" ".join(unlocked),
                water_do=water, sand_do=sand, table_attempts=table, failed_first_table_with_wood=failed_with_wood,
                invalid=sum(r["candidate"] != r["action"] for r in rows), input_tokens=input_tokens,
                cached_input=cached, uncached_input=uncached, output_tokens=output, reasoning_tokens=reasoning,
                usd_equivalent=f"{cost:.8f}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--partial", action="store_true", help="Include unfinished episodes for cost accounting")
    args = p.parse_args()
    records = [summarize(path, args.partial) for path in sorted(args.directory.glob("*.jsonl"))]
    if not records:
        p.error("No episode logs found")
    writer = csv.DictWriter(sys.stdout, fieldnames=records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)


if __name__ == "__main__":
    main()
