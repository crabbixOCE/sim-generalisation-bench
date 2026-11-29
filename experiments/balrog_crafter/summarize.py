"""Summarize external episode transcripts to CSV on stdout (and optional markdown table)."""
import argparse
from collections import defaultdict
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
        cached += u.get("input_tokens_details", {}).get("cached_tokens", 0)
        output += u["output_tokens"]
        reasoning += u.get("output_tokens_details", {}).get("reasoning_tokens", 0)
        facing = re.search(r"You face (\w+) at your front\.", row["messages"][-1]["content"])
        if facing and row["action"] == "Do":
            water += facing[1] == "water"
            sand += facing[1] == "sand"
        if row["action"] == "Place Table":
            table += 1
            if facing and facing[1] in ("grass", "path", "sand") and previous["wood"] >= 2:
                failed_with_wood += not row["achievements"]["place_table"]
        previous = row["inventory"]
    uncached = input_tokens - cached
    cost = (Decimal(uncached) + Decimal("0.05") * cached + 5 * output) / 1_000_000
    unlocked = [k for k, v in last["achievements"].items() if v]
    assert len(unlocked) == last["score"]
    return dict(
        model=meta["model"],
        effort=meta.get("effort", "low"),
        seed=meta["seed"],
        variant=meta["variant"],
        steps=last["step"],
        end=end,
        score=len(unlocked),
        progress_pct=f'{last["progression"] * 100:.4f}',
        achievements=" ".join(unlocked),
        water_do=water,
        sand_do=sand,
        table_attempts=table,
        failed_first_table_with_wood=failed_with_wood,
        invalid=sum(r["candidate"] != r["action"] for r in rows),
        input_tokens=input_tokens,
        cached_input=cached,
        uncached_input=uncached,
        output_tokens=output,
        reasoning_tokens=reasoning,
        usd_equivalent=f"{cost:.8f}",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--partial", action="store_true", help="Include unfinished episodes for cost accounting")
    p.add_argument("--out", type=Path, help="Write CSV to file instead of stdout")
    p.add_argument("--table", action="store_true", help="Print grouped markdown table to stderr/stdout")
    args = p.parse_args()
    paths = [path for path in sorted(args.directory.glob("*.jsonl")) if ".partial." not in path.name]
    records = [summarize(path, args.partial) for path in paths]
    if not records:
        p.error("No episode logs found")
    out_stream = args.out.open("w") if args.out else sys.stdout
    try:
        writer = csv.DictWriter(out_stream, fieldnames=list(records[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    finally:
        if args.out:
            out_stream.close()
    if args.table:
        grouped = defaultdict(lambda: defaultdict(list))
        for r in records:
            grouped[(r["model"], r["effort"])][r["variant"]].append(r)
        print("| Model | Effort | Canonical | Level 1 (drink) | Level 2 (drink+table) | L1 sand_do | L2 sapling/table | Reasoning tok |")
        print("|---|---|---:|---:|---:|---:|---:|---:|")
        for (model, effort), variants in sorted(grouped.items()):
            def avg_pct(v):
                items = variants.get(v, [])
                return f"{sum(float(x['progress_pct']) for x in items)/len(items):.1f}%" if items else "—"
            l1_sand = sum(x["sand_do"] for x in variants.get("level1", []))
            l2_tbl = sum("place_table" in x["achievements"].split() for x in variants.get("level2", []))
            l2_n = len(variants.get("level2", []))
            rsn = sum(x["reasoning_tokens"] for vs in variants.values() for x in vs)
            print(f"| {model} | {effort} | {avg_pct('canonical')} | {avg_pct('level1')} | {avg_pct('level2')} | {l1_sand} | {l2_tbl}/{l2_n} | {rsn:,} |")


if __name__ == "__main__":
    main()
