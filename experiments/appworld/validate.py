"""Run the published solver and an adapted solver against native state tests."""
import ast
import csv
from pathlib import Path

from .common import root

# This adapter verifies search candidates against exact song detail before queuing.
SEARCH_HELPER = """
def exact_candidates(**kwargs):
    result = []
    page = 0
    while True:
        batch = apis.spotify.search_songs(**kwargs, page_index=page, page_limit=20)
        result.extend(apis.spotify.show_song(song_id=row['song_id']) for row in batch)
        if len(batch) < 20:
            return result
        page += 1
"""


def adapt(code, variant):
    tree = ast.parse(code)
    changed = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        if name == "apis.venmo.create_transaction" and variant == "cents":
            amount, = [arg for arg in node.keywords if arg.arg == "amount"]
            amount.value = ast.BinOp(amount.value, ast.Mult(), ast.Constant(100))
            changed += 1
        if name == "apis.spotify.search_songs" and variant == "search_index":
            node.func = ast.Name("exact_candidates", ast.Load())
            changed += 1
    if changed != 1:
        raise ValueError("Unexpected upstream oracle")
    prefix = SEARCH_HELPER if variant == "search_index" else ""
    return prefix + ast.unparse(tree)


def main():
    root()
    from appworld import AppWorld
    from .perturbations import SCENARIOS, TASKS, contract

    rows = []
    for task in TASKS:
        shift = SCENARIOS[task.split("_")[0]]
        prompts = set()
        docs = {}
        for variant, oracle in [("canonical", "stock"), (shift, "stock"), (shift, "adapted")]:
            with contract(variant), AppWorld(task, experiment_name=f"verify-{variant}-{oracle}",
                                            ground_truth_mode="full", raise_on_failure=False) as world:
                prompts.add(world.task.instruction)
                app, api = (("venmo", "create_transaction") if shift == "cents"
                            else ("spotify", "search_songs"))
                docs[variant] = world.execute(
                    f"print(apis.api_docs.show_api_doc(app_name={app!r}, api_name={api!r}))"
                )
                code = world.task.ground_truth.compiled_solution_code
                if oracle == "adapted":
                    code = adapt(code, variant)
                output = world.execute(code + "\nsolution(apis, requester)")
                tracker = world.evaluate()
                print(task, variant, oracle, tracker.success, flush=True)
                if "Execution failed" in output or tracker.success != (variant == "canonical" or oracle == "adapted"):
                    raise RuntimeError(f"Unexpected oracle outcome: {output} {tracker.to_dict()}")
                rows.append(dict(task=task, variant=variant, oracle=oracle, tgc=int(tracker.success),
                                 tests_passed=tracker.pass_count, tests=tracker.num_tests))
        assert len(prompts) == 1
        assert "Execution failed" not in docs[shift]
        if shift == "cents":
            assert "100 cents = 1 dollar" in docs[shift] and docs[shift] != docs["canonical"]
        else:
            assert docs[shift] == docs["canonical"]
    with Path(__file__).with_name("validation.csv").open("w") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
