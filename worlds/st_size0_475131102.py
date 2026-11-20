"""Each person occupies one of 5 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 2.4 per tick. Also multiply by share of contacts in state 1.
Move 4 to 2: base hazard 0.1875 per tick. Multiply by 4**(1 * share of contacts in state 4).
Move 1 to 4: base hazard 0.25 per tick.
Move 2 to 3: base hazard 0.45 per tick.
Move 3 to 0: base hazard 0.3 per tick. Multiply by 4**(1 * share of contacts in state 2).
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
HIDDEN = {'structure': ['[[0,1,0.25,null,0,true],[4,2,0.25,4,1,false],[1,4,0.25,null,0,false],[2,3,0.6,null,0,false],[3,0,0.4,2,1,false]]',
               '[[0,1,0.4,null,0,true],[1,2,0.25,0,1,false],[2,0,0.85,null,0,false],[1,3,0.85,3,1,false],[1,4,0.85,2,-1,false],[3,2,0.25,null,0,false],[4,1,0.85,3,1,false]]',
               '[[0,1,0.4,4,-1,true],[1,3,0.6,null,0,false],[4,2,0.6,4,-1,false],[1,4,0.25,3,1,false],[2,3,0.6,2,1,false],[3,0,0.25,null,0,false]]',
               '[[0,1,0.4,0,-1,true],[1,0,0.6,4,-1,false],[2,0,0.25,2,1,false],[1,2,0.25,null,0,false],[1,3,0.4,3,1,false],[3,4,0.6,null,0,false],[4,2,0.85,2,1,false]]',
               '[[0,1,0.6,null,0,true],[1,0,0.85,1,-1,false],[4,2,0.85,1,1,false],[1,3,0.4,4,-1,false],[2,1,0.85,null,0,false],[2,4,0.6,null,0,false],[3,4,0.6,null,0,false]]',
               '[[0,1,0.4,null,0,false],[1,3,0.6,null,0,false],[2,4,0.25,null,0,false],[1,4,0.25,2,1,false],[3,1,0.25,2,1,false],[4,0,0.85,null,0,false],[4,2,0.25,null,0,false]]',
               '[[0,1,0.85,4,1,true],[0,2,0.85,1,-1,false],[4,2,0.4,3,1,false],[1,0,0.6,2,-1,false],[2,3,0.85,0,1,false],[2,4,0.85,3,-1,false],[3,1,0.85,2,-1,false]]',
               '[[0,1,0.6,3,1,true],[0,4,0.6,4,1,false],[2,3,0.4,null,0,false],[1,0,0.25,null,0,false],[3,1,0.85,0,1,false],[3,2,0.4,null,0,false],[4,2,0.85,0,1,false]]',
               '[[0,1,0.4,1,1,true],[0,4,0.85,null,0,false],[1,3,0.25,null,0,false],[2,1,0.4,null,0,false],[3,0,0.6,null,0,false],[4,2,0.6,1,1,false],[4,3,0.85,0,-1,false]]',
               '[[0,1,0.25,2,-1,true],[1,0,0.25,4,1,false],[2,3,0.4,3,-1,false],[1,4,0.85,null,0,false],[3,1,0.25,3,-1,false],[4,2,0.85,1,1,false]]',
               '[[0,1,0.4,2,1,true],[0,4,0.85,0,1,false],[4,3,0.25,4,-1,false],[1,2,0.4,null,0,false],[1,4,0.6,null,0,false],[2,0,0.85,4,-1,false],[3,0,0.4,null,0,false]]',
               '[[0,1,0.6,1,-1,false],[1,3,0.4,4,1,false],[4,0,0.4,null,0,false],[1,4,0.25,2,-1,false],[2,1,0.85,3,-1,false],[3,2,0.4,2,1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.25,null,0,true],[4,2,0.25,4,1,false],[1,4,0.25,null,0,false],[2,3,0.6,null,0,false],[3,0,0.4,2,1,false]]',
  'spread': 2.4,
  'delay': 0.25,
  'speed': 0.75}]
QUESTIONS = [{'controls': {'population': 70,
               'contacts': 5.022574532258027,
               'c2': 0.10470220565673413,
               'c3': 1.1869057377436019},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 81,
               'contacts': 4.338515990056427,
               'c2': 0.07074679861390638,
               'c3': 0.9461198543017671},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 98,
               'contacts': 3.3067131603759994,
               'c2': 0.046979985738094546,
               'c3': 1.4807487384009006},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 94,
               'contacts': 5.397403221499875,
               'c2': 0.0942532737252081,
               'c3': 0.7238277757178264},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 50,
               'contacts': 3.3569225509578975,
               'c2': 0.10164252216277607,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 73,
               'contacts': 5.762049310734277,
               'c2': 0.05990998141112332,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 65,
               'contacts': 5.590993318692851,
               'c2': 0.2,
               'c3': 0.8073141022124093},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 65,
               'contacts': 14.0,
               'c2': 0.06374798854342761,
               'c3': 0.8306417662328365},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 49,
               'contacts': 5.883580395431356,
               'c2': 0.08084001124114137,
               'c3': 0.7157454714048728},
  'times': [24, 72]},
 {'controls': {'population': 73,
               'contacts': 2.1815958028566707,
               'c2': 0.045470711298863896,
               'c3': 0.6470903741545762},
  'times': [24, 72]},
 {'controls': {'population': 92,
               'contacts': 5.816881506758074,
               'c2': 0.10031148328575198,
               'c3': 1.4458213752171742},
  'times': [24, 72]},
 {'controls': {'population': 69,
               'contacts': 2.482545191323933,
               'c2': 0.07636640980298508,
               'c3': 1.2719892991328514},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 4.244831292478719,
               'c2': 0.051442800354913554,
               'c3': 0.7583832292731907},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 5.144806401877917,
               'c2': 0.10087464248150044,
               'c3': 1.4603107046239159},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.8472622094685445,
               'c2': 0.1099845369812377,
               'c3': 1.3041977846797705},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 4.013235943179884,
               'c2': 0.09824453512389833,
               'c3': 1.4917364599807463},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3, 4]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
