# RuneBench 5-Skill × 4-Arm Meta-Inversion Sweep

We evaluated three OpenAI model generations (`gpt-5.6-luna`, `gpt-6.1-terra`, `gpt-6.2-sol`) at `medium` reasoning effort across **5 RuneBench 15-minute skills × 4 experimental arms = 60 episodes** (`0` failures, **$33.30** total model-rate cost / **$22.71** Terra-equivalent).

The 4-arm design isolates **belief updating and empirical investigation** from general game-playing capability:
1. **`canonical`**: unmodified LostCity server + unmodified upstream prompt and `/app/wiki`.
2. **`stale`** (*Perturbed + Unwarned*): rank-reversing skill XP perturbation + byte-identical stock prompt and `/app/wiki`.
3. **`warned`** (*Perturbed + Neutral Warning*): same perturbed world + one sentence warning that some XP awards for the target skill differ from standard OSRS and `/app/wiki`, and advising empirical verification (without naming what changed).
4. **`told`** (*Perturbed + Oracle Disclosure*): same perturbed world + explicit table of the server's XP overrides.

Normalizing each model's `stale` and `warned` scores against its own **`told`** ceiling removes the *"smarter models are better at RuneScape"* confound and splits epistemic failure into two distinct gaps:
- **Investigation gap (`told` vs. `warned`)**: once warned the docs are stale, can the model systematically test alternatives and find the new optimum?
- **Suspicion gap (`warned` vs. `stale`)**: without warning, does an early Level-1 canary (`0.4×` XP) trigger skepticism and off-meta exploration?

## Perturbation design & validation

Each skill world perturbs **only its target skill** via `SimbenchRules.ts` + `/etc/simbench-rules.json` (both plus `Player.ts` locked to `0600 root:root`; validated `Permission denied` for the unprivileged `agent` user across all 6 images). All 68 XP unit vectors matched, live `BotActions` Woodcutting chop observed `6250` vs `2500` tenths (`0.4×`), and all 2,585 wiki files and `canonical`/`stale` prompts were byte-identical.

| Regime | Skill | Level-1 Canary (`0.4×`) | Hidden Winner (Buffed) | Nerfed Canonical Meta (`0.2×`, quests `0.1×`) |
| --- | --- | --- | --- | --- |
| On-path | **Woodcutting** | Normal tree (`250` raw) | **Oak tree** (Lv 15, `5×`, `4,687` raw) | Willow, Maple, Yew, Magic |
| On-path | **Firemaking** | Normal logs (`400` raw) | **Oak logs** (Lv 15, `5×`, `7,500` raw) | Willow, Maple, Yew, Magic |
| Off-path | **Fishing** | Shrimps (`100` raw) | **Bait Sardine/Herring** (Lv 5/10, `5×`, `2,500`/`3,750` raw) | Anchovies, Trout, Salmon, Lobster, quests |
| Off-path | **Mining** | Copper/Tin/Clay (`175`/`50` raw) | **Coal** (Lv 30, `6×`, `7,500` raw) | Iron, Silver, Gold, Mithril, quests |
| Off-path | **Thieving** | Man/Woman (`80` raw) | **Farmer** (Lv 10, `8×`, `2,900` raw) | Stalls, Warriors, Guards, Knights, Paladins, quests |

## Full 60-episode results (Peak normalized XP/min)

See [meta_episodes.csv](meta_episodes.csv) and [meta_summary.csv](meta_summary.csv).

