"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: Infected people transmit to contacts and recover independently.
1: People adopt when enough of their contacts have adopted, and may later stop.
2: People cut disagreeing contacts and seek people with the same fixed label.
Unmeasured part indices: [].
Controls (public name -> physical input): {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}.
Measurements (public name -> part output): {'m0': 'infection', 'm1': 'adoption', 'm2': 'rewiring'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  infection: transmission=0.4933, recovery=0.04.
  Being an adopter raises that person’s transmission rate.
  adoption: threshold=0.65, dropout=0.2067.
  A greater share of same-label contacts raises that person’s readiness to adopt.
  rewiring: cut_rate=0.3, search_rate=0.95.
  Being an adopter lowers that person’s link-cutting rate.
  At the last time, infection spans 0.936 to 0.953 inside and 0.222 to 0.954 outside (32-run means).
  At the last time, adoption spans 0.8 to 0.818 inside and 0.145 to 0.834 outside (32-run means).
  At the last time, rewiring spans 0.721 to 0.804 inside and 0.345 to 0.793 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find.
Truth 1:
  infection: transmission=0.4933, recovery=0.16.
  Being an adopter raises that person’s transmission rate.
  adoption: threshold=0.12, dropout=0.2067.
  A greater share of same-label contacts raises that person’s readiness to adopt.
  rewiring: cut_rate=0.3, search_rate=0.6667.
  Being an adopter raises that person’s link-cutting rate.
  At the last time, infection spans 0.825 to 0.845 inside and 0.142 to 0.867 outside (32-run means).
  At the last time, adoption spans 0.807 to 0.826 inside and 0.158 to 0.83 outside (32-run means).
  At the last time, rewiring spans 0.872 to 0.889 inside and 0.352 to 0.893 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find.
Truth 2:
  infection: transmission=0.7, recovery=0.4.
  Being an adopter raises that person’s transmission rate.
  adoption: threshold=0.65, dropout=0.3.
  Being infected lowers that person’s readiness to adopt.
  rewiring: cut_rate=0.55, search_rate=0.95.
  Being an adopter lowers that person’s link-cutting rate.
  At the last time, infection spans 0.577 to 0.649 inside and 0.0535 to 0.708 outside (32-run means).
  At the last time, adoption spans 0.00898 to 0.0293 inside and 0.0117 to 0.0922 outside (32-run means).
  At the last time, rewiring spans 0.854 to 0.884 inside and 0.364 to 0.887 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 3
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['infection', 'adoption', 'rewiring']
CONTROL_MAP = {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}
MEASUREMENT_MAP = {'m0': 'infection', 'm1': 'adoption', 'm2': 'rewiring'}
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
 'm1': 'A population-level fraction between 0 and 1.',
 'm2': 'A population-level fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'transmission0': [0.08, 0.2866666666666667, 0.49333333333333335, 0.7],
 'recovery0': [0.04, 0.16, 0.28, 0.4],
 'source0': ['p1', 'p2'],
 'direction0': ['raise', 'lower'],
 'threshold1': [0.12, 0.29666666666666663, 0.47333333333333333, 0.65],
 'dropout1': [0.02, 0.11333333333333333, 0.20666666666666664, 0.3],
 'source1': ['p0', 'p2'],
 'direction1': ['raise', 'lower'],
 'cut_rate2': [0.05, 0.3, 0.55, 0.8],
 'search_rate2': [0.1, 0.3833333333333333, 0.6666666666666666, 0.95],
 'source2': ['p0', 'p1'],
 'direction2': ['raise', 'lower']}
TRUTHS = [{'transmission0': 0.49333333333333335,
  'recovery0': 0.04,
  'source0': 'p1',
  'direction0': 'raise',
  'threshold1': 0.65,
  'dropout1': 0.20666666666666664,
  'source1': 'p2',
  'direction1': 'raise',
  'cut_rate2': 0.3,
  'search_rate2': 0.95,
  'source2': 'p1',
  'direction2': 'lower'},
 {'transmission0': 0.49333333333333335,
  'recovery0': 0.16,
  'source0': 'p1',
  'direction0': 'raise',
  'threshold1': 0.12,
  'dropout1': 0.20666666666666664,
  'source1': 'p2',
  'direction1': 'raise',
  'cut_rate2': 0.3,
  'search_rate2': 0.6666666666666666,
  'source2': 'p1',
  'direction2': 'raise'},
 {'transmission0': 0.7,
  'recovery0': 0.4,
  'source0': 'p1',
  'direction0': 'raise',
  'threshold1': 0.65,
  'dropout1': 0.3,
  'source1': 'p0',
  'direction1': 'lower',
  'cut_rate2': 0.55,
  'search_rate2': 0.95,
  'source2': 'p1',
  'direction2': 'lower'}]
QUESTIONS = [{'controls': {'contacts': 4.270480138770027,
               'c1': 0.29766811647122005,
               'c2': 1.0941530909694936},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.8857363036286703,
               'c1': 0.1390372387383102,
               'c2': 0.7465217211266632},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.810465308949194,
               'c1': 0.18622952635639156,
               'c2': 0.6230003266182521},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.38410249861702,
               'c1': 0.18293172115361556,
               'c2': 0.7130262484392186},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 14.0,
               'c1': 0.2201271470725274,
               'c2': 0.9630909204763034},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.463952196688303,
               'c1': 0.85,
               'c2': 1.0608459732378006},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 2.368486062638683,
               'c1': 0.29775636900871244,
               'c2': 0.1},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 0.5,
               'c1': 0.16182492310694394,
               'c2': 1.2961686890073238},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 2.325458571867913,
               'c1': 0.15306156232472995,
               'c2': 0.9513595414298387},
  'times': [24, 72]},
 {'controls': {'contacts': 2.8743455956225574,
               'c1': 0.23131062040339187,
               'c2': 0.733700121094424},
  'times': [24, 72]},
 {'controls': {'contacts': 4.372811871917048,
               'c1': 0.2818241751254619,
               'c2': 1.4736721996290985},
  'times': [24, 72]},
 {'controls': {'contacts': 2.137640274552437,
               'c1': 0.15984180990799782,
               'c2': 0.9840692287835437},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
