# BoxingGym experiments

The [results](RESULTS.md) cover the native Dugongs and Temporal Discounting
severity sweep and the earlier paid-decision pilots. Commands run from the
repository root. Per-episode transcripts and logs stay in the local output
directory.

**Summary of findings:** Both the two-option paid-decision pilots (36/36 across
`gpt-5.6-luna` and `gpt-5.6-sol`, matching a naive split baseline) and direct
1D curve-fitting on Dugongs (`0.075–0.104` MSE after 10 observations even at
Level 4, versus `0.080–0.091` on stock) are near saturation. Meaningful headroom
mainly appears under the strongest Level 4 non-monotonic reversal on Temporal
Discounting (`63.3%–83.3%` direct vs. `90–93%` stock) and on the
scientist-to-novice `discovery` track (`gpt-6.2-sol` falls from `83.3%` on stock
to `53.3%` at Level 4).

## Original BoxingGym protocol with paired simulators

`experiments.boxinggym.upstream` loads the stock Dugongs and Temporal Discounting
environments, prompts, query validation, prediction questions and scoring
from BoxingGym commit `b43e38cb03d09c13efa9cf4d9bae740d51157bfd`.
The plain-scientist `oed` track scores ten native prediction questions at
0, 1, 3, 5, 7 and 10 experiments. The `discovery` track scores the novice's
predictions after the scientist's ten experiments and explanation.

| Level | Dugongs | Temporal Discounting |
| --- | --- | --- |
| Canonical | Stock growth model | Stock choice model |
| 1 | Scale the growth mean by 0.93 | Multiply the discount rate by 1.25 |
| 2 | Add a size drop at age 0.85 | Reduce deferred value by 20% from day 45 |
| 3 | Add a penalty that grows after age 1.2 | Add an erosion of deferred value after day 100 |
| 4 | Add a stronger late penalty that can reverse the age–length comparison | Reduce the credited amount above 125, so increasing a nominal offer can lower its credited value |

The effects accumulate across levels. The runner seeds the stock draw
paths for repeatable pairs and leaves the original reward-choice goal's
label-balancing procedure in place. This procedure can select different
held-out inputs across variants. The backend uses high reasoning effort for
the four current snapshots and caps visible answers at the upstream 512
tokens. The backend does not expose the original GPT-4o temperature setting.
The separate information-gain analysis and probabilistic-programming agent
are outside these runs.

Use a separate Python 3.12 environment. The commands replace the upstream
NumPy pin with 1.26.4 for PyMC 5.13.1. A saved Codex login supplies model access.

```sh
boxinggym_repo=/path/to/boxing-gym
boxinggym_venv=/path/to/boxinggym-venv
boxinggym_output=/path/to/results
git clone https://github.com/kanishkg/boxing-gym.git "$boxinggym_repo"
git -C "$boxinggym_repo" checkout b43e38cb03d09c13efa9cf4d9bae740d51157bfd
python3.12 -m venv "$boxinggym_venv"
sed 's/^numpy==2\.0\.1$/numpy==1.26.4/' "$boxinggym_repo/requirements.txt" \
  > "$boxinggym_venv/boxinggym-requirements.txt"
"$boxinggym_venv/bin/pip" install -r "$boxinggym_venv/boxinggym-requirements.txt" tiktoken==0.10.0
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTENSOR_FLAGS=blas__ldflags= \
  "$boxinggym_venv/bin/python" -m experiments.boxinggym.upstream \
  --upstream "$boxinggym_repo" --output "$boxinggym_output" \
  --tracks oed discovery --seeds 1 2 3
python3 -m experiments.boxinggym.summarize "$boxinggym_output"
```

For the stock-only run, add `--variants canonical`. Use `--models` to select
fewer snapshots. The legacy `python -m simbench.boxinggym_upstream` command is
also supported.

## Paid decision tasks adapted from BoxingGym

These tasks use BoxingGym response models to evaluate a single downstream
choice after optional paid sampling. The original BoxingGym evaluation uses
its own observation interface, prediction questions and metrics for
experimental design and model discovery.

Choose age 1 or 4 for a survey that values expected measured length. The
[BoxingGym growth model](https://github.com/kanishkg/boxing-gym/blob/b43e38cb03d09c13efa9cf4d9bae740d51157bfd/src/boxing_gym/envs/dugongs.py)
supplies the length equation and parameter priors for the canonical decision
task. The reflected world evaluates that same curve at
`5 - age`. The late-drop variant reduces mean lengths from age 2 to age 4,
and the young-cohort variant raises mean lengths locally around age 1.
The two new shifts each have a peak size of twice the canonical age-1 to
age-4 gap for that hidden draw. All four versions share five screened
hidden draws and the same sampling noise at each public age and replicate
index. The five `--truth` indices are paired across worlds.

`probe '{"age": 1, "n": 3}'` measures three animals at age 1 and charges
0.002 meter-equivalent per animal. An episode can offer 0–8 measurements.
The raw score is expected measured length of the selected age minus the
total measurement cost. The normalized score gives 1 to the best choice
with no spending and 0 to the worse choice with no spending.

```sh
uv run simbench check dugongs_canonical
uv run simbench check dugongs_late_loss
uv run simbench run dugongs_canonical --truth 0 --budget 0 --model openai/gpt-6.1-terra --effort high
uv run simbench run dugongs_perturbed --truth 0 --budget 8 --model openai/gpt-6.1-terra --effort high
```

`check` reports the privileged score, the textbook choice of age 4, the
Gaussian sign-detection probability for one observation per arm and for
splitting the full cap, and the fixed-design score on each saved noise tape.

The other BoxingGym adaptations have three paired seeds each. Their
prompts, action spaces and query budgets match across worlds. The costs
model information gathering and the score is decision value minus cost.

| World prefix | Decision | Perturbation | Paid cap | Cost per observation |
| --- | --- | --- | ---: | ---: |
| `discount` | 28- or 42-day payment offer | Reflect the discounted value around the 35-day offer to represent a delay-linked credit | 24 | 0.00065 |
| `survival` | Which registry group to review for five-year mortality | Reverse the metastasis coefficient and recenter the log-rate, exchanging both groups' complete probability curves | 48 | 0.00033 |
| `location` | Higher-intensity receiver site | Move the single beacon 3 units from its nominal region along the x axis, with the original sensor kernel | 16 | 0.001 |
| `death_process` | Inspection time with more failed sensors | Add an independent restart process from time 0.5, leaving the original failure hazard | 100 | 0.00016 |

Use `_canonical` or `_perturbed` with each prefix. Survival measures
independent synthetic records, and Death Process uses a sensor-failure setting
with the original binomial model in the canonical condition. The binomial
checks compute exact sign-detection probabilities with half credit for ties.
The location and Dugongs checks use Gaussian power, approximating the
folded measurement noise in Dugongs.

```sh
uv run simbench task discount_perturbed --budget 24
uv run simbench check discount_perturbed
uv run simbench run discount_perturbed --truth 0 --budget 24 --model openai/gpt-6.1-terra --effort high
```
