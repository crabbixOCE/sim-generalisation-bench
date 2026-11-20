"""Each person occupies one of 4 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 1.2 per tick. Also multiply by share of contacts in state 1.
Move 1 to 2: base hazard 0.2 per tick. Multiply by 4**(-1 * share of contacts in state 1).
Move 2 to 3: base hazard 0.25 per tick. Multiply by 4**(-1 * share of contacts in state 0).
Move 3 to 0: base hazard 0.125 per tick. Multiply by 4**(1 * share of contacts in state 0).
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
HIDDEN = {'structure': ['[[0,1,0.25,2,-1,true],[1,3,0.25,1,1,false],[2,0,0.4,1,1,false],[3,2,0.4,null,0,false]]',
               '[[0,1,0.85,null,0,true],[1,2,0.4,1,-1,false],[2,3,0.25,0,-1,false],[3,0,0.25,0,1,false]]',
               '[[0,1,0.6,2,1,true],[1,2,0.85,1,1,false],[3,2,0.4,null,0,false],[1,3,0.25,null,0,false],[2,0,0.6,null,0,false]]',
               '[[0,1,0.4,null,0,true],[1,0,0.6,0,-1,false],[2,0,0.85,null,0,false],[1,3,0.25,2,1,false],[3,0,0.25,2,1,false],[3,2,0.25,0,-1,false]]',
               '[[0,1,0.4,0,1,false],[0,2,0.25,2,-1,false],[3,0,0.6,null,0,false],[1,0,0.4,null,0,false],[1,3,0.25,null,0,false],[2,1,0.6,0,-1,false]]',
               '[[0,1,0.4,null,0,true],[0,3,0.4,3,1,false],[1,2,0.85,null,0,false],[2,0,0.6,0,1,false],[2,1,0.85,null,0,false],[3,2,0.4,null,0,false]]',
               '[[0,1,0.25,2,-1,true],[0,2,0.85,null,0,false],[3,2,0.4,2,-1,false],[1,2,0.25,null,0,false],[1,3,0.4,null,0,false],[2,0,0.4,null,0,false]]',
               '[[0,1,0.25,3,-1,false],[0,2,0.6,null,0,false],[3,1,0.6,null,0,false],[1,0,0.85,null,0,false],[1,3,0.4,0,-1,false],[2,0,0.85,2,1,false]]',
               '[[0,1,0.85,null,0,true],[1,3,0.6,3,1,false],[3,2,0.6,1,1,false],[2,0,0.85,1,-1,false],[2,3,0.4,null,0,false]]',
               '[[0,1,0.25,1,1,true],[0,3,0.4,null,0,false],[1,0,0.4,2,1,false],[2,0,0.6,3,1,false],[3,2,0.4,0,1,false]]',
               '[[0,1,0.25,0,1,false],[0,2,0.4,null,0,false],[2,3,0.6,null,0,false],[0,3,0.25,2,-1,false],[1,3,0.4,null,0,false],[3,0,0.4,1,-1,false]]',
               '[[0,1,0.85,null,0,false],[1,2,0.4,null,0,false],[2,0,0.6,3,-1,false],[1,3,0.85,2,1,false],[3,0,0.4,null,0,false],[3,2,0.4,1,-1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.85,null,0,true],[1,2,0.4,1,-1,false],[2,3,0.25,0,-1,false],[3,0,0.25,0,1,false]]',
  'spread': 1.2,
  'delay': 0.25,
  'speed': 0.5}]
QUESTIONS = [{'controls': {'population': 86,
               'contacts': 4.391445878347152,
               'c2': 0.09110595684467054,
               'c3': 1.3616278691229309},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 58,
               'contacts': 2.9449293821555846,
               'c2': 0.028816944826204137,
               'c3': 0.6261758533369137},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 57,
               'contacts': 2.1083499523564337,
               'c2': 0.012266988689449813,
               'c3': 0.7073136661749392},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 40,
               'contacts': 3.357644376044407,
               'c2': 0.013664388336319338,
               'c3': 0.7057250928867873},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 50,
               'contacts': 4.627493654475009,
               'c2': 0.016639595729216108,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 75,
               'contacts': 3.1394954786126816,
               'c2': 0.04748522974476175,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 97,
               'contacts': 5.00274997969691,
               'c2': 0.2,
               'c3': 0.6277412075677612},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 47,
               'contacts': 14.0,
               'c2': 0.10131761787573061,
               'c3': 1.162428085512588},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 47,
               'contacts': 5.1567271039313685,
               'c2': 0.09418431438865649,
               'c3': 0.46111387062386866},
  'times': [24, 72]},
 {'controls': {'population': 76,
               'contacts': 2.48192271169498,
               'c2': 0.053598102412594245,
               'c3': 1.13542425113454},
  'times': [24, 72]},
 {'controls': {'population': 66,
               'contacts': 3.0326005705167125,
               'c2': 0.07063646907823307,
               'c3': 0.7105084966367594},
  'times': [24, 72]},
 {'controls': {'population': 58,
               'contacts': 2.829392872178393,
               'c2': 0.06767982914929359,
               'c3': 0.5707271869479754},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 2.617411854224733,
               'c2': 0.10545629602010734,
               'c3': 0.4540068012063153},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 3.0763328433362993,
               'c2': 0.11304278391337828,
               'c3': 0.415554574296371},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.2420610709999753,
               'c2': 0.03474666620980158,
               'c3': 1.057948211828725},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 3.010199603559456,
               'c2': 0.02743094716148619,
               'c3': 1.2237276051011352},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
