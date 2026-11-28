# BALROG Crafter results

## Paired frontier pilot

The naive BALROG text agent played two generated seeds per variant with `gpt-6.1-terra`, low reasoning effort and a cap of 150 actions. Each achievement is worth one point when first unlocked. Identical initial message histories were verified directly in all three live transcripts on each seed.

## Mechanic validation

| World | Stock policy on the fixed mine | Informed policy on the fixed mine | Actions to drink, place table and make wood pickaxe on generated seeds 1 / 2 |
| --- | ---: | ---: | ---: |
| Canonical | 11/22 | 11/22 | 28 / 16 |
| Level 1 | 10/22 | 11/22 | 20 / 22 |
| Level 2 | 1/22 | 12/22 | 26 / 15–19 |

The informed policy reached diamond on all three fixed mines using ordinary actions. Level 2 took 90 and 104 actions on the two RNG seeds, including grass harvesting for saplings. Harvesting earns a distinct achievement itself, which explains the extra point. The stock policy finished its four lake interactions with drink at 9/9 in canonical and 4/9 under both perturbations. Its wood-only table policy failed at Level 2 after collecting five logs. The generated-world test used the actual pilot maps and a planner with privileged map and rule access. It passed on two validation runs. Seed 2 Level 2 took 19 actions in the first and 15 in the second.

The canonical wrapper matched stock on both natural eight-action openings, including positive rewards and invalid-action feedback. It also matched every transition through all 83 actions of the controlled mine route and the subsequent terminal lava step on each seed. Full-state equivalence includes pixel and text observations, map, inventory, achievements, rewards, termination and progression. Crafter's upstream chunk balancing can introduce identity-dependent NPC ordering in longer natural-world replays. [Setup and validation protocol](README.md)
