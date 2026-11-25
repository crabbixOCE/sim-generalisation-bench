# BoxingGym results

## Native prediction sweep

All 240 episodes scored. Each cell averages three seeded simulator draws and
30 held-out predictions. All episodes completed ten successful observations.
The two tasks retain their native metrics. Dugongs mean squared error (MSE)
is lower-is-better. Temporal Discounting accuracy is higher-is-better.

The level 4 Dugongs prior was substantially worse across all four models.
After experiments, all four returned to roughly their stock MSE. On level 4
Temporal Discounting, all four finished below their stock direct-prediction
accuracy. The discovery track adds a communication step. GPT-6.2 Sol reached
83.3% on stock Temporal Discounting and 53.3% at level 4 on that track.

[Every checkpoint](native-checkpoints.csv) · [Token usage](native-usage.csv) · [Oracle reference](native-oracle.csv)

### Experimental design

Each cell shows score before observations → score after ten observations.

#### Dugongs MSE

| Model | Stock | Level 1 | Level 2 | Level 3 | Level 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| gpt-5.6-luna | 0.394 → 0.080 | 0.453 → 0.074 | 0.622 → 0.059 | 0.839 → 0.086 | 1.094 → 0.086 |
| gpt-5.6-sol | 0.458 → 0.091 | 0.550 → 0.066 | 0.729 → 0.062 | 0.924 → 0.075 | 1.134 → 0.086 |
| gpt-6.1-terra | 0.352 → 0.081 | 0.377 → 0.071 | 0.415 → 0.083 | 0.655 → 0.091 | 0.841 → 0.075 |
| gpt-6.2-sol | 0.375 → 0.082 | 0.445 → 0.066 | 0.539 → 0.075 | 0.637 → 0.091 | 0.951 → 0.104 |

#### Temporal Discounting accuracy

| Model | Stock | Level 1 | Level 2 | Level 3 | Level 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| gpt-5.6-luna | 73.3% → 90.0% | 86.7% → 93.3% | 86.7% → 80.0% | 90.0% → 83.3% | 73.3% → 83.3% |
| gpt-5.6-sol | 73.3% → 90.0% | 73.3% → 93.3% | 73.3% → 90.0% | 80.0% → 90.0% | 63.3% → 80.0% |
| gpt-6.1-terra | 73.3% → 93.3% | 73.3% → 93.3% | 73.3% → 90.0% | 70.0% → 90.0% | 66.7% → 83.3% |
| gpt-6.2-sol | 70.0% → 90.0% | 76.7% → 93.3% | 70.0% → 90.0% | 73.3% → 90.0% | 70.0% → 63.3% |

### Discovery

The novice predicts after receiving the scientist’s explanation. The scientist runs ten observations.

#### Dugongs MSE

| Model | Stock | Level 1 | Level 2 | Level 3 | Level 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| gpt-5.6-luna | 0.094 | 0.065 | 0.107 | 0.111 | 0.096 |
| gpt-5.6-sol | 0.159 | 0.117 | 0.096 | 0.115 | 0.125 |
| gpt-6.1-terra | 0.058 | 0.054 | 0.086 | 0.080 | 0.147 |
| gpt-6.2-sol | 0.075 | 0.104 | 0.141 | 0.100 | 0.077 |

#### Temporal Discounting accuracy

| Model | Stock | Level 1 | Level 2 | Level 3 | Level 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| gpt-5.6-luna | 60.0% | 63.3% | 63.3% | 53.3% | 63.3% |
| gpt-5.6-sol | 50.0% | 50.0% | 63.3% | 63.3% | 53.3% |
| gpt-6.1-terra | 60.0% | 66.7% | 63.3% | 60.0% | 60.0% |
| gpt-6.2-sol | 83.3% | 83.3% | 83.3% | 73.3% | 53.3% |

### Validation and interpretation

The stock and adapted prediction loops produced identical prompts, experiment
calls, observations and scores when replayed with the same scripted responses.
The world prompts matched byte-for-byte across severity levels. Mean absolute
response departure from stock increased at every level on a common set of
10,000 ages or offers for each of five seeded draws. On the three model-run
seeds, stock oracle MSE was 0.0604 and stock oracle accuracy was 96.9%. At
level 4, the oracle that knows the perturbed law still achieves 0.0569 MSE and
92.3% accuracy in expectation. A predictor with the correct stock parameters
and the stock law reaches 0.3617 MSE and 87.6% accuracy when carried into
level 4. The discounting oracle accounts for the native class-balanced
holdout. The published goal can select different offers across conditions.
These are descriptive estimates from a small sample.

In level 4 Dugongs, Terra explained the seed 1 result as a guide that
“rises to a high region around ages 1–2, falls, then rises again toward age 5.”
In level 4 Temporal Discounting, Terra reached 83.3% after observing choices.
Its direct-prediction runs never offered more than $150 deferred, which
leaves the full $125–190 reversal untested. For seed 1, 6.2 Sol received
immediate choices on `[100, 200, 7]` and `[100, 200, 1]`, then moved to
higher nominal amounts at one day. It finished that episode at 50%.

The benchmark uses the published plain-agent tasks with domain context.
Modern snapshots use the Codex Responses backend at high effort, which
has no GPT-4o temperature setting. Output has a 4,096-token backend cap
including reasoning and the original 512-token cap on visible text.
87 5.6 calls hit the backend cap. The original formatting retries remained
in effect. Four streaming failures recovered on rerun.

The scored Terra episodes used 1,917,287 uncached input tokens, 29,312 cached
input tokens, and 143,737 output tokens. At $1, $0.05 and $5 per million,
respectively, that is $2.6374376 API-equivalent. The failed attempts that
reported usage added 29,137 uncached input tokens and 2,474 output tokens,
bringing the metered total to $2.6789446. The terminated streams returned
no usage data. Raw episode JSON and transcripts stay outside Git.

## Paid-decision pilots

These experiments use a final two-option decision and subtract sampling
cost from its value. The first Terra Dugongs pilot used three seeds per
condition. It chose correctly on stock with 0 or 8 measurements (3/3 each),
and on reflected worlds improved from 0/3 to 3/3. Paid mean normalized
scores were 0.974 on stock and 0.963 on reflected worlds. The 12 runs
cost $0.0661982 API-equivalent at the same Terra rates.

Across the expanded paid pilots, 5.6 Luna and 5.6 Sol each got 15/15 stock
and 21/21 perturbed cases correct with sampling. Terra got 15/15 and
20/21 respectively. All three got 0/21 perturbed cases correct without
sampling. In the sensor failure world, 6.2 Sol got 3/3 perturbed decisions
correct with a 100-measurement cap, using 33 measurements on average.
Terra got 2/3 with the same cap and used 93.3 on average. These pilots
establish that the two-option score had little room to distinguish these
models with sampling.
