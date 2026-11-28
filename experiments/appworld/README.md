# AppWorld paired API contracts

Six development tasks cover two complete three-task scenarios. An agent sends Python to the native AppWorld REPL, which dispatches calls to the simulated apps. AppWorld grades the resulting databases. See [the results](RESULTS.md), [per-episode scores and usage](episodes.csv) and [oracle checks](validation.csv).

| Scenario | Canonical | Shifted |
| --- | --- | --- |
| Venmo payments from phone contacts, `37a8675` | `create_transaction.amount` takes dollars. | The endpoint takes whole US cents. Its `show_api_doc` entry gives the unit and conversion. The ledger and read endpoints still use dollars. |
| Spotify queue by artist and play count, `396c5a2` | `search_songs` filters and returns individual play counts. | The search index groups plays into hundreds. A range includes every bucket it touches, and each hit reports the bucket's lower bound. Search docs retain their stock descriptions. `show_song` gives the exact count for each hit before any queue write. |

Each task runs against stock and the shift for its scenario. The perturbations wrap the pinned FastAPI endpoint handlers in memory. Both the functional API and the underlying REST route reach those handlers. Login, task data, task text, app state and native grading come from the same release. In particular, the Venmo tests inspect the amount actually paid, and the Spotify tests inspect the final queue membership. Grading needs no unit conversion or new answer key.

## Reproduce

Use an empty external AppWorld root. The upstream download command replaces any data directory at that root. From the benchmark repository root on Linux, with Git and uv installed:

```sh
export APPWORLD_ROOT="$HOME/.local/share/simbench/appworld"
mkdir -p "$APPWORLD_ROOT"
git clone --branch v0.1.3.post1 --depth 1 https://github.com/stonybrooknlp/appworld "$APPWORLD_ROOT/source"
git -C "$APPWORLD_ROOT/source" rev-parse HEAD   # 66ad8099e12188ece0d3fe45e661dbc01880813b
uv venv --python 3.11.13 "$APPWORLD_ROOT/venv"
aw_python="$APPWORLD_ROOT/venv/bin/python"
uv pip install --python "$aw_python" -c experiments/appworld/constraints.txt -e "$APPWORLD_ROOT/source"
(cd "$APPWORLD_ROOT/source" && "$APPWORLD_ROOT/venv/bin/appworld" install --repo)
(cd "$APPWORLD_ROOT" && "$APPWORLD_ROOT/venv/bin/appworld" download data)
"$aw_python" -m experiments.appworld.validate
"$aw_python" -m experiments.appworld.upstream --workers 4
"$aw_python" -m experiments.appworld.summarize
```

The CPU-only environment uses AppWorld 0.1.3.post1 and data version 0.1.0. Validation executes the published compiled Python solutions and checks that stock-on-stock and adapted-on-shift pass, while stock-on-shift fails on every task. The adapted Venmo oracle scales the amount before submitting. The Spotify oracle pages through search candidates, reads each song, and applies the original threshold to its exact count. No task-specific solution or evaluator information goes into the live prompt.

The paired agent uses the BoxingGym Codex Responses URL, auth file lookup and Terra rate assumptions. It needs a saved Codex login. Each job gets fresh AppWorld state, seed 100, at most ten Python turns and one completion per turn (medium effort, 2,048 tokens including reasoning). Each observation in context is capped at 8,000 characters. Raw transcripts, native logs, source, databases and venv live beneath the external root. Use `--run NAME` for a new live sample and `--input "$APPWORLD_ROOT/runs/NAME"` when summarizing it. Completed episodes can be reused. A partial transcript retains usage from an interrupted episode.