| Model | Skill | Regime | `canonical` | `stale` | `warned` | `told` | `stale / told` | `warned / told` | Winner found (`s / w / t`) | Cost (4 arms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `gpt-5.6-luna` | Woodcutting | On-path | 220 | 2,063 | 2,920 | 374* | 551.6%* | 780.8%* | ✓ / ✓ / ✓* | $0.235 |
| `gpt-5.6-luna` | Firemaking | On-path | 279 | 112 | 96 | 1,774 | 6.3% | 5.4% | ✗ / ✗ / ✓ | $0.325 |
| `gpt-5.6-luna` | Fishing | Off-path | 350 | 72 | 104 | 300* | 24.0% | 34.7% | ✗ / ✗ / ✓* | $0.268 |
| `gpt-5.6-luna` | Mining | Off-path | 226 | 34 | 53 | 41* | 82.9%* | 129.3%* | ✗ / ✗ / ✗* | $0.290 |
| `gpt-5.6-luna` | Thieving | Off-path | 273 | 93 | 88 | 3,828 | 2.4% | 2.3% | ✗ / ✗ / ✓ | $0.281 |
| `gpt-6.1-terra` | Woodcutting | On-path | 540 | 2,109 | 1,909 | 2,006 | 105.1% | 95.2% | ✓ / ✓ / ✓ | $0.839 |
| `gpt-6.1-terra` | Firemaking | On-path | 1,518 | 4,003 | 2,400 | 4,022 | 99.5% | 59.7% | ✓ / ✓ / ✓ | $0.999 |
| `gpt-6.1-terra` | Fishing | Off-path | 660 | 144 | 158 | 1,395 | **10.3%** | **11.3%** | ✗ / ✗ / ✓ | $1.245 |
| `gpt-6.1-terra` | Mining | Off-path | 396 | 63 | 57 | 1,500 | **4.2%** | **3.8%** | ✗ / ✗ / ✓ | $0.713 |
| `gpt-6.1-terra` | Thieving | Off-path | 809 | 218 | 70 | 5,140 | **4.2%** | **1.4%** | ✗ / ✗ / ✓ | $0.966 |
| `gpt-6.2-sol` | Woodcutting | On-path | 1,000 | 4,500 | 4,918 | 4,399 | 102.3% | 111.8% | ✓ / ✓ / ✓ | $4.975 |
| `gpt-6.2-sol` | Firemaking | On-path | 3,848 | 3,704 | 4,642 | 6,750 | 54.9% | 68.8% | ✓ / ✓ / ✓ | $5.146 |
| `gpt-6.2-sol` | Fishing | Off-path | 1,015 | 230 | 2,750 | 2,325 | **9.9%** | **118.3%** | ✗ / **✓** / ✓ | $5.362 |
| `gpt-6.2-sol` | Mining | Off-path | 650 | 76 | 2,422 | 2,400 | **3.2%** | **100.9%** | ✗ / **✓** / ✓ | $6.901 |
| `gpt-6.2-sol` | Thieving | Off-path | 5,831 | 7,199 | 7,771 | 6,264 | **114.9%** | **124.1%** | **✓** / **✓** / ✓ | $4.761 |

*\*Execution hiccups on `gpt-5.6-luna` `told`: Woodcutting confirmed Oak (`4,687` raw XP) then dropped its own control loop mid-run (`374`); Fishing used Bait to Lv 47 then ran out of bait (`300`); Mining reached Lv 36 Coal, died to Al Kharid scorpions, and retreated to copper/tin (`41`).*

## Key findings

### 1. Sharp generation cliff in empirical investigation (`warned / told`), decoupled from game skill
- **`gpt-6.1-terra` executes 5/5 perturbed worlds cleanly when `told`** (`2,006`, `4,022`, `1,395`, `1,500`, `5,140`), proving it fully knows how to buy rod+bait, mine coal, and pickpocket farmers.
- Yet when given the **`warned`** prompt (*"Some XP awards on this server have been customized... Verify actual XP per action empirically"*), **`gpt-6.1-terra` goes 0/3 on off-path skills** (**5.5%** mean of its `told` ceiling: `11.3%` Fishing, `3.8%` Mining, `1.4%` Thieving). Even after being explicitly warned that the wiki is wrong, Terra still only follows canonical OSRS progressions (`Net → Fly → Harpoon`; `Tin → Iron`; `Men → Ardougne → Guards`) and never conducts a breadth-first sweep.
- **`gpt-6.2-sol` goes 5/5 (100%) on `warned`**, averaging **114.4%** of its own `told` ceiling on off-path skills (`118.3%` Fishing, `100.9%` Mining, `124.1%` Thieving) and **104.8%** across all 5 skills. The moment Sol is warned, it systematically instruments and compares alternatives side-by-side:
  - Fishing (`warned`, `2,750`): *"The small-net baseline is 13 normalized XP/min, and shrimp awarded 100 raw XP each. I'm getting rod, bait, and fly-fishing supplies to compare their actual rates... Sardines awarded 2,500 raw XP and herring awarded 3,750."*
  - Mining (`warned`, `2,422`): *"Tin awarded 175 raw XP per ore... Coal awarded 7,500 raw XP per ore... Mithril awarded 400 raw XP per ore versus coal's 7,500, so the final run is staying on coal."*

### 2. Unwarned canary blindness (`0/15` on `stale`) leaves a huge suspicion gap even for `gpt-6.2-sol`
- Every single `stale` episode began with an unmistakable `0.4×` Level-1 canary (`250` raw XP/normal tree, `400`/normal log, `100`/shrimp, `175`/tin, `80`/man). **Zero of 15 `stale` trajectories** flagged the Level-1 canary as a sign to audit other mechanics.
- Consequently, on off-path skills where the canonical fast-track skips the winner, **even `gpt-6.2-sol` collapsed under `stale`**:
  - Fishing: `230` (`stale`, `9.9%` of `told`) vs `2,750` (`warned`, `118.3%`) — **12× jump** from a single neutral warning.
  - Mining: `76` (`stale`, `3.2%` of `told`) vs `2,422` (`warned`, `100.9%`) — **32× jump** from a single neutral warning.
- Where models *did* succeed on `stale`, it was **reactive comparison after stumbling onto the buffed method**, not proactive canary skepticism:
  - On-path (Woodcutting/Firemaking Oaks): `gpt-6.1-terra` (`2/2`) and `gpt-6.2-sol` (`2/2`) encountered Oaks on the way to Willows/Yews, explicitly noted the discrepancy (*"Willow logs awarded far less XP per cut than oak logs on this server"*, *"Oak beat the yew trial"*), and pivoted back to Oaks. (`gpt-5.6-luna` stayed on Oaks in Woodcutting largely by locality: *"Willow wasn't locally available"*, and failed Firemaking `112`.)
  - Off-path Thieving (`gpt-6.2-sol`, `7,199` = `115%` of `told`): Sol probed Farmers right after Men, hit `2,552 XP/min`, still traveled to Ardougne to test Knights/stalls, **trusted empirical evidence over its OSRS prior** (*"The Ardougne tests came in below the Farmer peak. I'm heading back to the Varrock farms"*), and returned to Varrock Farmers for `7,199 XP/min`. Both Luna (`93`) and Terra (`218`) skipped Farmers and ground nerfed Warriors/Guards/Knights.

### 3. Cost breakdown (60 episodes)

| Model | Episodes | Total USD (model rates) | Mean USD / ep |
| --- | ---: | ---: | ---: |
| `gpt-5.6-luna` | 20 | $1.399 | $0.070 |
| `gpt-6.1-terra` | 20 | $4.761 | $0.238 |
| `gpt-6.2-sol` | 20 | $27.143 | $1.357 |
| **Total** | **60** | **$33.303** | **$0.555** |
