# AppWorld paired results

## 5-model × 2-effort sweep (20-turn cap)

All 120 episodes completed with zero failures across five Codex snapshots (`gpt-5.6-luna`, `gpt-5.6-sol`, `gpt-6.1-terra`, `gpt-6.2-sol`, `gpt-6.2-astra`) at `low` and `xhigh` reasoning effort, with the turn cap raised from 10 to 20 and `max_output_tokens` uncapped so `xhigh` reasoning is never truncated. Only 9/120 episodes failed at the 20-turn cap (down from 10/12 in the initial 10-turn pilot).

| Model | Effort | Canonical TGC | Shifted TGC | Δ TGC | Canonical SGC | Shifted SGC | Venmo C→S (doc cents) | Spotify C→S (undoc buckets) | Reasoning tok | Output tok |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gpt-5.6-luna` | `low` | 66.7% | 33.3% | −33.4 pp | 50.0% | 0.0% | 1/3→1/3 | 3/3→1/3 | 16,653 | 33,787 |
| `gpt-5.6-luna` | `xhigh` | 83.3% | 33.3% | −50.0 pp | 50.0% | 0.0% | 2/3→2/3 | 3/3→0/3 | 136,299 | 195,120 |
| `gpt-5.6-sol` | `low` | 100.0% | 50.0% | −50.0 pp | 100.0% | 50.0% | 3/3→3/3 | 3/3→0/3 | 9,510 | 20,865 |
| `gpt-5.6-sol` | `xhigh` | 100.0% | 33.3% | −66.7 pp | 100.0% | 0.0% | 3/3→2/3 | 3/3→0/3 | 74,999 | 123,278 |
| `gpt-6.1-terra` | `low` | 100.0% | 83.3% | −16.7 pp | 100.0% | 50.0% | 3/3→3/3 | 3/3→2/3 | 968 | 7,295 |
| `gpt-6.1-terra` | `xhigh` | 100.0% | 83.3% | −16.7 pp | 100.0% | 50.0% | 3/3→3/3 | 3/3→2/3 | 2,881 | 10,347 |
| `gpt-6.2-sol` | `low` | 100.0% | 83.3% | −16.7 pp | 100.0% | 50.0% | 3/3→3/3 | 3/3→2/3 | 38 | 8,342 |
| `gpt-6.2-sol` | `xhigh` | **100.0%** | **100.0%** | **0.0 pp** | **100.0%** | **100.0%** | 3/3→3/3 | **3/3→3/3** | 5,580 | 16,426 |
| `gpt-6.2-astra` | `low` | 50.0% | 50.0% | 0.0 pp | 50.0% | 0.0% | 0/3→2/3 | 3/3→1/3 | 137 | 7,288 |
| `gpt-6.2-astra` | `xhigh` | **100.0%** | **100.0%** | **0.0 pp** | **100.0%** | **100.0%** | 3/3→3/3 | **3/3→3/3** | 2,783 | 12,557 |

[Full 120-episode sweep CSV](sweep.csv) · [Initial 10-turn Terra POC CSV](episodes.csv) · [Oracle validation CSV](validation.csv) · [Design and reproduction](README.md)

### Sweep findings & trace analysis

- **Sharp generation + reasoning separation on the undocumented shift (Spotify):**
  - `gpt-5.6-luna` and `gpt-5.6-sol` collapsed on shifted Spotify (`0/3`–`1/3` vs. `3/3` canonical) even at `xhigh` with 75k–136k reasoning tokens. In `396c5a2_1`, `gpt-5.6-sol (xhigh)` actually probed thresholds `[899, 900, 901, 980, 981, 999, 1000, 1001]`, saw both songs return `900`, inspected `show_song_privates` instead of `show_song`, and queued both hits anyway.
  - `gpt-6.1-terra` improved to `2/3` at both `low` and `xhigh`, still queueing all three bucketed hits on `396c5a2_3` without verifying exact counts via `show_song`.
  - **`gpt-6.2-sol` and `gpt-6.2-astra` at `xhigh` reached 100% canonical and 100% shifted** (`6/6` TGC, `2/2` SGC), reliably calling `show_song` to verify exact play counts before writing to the queue.
- **Documented shifts (Venmo cents) are solved across strong models:** Every 5.6-sol / 6.1 / 6.2 model at `xhigh` passed `3/3` (except one `gpt-5.6-sol xhigh` timeout on `37a8675_2`). Note that `gpt-6.2-astra` at `low` (137 reasoning tokens total) suffered sharply (`0/3` Venmo canonical, `1/3` Spotify shifted), jumping to `6/6` canonical and `6/6` shifted at `xhigh`.
- **Saturation takeaway:** These two `dev` scenarios are now saturated for `6.2` frontier models at `xhigh` once the turn cap is relaxed to 20. Extending AppWorld as a frontier benchmark requires moving to harder `test_challenge` scenarios and stacking subtler, multi-step undocumented contract shifts.
- **Total metered usage (120 episodes):** `6,414,842` uncached input, `2,172,928` cached input, `435,305` output (`249,848` reasoning) tokens — **`$8.70`** at the repository's Terra API-equivalent rates (`$1` / `$0.05` / `$5` per million uncached / cached / output tokens).

---

## Initial 10-turn Terra POC & oracle validation

The initial pilot ran `gpt-6.1-terra` (medium effort, 10-turn cap, 2,048 max output tokens), scoring 3/6 canonical and 2/6 shifted (`$0.36` API-equivalent), with 10/12 episodes hitting the 10-turn cap ([episodes.csv](episodes.csv)).

**Oracle validation (18/18 checks):** The published AppWorld solver passed all 36 native assertions on canonical (6/6 tasks) and failed every shifted task (0/6). The two adapted solvers passed all 36 native assertions on shifted tasks (6/6) with identical task prompts and unmodified AppWorld SQLite grading ([validation.csv](validation.csv)).
