"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: People adopt when enough of their contacts have adopted, and may later stop.
Unmeasured part indices: [].
Controls (public name -> physical input): {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}.
Measurements (public name -> part output): {'m0': 'adoption', 'm1': 'adoption_secondary'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  adoption: threshold=0.5117, dropout=0.227.
  At the last time, adoption spans 0.0266 to 0.356 inside and 0.0129 to 0.8 outside (32-run means).
  At the last time, adoption_secondary spans 0.143 to 0.416 inside and 0.0831 to 0.395 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
Truth 1:
  adoption: threshold=0.65, dropout=0.2513.
  At the last time, adoption spans 0.016 to 0.0484 inside and 0.00977 to 0.789 outside (32-run means).
  At the last time, adoption_secondary spans 0.1 to 0.187 inside and 0.072 to 0.403 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
Truth 2:
  adoption: threshold=0.6039, dropout=0.2391.
  At the last time, adoption spans 0.0203 to 0.0656 inside and 0.0113 to 0.795 outside (32-run means).
  At the last time, adoption_secondary spans 0.12 to 0.223 inside and 0.0793 to 0.399 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 1
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['adoption']
CONTROL_MAP = {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}
MEASUREMENT_MAP = {'m0': 'adoption', 'm1': 'adoption_secondary'}
CONTROLS = {'contacts': {'type': 'float',
              'probe': [2.0, 5.0],
              'test': [0.5, 14.0],
              'help': 'Expected contacts per person.'},
 'c1': {'type': 'float',
        'probe': [0.1, 0.4],
        'test': [0.02, 0.85],
        'help': 'Initial probability that a person starts in state 1.'},
 'c2': {'type': 'float',
        'probe': [0.5, 1.5],
        'test': [0.1, 4.0],
        'help': 'A multiplier on the rate of one process.'}}
OBSERVABLES = {'m0': 'A population-level fraction between 0 and 1.',
 'm1': 'A non-negative population-level quantity.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'threshold0': [0.12,
                0.14304347826086955,
                0.16608695652173913,
                0.1891304347826087,
                0.21217391304347827,
                0.23521739130434782,
                0.2582608695652174,
                0.28130434782608693,
                0.30434782608695654,
                0.32739130434782604,
                0.35043478260869565,
                0.3734782608695652,
                0.39652173913043476,
                0.4195652173913043,
                0.4426086956521739,
                0.4656521739130435,
                0.48869565217391303,
                0.5117391304347826,
                0.5347826086956522,
                0.5578260869565217,
                0.5808695652173913,
                0.6039130434782609,
                0.6269565217391304,
                0.65],
 'dropout0': [0.02,
              0.03217391304347826,
              0.04434782608695652,
              0.056521739130434775,
              0.06869565217391303,
              0.08086956521739129,
              0.09304347826086956,
              0.10521739130434782,
              0.11739130434782608,
              0.12956521739130433,
              0.1417391304347826,
              0.15391304347826085,
              0.1660869565217391,
              0.17826086956521736,
              0.19043478260869562,
              0.20260869565217388,
              0.21478260869565213,
              0.2269565217391304,
              0.23913043478260865,
              0.2513043478260869,
              0.26347826086956516,
              0.2756521739130435,
              0.28782608695652173,
              0.3]}
TRUTHS = [{'threshold0': 0.5117391304347826, 'dropout0': 0.2269565217391304},
 {'threshold0': 0.65, 'dropout0': 0.2513043478260869},
 {'threshold0': 0.6039130434782609, 'dropout0': 0.23913043478260865}]
QUESTIONS = [{'controls': {'contacts': 2.623536367883112,
               'c1': 0.13299262870806303,
               'c2': 0.7012577169134294},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.227378250100115,
               'c1': 0.24635698499165434,
               'c2': 1.1304299833996452},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.93666263328698,
               'c1': 0.23084467112732024,
               'c2': 0.640385757135263},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.4062021698769955,
               'c1': 0.21735797669448542,
               'c2': 0.5149604039280335},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 14.0,
               'c1': 0.10181373355601649,
               'c2': 0.6561128975119047},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.262835534017723,
               'c1': 0.85,
               'c2': 1.4487396481193084},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.972919798747423,
               'c1': 0.346377003275989,
               'c2': 0.1},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 0.5,
               'c1': 0.26966625382101106,
               'c2': 1.4073545141476398},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.3432124638419567,
               'c1': 0.2432029136402733,
               'c2': 0.7921760455247446},
  'times': [24, 72]},
 {'controls': {'contacts': 4.86711551743881,
               'c1': 0.26515550994628057,
               'c2': 0.5196789976245191},
  'times': [24, 72]},
 {'controls': {'contacts': 4.997124173909553,
               'c1': 0.3376380398789901,
               'c2': 1.1329845371807301},
  'times': [24, 72]},
 {'controls': {'contacts': 4.2867356032695545,
               'c1': 0.34064214096710665,
               'c2': 0.7950102575811862},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
