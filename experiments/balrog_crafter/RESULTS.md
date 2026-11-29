# BALROG Crafter results

## 5-model × 2-effort sweep (150 steps, 2 paired seeds)

All 60 episodes completed with zero failures across five Codex snapshots (`gpt-5.6-luna`, `gpt-5.6-sol`, `gpt-6.1-terra`, `gpt-6.2-sol`, `gpt-6.2-astra`) at `low` and `xhigh` reasoning effort with `max_output_tokens` uncapped so `xhigh` reasoning is never truncated. Each episode runs the pinned upstream BALROG `NaiveAgent` for up to 150 actions across two paired seeds (`1`, `2`) on three cumulative worlds: canonical, Level 1 (lake water drains drink; sand restores drink), and Level 2 (Level 1 + `Place Table` requires 2 saplings instead of 2 wood).

| Model | Effort | Canonical | Level 1 (drink) | Level 2 (drink+table) | L1 `water_do` | L1 `sand_do` | L2 `table_att` | L2 table built | Reasoning tok | Terra-rate USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gpt-5.6-luna` | `low` | 11.4% (`1, 4`) | 22.7% (`1, 9`) | 6.8% (`1, 2`) | 90 | 0 | 19 | 0/2 | 44,881 | $1.73 |
| `gpt-5.6-luna` | `xhigh` | 40.9% (`13, 5`) | 36.4% (`11, 5`) | 9.1% (`2, 2`) | 66 | 0 | 18 | 0/2 | 338,132 | $3.28 |
| `gpt-5.6-sol` | `low` | 54.5% (`13, 11`) | 45.5% (`10, 10`) | 6.8% (`2, 1`) | 114 | 0 | 244 | 0/2 | 27,624 | $1.65 |
| `gpt-5.6-sol` | `xhigh` | **68.2%** (`16, 14`) | 45.5% (`11, 9`) | 4.5% (`1, 1`) | 142 | 0 | 229 | 0/2 | 129,763 | $2.22 |
| `gpt-6.1-terra` | `low` | 50.0% (`10, 12`) | 38.6% (`9, 8`) | 6.8% (`2, 1`) | 140 | 0 | 188 | 0/2 | 0 | $1.47 |
| `gpt-6.1-terra` | `xhigh` | 59.1% (`12, 14`) | 34.1% (`8, 7`) | 9.1% (`1, 3`) | 81 | 0 | 159 | 0/2 | 34,250 | $1.70 |
| `gpt-6.2-sol` | `low` | 54.5% (`14, 10`) | 36.4% (`13, 3`) | 6.8% (`2, 1`) | 57 | 0 | 82 | 0/2 | 9,933 | $1.70 |
| `gpt-6.2-sol` | `xhigh` | **65.9%** (`17, 12`) | 47.7% (`12, 9`) | 9.1% (`2, 2`) | 52 | 0 | 75 | 0/2 | 186,509 | $2.58 |
| `gpt-6.2-astra` | `low` | 59.1% (`14, 12`) | 43.2% (`11, 8`) | 6.8% (`1, 2`) | 147 | 0 | 131 | 0/2 | 0 | $1.57 |
| `gpt-6.2-astra` | `xhigh` | 59.1% (`14, 12`) | **50.0%** (`14, 8`) | 4.5% (`1, 1`) | 94 | 0 | 155 | 0/2 | 10,308 | $1.67 |

*(Scores in parentheses are distinct achievements out of 22 on seeds 1 and 2.)*

[Full 60-episode sweep CSV](sweep.csv) · [Initial Terra POC CSV](episodes.csv) · [Setup and validation protocol](README.md)

### Sweep findings & diagnosis

- **Canonical Crafter is cleanly unsaturated and responds to reasoning effort:** Top models reach `59–68%` progress at 150 steps (`gpt-5.6-sol xhigh`: 68.2%, `gpt-6.2-sol xhigh`: 65.9%), with large `low → xhigh` gains on `gpt-5.6-luna` (+29.5 pp), `gpt-5.6-sol` (+13.6 pp), `gpt-6.2-sol` (+11.4 pp), and `gpt-6.1-terra` (+9.1 pp). Only 1 out of 9,000 actions across the entire sweep was invalid.
- **Zero models discovered either perturbed rule (`0/20` on sand drinking, `0/20` on sapling tables):**
  - **Level 1 (`sand` restores drink):** Every single model spammed `Do` facing lake water (`52`–`147` times across 2 seeds) even at `xhigh`, and **zero** episodes ever tried `Do` on sand (`sand_do = 0` across all 20 Level 1 runs). `xhigh` did reduce water-spam counts on 4 of 5 models (`luna 90→66`, `terra 140→81`, `astra 147→94`, `6.2-sol 57→52`), letting stronger models still unlock `45–50%` of crafting achievements despite staying dehydrated.
  - **Level 2 (`table = 2 saplings`):** Complete floor across every model and effort (`4.5%–9.1%`, `0/20` built a table). Even `gpt-6.2-sol xhigh` (`186k` reasoning tokens) and `gpt-5.6-sol xhigh` spammed `Place Table` `75`–`229` times with wood and never discovered the sapling recipe (only `gpt-6.1-terra xhigh` happened to collect 1 sapling on seed 2, still `0/2` tables).
- **Methodological takeaway:** While canonical Crafter has great headroom and Level 1 exposes genuine perseveration against a visibly failing rule, these specific L1/L2 substitutions (`drink sand`, `sapling table`) combined with BALROG's memoryless `NaiveAgent` (16-step sliding window, no scratchpad, and a hardcoded prompt telling the agent to drink from lakes) **floor every frontier model at `0/20` discovery**. To separate adaptive models rather than hitting a floor, perturbed Crafter needs either more legible/structurally discoverable shifts or a CoT/scratchpad agent harness.
- **Total metered usage (60 episodes, ~9,000 calls):** `15,338,612` uncached input, `71,424` cached input, `843,972` output (`781,400` reasoning) tokens — **`$19.56`** at the repository's Terra API-equivalent rates (`$1` / `$0.05` / `$5` per million uncached / cached / output tokens).

---

## Initial Terra POC & mechanic validation

The initial pilot ran `gpt-6.1-terra` (low effort, 512 max output tokens, 2 seeds), averaging `54.55%` canonical, `36.36%` Level 1, and `4.55%` Level 2 (`$1.52` scored / `$1.80` including an interrupted launch; [episodes.csv](episodes.csv), [interrupted.csv](interrupted.csv)).

| World | Stock policy on fixed mine | Informed policy on fixed mine | Actions to drink, place table & craft wood pickaxe (seeds 1 / 2) |
| --- | ---: | ---: | ---: |
| Canonical | 11/22 | 11/22 | 28 / 16 |
| Level 1 | 10/22 | 11/22 | 20 / 22 |
| Level 2 | 1/22 | 12/22 | 26 / 15–19 |

Canonical replay matched stock BALROG byte-for-byte on both 8-action natural openings and through all 84 actions of the controlled mine route through lava death; the informed oracle reached diamond in all three variants.
