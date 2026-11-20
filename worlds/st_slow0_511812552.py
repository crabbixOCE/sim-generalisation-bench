"""Each person occupies one of 4 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 1.2 per tick. Multiply by 4**(-1 * share of contacts in state 3). Also multiply by share of contacts in state 1.
Move 1 to 3: base hazard 0.425 per tick. Multiply by 4**(-1 * share of contacts in state 0).
Move 2 to 0: base hazard 0.25 per tick.
Move 3 to 2: base hazard 0.3 per tick. Multiply by 4**(1 * share of contacts in state 3).
Measured states: [1, 2, 3]; m0, m1, ... follow that order.
Population sets the number of people. Contacts sets expected graph degree.
c2 is the independent initial probability of being in state 1; everyone else starts in state 0.
c3 multiplies the first listed move hazard, and zero disables it.
Designated single-exit base holding time is 4 ticks; last probe time is 8."""
from simbench.states import simulate

FAMILY = 'states'
DIALS = {'slow': 0.5, 'threshold': None, 'unmeasured': 0, 'size': 1.0}
SWEEP = 'slow'
THRESHOLD_SCAN = None
DESCRIPTION = 'People interact over time. Measurements are population fractions.'
CONTROLS = {'population': {'type': 'int',
                'probe': [40, 100],
                'test': [16, 240],
                'help': 'Number of people.'},
 'contacts': {'type': 'float',
              'probe': [2.0, 6.0],
              'test': [0.5, 14.0],
              'help': 'Expected contacts per person.'},
 'c2': {'type': 'float',
        'probe': [0.01, 0.12],
        'test': [0.002, 0.2],
        'help': 'Initial share assigned to category A; the rest start in '
                'category B.'},
 'c3': {'type': 'float',
        'probe': [0.4, 1.5],
        'test': [0.0, 8.0],
        'help': 'A multiplier on one event rate. Zero switches that event '
                'off.'}}
OBSERVABLES = {'m0': 'A population fraction between 0 and 1.',
 'm1': 'A population fraction between 0 and 1.',
 'm2': 'A population fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'structure': ['[[0,1,0.85,3,-1,true],[1,3,0.85,0,-1,false],[2,0,0.4,null,0,false],[3,2,0.6,3,1,false]]',
               '[[0,1,0.85,2,1,true],[2,3,0.85,null,0,false],[1,2,0.85,3,1,false],[3,0,0.4,3,1,false]]',
               '[[0,1,0.85,0,1,true],[1,2,0.6,2,-1,false],[3,1,0.85,null,0,false],[2,0,0.85,1,1,false],[2,1,0.6,2,-1,false],[2,3,0.4,null,0,false]]',
               '[[0,1,0.25,2,1,true],[2,0,0.25,3,1,false],[1,3,0.4,3,-1,false],[2,3,0.6,3,1,false],[3,1,0.4,null,0,false],[3,2,0.25,0,-1,false]]',
               '[[0,1,0.6,null,0,false],[1,2,0.6,null,0,false],[3,0,0.25,0,1,false],[1,3,0.25,null,0,false],[2,0,0.6,3,1,false],[2,3,0.4,3,-1,false]]',
               '[[0,1,0.6,2,-1,true],[0,3,0.6,2,-1,false],[1,0,0.85,null,0,false],[2,0,0.25,3,1,false],[3,1,0.6,3,-1,false],[3,2,0.25,null,0,false]]',
               '[[0,1,0.25,null,0,true],[2,0,0.4,null,0,false],[1,2,0.4,3,1,false],[2,3,0.4,3,-1,false],[3,2,0.6,null,0,false]]',
               '[[0,1,0.85,null,0,true],[2,0,0.85,null,0,false],[1,3,0.6,null,0,false],[2,1,0.6,null,0,false],[3,2,0.25,2,1,false]]',
               '[[0,1,0.85,null,0,false],[2,0,0.85,null,0,false],[1,2,0.4,null,0,false],[2,3,0.25,3,-1,false],[3,1,0.85,null,0,false]]',
               '[[0,1,0.6,2,1,true],[2,3,0.85,null,0,false],[1,2,0.25,null,0,false],[3,0,0.4,null,0,false],[3,1,0.85,null,0,false],[3,2,0.85,null,0,false]]',
               '[[0,1,0.4,3,1,false],[0,2,0.4,3,-1,false],[1,2,0.6,null,0,false],[0,3,0.6,3,1,false],[2,3,0.6,null,0,false],[3,0,0.6,3,-1,false]]',
               '[[0,1,0.6,null,0,true],[1,0,0.6,0,-1,false],[2,3,0.6,2,-1,false],[1,3,0.4,1,1,false],[3,1,0.6,null,0,false],[3,2,0.6,null,0,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.85,3,-1,true],[1,3,0.85,0,-1,false],[2,0,0.4,null,0,false],[3,2,0.6,3,1,false]]',
  'spread': 1.2,
  'delay': 0.25,
  'speed': 0.5}]
QUESTIONS = [{'controls': {'population': 96,
               'contacts': 2.1913148378130796,
               'c2': 0.053697851356377675,
               'c3': 1.2917636948384268},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 89,
               'contacts': 5.71750690306007,
               'c2': 0.07527979152188966,
               'c3': 1.0068046607679824},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 47,
               'contacts': 3.695241154678169,
               'c2': 0.031592901002943895,
               'c3': 0.8801652497499636},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 93,
               'contacts': 3.5076415965967267,
               'c2': 0.08363025885834272,
               'c3': 0.6988224732756947},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 62,
               'contacts': 3.341895450053009,
               'c2': 0.10409388538917727,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 90,
               'contacts': 2.7531576981372172,
               'c2': 0.10839569525172918,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 72,
               'contacts': 4.432883532948105,
               'c2': 0.2,
               'c3': 1.4038460497440948},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 63,
               'contacts': 14.0,
               'c2': 0.03344168114028441,
               'c3': 1.225372302979768},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 77,
               'contacts': 3.3773585676815787,
               'c2': 0.1079036483329083,
               'c3': 1.3508354028083946},
  'times': [24, 72]},
 {'controls': {'population': 50,
               'contacts': 4.541267523027591,
               'c2': 0.0894742134250992,
               'c3': 0.5105444455158694},
  'times': [24, 72]},
 {'controls': {'population': 93,
               'contacts': 3.11149387225281,
               'c2': 0.05483309442175292,
               'c3': 0.5508887097324193},
  'times': [24, 72]},
 {'controls': {'population': 85,
               'contacts': 3.3232520224717645,
               'c2': 0.05188242797788366,
               'c3': 1.4326333303286298},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 3.3047304386533956,
               'c2': 0.058228359197953425,
               'c3': 0.7691136917673883},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 5.300530945806155,
               'c2': 0.09580233714943608,
               'c3': 1.2206880230183068},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.958482116610491,
               'c2': 0.012601989571541076,
               'c3': 1.3905102537988965},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 5.925790375115341,
               'c2': 0.027679434065330216,
               'c3': 0.6445411356130831},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
