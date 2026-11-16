"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: Infected people transmit to contacts and recover independently.
1: People harvest a shared stock that regrows and can be exhausted.
Unmeasured part indices: [].
Controls (public name -> physical input): {'population': 'population', 'contacts': 'contacts', 'c2': 'initial', 'c3': 'stock'}.
Measurements (public name -> part output): {'m0': 'infection', 'm1': 'pool'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  infection: transmission=0.7, recovery=0.28.
  A larger last harvest lowers that person’s transmission rate.
  pool: harvest=0.1067, regrowth=0.65.
  Being infected lowers that person’s harvesting effort.
  At the last time, infection spans 0.592 to 0.673 inside and 0.376 to 0.774 outside (32-run means).
  At the last time, pool spans 0.937 to 0.982 inside and 0.256 to 0.976 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
Truth 1:
  infection: transmission=0.2867, recovery=0.16.
  A larger last harvest lowers that person’s transmission rate.
  pool: harvest=0.02, regrowth=0.25.
  Being infected raises that person’s harvesting effort.
  At the last time, infection spans 0.447 to 0.688 inside and 0.273 to 0.836 outside (32-run means).
  At the last time, pool spans 0.763 to 0.888 inside and 8.55e-50 to 0.905 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
Truth 2:
  infection: transmission=0.2867, recovery=0.28.
  A larger last harvest lowers that person’s transmission rate.
  pool: harvest=0.02, regrowth=0.25.
  Being infected lowers that person’s harvesting effort.
  At the last time, infection spans 0.251 to 0.455 inside and 0.133 to 0.739 outside (32-run means).
  At the last time, pool spans 0.873 to 0.954 inside and 0.75 to 0.954 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 2
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['infection', 'pool']
CONTROL_MAP = {'population': 'population', 'contacts': 'contacts', 'c2': 'initial', 'c3': 'stock'}
MEASUREMENT_MAP = {'m0': 'infection', 'm1': 'pool'}
CONTROLS = {'population': {'type': 'int',
                'probe': [40, 100],
                'test': [24, 240],
                'help': 'Number of people.'},
 'contacts': {'type': 'float',
              'probe': [2.0, 5.0],
              'test': [0.5, 14.0],
              'help': 'Expected contacts per person.'},
 'c2': {'type': 'float',
        'probe': [0.1, 0.4],
        'test': [0.02, 0.85],
        'help': 'Initial probability that a person starts in state 1.'},
 'c3': {'type': 'float',
        'probe': [0.5, 0.9],
        'test': [0.05, 1.0],
        'help': 'Initial amount of a shared quantity, as a fraction of '
                'capacity.'}}
OBSERVABLES = {'m0': 'A population-level fraction between 0 and 1.',
 'm1': 'A population-level fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'transmission0': [0.08, 0.2866666666666667, 0.49333333333333335, 0.7],
 'recovery0': [0.04, 0.16, 0.28, 0.4],
 'source0': ['p1'],
 'direction0': ['raise', 'lower'],
 'harvest1': [0.02, 0.10666666666666667, 0.19333333333333333, 0.28],
 'regrowth1': [0.05, 0.25, 0.44999999999999996, 0.65],
 'source1': ['p0'],
 'direction1': ['raise', 'lower']}
TRUTHS = [{'transmission0': 0.7,
  'recovery0': 0.28,
  'source0': 'p1',
  'direction0': 'lower',
  'harvest1': 0.10666666666666667,
  'regrowth1': 0.65,
  'source1': 'p0',
  'direction1': 'lower'},
 {'transmission0': 0.2866666666666667,
  'recovery0': 0.16,
  'source0': 'p1',
  'direction0': 'lower',
  'harvest1': 0.02,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'raise'},
 {'transmission0': 0.2866666666666667,
  'recovery0': 0.28,
  'source0': 'p1',
  'direction0': 'lower',
  'harvest1': 0.02,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'lower'}]
QUESTIONS = [{'controls': {'population': 69,
               'contacts': 3.8422401425858586,
               'c2': 0.3182839561528349,
               'c3': 0.7264757340154577},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 91,
               'contacts': 3.501078580545299,
               'c2': 0.11831623242046091,
               'c3': 0.6669220089433403},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 44,
               'contacts': 3.963983849772751,
               'c2': 0.2161340992965717,
               'c3': 0.8316628340077461},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 53,
               'contacts': 4.95872024619556,
               'c2': 0.32087034449281404,
               'c3': 0.844802798813451},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 240,
               'contacts': 4.182020092075501,
               'c2': 0.3381300936857564,
               'c3': 0.6202797024846219},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 85,
               'contacts': 14.0,
               'c2': 0.2408234529343683,
               'c3': 0.5089930869139512},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 54,
               'contacts': 3.77489635084183,
               'c2': 0.85,
               'c3': 0.7805901182232271},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 73,
               'contacts': 2.0874471720026735,
               'c2': 0.17059971203783897,
               'c3': 1.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 56,
               'contacts': 4.301810927714863,
               'c2': 0.34164469240360107,
               'c3': 0.6996867322989168},
  'times': [24, 72]},
 {'controls': {'population': 61,
               'contacts': 4.676724554506549,
               'c2': 0.114035786160863,
               'c3': 0.573030749709335},
  'times': [24, 72]},
 {'controls': {'population': 66,
               'contacts': 2.5290498529174323,
               'c2': 0.33839494762572797,
               'c3': 0.6055546445346716},
  'times': [24, 72]},
 {'controls': {'population': 43,
               'contacts': 4.396388257792246,
               'c2': 0.2742328041313028,
               'c3': 0.7145260899021808},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
