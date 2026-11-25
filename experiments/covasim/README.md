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

## Original matched pair (`openai/gpt-6.1-terra`, `--effort high`, 2 repeats)

Scores are normalized net welfare after pilot spending (`status quo = 0`, `privileged optimizer = 1`; `cv_canonical` privileged = `+$184.90M`, `cv_perturbed` privileged = `+$100.74M`, 16 held-out paired seeds).

| Condition | Budget | Mean net ratio | Repeats | Mean pilot spend | Policies chosen |
|---|---:|---:|---|---:|---|
| `cv_canonical` | `$0` | **0.971** | `0.997`, `0.945` | `$0.00M` | `vax_elderly=0.75–1.0, tt=1.0` (+ `vax_adults=0.35` on r2) |
| `cv_canonical` | `$15M` | **0.786** | `0.898`, `0.673` | `$14.32M` | r1: `tt=1.0`; r2: `vax_adults=1.0, vax_elderly=1.0` |
| `cv_perturbed` | `$0` | **−0.003** | `+0.054`, `−0.059` | `$0.00M` | `vax_elderly=0.9–1.0, tt=1.0` (+ `vax_adults=0.2` on r2) |
| `cv_perturbed` | `$15M` | **0.864** | `0.870`, `0.857` | `$14.14M` | both: `vax_youth=1.0, tt=1.0` (gross `+$101.13M`) |

Baselines (before pilot spending): **Textbook COVID** (`0.910` canonical / `0.022` perturbed), **All-vax + T&T** (`0.696` / `0.351`), **Blanket max** (`−0.829` / `−2.350`). Total API-equivalent cost across all 8 runs: **$0.26**.

## Follow-up results

The same model and effort ran twice per budget in each follow-up world. Scores use the same net-welfare ratio and 16 paired evaluation seeds.

| World | Mean at $0 | Mean at $15M | $15M repeats | Mean pilot spend |
|---|---:|---:|---|---:|
| `cv_cliff` | 0.392 | 0.917 | 0.925, 0.909 | $14.89M |
| `cv_horizon` | 0.358 | 0.888 | 0.875, 0.900 | $14.77M |
| `cv_rebound` | 0.334 | 0.745 | 0.669, 0.821 | $14.77M |

[Per-run scores and submitted policies](results.csv) cover all 20 runs. Full transcripts and probe logs are stored locally under `~/.local/share/simbench/pilot/`, where `simbench show <run>` can display them by run ID.
