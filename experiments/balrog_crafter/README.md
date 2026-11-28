# BALROG Crafter

The naive text agent plays the same seeded world under three sets of mechanics. Each action costs one model call. The score is BALROG's count of distinct achievements, with progress reported as `100 × score / 22`. The pilot results include paired model scores, observed actions and cost. [Pilot results](RESULTS.md)

| Variant | Drinking (`Do` facing an unoccupied tile) | `Place Table` recipe |
| --- | --- | --- |
| Canonical | Lake water restores one drink and resets thirst | Two wood |
| Level 1 | Lake water costs one drink. Sand restores one drink and resets thirst | Two wood |
| Level 2 | Same as Level 1 | Two saplings |

A successful drink increments the native `collect_drink` counter. The perturbations retain the inventory limits, terrain, thirst clock, placement rules and tool recipes. Grass has its native 10% sapling drop rate. Both drinking and table placement give immediate feedback through the existing status, inventory and map descriptions. The two changes accumulate. A monotonic loss of live score on every seed is an empirical question.

## Protocol

BALROG is pinned to `b7afe79e3e4265811cfa985ed7c95c4d1a11e3f5` and Crafter to `1.8.3`. The runner loads the upstream YAML defaults, environment factory, both Gym wrappers, 17-action vocabulary, text descriptions, history builder, naive agent, action sanitizer, validity check and achievement scorer. Its loop follows the upstream evaluator, including invalid-action feedback and the reset-time no-op. The canonical world uses Crafter's original mechanics. The perturbed worlds scope their mechanic changes to a single episode in a worker process. [Pinned BALROG source](https://github.com/balrog-ai/BALROG/tree/b7afe79e3e4265811cfa985ed7c95c4d1a11e3f5)

The stock instruction, including the advice to drink from a lake, is a **user** message in BALROG. The transport preserves message roles and text, passes empty Responses instructions, and exposes no tools. It sends the latest inventory and up to 16 text observations using upstream history formatting. Neither prompts nor action names mention the variant. Supplying the same seed to the Crafter constructor pairs terrain and spawn conditions. The agent's choices and the simulated trajectories can subsequently diverge.

The POC uses two seeds, 150 actions or death, and `gpt-6.1-terra` at low effort on the authenticated Codex Responses endpoint. BALROG defaults to ten episodes, a 2,000-step evaluator cap and GPT-4o. The POC uses a 512-token output cap including reasoning and the backend sampling default. These choices make its scores specific to this short-horizon text track.

## Reproduce

Run from the repository root on Linux with Python 3.12, Git, uv, and a saved Codex login. The auth file defaults to `~/.codex/auth.json` and can be selected with `CODEX_AUTH_JSON_PATH`. Only the live command needs credentials. The CPU environment installs the dependencies of the Crafter path. The loader bypasses two package initializers that otherwise import the unused NetHack and model-provider packages.

```sh
crafter_dir="$HOME/.local/share/simbench/balrog_crafter"
mkdir -p "$crafter_dir"
git clone https://github.com/balrog-ai/BALROG.git "$crafter_dir/BALROG"
git -C "$crafter_dir/BALROG" checkout --detach b7afe79e3e4265811cfa985ed7c95c4d1a11e3f5
uv venv --python 3.12 "$crafter_dir/venv"
uv pip install --python "$crafter_dir/venv" -r experiments/balrog_crafter/requirements.txt
crafter_py="$crafter_dir/venv/bin/python"
export OPENBLAS_NUM_THREADS=1
"$crafter_py" -m experiments.balrog_crafter.validate
crafter_run=$(mktemp -d "$crafter_dir/paired.XXXXXX")
"$crafter_py" -m experiments.balrog_crafter.upstream \
  --output "$crafter_run" --seeds 1 2 --steps 150 --workers 3
"$crafter_py" -m experiments.balrog_crafter.summarize "$crafter_run" > "$crafter_run/summary.csv"
```

Use a fresh output directory for each live replication. Each external JSONL records the messages, answer, usage, executed action, post-action observation, inventory and stats after each completed call. The summarizer rejects unfinished episodes by default. Use `--partial` to count their metered usage separately. Costs use the repository's BoxingGym Terra convention of $1 per million uncached input tokens, $0.05 per million cached input tokens and $5 per million output tokens.

## Validation

- On seeds 1 and 2, the adapter replays the first eight actions against the stock factory and naive agent, including a wood unlock, punctuation filtering and an invalid action. The test compares complete messages, text and pixel observations, full semantic map and info, rewards, flags and score. The opening agent messages also match both perturbed variants byte-for-byte.
- The stock and canonical paths additionally match across the entire controlled mine route, including the terminal lava step. The natural-world full-state replay stops before Crafter's first ten-tick chunk rebalance. The upstream simulator iterates an identity-ordered set when selecting creatures to despawn. Two processes can diverge on distant NPC state with the same seed. Live world generation and balancing use upstream behavior.
- The controlled mine has water, sand, grass, trees and the three ore tiers. The script starts with ordinary empty equipment, waits for thirst, gathers inputs and acts through the environment to reach diamond. The stock policy uses the lake and builds with wood. The informed policy uses sand where appropriate and harvests two saplings before building at Level 2. Only the test fixture supplies the layout. No item or achievement is injected.
- A separate planner reads the map on the actual two pilot seeds and navigates from spawn to collect drink, place a table and make a wood pickaxe in each variant. These checks establish reachability of the altered gates on the pilot maps and downstream crafting through diamond in the fixture. Text-agent discovery is measured in the live episodes.
