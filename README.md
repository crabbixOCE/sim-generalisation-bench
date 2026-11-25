# Can an agent figure out a simulation?

Are simulations cheaper to write than to figure out? An agent gets a hidden
simulation, a small experiment budget, and twelve prediction questions. Generated worlds ask four questions inside the experiment range, four outside it,
and four at later times (24 and 72), with controls inside the experiment range.
Experiments and the first eight questions report times 0, 2, 4 and 8. The agent sees only
a neutral description, controls and measurements, never source or hidden values.
Each probe reports means and standard deviations from four fresh runs.

## Worlds

A world in `worlds/` declares `DESCRIPTION`, `CONTROLS`, `OBSERVABLES`, `TIMES`,
`HIDDEN`, `TRUTHS`, `QUESTIONS` and `run(controls, hidden, seed)`. Controls declare
`type`, `probe`, `test` and `help`. Each truth is a hidden-settings dictionary;
questions stay the same across truths. A two-number hidden prior means an
inclusive integer range or continuous float range; other lists mean choices.
Optional `SNAPSHOTS = True` exposes a run's `_snapshot` value.

Generated worlds compose up to eight stochastic processes on a random
undirected contact graph: adoption, infection, harvesting, imitation, link
selection, conservative exchange, reproduction and refractory activity. Each
has two physical parameters. For two or more parts, hidden source and direction
settings couple one process's state to another's event rate (or adoption
threshold). The prior contains at least 500 settings. Controls follow the
selected processes: population varies only with a fixed-capacity pool, and
contacts only with a network process. Population is otherwise 80. Initial
fractions, starting stocks and per-person effort supply other physical knobs.
No control triggers a separate regime rule. With `--hidden H`, H randomly selected processes run and affect the others but
report no measurements. The agent sees neutral measurement and control names;
the private source maps them to their physical meanings. Generated source begins with a
private explanation of the processes, each truth's wiring and measured
outcomes.

Generation is bounded by `--attempts` (default 40); failure to find a world is
a reported result. For each composition, up to 40 truths are drawn from the
prior; the first three passing every filter are saved. A composition with fewer
than three is rejected.

## Scoring

Truth is the mean of 32 runs. Each observable's scale is its standard deviation
across truth questions and times, with a small positive minimum.

1. Error = mean(min(abs(prediction - truth) / scale, 2)).
2. Floor = the same error for an independent ensemble of 32 runs.
3. Skill = (baseline error - prediction error) / (baseline error - floor).

The baseline copies the nearest observation from a fixed random probe bank,
using distances normalized by control ranges. Skill zero matches this baseline;
one matches the floor. Overall, inside, outside and late skills are reported separately.
For late questions the baseline repeats its last experimental measurement.
A subset with baseline < 3 × floor or baseline minus floor < .05 has
undefined skill, printed as `n/a`.
The generic oracle searches the hidden prior, screens candidates on every supplied probe,
then refines 64 survivors with 32 replicates on the full bank. For a sampled large prior it also tries nearby settings; it never uses the true setting.

## Generation filters

Every truth must pass: zero-probe oracle skill ≤ .5, bank oracle skill ≥ .9,
and baseline ≥ 3 × floor. Every observable must spread across questions by ≥ 5
× replicate noise at the final time as well as across all questions and times;
every control must change answers by ≥ 5 × floor; removing each part must
change answers by ≥ 5 × floor, using the most affected observable’s capped
normalized error and that same observable’s floor. Control and wiring effects
use this rule too. Finally, a quadratic ridge fit to 200 in-range probes must
have outside skill < .5. `check` reports that curve-fit skill for hand-written
worlds too, as information only. The floor must be at least .005. For multiple
parts, three distinct random alternative wirings with true physical parameters
must each change answers by at least 5 × the affected observable’s floor.
Binary states and contact similarity are direct 0–1 coupling signals; harvest
and holdings are divided by themselves plus their population mean. The target
rate multiplier is `4**(sign * signal)` (for adoption, the threshold is
divided). The late baseline must exceed three times its noise floor, and the fitted oracle
must reach .9 late skill. Rejected candidates print the failed filters; generation stops at the
attempt limit if too few pass. Cheap filters run before oracle fitting. A
rejected truth leaves the remaining truth draws available. No acceptance
threshold is relaxed.

