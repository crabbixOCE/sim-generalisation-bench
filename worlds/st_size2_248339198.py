"""Each person occupies one of 6 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 0.6 per tick. Multiply by 4**(1 * share of contacts in state 2). Also multiply by share of contacts in state 1.
Move 1 to 5: base hazard 0.6 per tick.
Move 2 to 0: base hazard 0.25 per tick. Multiply by 4**(-1 * share of contacts in state 1).
Move 5 to 4: base hazard 0.6 per tick. Multiply by 4**(-1 * share of contacts in state 5).
Move 4 to 3: base hazard 0.85 per tick.
Move 3 to 2: base hazard 0.6 per tick.
Measured states: [1, 2, 3, 4, 5]; m0, m1, ... follow that order.
Population sets the number of people. Contacts sets expected graph degree.
c2 is the independent initial probability of being in state 1; everyone else starts in state 0.
c3 multiplies the first listed move hazard, and zero disables it.
Designated single-exit base holding time is 4 ticks; last probe time is 8."""
from simbench.states import simulate

FAMILY = 'states'
DIALS = {'slow': 0.5, 'threshold': None, 'unmeasured': 0, 'size': 30.0}
SWEEP = 'size'
THRESHOLD_SCAN = None
DESCRIPTION = 'People interact over time. Measurements are population fractions.'
CONTROLS = {'population': {'type': 'int',
                'probe': [40, 100],
                'test': [16, 3000],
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
 'm3': 'A population fraction between 0 and 1.',
 'm4': 'A population fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'structure': ['[[0,1,0.25,2,1,true],[1,5,0.6,null,0,false],[2,0,0.6,1,-1,false],[5,4,0.6,5,-1,false],[4,3,0.85,null,0,false],[3,2,0.6,null,0,false]]',
               '[[0,1,0.4,null,0,true],[1,2,0.85,4,-1,false],[5,4,0.25,5,-1,false],[2,0,0.85,null,0,false],[2,3,0.25,2,-1,false],[2,4,0.4,null,0,false],[3,5,0.25,null,0,false],[4,2,0.4,1,-1,false]]',
               '[[0,1,0.4,0,1,true],[1,5,0.85,null,0,false],[5,2,0.25,null,0,false],[2,3,0.85,1,-1,false],[2,4,0.85,null,0,false],[3,0,0.25,3,1,false],[3,5,0.4,1,1,false],[4,5,0.85,0,1,false]]',
               '[[0,1,0.4,0,-1,true],[2,5,0.4,3,1,false],[1,4,0.85,null,0,false],[3,0,0.85,3,-1,false],[3,1,0.85,5,-1,false],[4,0,0.25,5,-1,false],[4,2,0.25,2,1,false],[5,3,0.25,null,0,false]]',
               '[[0,1,0.4,2,1,false],[0,5,0.4,null,0,false],[4,5,0.85,4,-1,false],[1,0,0.6,null,0,false],[1,4,0.25,2,-1,false],[2,1,0.4,5,-1,false],[3,2,0.6,4,1,false],[5,3,0.85,null,0,false]]',
               '[[0,1,0.6,0,1,false],[1,4,0.85,0,1,false],[4,5,0.4,null,0,false],[2,3,0.25,3,1,false],[3,0,0.4,null,0,false],[3,4,0.4,null,0,false],[5,2,0.6,null,0,false],[5,4,0.25,null,0,false]]',
               '[[0,1,0.4,null,0,false],[0,4,0.4,null,0,false],[2,0,0.6,null,0,false],[1,5,0.6,4,1,false],[3,1,0.85,4,-1,false],[4,1,0.25,4,-1,false],[4,3,0.85,4,-1,false],[5,2,0.4,null,0,false]]',
               '[[0,1,0.4,null,0,true],[0,3,0.4,null,0,false],[1,4,0.85,5,1,false],[2,3,0.25,0,1,false],[3,5,0.4,null,0,false],[4,0,0.85,null,0,false],[4,2,0.6,5,1,false],[5,4,0.85,null,0,false]]',
               '[[0,1,0.4,3,-1,true],[1,2,0.6,null,0,false],[3,4,0.85,4,-1,false],[2,1,0.6,2,1,false],[2,3,0.6,1,1,false],[4,5,0.25,5,1,false],[5,0,0.4,4,-1,false],[5,4,0.4,null,0,false]]',
               '[[0,1,0.4,4,1,false],[0,2,0.4,1,1,false],[4,1,0.25,2,-1,false],[1,0,0.85,null,0,false],[2,3,0.25,2,1,false],[2,5,0.85,1,1,false],[3,0,0.6,null,0,false],[5,4,0.25,3,1,false]]',
               '[[0,1,0.25,5,1,false],[1,4,0.4,2,1,false],[2,5,0.85,3,-1,false],[1,5,0.85,null,0,false],[3,0,0.4,0,1,false],[4,5,0.25,2,1,false],[5,2,0.6,null,0,false],[5,3,0.6,null,0,false]]',
               '[[0,1,0.4,4,-1,true],[1,2,0.85,0,1,false],[2,5,0.4,2,1,false],[3,0,0.85,null,0,false],[3,2,0.4,0,-1,false],[4,3,0.6,1,-1,false],[5,0,0.6,0,-1,false],[5,4,0.25,5,-1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.25,2,1,true],[1,5,0.6,null,0,false],[2,0,0.6,1,-1,false],[5,4,0.6,5,-1,false],[4,3,0.85,null,0,false],[3,2,0.6,null,0,false]]',
  'spread': 0.6,
  'delay': 0.25,
  'speed': 1.0}]
