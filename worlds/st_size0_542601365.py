"""Each person occupies one of 5 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 1.2 per tick. Multiply by 4**(-1 * share of contacts in state 1). Also multiply by share of contacts in state 1.
Move 3 to 4: base hazard 0.6 per tick. Multiply by 4**(-1 * share of contacts in state 3).
Move 1 to 3: base hazard 0.25 per tick. Multiply by 4**(1 * share of contacts in state 2).
Move 4 to 2: base hazard 0.25 per tick. Multiply by 4**(1 * share of contacts in state 4).
Move 2 to 0: base hazard 0.6 per tick. Multiply by 4**(1 * share of contacts in state 3).
Measured states: [1, 2, 3, 4]; m0, m1, ... follow that order.
Population sets the number of people. Contacts sets expected graph degree.
c2 is the independent initial probability of being in state 1; everyone else starts in state 0.
c3 multiplies the first listed move hazard, and zero disables it.
Designated single-exit base holding time is 4 ticks; last probe time is 8."""
from simbench.states import simulate

FAMILY = 'states'
DIALS = {'slow': 0.5, 'threshold': None, 'unmeasured': 0, 'size': 1.0}
SWEEP = 'size'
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
 'm2': 'A population fraction between 0 and 1.',
 'm3': 'A population fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'structure': ['[[0,1,0.25,1,-1,true],[3,4,0.6,3,-1,false],[1,3,0.85,2,1,false],[4,2,0.25,4,1,false],[2,0,0.6,3,1,false]]',
               '[[0,1,0.4,1,-1,true],[2,4,0.4,2,-1,false],[1,3,0.4,null,0,false],[3,0,0.85,2,-1,false],[3,2,0.4,1,1,false],[3,4,0.6,null,0,false],[4,0,0.85,3,-1,false]]',
               '[[0,1,0.6,3,-1,true],[1,3,0.6,1,1,false],[2,4,0.6,null,0,false],[3,2,0.25,0,-1,false],[3,4,0.25,2,1,false],[4,0,0.25,null,0,false]]',
               '[[0,1,0.25,2,1,true],[1,0,0.6,null,0,false],[2,3,0.85,3,1,false],[1,2,0.4,4,-1,false],[3,1,0.4,null,0,false],[3,4,0.6,2,1,false],[4,1,0.85,null,0,false]]',
               '[[0,1,0.6,null,0,true],[1,2,0.6,0,1,false],[3,1,0.4,0,1,false],[1,3,0.85,null,0,false],[1,4,0.4,4,-1,false],[2,0,0.85,null,0,false],[4,3,0.25,null,0,false]]',
               '[[0,1,0.25,4,-1,false],[0,3,0.6,null,0,false],[4,2,0.25,3,1,false],[1,2,0.85,null,0,false],[2,3,0.4,0,1,false],[3,0,0.25,2,1,false],[3,4,0.4,4,1,false]]',
               '[[0,1,0.85,null,0,true],[0,2,0.4,1,1,false],[1,3,0.4,null,0,false],[2,0,0.85,1,-1,false],[3,1,0.25,1,-1,false],[3,4,0.6,4,1,false],[4,2,0.85,4,-1,false]]',
               '[[0,1,0.6,3,1,true],[0,2,0.85,null,0,false],[3,1,0.6,null,0,false],[1,2,0.25,3,-1,false],[2,0,0.25,null,0,false],[2,4,0.85,3,1,false],[4,3,0.6,1,1,false]]',
               '[[0,1,0.4,4,1,false],[0,4,0.4,null,0,false],[4,3,0.25,null,0,false],[1,0,0.4,3,1,false],[1,2,0.6,null,0,false],[2,3,0.85,1,1,false],[3,1,0.4,4,1,false]]',
               '[[0,1,0.85,3,-1,false],[0,3,0.6,null,0,false],[3,0,0.85,1,1,false],[0,4,0.6,2,1,false],[1,0,0.4,2,-1,false],[2,3,0.6,0,1,false],[4,2,0.4,4,1,false]]',
               '[[0,1,0.85,2,-1,true],[2,0,0.85,3,1,false],[1,2,0.4,0,1,false],[2,4,0.6,1,-1,false],[3,4,0.4,1,1,false],[4,2,0.25,null,0,false],[4,3,0.25,3,-1,false]]',
               '[[0,1,0.6,3,1,false],[1,2,0.4,3,-1,false],[4,2,0.6,2,-1,false],[1,3,0.25,2,-1,false],[1,4,0.85,null,0,false],[2,0,0.85,0,-1,false],[3,2,0.4,0,-1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.25,1,-1,true],[3,4,0.6,3,-1,false],[1,3,0.85,2,1,false],[4,2,0.25,4,1,false],[2,0,0.6,3,1,false]]',
  'spread': 1.2,
  'delay': 0.25,
  'speed': 1.0}]
QUESTIONS = [{'controls': {'population': 43,
               'contacts': 2.4562101791355566,
               'c2': 0.023119017776835615,
               'c3': 0.8347976531000294},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 70,
               'contacts': 3.2468016097270955,
               'c2': 0.07125643471138189,
               'c3': 0.9295799111661407},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 76,
               'contacts': 4.394888157460443,
               'c2': 0.05770977200412856,
               'c3': 0.6969033481819373},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 90,
               'contacts': 4.329719028049789,
               'c2': 0.10079940118546948,
               'c3': 1.1635176597845587},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 43,
               'contacts': 3.743327524743054,
               'c2': 0.06190147196417739,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 63,
               'contacts': 3.6130941869584414,
               'c2': 0.0848443523313418,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 50,
               'contacts': 2.318645497849252,
               'c2': 0.2,
               'c3': 0.994924325827383},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 51,
               'contacts': 14.0,
               'c2': 0.04229771838895744,
               'c3': 0.7541784854647909},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 62,
               'contacts': 5.855437433466927,
               'c2': 0.10098507892418083,
               'c3': 1.0086143306353386},
  'times': [24, 72]},
 {'controls': {'population': 66,
               'contacts': 4.921259354978388,
               'c2': 0.09726136302805956,
               'c3': 1.3804501638556925},
  'times': [24, 72]},
 {'controls': {'population': 89,
               'contacts': 5.696116386707522,
               'c2': 0.040508970544706535,
               'c3': 1.1868021608385193},
  'times': [24, 72]},
 {'controls': {'population': 51,
               'contacts': 5.2626463847280665,
               'c2': 0.0913536785434527,
               'c3': 1.3701986297511564},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 4.653891390009287,
               'c2': 0.06836229657697475,
               'c3': 1.405095248050872},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 4.58769968824574,
               'c2': 0.11505461782471385,
               'c3': 0.40985348721993925},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.52667279527521,
               'c2': 0.10144015687365529,
               'c3': 0.5237002086558009},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.656042346408829,
               'c2': 0.03469492007145089,
               'c3': 1.474190026472456},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3, 4]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
