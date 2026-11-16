"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: People adopt when enough of their contacts have adopted, and may later stop.
1: People harvest a shared stock that regrows and can be exhausted.
Unmeasured part indices: [0].
Controls (public name -> physical input): {'population': 'population', 'contacts': 'contacts', 'c2': 'initial', 'c3': 'stock'}.
Measurements (public name -> part output): {'m0': 'pool'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  adoption: threshold=0.4733, dropout=0.1133.
  A larger last harvest raises that person’s readiness to adopt.
  pool: harvest=0.02, regrowth=0.25.
  Being an adopter raises that person’s harvesting effort.
  At the last time, pool spans 0.528 to 0.813 inside and -2.97e-66 to 0.809 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
Truth 1:
  adoption: threshold=0.4733, dropout=0.3.
  A larger last harvest raises that person’s readiness to adopt.
  pool: harvest=0.02, regrowth=0.45.
  Being an adopter raises that person’s harvesting effort.
  At the last time, pool spans 0.849 to 0.94 inside and -5.59e-35 to 0.921 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest.
Truth 2:
  adoption: threshold=0.65, dropout=0.1133.
  A larger last harvest raises that person’s readiness to adopt.
  pool: harvest=0.1067, regrowth=0.25.
  Being an adopter lowers that person’s harvesting effort.
  At the last time, pool spans 0.536 to 0.848 inside and 0 to 0.894 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
  Larger populations draw on the same 80-unit stock, so extraction
  can outrun regrowth and leave little stock or harvest."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 2
HIDDEN_PARTS = 1
HIDDEN_INDICES = [0]
COMPOSITION = ['adoption', 'pool']
CONTROL_MAP = {'population': 'population', 'contacts': 'contacts', 'c2': 'initial', 'c3': 'stock'}
MEASUREMENT_MAP = {'m0': 'pool'}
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
OBSERVABLES = {'m0': 'A population-level fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'threshold0': [0.12, 0.29666666666666663, 0.47333333333333333, 0.65],
 'dropout0': [0.02, 0.11333333333333333, 0.20666666666666664, 0.3],
 'source0': ['p1'],
 'direction0': ['raise', 'lower'],
 'harvest1': [0.02, 0.10666666666666667, 0.19333333333333333, 0.28],
 'regrowth1': [0.05, 0.25, 0.44999999999999996, 0.65],
 'source1': ['p0'],
 'direction1': ['raise', 'lower']}
TRUTHS = [{'threshold0': 0.47333333333333333,
  'dropout0': 0.11333333333333333,
  'source0': 'p1',
  'direction0': 'raise',
  'harvest1': 0.02,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'raise'},
 {'threshold0': 0.47333333333333333,
  'dropout0': 0.3,
  'source0': 'p1',
  'direction0': 'raise',
  'harvest1': 0.02,
  'regrowth1': 0.44999999999999996,
  'source1': 'p0',
  'direction1': 'raise'},
 {'threshold0': 0.65,
  'dropout0': 0.11333333333333333,
  'source0': 'p1',
  'direction0': 'raise',
  'harvest1': 0.10666666666666667,
  'regrowth1': 0.25,
  'source1': 'p0',
  'direction1': 'lower'}]
QUESTIONS = [{'controls': {'population': 72,
               'contacts': 3.180122281590316,
               'c2': 0.32096644609094854,
               'c3': 0.8985679733442268},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 77,
               'contacts': 4.626891339194724,
               'c2': 0.22081380544113471,
               'c3': 0.898656216156182},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 83,
               'contacts': 4.899473484372383,
               'c2': 0.2343548037543551,
               'c3': 0.5310139713157849},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 54,
               'contacts': 4.39121568295611,
               'c2': 0.15206301146311502,
               'c3': 0.7232586544136645},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 240,
               'contacts': 4.537836629680525,
               'c2': 0.32824452294855144,
               'c3': 0.523617918576131},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 100,
               'contacts': 14.0,
               'c2': 0.2574651516010499,
               'c3': 0.8579922508434099},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 94,
               'contacts': 2.445453564737559,
               'c2': 0.85,
               'c3': 0.5947864796067286},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 66,
               'contacts': 3.5737298455760347,
               'c2': 0.39816556107166545,
               'c3': 1.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 64,
               'contacts': 4.193195672902413,
               'c2': 0.16688838840711145,
               'c3': 0.7104033244178961},
  'times': [24, 72]},
 {'controls': {'population': 81,
               'contacts': 3.6688017254327296,
               'c2': 0.15376196085798607,
               'c3': 0.691271855543824},
  'times': [24, 72]},
 {'controls': {'population': 96,
               'contacts': 3.1546478549384935,
               'c2': 0.2906291017721301,
               'c3': 0.7037979000464921},
  'times': [24, 72]},
 {'controls': {'population': 44,
               'contacts': 2.3493590948340835,
               'c2': 0.13699239200139948,
               'c3': 0.8210849563223758},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
