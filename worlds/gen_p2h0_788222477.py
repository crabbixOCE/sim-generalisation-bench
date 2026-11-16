"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: Contacts transfer a random share of their holdings, conserving the total; either endpoint can give.
1: People harvest a shared stock that regrows and can be exhausted.
Unmeasured part indices: [].
Controls (public name -> physical input): {'population': 'population', 'contacts': 'contacts', 'c2': 'stock'}.
Measurements (public name -> part output): {'m0': 'exchange', 'm1': 'pool'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  exchange: transfer_rate=0.3, share=0.8.
  A larger last harvest lowers that person’s transfer rate.
  pool: harvest=0.02, regrowth=0.25.
  A larger holding raises that person’s harvesting effort.
  At the last time, exchange spans 0.0676 to 0.0997 inside and 0.09 to 0.114 outside (32-run means).
  At the last time, pool spans 0.766 to 0.863 inside and 0 to 0.932 outside (32-run means).
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer.
Truth 1:
  exchange: transfer_rate=0.8, share=0.8.
  A larger last harvest lowers that person’s transfer rate.
  pool: harvest=0.02, regrowth=0.05.
  A larger holding lowers that person’s harvesting effort.
  At the last time, exchange spans 0.154 to 0.192 inside and 0.157 to 0.185 outside (32-run means).
  At the last time, pool spans 0.667 to 0.819 inside and 1.68e-51 to 0.821 outside (32-run means).
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer.
Truth 2:
  exchange: transfer_rate=0.3, share=0.8.
  A larger last harvest raises that person’s transfer rate.
  pool: harvest=0.1067, regrowth=0.25.
  A larger holding raises that person’s harvesting effort.
  At the last time, exchange spans 0.147 to 0.223 inside and 0.129 to 0.184 outside (32-run means).
  At the last time, pool spans -7.79e-19 to 4.81e-35 inside and -4.62e-128 to 0.708 outside (32-run means).
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
  Transfers change inequality while keeping the total holding fixed;
  contact density changes the opportunities to transfer."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 2
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['exchange', 'pool']
CONTROL_MAP = {'population': 'population', 'contacts': 'contacts', 'c2': 'stock'}
MEASUREMENT_MAP = {'m0': 'exchange', 'm1': 'pool'}
CONTROLS = {'population': {'type': 'int',
                'probe': [40, 100],
                'test': [24, 240],
                'help': 'Number of people.'},
 'contacts': {'type': 'float',
              'probe': [2.0, 5.0],
              'test': [0.5, 14.0],
              'help': 'Expected contacts per person.'},
 'c2': {'type': 'float',
        'probe': [0.5, 0.9],
        'test': [0.05, 1.0],
        'help': 'Initial amount of a shared quantity, as a fraction of '
                'capacity.'}}
OBSERVABLES = {'m0': 'A population-level fraction between 0 and 1.',
 'm1': 'A population-level fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'transfer_rate0': [0.05, 0.3, 0.55, 0.8],
 'share0': [0.05, 0.3, 0.55, 0.8],
 'source0': ['p1'],
 'direction0': ['raise', 'lower'],
 'harvest1': [0.02, 0.10666666666666667, 0.19333333333333333, 0.28],
 'regrowth1': [0.05, 0.25, 0.44999999999999996, 0.65],
 'source1': ['p0'],
 'direction1': ['raise', 'lower']}
TRUTHS = [{'transfer_rate0': 0.3,
  'share0': 0.8,
  'source0': 'p1',
  'direction0': 'lower',
  'harvest1': 0.02,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'raise'},
 {'transfer_rate0': 0.8,
  'share0': 0.8,
  'source0': 'p1',
  'direction0': 'lower',
  'harvest1': 0.02,
  'regrowth1': 0.05,
  'source1': 'p0',
  'direction1': 'lower'},
 {'transfer_rate0': 0.3,
  'share0': 0.8,
  'source0': 'p1',
  'direction0': 'raise',
  'harvest1': 0.10666666666666667,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'raise'}]
QUESTIONS = [{'controls': {'population': 58,
               'contacts': 4.725021813902807,
               'c2': 0.7583037150215535},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 98,
               'contacts': 2.8728274451573426,
               'c2': 0.834083507886269},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 85,
               'contacts': 2.8584651955860867,
               'c2': 0.6633946812662157},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 68,
               'contacts': 3.470522965647386,
               'c2': 0.8292281012142897},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 240,
               'contacts': 4.370371070804781,
               'c2': 0.5508550915999884},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 91, 'contacts': 14.0, 'c2': 0.8134885177813223},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 82, 'contacts': 3.0306455986311938, 'c2': 0.05},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 24,
               'contacts': 4.462688376544229,
               'c2': 0.7813497857925815},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 41,
               'contacts': 3.2301777250820054,
               'c2': 0.6339632597237314},
  'times': [24, 72]},
 {'controls': {'population': 61,
               'contacts': 3.223702300348564,
               'c2': 0.714379678184601},
  'times': [24, 72]},
 {'controls': {'population': 72,
               'contacts': 3.674538686126102,
               'c2': 0.6565364583252601},
  'times': [24, 72]},
 {'controls': {'population': 73,
               'contacts': 4.317680206241499,
               'c2': 0.6043784368661369},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
