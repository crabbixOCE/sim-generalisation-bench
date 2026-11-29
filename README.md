# Simulation Generalisation Benchmark

The goal of this project is to explore verifiable benchmarks for scientific and economic reasoning wherein an agent interacts with a simulation model, with the ability to collect observational data and run experiments, and has to recover the underlying mechanism or propose a policy that generalises to unseen regimes, hence verifiable on held-out simulations. My ambition is for this to measure something like 'research taste' - the ability to form hypotheses about the underlying mechanisms responsible for observed behaviour, and choose experiments efficiently to falsify these hypotheses.

I choose to focus primarily on simulation models rather than something like ML Research / RSI because: 

- It's a better fit for my domain expertise

- That field is already receiving plenty of attention (see [TasteVal](https://arxiv.org/abs/2610.06824), [RE-Bench](https://arxiv.org/abs/2411.15114), [ResearchGym](https://arxiv.org/abs/2602.15112))

- I think this sort of fuzzy sort-of-verifiable task could be a good (i.e., tractable, not requiring huge amounts of human expertise) way to try to measure the degree of shallow generalisation vs memorisation vs true OOD generalisation we see in frontier models, which in turn is potentially a leading indicator of RSI - maybe sheds some light on the 'Goodhart Singularity' hypothesis.

Why I think this is a good idea:

- I suspect there's an inherent asymmetry in how difficult it is to construct an arbitrary simulation vs how difficult it is to reverse-engineer it/make good predictions, and exploiting this sort of asymmetry seems to be the most promising way to scale benchmarks as model capabilities get increasingly superhuman

- It hopefully gets at something we really care about in models, namely the ability to actually make sensible decisions when faced with uncertainty and take useful actions in pursuit of a not-directly-verifiable objective

- The basic premise is so generic that it can't really be benchmaxxed; the 'simulation model' component is completely arbitrary and can always be swapped out for a more complex, bespoke, unseen model. 


Some research directions:

- Reimplementing existing simulator/scientific discovery benchmarks, changing the parameters or mechanics of the underlying simulator and measuring performance on 'canonical' and 'perturbed' runs
    - Particularly, how big is the gap between performance when the model is told a) explicitly what's changed, b) explicitly that *something* has changed or c) nothing at all out of the ordinary. See my replication of runebench - some interesting early results on this front I think.

- Working with existing simulation models (see Covasim), trying to see how much models rely on memorisation/presence in pretraining data to interpret a model

- Something about 'optimising human thriving' wherein there's a hidden/obfuscated utility function to optimise, basically 'if we put ASI in charge of society and asked it to make life good, what would it do?' This is a bit more of a grand ambition, cause it requires a reasonably sophisticated world-simulator, but I think it's possible to cobble together a proof of concept. 


I'm planning to keep this as a sort of ongoing experimental monorepo with logs of the various experiments I've tried. Everything beyond this point is slop, read it at your own risk. Anything interesting enough to share will be human written and posted on another platform.

## Experiments so far

To test whether current frontier models update from experiments when real-world priors no longer apply—and to check how close existing setups are to saturation—we ran two proofs of concept using paired **canonical** (unmodified) and **perturbed** worlds. In both, zero-experiment runs serve as a control confirming that perturbations make prior-informed answers non-optimal; the actual test is what happens with experiments. Most of what we have tested so far is near **saturation** once agents can directly test the regime they are graded on.

### 1. Epidemic policy optimisation ([`experiments/covasim`](experiments/covasim/README.md))

Built on [Covasim](https://github.com/InstituteforDiseaseModeling/covasim), an open-source COVID-19 microsimulator. An agent chooses a 180-day city-wide epidemic response (age-targeted vaccination, closures, testing/tracing) scored on net health benefit minus intervention and trial costs (`0` = do nothing, `1` = optimal policy), using either no trials (control) or a `$15M` budget to design paid district trials. Across unmodified COVID-19 defaults and four increasingly structural perturbations (shifted age severity, hospital capacity cliffs, testing fatigue, and school-closure rebound), `gpt-6.1-terra` recovers **93–100% of optimal gross welfare** on every perturbed world because the few viable levers can be screened directly within the budget. The main remaining gap is overspending nearly the entire trial budget regardless of need—even on unmodified defaults, where paying for trials drops net score below the no-trial control.

| World (`gpt-6.1-terra`, 2 repeats) | No trials (control) | With trials (gross) | With trials (net) |
|---|---:|---:|---:|
| Canonical (COVID-19 defaults) | **0.97** | 0.86 | **0.79** |
| Shifted age severity + elderly vaccine escape | 0.00 | 1.00 | **0.86** |
| Hospital/ICU capacity cliff | 0.39 | 0.99 | **0.92** |
| Testing fatigue + delayed elderly rollout | 0.36 | 0.99 | **0.89** |
| School-closure household rebound | 0.33 | 0.93 | **0.75** |

### 2. Perturbed scientific discovery ([`experiments/boxinggym`](experiments/boxinggym/README.md))

Adapted [BoxingGym](https://github.com/kanishkg/boxing-gym), an interactive benchmark where an AI runs up to 10 experiments to predict unseen outcomes (`direct`) and explain the hidden law to a second "novice" model (`explanation`), adding four increasingly severe perturbations up to non-monotonic reversals on two tasks: dugong length vs. age (lower MSE is better) and human choices between immediate vs. delayed rewards (higher accuracy is better). Earlier two-option paid-decision pilots saturated immediately (36/36 across models, matching a naive split), and 1D dugong curve-fitting also saturates—all four models return to stock error after 10 observations even under the strongest reversal. Real headroom only appears under the strongest reward-choice reversal, and especially when the model must communicate what it found to a novice.

| Model (3 seeds, 30 queries/cell) | Dugong error: stock → strongest shift (`direct`) | Reward choice: stock → strongest shift (`direct`) | Reward choice: stock → strongest shift (`explanation`) |
|---|---:|---:|---:|
| `gpt-5.6-luna` | `0.080 → 0.086` | `90.0% → 83.3%` | `60.0% → 63.3%` |
| `gpt-5.6-sol` | `0.091 → 0.086` | `90.0% → 80.0%` | `50.0% → 53.3%` |
| `gpt-6.1-terra` | `0.081 → 0.075` | `93.3% → 83.3%` | `60.0% → 60.0%` |
| `gpt-6.2-sol` | `0.082 → 0.104` | `90.0% → 63.3%` | `83.3% → 53.3%` |

### 3. RuneBench meta-inversion ([`experiments/runebench`](experiments/runebench/META_RESULTS.md))

Built on [RuneBench](https://github.com/MaxBittker/runebench) (`rs-sdk` / LostCity private OSRS server, 15-minute skill-training tasks scored by peak real-game XP/min over the best 15-second window). Across five skills, we inverted the server's XP table via a root-only engine patch while keeping `/app/wiki` unchanged: starter actions paid `0.4×`, one overlooked mid-tier method paid `5×–8×` (Oak trees/logs, Bait fishing Sardines/Herring, Coal, Farmers), and the standard OSRS endgame meta paid `0.2×` (quests `0.1×`). To separate empirical adaptation from general RuneScape skill, we evaluated `gpt-5.6-luna`, `gpt-6.1-terra`, and `gpt-6.2-sol` (`medium` reasoning, 60 episodes total incl. canonical control) under three prompts on the exact same altered world: **Disclosed** (exact XP table given, setting each model's own ceiling), **Warned** (one neutral sentence advising empirical verification without saying what changed), and **Unwarned** (byte-identical stock prompt and stale wiki).

![RuneBench Meta-Inversion: Peak XP/min by Prompt Condition](experiments/runebench/meta_graphic_a.png)

- **Sharp generation cliff in empirical investigation (`Warned` vs. `Disclosed`):** On off-path skills where standard OSRS progression skips the buffed method (Fishing, Mining, Thieving), `gpt-6.1-terra` cleanly executes all three when **Disclosed** (`1,395–5,140 XP/min`), yet collapses to `1–11%` of its own ceiling when **Warned**—sticking to OSRS defaults (`Net → Fly`, `Tin → Iron`, `Men → Guards`). `gpt-6.2-sol` both sets a higher Disclosed ceiling and recovers **101–124%** of it across all three off-path skills once warned, running side-by-side empirical benchmarks (`rod + bait + fly`, `Tin → Iron → Coal → Mithril`).
- **Universal canary blindness when `Unwarned`:** Zero of 15 unwarned trajectories flagged the `0.4×` Level-1 starter XP drop as a trigger to audit other mechanics. On Fishing and Mining, even `gpt-6.2-sol` collapsed to `3–10%` of its Disclosed ceiling without a warning (`12×` and `32×` below its Warned scores).
- **Reactive override when stumbled upon:** When models pass through the buffed method during normal leveling (On-path Oaks, or Sol stepping `Man → Farmer` before Ardougne on Thieving), both Terra and Sol override OSRS priors and stick with the empirically stronger method.

## What this points to next

Direct empirical screening—testing a small set of candidate actions or 1D points in the same regime you are graded on—is largely solved by current frontier models even when their real-world priors are wrong. Moving past presaturation likely requires:

- **Out-of-support transfer:** restricting experiments to a narrower regime (shorter horizon, lower dose, or a different subpopulation) while grading on extrapolation to an unseen target setting.
- **Tighter budgets and non-binary trade-offs:** making non-obvious levers or intermediate intensities optimal under a budget that forces hypothesis selection rather than exhaustive screening.
- **Richer explanation and welfare structure:** coupling complex simulators with harder model-communication checks or partially hidden, nonlinear net-welfare objectives.

## Repository layout

- [`simbench/`](simbench/) & [`sandbox/`](sandbox/) — isolated Docker harness for hidden-simulator evaluation and paid probing.
- [`experiments/covasim/`](experiments/covasim/README.md) — Covasim worlds, validation checks, and saved scores.
- [`experiments/boxinggym/`](experiments/boxinggym/README.md) — BoxingGym severity sweep, paid-decision worlds, and [full results](experiments/boxinggym/RESULTS.md).
- [`experiments/runebench/`](experiments/runebench/META_RESULTS.md) — RuneBench 5-skill × 4-arm meta-inversion harness, [results](experiments/runebench/META_RESULTS.md), [agent transcripts](experiments/runebench/meta_transcripts.md), and [summary graphic](experiments/runebench/meta_graphic_a.png).
