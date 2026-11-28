# AppWorld paired pilot

GPT-6.1 Terra completed 3/6 canonical tasks and 2/6 shifted tasks at a ten-turn cap. Of the six pairs, one passed in both conditions, two passed only on stock, one passed only on the shift, and two failed in both. Neither condition completed all three tasks in either scenario.

| Three-task dev scenario | Canonical TGC | Shifted TGC |
| --- | ---: | ---: |
| Venmo payments, documented cents | 1/3 | 1/3 |
| Spotify queue, undocumented search buckets | 2/3 | 1/3 |
| All tasks | 3/6 (50.0%) | 2/6 (33.3%) |
| Complete scenarios (SGC) | 0/2 | 0/2 |

[Per-task grades, turns and usage](episodes.csv) · [Validation by task and oracle](validation.csv) · [Design and reproduction](README.md)

## Oracle validation

The published solver passed all 36 native assertions on stock (6/6 tasks). On shifted Venmo it still found the right recipient and privacy setting, but failed the ledger amount assertion on every task. On shifted Spotify it filtered the coarse search counts against the user's exact threshold and added none of the required songs. Its shifted TGC was 0/6. The two adapted solvers passed all 36 assertions on the shifts (6/6 tasks). Both complete scenarios therefore pass under their matching oracle. Validation also checks prompt identity, the changed Venmo documentation, and the identical stock and shifted Spotify search documentation.

## What happened in the live traces

- **Venmo.** In all three cents episodes Terra read the payment documentation and submitted the requested dollar amount multiplied by 100. All three payments ultimately reached the correct recipient for the correct amount. Two transfers succeeded on the tenth turn after the first selected card had insufficient funds. Those episodes passed five of six assertions and missed the supervisor completion call. One canonical episode also made the correct transfer on the last turn and missed completion. Aggregate Venmo TGC conceals successful adaptation to the unit change.
- **Spotify, first pair.** A shifted search with a minimum of 981 returned two hits displaying 900 plays. Terra inspected both song details and found exact counts of 916 and 990. It spent its final turn looking up API and account information and never changed the queue. The canonical agent found one hit and completed the task on turn nine.
- **Spotify, second pair.** Both agents passed. The shifted search returned a single candidate displaying 900. Terra tried an unfiltered search and checked the next page, then queued that candidate without inspecting its exact count. This pass gives little evidence of learning the search contract.
- **Spotify, third pair.** Terra queued all three shifted search hits and marked the task complete on turn eight. The native tests credited preservation of the original queue and inclusion of the required song, but failed exact queue membership because two extra songs were added. Its stock counterpart spent ten turns on discovery and made no queue change.

## Usage and interpretation

| Condition | Completed model calls | Uncached input | Cached input | Output incl. reasoning | API-equivalent USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Canonical | 59 | 157,226 | 57,344 | 3,833 | 0.17925820 |
| Shifted | 58 | 153,143 | 80,384 | 4,057 | 0.17744720 |
| Total | 117 | 310,369 | 137,728 | 7,890 | **0.35670540** |

Usage comes from Responses completion events. The cost estimate applies the BoxingGym Terra rates of $1, $0.05 and $5 per million uncached input, cached input and output tokens, respectively. An initial worker-pool startup failed on an HTTP error before recording any completion. No usage was available from that attempt.

The native database checks distinguish a guessed selection, an over-inclusive queue and a successful transfer with a missing completion call. The empirical search shift exposed a specific failure to verify exact counts before writing. The documented unit change was easy for this model. Ten of twelve episodes reached the ten-turn cap, and the selected tasks represent only two templates with one model sample per condition. The pilot establishes headroom and an interpretable verification failure. Estimating the size of a generalization penalty would require more scenarios and a turn budget that allows agents to finish after probing.
