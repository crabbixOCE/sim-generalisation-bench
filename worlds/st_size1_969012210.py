"""Each person occupies one of 4 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 1.2 per tick. Multiply by 4**(-1 * share of contacts in state 1). Also multiply by share of contacts in state 1.
Move 3 to 2: base hazard 0.375 per tick. Multiply by 4**(1 * share of contacts in state 0).
Move 1 to 3: base hazard 0.25 per tick. Multiply by 4**(1 * share of contacts in state 3).
Move 2 to 0: base hazard 0.6 per tick. Multiply by 4**(-1 * share of contacts in state 2).
Measured states: [1, 2, 3]; m0, m1, ... follow that order.
Population sets the number of people. Contacts sets expected graph degree.
c2 is the independent initial probability of being in state 1; everyone else starts in state 0.
c3 multiplies the first listed move hazard, and zero disables it.
Designated single-exit base holding time is 4 ticks; last probe time is 8."""
from simbench.states import simulate

FAMILY = 'states'
DIALS = {'slow': 0.5, 'threshold': None, 'unmeasured': 0, 'size': 4.0}
SWEEP = 'size'
THRESHOLD_SCAN = None
DESCRIPTION = 'People interact over time. Measurements are population fractions.'
CONTROLS = {'population': {'type': 'int',
                'probe': [40, 100],
                'test': [16, 400],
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
HIDDEN = {'structure': ['[[0,1,0.4,1,-1,true],[3,2,0.25,0,1,false],[1,3,0.6,3,1,false],[2,0,0.4,2,-1,false]]',
               '[[0,1,0.25,null,0,true],[1,0,0.85,0,1,false],[3,1,0.6,null,0,false],[1,2,0.6,0,1,false],[2,3,0.4,3,1,false]]',
               '[[0,1,0.25,1,1,true],[1,2,0.85,null,0,false],[3,2,0.85,2,1,false],[1,3,0.25,0,-1,false],[2,0,0.6,1,1,false],[2,3,0.25,0,-1,false]]',
               '[[0,1,0.25,2,-1,true],[1,2,0.6,0,1,false],[3,1,0.25,null,0,false],[2,0,0.4,null,0,false],[2,1,0.4,0,-1,false],[2,3,0.85,null,0,false]]',
               '[[0,1,0.25,2,-1,true],[0,2,0.6,2,1,false],[3,2,0.4,1,1,false],[1,3,0.25,null,0,false],[2,0,0.25,null,0,false]]',
               '[[0,1,0.25,0,-1,true],[1,3,0.85,1,-1,false],[2,1,0.6,null,0,false],[3,0,0.85,null,0,false],[3,2,0.4,null,0,false]]',
               '[[0,1,0.6,1,1,false],[0,3,0.25,0,-1,false],[2,0,0.6,null,0,false],[1,3,0.4,0,1,false],[3,2,0.4,null,0,false]]',
               '[[0,1,0.85,3,1,true],[1,2,0.25,null,0,false],[2,0,0.25,0,1,false],[1,3,0.25,null,0,false],[3,0,0.4,2,1,false],[3,2,0.85,0,-1,false]]',
               '[[0,1,0.25,0,1,false],[0,2,0.6,null,0,false],[2,0,0.85,0,1,false],[1,2,0.4,1,1,false],[1,3,0.85,3,1,false],[3,2,0.4,3,1,false]]',
               '[[0,1,0.85,1,-1,false],[0,2,0.25,1,1,false],[2,3,0.4,1,1,false],[1,0,0.85,2,-1,false],[1,2,0.85,1,-1,false],[3,0,0.25,1,1,false]]',
               '[[0,1,0.85,0,1,true],[2,0,0.4,0,-1,false],[1,2,0.85,3,-1,false],[2,3,0.85,null,0,false],[3,1,0.6,null,0,false]]',
               '[[0,1,0.6,null,0,true],[1,0,0.4,2,1,false],[2,1,0.4,2,-1,false],[1,3,0.6,3,-1,false],[3,2,0.25,0,-1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.4,1,-1,true],[3,2,0.25,0,1,false],[1,3,0.6,3,1,false],[2,0,0.4,2,-1,false]]',
  'spread': 1.2,
  'delay': 0.25,
  'speed': 1.5}]
QUESTIONS = [{'controls': {'population': 98,
               'contacts': 4.225772640109558,
               'c2': 0.020922955794567197,
               'c3': 1.0509074888695489},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 97,
               'contacts': 3.1944386447742157,
               'c2': 0.018278387560783746,
               'c3': 0.7725751666016355},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 69,
               'contacts': 3.5023719137145766,
               'c2': 0.08044203729823222,
               'c3': 0.8487238112368936},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 96,
               'contacts': 5.0994839914425665,
               'c2': 0.10308439640972157,
               'c3': 0.6775707936721334},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 46,
               'contacts': 4.739517072033157,
               'c2': 0.03848690841422469,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 52,
               'contacts': 2.797793043473335,
               'c2': 0.06382860194010823,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 69,
               'contacts': 5.083872592215034,
               'c2': 0.2,
               'c3': 0.43973106443447574},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 65,
               'contacts': 14.0,
               'c2': 0.10388574907905335,
               'c3': 1.402162623008821},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 43,
               'contacts': 3.42585459525963,
               'c2': 0.013714167747132897,
               'c3': 1.1510767668103896},
  'times': [24, 72]},
 {'controls': {'population': 72,
               'contacts': 5.227888113666538,
               'c2': 0.04091631952271456,
               'c3': 1.0998788989484636},
  'times': [24, 72]},
 {'controls': {'population': 57,
               'contacts': 5.7812308324296,
               'c2': 0.11489691448660302,
               'c3': 0.8203914283572549},
  'times': [24, 72]},
 {'controls': {'population': 65,
               'contacts': 4.781150632263781,
               'c2': 0.10537561324106051,
               'c3': 0.40443893927955277},
  'times': [24, 72]},
 {'controls': {'population': 400,
               'contacts': 2.8812440845018314,
               'c2': 0.09932795829266551,
               'c3': 1.2487584765500428},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 5.757267691253871,
               'c2': 0.11967434469549056,
               'c3': 0.8200547555738575},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 4.346902904903526,
               'c2': 0.10812820179584126,
               'c3': 0.6613415313327573},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 5.463085176185433,
               'c2': 0.09280779129824115,
               'c3': 1.4885118883349913},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