## Commands

```sh
uv sync
uv run simbench generate --parts 3 --hidden 1 --count 2 --seed 30 --attempts 60
uv run simbench difficulty                 # separate intrinsic difficulty measures
uv run simbench check                      # every world and truth
uv run simbench check gen_p3_123456789
uv run simbench task schelling --budget 12
uv run simbench run schelling --truth 0 --budget 6
uv run simbench pilot 'gen_*'
uv run simbench results
uv run simbench show <unique-run-folder-prefix>
uv run simbench rescore
```

`config.toml` sets model, effort, limits, replicates, budgets, parallelism and how
many truths per world the pilot runs (first N). Pilot resumes by world, truth,
budget, model and effort. Runs need Docker and a saved `codex login`; they save
prompt, probes, predictions, score and transcript in `~/.local/share/simbench/pilot/`.
Folders are `<world>-t<truth>-b<budget>-<stamp>`. Rescore regrades saved predictions
and probes, preserving model and effort; older folders are truth zero.

Rescore preserves saved scores when their world source has been removed, and reports
those runs as skipped. Results groups unavailable worlds under parts=None.

`difficulty [WORLD]` reports parts, unmeasured parts, prior bits, probes needed by
the oracle, disagreement among its 32 fitted settings on outside and late questions,
curve-fit outside skill, and baseline outside/late errors. `results` also reports
rank correlations between each measure and saved agent skill, within each model and probe budget, using only worlds with that measure.
Generated questions use `{"controls": {...}, "times": [...]}`; predictions contain
one array per visible measurement in exactly that question’s time order. Older
worlds keep their original question format and have no late score.

The `habitat` family has two to four occupant types on a contact graph and
one or two shared conditions. Occupants change the conditions that affect their
colonisation. Two conditions may exchange through a hidden coupling. Run
`uv run python -m simbench.habitat --dial NAME --level VALUE --count 2 --seed S`.
Its slow dial is the condition's intrinsic response time divided by 8.
`slow_effective` additionally records the first time after 8 at which a central
control trajectory covers 63% of its remaining change to time 72, divided by 8
(integer ticks, 32 runs; choose the measurement with largest remaining change
relative to its trajectory range). It describes that finite trajectory, not an
asymptotic relaxation eigenvalue. The unmeasured sweep keeps two types and two
conditions fixed and omits 0–3 measurements; other sweeps draw the dimensions.
Only threshold sweeps require and calibrate a population tipping-point scan.

The `states` family has four to six exclusive states on a sparse contact graph.
Each hidden grid contains 12 random strongly connected directed move graphs.
Truth draws use a graph that can lose its initial active seed, so finite
population effects can be tested; the grid also includes spontaneous exits.
Every allowed move has a base hazard, optionally multiplied by a bounded
contact-state driver; the first move may require target-state contact.
Competing hazards move each person at most once per tick. An independent
initial draw puts each person in state 1 or state 0. Run `generate-states --dial
NAME --level VALUE --count N --seed S`. At unmeasured level 0 one state is
already omitted because shares sum to one; level u omits u additional states.
That sweep fixes six states. The slow dial is the designated single-exit
state's base holding time divided by 8. Size is the large-question population
relative to the largest probe population. Threshold scans use initial share
.065, inside the probe range [.01,.12], at time 72.

Levels are `slow`: 0.5, 1.5, 4, 10; `threshold`: -0.15, 0.15, 0.5, 1;
`unmeasured`: 0, 1, 2, 3; states additionally has `size`: 1, 4, 30, 300.
Non-threshold sweeps do not prescribe a tipping point. Empty cells mean the
bounded search found no world passing every filter. Measurement variation uses
five times RMS single-run standard deviation divided by sqrt(configured probe
replicates), at the final requested time and across all questions and times.

## BoxingGym decision tasks

