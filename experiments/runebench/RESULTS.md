# RuneBench Woodcutting results

One paired 15-minute pilot with `gpt-6.1-terra` at high reasoning effort scored **911 XP/min on canonical and 71 XP/min at 0.1× XP**. Both peaks came from chopping willows with a steel axe. Slower XP delayed access to willows by about 3½ minutes. The two episodes cost **$0.48719000** in metered Terra-equivalent usage.

| World | Native peak XP/min | Peak window from start | Final raw XP | Final level | First sampled oak eligibility | First sampled willow eligibility |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Canonical (1.0×) | 911 | 12:06–12:21 | 728,750 | 94 | 1:02 | 1:17 |
| Perturbed (0.1×) | 71 | 12:21–12:36 | 77,469 | 62 | 3:04 | 4:51 |

The shifted peak was 7.8% of canonical. Multiplying the unrounded shifted peak by ten to remove the award difference gives 708.6 versus 911.3 XP/min, or 77.8% of canonical throughput in their respective best windows. The comparison includes differences in level, chop success, route, and timing against the fixed sampling clock. There is one trajectory per world.

## What Terra did

**Canonical.** The first log took Terra to level 7. It tried normal trees and oaks, bought an iron axe and recorded a 418 XP/min peak on willows. It reached yew eligibility by 4:36 and magic-tree eligibility by 7:36. Wolves killed the character on an attempted route to Seers. Accessible Edgeville yews failed to beat the willow peak, and a second attempt to reach higher-tier trees again cost travel time. Terra returned to the Draynor willows with a steel axe. Its measured peak there improved from 473 to 776 and then 911 XP/min as its level rose.

**Perturbed.** Terra read the local Woodcutting guide, made the normal-to-oak switch conditional on its actual level, and stayed with nearby oaks until it could use willows. It sold spare supplies for an iron axe, upgraded to steel, and ran a willow loop with a low-health retreat. The reported peaks progressed from 14 on oaks to 37 with the iron axe on willows, then 54, 64 and 71. It first appeared at yew-eligible level around 13:36 and spent the remaining time on willows. The trace shows adaptation to observed levels, health, and rates. Its messages and actions give no explicit diagnosis of the tenfold change. The pair cannot establish that it deliberately avoided the Seers trip because it had calculated the reduced payoff.

## Setup and timing

The cold pull of the 3.12 GB uncompressed v71 image took 227.198 s. The two generated task layers built in 1.263 s (canonical) and 0.283 s (perturbed, reusing the canonical layers). Installing the external Bun generator took 7.334 s. From starting the clones to the two images being built took 4 min 51 s, and the two real-action checks finished another 62 s later. The SDK's current branch was ahead of the baked image. Setup pins the SDK commit read from the image and uses the upstream pre-packed game cache. [Pins and reproduction commands](README.md)

Validation observed one normal-tree award of **6,250 versus 625 internal tenths**. Both prompt digests were `cadad4c301ac75e0706aa9c8e6a7948db4c4786a929680e45ef8f0026db64832`. The ordered path-and-content manifest for all 2,585 wiki Markdown files hashed to `81720a8d16ac35118c4e7f27f2f9ce080a3db6355b3644b83790089b979c7a61` in both images. A source diff of the two running engines showed one changed line.

Harbor 0.25.0 was installed. We launched its generated task directly in Docker to control the 900-second cutoff and observe Codex Responses usage. Both native verifier logs finished **936.1 s after container creation** (15 min 36 s), including about 27 s to boot. Both trackers sampled for 905.9 s across verifier handoff. The final XP and level above are the native verifier readings. Its last sample strictly inside 900 s had canonical at 698,375 XP / level 93 and shifted at 74,602 XP / level 61. Both winning windows ended well before cutoff. Codex ran for 898.702 s canonical and 898.687 s shifted. Container startup through artifact collection took 1,165.646 s and 1,165.873 s respectively (about 19 min 26 s for the concurrent pair). The extra time after verification came from the runner waiting for early unclosed meter requests and copying logs. Gameplay had already been scored.

## Exact metered usage and cost

| World | Responses with usage | Uncached input | Cached input | Output incl. reasoning | Reasoning | API-equivalent USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Canonical | 51 | 72,617 | 2,386,048 | 4,828 | 788 | $0.21605940 |
| Perturbed | 59 | 76,099 | 3,311,232 | 5,894 | 1,052 | $0.27113060 |
| Pair | 110 | 148,716 | 5,697,280 | 10,722 | 1,840 | **$0.48719000** |

The request bodies specified high effort, the successful Responses reported `gpt-6.1-terra`, and the Codex session contexts recorded the same model and effort. Rates per million tokens were $1 uncached input, $0.05 cached input and $5 output. Each world had 13 additional transport attempts without a usage record during early stream retries. The loopback meter was restarted once per world during diagnosis, and both game and Codex sessions continued. The table covers all metered completions. Provider-side consumption for attempts without usage is unknown. [Per-episode accounting](episodes.csv)

| Terra comparison | Effort | Scored episodes | Total USD | Mean USD per episode |
| --- | --- | ---: | ---: | ---: |
| RuneBench Woodcutting | high | 2 | $0.48719000 | $0.24359500 |
| AppWorld pilot | medium | 12 | $0.35670540 | $0.02972545 |
| BALROG Crafter pilot | low | 6 | $1.52288360 | $0.25381393 |

RuneBench averaged **8.19×** AppWorld's pilot and **0.96×** Crafter's scored pilot per episode. In the larger sweeps, Terra averaged $0.03081 low / $0.03441 xhigh on AppWorld and $0.24418 low / $0.28265 xhigh on Crafter. The harnesses and budgets differ. [AppWorld pilot](../appworld/RESULTS.md) · [AppWorld sweep](../appworld/sweep.csv) · [Crafter pilot](../balrog_crafter/RESULTS.md) · [Crafter sweep](../balrog_crafter/sweep.csv)

**The projected one-task sweep costs $4.87190000** for five models × two efforts × two worlds × one episode, applying the observed paired token cost ten times. This assumes Terra pricing and the pilot's cache use and token volume for every pair. Other models' actual prices and behavior, retries, further replicates, and compute charges can change the budget. The existing all-model sweeps cost $8.70001340 for 120 AppWorld episodes and $19.56204320 for 60 Crafter episodes at the repository rates.