QUESTIONS = [{'controls': {'population': 42,
               'contacts': 3.881424912186918,
               'c2': 0.09760920771469322,
               'c3': 1.4917231510366675},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 71,
               'contacts': 4.16116071949165,
               'c2': 0.08382010424700163,
               'c3': 0.741058688120031},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 99,
               'contacts': 3.4777990738300346,
               'c2': 0.01167009527197224,
               'c3': 1.1900862105655472},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 67,
               'contacts': 3.3456333006089105,
               'c2': 0.030533562332989483,
               'c3': 0.663242217490442},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 54,
               'contacts': 3.16603769547,
               'c2': 0.06988611854070695,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 72,
               'contacts': 5.921616934163019,
               'c2': 0.08665080197794209,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 69,
               'contacts': 4.549234194534624,
               'c2': 0.2,
               'c3': 0.5737216991241763},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 90,
               'contacts': 14.0,
               'c2': 0.11098892101178956,
               'c3': 0.5801167469690529},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 90,
               'contacts': 5.593127868382969,
               'c2': 0.0846504171095371,
               'c3': 1.1857575164537253},
  'times': [24, 72]},
 {'controls': {'population': 60,
               'contacts': 2.4621673435163047,
               'c2': 0.03396129345962893,
               'c3': 1.411175025586315},
  'times': [24, 72]},
 {'controls': {'population': 95,
               'contacts': 4.096865708063609,
               'c2': 0.1093940504825715,
               'c3': 0.9020386329077483},
  'times': [24, 72]},
 {'controls': {'population': 84,
               'contacts': 2.5200456381905907,
               'c2': 0.11836587276616556,
               'c3': 0.43565528654230085},
  'times': [24, 72]},
 {'controls': {'population': 3000,
               'contacts': 4.51278775403984,
               'c2': 0.09125886088550114,
               'c3': 1.0730276949628128},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 3000,
               'contacts': 4.613213622120405,
               'c2': 0.03402648269599472,
               'c3': 1.1286832446240687},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 3000,
               'contacts': 4.332233163287188,
               'c2': 0.02197531242400426,
               'c3': 0.9865055103818605},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 3000,
               'contacts': 4.84170913991331,
               'c2': 0.11239676382855247,
               'c3': 1.4739598147980466},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3, 4, 5]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
