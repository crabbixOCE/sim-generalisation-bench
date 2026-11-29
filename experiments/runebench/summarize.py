"""Summarize the native reward and reconcile every Responses call by request ID."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path

from run import EFFORT, MODEL, WORLDS
from setup import HERE, ROOT


def events(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def episode(path):
    ledger = events(path / "usage.jsonl")
    requests = {e["request"]: e for e in ledger if "request" in e}
    completed = [e for e in ledger if "completed" in e]
    completed_ids = {e["completed"] for e in completed}
    assert completed and len(completed_ids) == len(completed)
    assert completed_ids <= requests.keys()
    unmetered = len(requests) - len(completed_ids)
    assert all(e["model"] == MODEL and e["effort"] == EFFORT for e in requests.values())
    snapshots = {e["model"] for e in completed}
    assert len(snapshots) == 1 and next(iter(snapshots))
    sessions = list((path / "sessions").rglob("*.jsonl"))
    assert len(sessions) == 1
    session = events(sessions[0])
    contexts = [e["payload"] for e in session if e["type"] == "turn_context"]
    assert contexts and all(c["model"] == MODEL and c["effort"] == EFFORT for c in contexts)
    usage = [e["usage"] for e in completed]
    # The cutoff can close Codex while its final response is still being metered.
    api_counts = Counter((u["input_tokens"], u["input_tokens_details"]["cached_tokens"],
                          u["output_tokens"], u["output_tokens_details"]["reasoning_tokens"]) for u in usage)
    cli = [e["payload"]["usage"] for e in session if e["type"] == "token_usage_record"]
    cli_counts = Counter((u["input_tokens"], u["cached_input_tokens"], u["output_tokens"],
                          u["reasoning_output_tokens"]) for u in cli)
    assert cli_counts and not (cli_counts - api_counts), "Missing CLI completions in meter"
    cache = sum(u["input_tokens_details"]["cached_tokens"] for u in usage)
    uncached = sum(u["input_tokens"] for u in usage) - cache
    output = sum(u["output_tokens"] for u in usage)
    reasoning = sum(u["output_tokens_details"]["reasoning_tokens"] for u in usage)
    cost = (uncached + Decimal("0.05") * cache + 5 * output) / 1_000_000
    reward = json.loads((path / "reward.json").read_text())
    timing = json.loads((path / "timing.json").read_text())
    assert timing["verifier_status"] == 0 and reward["tracking"]["samples"]
    assert timing["cli_status"] in ("deadline", 0)
    return dict(task="woodcutting-xp-15m", world=path.name, model=MODEL,
                response_model=next(iter(snapshots)), effort=EFFORT,
                peak_xp_min=reward["peakXpRate"], total_xp=reward["xp"], level=reward["level"],
                calls=len(usage), attempts_without_usage=unmetered, uncached_input=uncached, cached_input=cache,
                output=output, reasoning=reasoning, usd_terra_rate=f"{cost:.8f}",
                agent_seconds=round(timing["agent_seconds"], 3),
                episode_seconds=round(timing["episode_seconds"], 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--output", type=Path, default=HERE / "episodes.csv")
    args = parser.parse_args()
    rows = [episode(ROOT / "runs" / args.run / w) for w in WORLDS]
    with args.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    pair = sum(Decimal(r["usd_terra_rate"]) for r in rows)
    print(f"Pair ${pair:.8f}. Ten pairs at Terra rates ${10 * pair:.8f}.")