Choose age 1 or 4 for a survey that values expected measured length. The
[BoxingGym growth model](https://github.com/kanishkg/boxing-gym/blob/b43e38cb03d09c13efa9cf4d9bae740d51157bfd/src/boxing_gym/envs/dugongs.py)
is the canonical world. The reflected world evaluates that same curve at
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

## Labour family: minimum-wage policy (`lb_*`)

A different task shape: build a model from observational data plus costly experiments, and
submit it as code. `simbench/labour.py` holds the simulator, oracle, scoring and generator.

**Economy.** 24 commuting zones (neighbours from 3-nearest geography), six skill groups and five
firm productivity types per zone. Each year, firms post marked-down wages; workers choose a
workplace zone (elasticity 3, neighbours weighted by `d`) and then a firm (elasticity `eps`);
participation follows a nested logit with elasticity `eta`. A minimum wage raises pay where it
lies between the markdown wage and productivity (monopsony gains), and destroys jobs whose
productivity is below `(1 - pass_)` × minimum (smoothed by within-cell dispersion; `pass_` is price
pass-through). Firm counts adjust toward profitability at speed `rho` (reallocation); a rise in a
skill group's labour share drives automation (`alpha`, time constant `tau`). Demand shocks are
national plus local AR(1). Hidden parameters: `eps, eta, rho, alpha, tau, d, pass_`, drawn
uniformly from `labour.PRIOR`.

**Agent's information.** `/app/panel.csv`: years -12..0, five outcomes per zone (employment,
low-skill employment, jobs per resident, mean wage, firms per 1000) from a noisy routine survey,
plus the minimum wage and the exact log demand index. Past minimum-wage rises were made by local
governments, mostly in local booms, and never exceeded 0.42 of the mean wage. So naive panel
regressions are confounded, and the regime where pass-through matters is unobserved.
`/app/zones.json`: population, neighbours, current wage and minimum wage.

**Pilots.** `pilot '{"zones": [...], "bite": b, "years": n}'`, with 1–8 zones, bite 0.35–0.55
and 1–3 years. A pilot returns all zones' outcomes from a five-times-larger evaluation survey.
It costs `2 + 0.25 × zones × years`, with a total cap of 48.

**Deliverable.** `/app/work/model.py` with `predict(policy)`, returning the expected *effect*
(policy minus unchanged minimum wages) on each outcome for years 1..n. The effect is
population-weighted over the policy's zones. After the agent finishes, `runtime.Discovery`:

1. closes the pilot service;
2. kills the agent's processes;
3. uploads 16 hidden policies;
4. runs the model through `sandbox/run_model.py`, with a 10-minute limit.

The 16 hidden policies are:

| Group | Count | Zones | Bite | Years |
|---|---|---|---|---|
| inside | 4 | 6 | 0.42–0.55 | 3 |
| outside | 4 | 6 | 0.60–0.72 | 3 |
| late | 4 | 6 | 0.42–0.55 | 10 |
| national | 4 | all 24 | 0.45–0.72 | 10 |

A policy the model fails on is scored as "no effect".

**Score.** Skill uses the usual capped normalised error, but:
- the baseline is "no effect";
- the floor is a second 256-run ensemble;
- each outcome's scale is the RMS true effect on that outcome.

From skill:
- value = clip(skill, −1, 1) − 0.01 × pilot cost;
- `net` = value / V\*, where V\* is the oracle's best value along a fixed 8-pilot bank (`labour.frontier`, cached on disk).

**Oracle.** The oracle knows the model class and nothing else: it uses the same panel and pilots as
the agent.
- **Likelihood:** profile likelihood with residual variance per outcome profiled out. It uses panel levels plus pilot changes since year 0, demeaned across zones (a DiD contrast). The pilot term is tempered by 2.
- **Search:** Latin-hypercube screen, then local refinement.
- **Sampling:** component-wise adaptive Metropolis.
- **Prediction:** averages over 32 posterior draws, so unidentified parameters are averaged over rather than guessed.

**Generation filters:**

| Filter | Requirement |
|---|---|
| Bank oracle skill | ≥ .85 |
| Best net value V\* | ≥ .3 |
| Oracle's optimum | Includes at least one pilot |
| Consensus model (mid-prior parameters, no data) | ≤ .5 |
| Two-way fixed-effects panel regression, extrapolated linearly | ≤ .5 |

`generate-labour` also prints each mechanism's ablation effect in floor units.

```sh
uv run simbench generate-labour --count 4 --seed 7
uv run simbench check lb_123456789      # frontier, baselines, filters
uv run simbench task lb_123456789       # prompt and public files
uv run simbench run lb_123456789
```
