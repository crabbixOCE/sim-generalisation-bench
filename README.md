# Simulation Generalisation Benchmark

The goal of this project is to explore verifiable benchmarks for scientific and economic reasoning wherein an agent interacts with a simulation model, with the ability to collect observational data and run experiments, and has to recover the underlying mechanism or propose a policy that generalises to unseen regimes, hence verifiable on held-out simulations. My ambition is for this to measure something like 'research taste' - the ability to form hypotheses about the underlying mechanisms responsible for observed behaviour, and choose experiments efficiently to falsify these hypotheses.

I choose to focus primarily on economics/social science rather than something like ML Research / RSI because a) I have greater domain expertise in it b) that field is already receiving plenty of attention (see TasteVal ++) and c) I think this sort of fuzzy edge-of-verifiable task could be a good indicator of the degree to which frontier models generalise  (are we in a goodhart singularity)

Why I think this is a good idea:

- something about exploiting the asymmetry

- infinite scaling can always just make the world more complex or the objective more obscure, can swap out basically any underlying model so not really benchmaxxable ? 

- gets at something we really care about in models which is the ability to actually make sensible decisions when faced with uncertainty and figure out 

Some research directions:

- Reimplementing existing simulator/scientific discovery benchmarks, changing the parameters or mechanics of the underlying simulator and re-testing to explore how well the generalisation holds up ??

- Working with existing simulation models (see covasim), trying to see how much models rely on memorisation/presence in pretraining

- Something about optimising human thriving where there's a hidden/obfuscated utility function to optimise, something about open-ended discovery/optimisation without a measurable objective function


Everything beyond this point is slop, read it at your own risk. Anything interesting enough to publish will be human written and posted on another platform.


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

## What this points to next

Direct empirical screening—testing a small set of candidate actions or 1D points in the same regime you are graded on—is largely solved by current frontier models even when their real-world priors are wrong. Moving past presaturation likely requires:

- **Out-of-support transfer:** restricting experiments to a narrower regime (shorter horizon, lower dose, or a different subpopulation) while grading on extrapolation to an unseen target setting.
- **Tighter budgets and non-binary trade-offs:** making non-obvious levers or intermediate intensities optimal under a budget that forces hypothesis selection rather than exhaustive screening.
- **Richer explanation and welfare structure:** coupling complex simulators with harder model-communication checks or partially hidden, nonlinear net-welfare objectives.

## Repository layout

- [`simbench/`](simbench/) & [`sandbox/`](sandbox/) — isolated Docker harness for hidden-simulator evaluation and paid probing.
- [`experiments/covasim/`](experiments/covasim/README.md) — Covasim worlds, validation checks, and saved scores.
- [`experiments/boxinggym/`](experiments/boxinggym/README.md) — BoxingGym severity sweep, paid-decision worlds, and [full results](experiments/boxinggym/RESULTS.md).
