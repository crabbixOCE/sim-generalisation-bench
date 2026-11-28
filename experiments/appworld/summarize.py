"""Rebuild compact results and native aggregate metrics from a complete paired run."""
import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path

from .common import PIN, root


def main():
    base = root()
    from appworld.evaluator import Metric, TestTracker
    from .perturbations import SCENARIOS, TASKS
    from .upstream import MODEL

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=base / "runs/terra-poc")
    args = parser.parse_args()
    groups = {"canonical": {}, "shifted": {}}
    rows = []
    for task in TASKS:
        pair = set()
        for variant in ("canonical", SCENARIOS[task.split("_")[0]]):
            record = json.loads((args.input / f"{task}-{variant}.json").read_text())
            assert (record["model"], record["upstream"], record["task"], record["variant"]) == (MODEL, PIN, task, variant)
            pair.add((record["instructions"], record["prompt"]))
            grades = TestTracker.from_dict(record["grading"])
            assert bool(record["tgc"]) == grades.success
            groups["canonical" if variant == "canonical" else "shifted"][task] = grades
            usage = [call["usage"] for call in record["calls"]]
            cached = sum(u["input_tokens_details"]["cached_tokens"] for u in usage)
            fresh = sum(u["input_tokens"] for u in usage) - cached
            output = sum(u["output_tokens"] for u in usage)
            usd = (fresh + Decimal(".05") * cached + 5 * output) / 1_000_000
            rows.append(dict(task=task, variant=variant, tgc=int(grades.success),
                             tests_passed=grades.pass_count, tests=grades.num_tests, turns=len(usage),
                             uncached_input=fresh, cached_input=cached, output=output, usd=f"{usd:.8f}"))
        if len(pair) != 1:
            raise ValueError(f"Prompt mismatch for {task}")
    with Path(__file__).with_name("episodes.csv").open("w") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for condition, trackers in groups.items():
        print(condition, Metric.compute_metrics(trackers)["aggregate"])
    for field in ("uncached_input", "cached_input", "output", "usd"):
        print(field, sum(Decimal(r[field]) for r in rows))


if __name__ == "__main__":
    main()
