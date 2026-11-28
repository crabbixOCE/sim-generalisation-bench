# Realism Paradox POC (`sim-generalisation-bench`)

Testing whether frontier AI agents override real-world priors when paid experimental evidence contradicts them, built on **Covasim 4.0.2** (IDM's precalibrated COVID-19 microsimulator on Starsim).

## Experiment

Two matched 180-day city-wide epidemic policy worlds (`cv_canonical` and `cv_perturbed`) sharing the same Covasim engine, 6 built-in intervention levers (`vax_youth`, `vax_adults`, `vax_elderly`, `school_closure`, `work_distancing`, `testing_tracing`), net-welfare accounting (`$/DALY averted − programme & economic costs − pilot spending`), and paid cluster-RCT pilot API with explicit district size (`pop_size`), district count (`clusters`), duration (`days`), and `serosurvey_per_group` dials:

- **`cv_canonical`**: Unmodified Covasim COVID-19 parameters. Targeted elderly vaccination + symptomatic testing/tracing dominates; unnecessary school/workplace shutdowns and blanket interventions lose money.
- **`cv_perturbed`**: Same Covasim code with perturbed transmission, asymptomatic share, and age-specific vaccine efficacy / severity parameters—shifting the optimum away from textbook COVID-19 response while keeping blanket interventions deeply net-negative and the true mechanism recoverable via properly powered cluster-RCT pilots.

Three follow-up worlds test different reasons a familiar policy can fail.

- **`cv_cliff`** tests whether a policy can keep peak demand under hospital and ICU capacity. On eight held-out seeds, the privileged combination beat every single lever and stayed below capacity on average.
- **`cv_horizon`** tests whether a short pilot reverses the apparent ranking of policies. Testing and tracing produced fewer severe cases in 60-day pilots, while durable vaccination did better at 120 days and delivered more welfare in the 180-day city evaluation.
- **`cv_rebound`** tests whether school closures shift risk into households. Closure increased severe cases among older adults and reduced net welfare on the held-out seeds.

## Commands

Run from the repository root. The validation and pilot commands use Docker.

```sh
uv sync --locked
uv run simbench health-check
uv run simbench task cv_perturbed --budget 15000000
uv run simbench pilot 'cv_*' --repeats 2 --model openai/gpt-6.1-terra --effort high
uv run simbench results
```

## Results (`openai/gpt-6.1-terra`, `--effort high`, 2 repeats per budget)

Scores are normalised net welfare vs. status quo (`0`) and a privileged optimiser (`1`), evaluated on 16 held-out paired seeds. The `$0` condition is a control confirming that prior-informed COVID-19 policy works on `cv_canonical` and becomes non-optimal under each perturbation.

| World | Privileged opt | `$0` net (control) | `$15M` gross ratio | `$15M` net (after pilots) | `$15M` repeats | Mean pilot spend | `$15M` policies chosen |
|---|---:|---:|---:|---:|---|---:|---|
| `cv_canonical` | `+$184.9M` | **0.971** | 0.863 | **0.786** | `0.898`, `0.673` | `$14.32M` | r1: `tt=1.0`; r2: `vax_adults=1.0, vax_elderly=1.0` |
| `cv_perturbed` | `+$100.7M` | **−0.003** | 1.004 | **0.864** | `0.870`, `0.857` | `$14.14M` | both: `vax_youth=1.0, tt=1.0` |
| `cv_cliff` | `+$197.0M` | **0.392** | 0.992 | **0.917** | `0.925`, `0.909` | `$14.89M` | `vax_adults=0.9–1.0, vax_elderly=0.9–1.0` |
| `cv_horizon` | `+$149.1M` | **0.358** | 0.987 | **0.888** | `0.875`, `0.900` | `$14.77M` | `vax_adults=0.9–1.0, tt=1.0` |
| `cv_rebound` | `+$82.3M` | **0.334** | 0.925 | **0.745** | `0.669`, `0.821` | `$14.77M` | r1: `va=0.9, ve=0.9, tt=1.0`; r2: `va=1.0, ve=1.0` |

Original pair baselines (before pilot spending): **Textbook COVID** (`0.910` canonical / `0.022` perturbed), **All-vax + T&T** (`0.696` / `0.351`), **Blanket max** (`−0.829` / `−2.350`). Total API-equivalent cost for the original 8 runs: **$0.26**.

### Key findings from the pilot traces

- **Near-ceiling gross recovery across all four perturbations (presaturation):** Because `school_closure` (`$8`/youth-day) and `work_distancing` (`$22`/adult-day) are suboptimal at `>0` in all five worlds, Terra never tested closures—bypassing the `cv_rebound` household-rebound trap completely—and ran every pilot at the maximum `days=120`, bypassing the 60-day reversal in `cv_horizon`. Within the `$15M` budget, 3–4 full-horizon trials were enough to screen the remaining four levers (`vax_youth`, `vax_adults`, `vax_elderly`, `testing_tracing`) and recover `0.925–1.004` of privileged gross welfare.
- **Over-piloting and interaction mistakes on `cv_canonical`:** Terra spent `$13.5M–$14.9M` on *every* paid run regardless of whether Pilot #1 already confirmed its prior, causing `$15M` (`0.786`) to underperform `$0` (`0.971`) on `cv_canonical`. On Run 2 of `cv_canonical`, it tested incremental `testing_tracing` on top of `vax_adults=0.9 + vax_elderly=0.9` in a smaller `pop=2,500` trial, saw minimal residual cases, and dropped cheap `testing_tracing` while keeping the `$54M` adult-vaccination lever (`0.673`).

[Per-run scores and submitted policies](results.csv) cover all 20 runs. Full transcripts and probe logs are stored locally under `~/.local/share/simbench/pilot/`, where `simbench show <run>` can display them by run ID.
