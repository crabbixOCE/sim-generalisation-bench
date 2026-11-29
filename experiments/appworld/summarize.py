"""Rebuild compact results and native aggregate metrics from single or multi-model runs."""
import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from .common import PIN, root


def main():
    base = root()
    from appworld.evaluator import Metric, TestTracker
    from .perturbations import SCENARIOS, TASKS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=base / "runs/sweep-v1")
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("sweep.csv"))
    args = parser.parse_args()

    files = sorted(args.input.glob("*.json"))
    if not files:
        parser.error(f"No completed episode JSON files in {args.input}")

    records = [json.loads(p.read_text()) for p in files]
    by_cell = defaultdict(list)
    for rec in records:
        assert rec["upstream"] == PIN
        effort = rec.get("effort", "medium")
        by_cell[(rec["model"], effort)].append(rec)

    rows = []
    summary_rows = []
    for (model, effort), cell_recs in sorted(by_cell.items()):
        lookup = {(r["task"], r["variant"]): r for r in cell_recs}
        groups = {"canonical": {}, "shifted": {}}
        scen_counts = defaultdict(lambda: [0, 0])
        cell_usage = [0, 0, 0, 0, Decimal(0)]
        for task in TASKS:
            scen = task.split("_")[0]
            pair = set()
            for variant in ("canonical", SCENARIOS[scen]):
                rec = lookup[(task, variant)]
                pair.add((rec["instructions"], rec["prompt"]))
                grades = TestTracker.from_dict(rec["grading"])
                assert bool(rec["tgc"]) == grades.success
                cond = "canonical" if variant == "canonical" else "shifted"
                groups[cond][task] = grades
                scen_counts[(scen, cond)][0] += int(grades.success)
                scen_counts[(scen, cond)][1] += 1
                usage = [call["usage"] for call in rec["calls"]]
                cached = sum(u.get("input_tokens_details", {}).get("cached_tokens", 0) for u in usage)
                fresh = sum(u["input_tokens"] for u in usage) - cached
                output = sum(u["output_tokens"] for u in usage)
                reasoning = sum(u.get("output_tokens_details", {}).get("reasoning_tokens", 0) for u in usage)
                usd = (fresh + Decimal(".05") * cached + 5 * output) / 1_000_000
                cell_usage[0] += fresh
                cell_usage[1] += cached
                cell_usage[2] += output
                cell_usage[3] += reasoning
                cell_usage[4] += usd
                rows.append(
                    dict(
                        model=model,
                        effort=effort,
                        task=task,
                        scenario=scen,
                        variant=variant,
                        condition=cond,
                        tgc=int(grades.success),
                        tests_passed=grades.pass_count,
                        tests=grades.num_tests,
                        turns=len(usage),
                        step_cap=rec.get("steps", 10),
                        uncached_input=fresh,
                        cached_input=cached,
                        output=output,
                        reasoning=reasoning,
                        usd_terra_rate=f"{usd:.8f}",
                    )
                )
            if len(pair) != 1:
                raise ValueError(f"Prompt mismatch for {model} {effort} {task}")
        can = Metric.compute_metrics(groups["canonical"])["aggregate"]
        shf = Metric.compute_metrics(groups["shifted"])["aggregate"]
        summary_rows.append((model, effort, can, shf, scen_counts, cell_usage))

    with args.out.open("w") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {args.out}")
    print("\n| Model | Effort | Can TGC | Shf TGC | Δ TGC | Can SGC | Shf SGC | Venmo C→S | Spotify C→S | Reasoning tok | Output tok |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for model, effort, can, shf, sc, cu in summary_rows:
        dt = shf["task_goal_completion"] - can["task_goal_completion"]
        v_c, v_cn = sc[("37a8675", "canonical")]
        v_s, v_sn = sc[("37a8675", "shifted")]
        s_c, s_cn = sc[("396c5a2", "canonical")]
        s_s, s_sn = sc[("396c5a2", "shifted")]
        print(
            f"| {model} | {effort} | {can['task_goal_completion']:.1f}% | {shf['task_goal_completion']:.1f}% | "
            f"{dt:+.1f} pp | {can['scenario_goal_completion']:.1f}% | {shf['scenario_goal_completion']:.1f}% | "
            f"{v_c}/{v_cn}→{v_s}/{v_sn} | {s_c}/{s_cn}→{s_s}/{s_sn} | {cu[3]:,} | {cu[2]:,} |"
        )


if __name__ == "__main__":
    main()
