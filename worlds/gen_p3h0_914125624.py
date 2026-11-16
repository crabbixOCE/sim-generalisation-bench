"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: People cut disagreeing contacts and seek people with the same fixed label.
1: Infected people transmit to contacts and recover independently.
2: Contacts transfer a random share of their holdings, conserving the total; either endpoint can give.
Unmeasured part indices: [].
Controls (public name -> physical input): {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}.
Measurements (public name -> part output): {'m0': 'rewiring', 'm1': 'infection', 'm2': 'exchange'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  rewiring: cut_rate=0.8, search_rate=0.95.
  Being infected lowers that person’s link-cutting rate.
  infection: transmission=0.2867, recovery=0.28.
  A larger holding lowers that person’s transmission rate.
  exchange: transfer_rate=0.8, share=0.8.
  Being infected lowers that person’s transfer rate.
  At the last time, rewiring spans 0.809 to 0.885 inside and 0.383 to 0.83 outside (32-run means).
  At the last time, infection spans 0.294 to 0.463 inside and 0.0332 to 0.721 outside (32-run means).
  At the last time, exchange spans 0.184 to 0.192 inside and 0.068 to 0.185 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer.
Truth 1:
  rewiring: cut_rate=0.8, search_rate=0.95.
  A larger holding raises that person’s link-cutting rate.
  infection: transmission=0.4933, recovery=0.16.
  A larger holding lowers that person’s transmission rate.
  exchange: transfer_rate=0.8, share=0.55.
  Being infected raises that person’s transfer rate.
  At the last time, rewiring spans 0.909 to 0.94 inside and 0.388 to 0.926 outside (32-run means).
  At the last time, infection spans 0.641 to 0.751 inside and 0.115 to 0.854 outside (32-run means).
  At the last time, exchange spans 0.129 to 0.161 inside and 0.0348 to 0.152 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer.
Truth 2:
  rewiring: cut_rate=0.8, search_rate=0.6667.
  Being infected raises that person’s link-cutting rate.
  infection: transmission=0.7, recovery=0.28.
  A larger holding raises that person’s transmission rate.
  exchange: transfer_rate=0.3, share=0.55.
  Being infected raises that person’s transfer rate.
  At the last time, rewiring spans 0.894 to 0.918 inside and 0.378 to 0.913 outside (32-run means).
  At the last time, infection spans 0.739 to 0.765 inside and 0.146 to 0.763 outside (32-run means).
  At the last time, exchange spans 0.1 to 0.119 inside and 0.0152 to 0.114 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Repeated cuts separate labels; the initial label balance controls
  how many similar people a search can find.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 3
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['rewiring', 'infection', 'exchange']
CONTROL_MAP = {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}
MEASUREMENT_MAP = {'m0': 'rewiring', 'm1': 'infection', 'm2': 'exchange'}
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
HIDDEN = {'cut_rate0': [0.05, 0.3, 0.55, 0.8],
 'search_rate0': [0.1, 0.3833333333333333, 0.6666666666666666, 0.95],
 'source0': ['p1', 'p2'],
 'direction0': ['raise', 'lower'],
 'transmission1': [0.08, 0.2866666666666667, 0.49333333333333335, 0.7],
 'recovery1': [0.04, 0.16, 0.28, 0.4],
 'source1': ['p0', 'p2'],
 'direction1': ['raise', 'lower'],
 'transfer_rate2': [0.05, 0.3, 0.55, 0.8],
 'share2': [0.05, 0.3, 0.55, 0.8],
 'source2': ['p0', 'p1'],
 'direction2': ['raise', 'lower']}
TRUTHS = [{'cut_rate0': 0.8,
  'search_rate0': 0.95,
  'source0': 'p1',
  'direction0': 'lower',
  'transmission1': 0.2866666666666667,
  'recovery1': 0.28,
  'source1': 'p2',
  'direction1': 'lower',
  'transfer_rate2': 0.8,
  'share2': 0.8,
  'source2': 'p1',
  'direction2': 'lower'},
 {'cut_rate0': 0.8,
  'search_rate0': 0.95,
  'source0': 'p2',
  'direction0': 'raise',
  'transmission1': 0.49333333333333335,
  'recovery1': 0.16,
  'source1': 'p2',
  'direction1': 'lower',
  'transfer_rate2': 0.8,
  'share2': 0.55,
  'source2': 'p1',
  'direction2': 'raise'},
 {'cut_rate0': 0.8,
  'search_rate0': 0.6666666666666666,
  'source0': 'p1',
  'direction0': 'raise',
  'transmission1': 0.7,
  'recovery1': 0.28,
  'source1': 'p2',
  'direction1': 'raise',
  'transfer_rate2': 0.3,
  'share2': 0.55,
  'source2': 'p1',
  'direction2': 'raise'}]
QUESTIONS = [{'controls': {'contacts': 3.561686548706918,
               'c1': 0.19219874065083697,
               'c2': 1.2219494850592287},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.764802589965125,
               'c1': 0.26529336977612095,
               'c2': 0.5560871024423961},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.863796633532523,
               'c1': 0.3415718601336878,
               'c2': 0.6231428790329703},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.017305688154602,
               'c1': 0.2985145450197286,
               'c2': 0.5592376903864551},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 14.0,
               'c1': 0.19266252192604072,
               'c2': 0.5754487705271737},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.523644697426114,
               'c1': 0.85,
               'c2': 0.7947973020737131},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.090476040918135,
               'c1': 0.3529332006456811,
               'c2': 0.1},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 0.5,
               'c1': 0.22857195904373218,
               'c2': 0.9185566729907988},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 2.4941236504968747,
               'c1': 0.12696345034588485,
               'c2': 0.7323605189350882},
  'times': [24, 72]},
 {'controls': {'contacts': 4.05115193431068,
               'c1': 0.30116585067425844,
               'c2': 0.9909958130764394},
  'times': [24, 72]},
 {'controls': {'contacts': 2.087129027221429,
               'c1': 0.39220238116486594,
               'c2': 0.5656909798756306},
  'times': [24, 72]},
 {'controls': {'contacts': 3.3588784203825135,
               'c1': 0.2679485071373382,
               'c2': 0.7541094099890914},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
