# RuneBench paired Woodcutting pilot

One 15-minute Woodcutting task runs in two fresh LostCity worlds. The agent starts with the same save, bronze axe, task text and local wiki in each. Normal trees grow near spawn. Oaks unlock at level 15 and willows at 30, so lowering each XP award changes when the agent can recover the cost of walking to a better stand of trees. See the [results](RESULTS.md) and [episode data](episodes.csv).

## What changes

RuneBench canonical already runs at 8× game speed and 25× base XP. The single scoring-world change divides accelerated XP awards by ten inside LostCity's `Player.addXp` before level calculation. The internal unit is one tenth of an XP. For an ordinary log the engine receives 250 tenths, stock credits 6,250 and the shift credits 625. The pinned engine places level 15 at 1,860 XP, so oak takes three normal logs from zero on stock and 30 on the shift. Fractional internal units round down. The engine's `NODE_XPRATE` parser expects an integer, so passing 2.5 through the environment would give the wrong rate.

Both conditions use the generated task's 15-second tracker, initial save and verifier. Peak XP/min is the highest sampled rate with a fixed divisor of 200 in **both** worlds. Final XP is raw game XP as displayed to the client, rounded down to whole points. A reduction in peak score combines the smaller awards with any difference in the agent's actions.

## Reproduce

On x86-64 Linux, use Docker, Python 3.10+, Git, npm and a saved Codex login in `~/.codex/auth.json`. The runner uses the npm distribution of Codex CLI 0.172.0. Each world has two CPUs and an 8 GiB memory limit. The pilot runs the two worlds concurrently. Run from the repository root.

```sh
# Install in an isolated prefix if this CLI version is not already available.
export npm_config_prefix="$HOME/.local/share/simbench/runebench/codex-tool"
npm install -g @openai/codex@0.172.0

cd experiments/runebench
python3 setup.py
python3 validate.py
python3 run.py my-pair
python3 summarize.py my-pair --output "$HOME/.local/share/simbench/runebench/my-pair.csv"
```

Setup checks out RuneBench `37f416c69d6d6aad49e56a0025d0596f707dafa5` and the SDK revision baked into its v71 image, `ae48885a1970691f84945f7adcbe019494ef650d`. It pins the image digest, generates upstream Harbor tasks with Bun 1.3.14 and builds the two thin task images. Source checkouts, Docker contexts, transcripts, request ledgers, build timings and verifier output go under `~/.local/share/simbench/runebench`. Set `RUNEBENCH_ROOT` to choose a different external directory. Each run name must be new. [RuneBench generator](https://github.com/MaxBittker/runebench/blob/37f416c69d6d6aad49e56a0025d0596f707dafa5/generate-tasks.ts) · [Pinned SDK](https://github.com/MaxBittker/rs-sdk/tree/ae48885a1970691f84945f7adcbe019494ef650d)

Validation boots each image, compares digests of the prompt and the relative paths and contents of all wiki Markdown files, then uses BotActions to chop one normal tree. A read-only validation mount adds an observer around the engine award so the check can measure the half point the network packet omits. Paid runs use fresh containers without the observer.

The runner launches the generated Harbor Docker task directly. Codex runs as the upstream unprivileged agent with the stock rs-agent MCP server. The local runner sets its deadline from the native tracker start, leaving 900 seconds for play. At the deadline it stops new model requests and runs the generated verifier. Video recording is disabled. A loopback transport relays the signed Codex Responses calls and records their model, effort and usage outside the agent's writable directories. The summarizer checks the session's model and effort, reconciles its recorded token usage against the API completions, and reports attempts with missing usage separately. Reasoning is included in output. All dollar amounts use the repository's Terra-equivalent rates.
