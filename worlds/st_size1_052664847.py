"""Each person occupies one of 6 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 2.4 per tick. Multiply by 4**(-1 * share of contacts in state 4). Also multiply by share of contacts in state 1.
Move 1 to 0: base hazard 0.6 per tick. Multiply by 4**(1 * share of contacts in state 4).
Move 3 to 5: base hazard 0.25 per tick.
Move 1 to 3: base hazard 0.6 per tick. Multiply by 4**(1 * share of contacts in state 3).
Move 2 to 3: base hazard 1.275 per tick. Multiply by 4**(-1 * share of contacts in state 3).
Move 4 to 0: base hazard 0.375 per tick.
Move 5 to 2: base hazard 1.275 per tick.
Move 5 to 4: base hazard 1.275 per tick. Multiply by 4**(1 * share of contacts in state 0).
Measured states: [1, 2, 3, 4, 5]; m0, m1, ... follow that order.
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
 'm2': 'A population fraction between 0 and 1.',
 'm3': 'A population fraction between 0 and 1.',
 'm4': 'A population fraction between 0 and 1.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'structure': ['[[0,1,0.25,null,0,true],[1,3,0.6,null,0,false],[5,2,0.6,4,-1,false],[3,4,0.6,null,0,false],[4,5,0.25,3,-1,false],[2,0,0.6,null,0,false]]',
               '[[0,1,0.4,4,-1,true],[1,0,0.4,4,1,false],[3,5,0.85,null,0,false],[1,3,0.4,3,1,false],[2,3,0.85,3,-1,false],[4,0,0.25,null,0,false],[5,2,0.85,null,0,false],[5,4,0.85,0,1,false]]',
               '[[0,1,0.25,5,1,true],[1,4,0.6,null,0,false],[5,3,0.4,null,0,false],[1,5,0.6,0,-1,false],[2,1,0.25,0,-1,false],[3,0,0.25,null,0,false],[3,2,0.25,2,1,false],[4,5,0.25,null,0,false]]',
               '[[0,1,0.4,4,1,true],[2,5,0.4,2,-1,false],[1,2,0.4,4,-1,false],[3,4,0.85,null,0,false],[3,5,0.4,1,-1,false],[4,0,0.25,null,0,false],[4,3,0.6,null,0,false],[5,3,0.25,null,0,false]]',
               '[[0,1,0.6,null,0,true],[1,2,0.4,0,-1,false],[4,5,0.6,null,0,false],[1,4,0.85,3,1,false],[2,3,0.25,null,0,false],[3,4,0.4,5,1,false],[5,0,0.6,null,0,false],[5,2,0.85,4,-1,false]]',
               '[[0,1,0.4,4,1,false],[1,4,0.25,4,-1,false],[5,2,0.4,null,0,false],[2,1,0.85,null,0,false],[3,0,0.6,1,-1,false],[3,4,0.85,5,1,false],[3,5,0.4,0,-1,false],[4,3,0.85,0,1,false]]',
               '[[0,1,0.6,0,-1,true],[1,3,0.4,null,0,false],[2,4,0.4,null,0,false],[1,5,0.25,0,-1,false],[3,0,0.25,2,-1,false],[4,3,0.85,5,-1,false],[5,2,0.25,null,0,false]]',
               '[[0,1,0.25,null,0,false],[1,3,0.4,null,0,false],[4,0,0.25,null,0,false],[1,5,0.6,2,1,false],[2,4,0.6,null,0,false],[3,2,0.85,null,0,false],[5,2,0.25,2,1,false]]',
               '[[0,1,0.85,null,0,true],[0,4,0.6,1,1,false],[3,5,0.6,0,1,false],[1,5,0.25,2,-1,false],[2,0,0.85,null,0,false],[4,3,0.4,4,-1,false],[5,2,0.6,null,0,false]]',
               '[[0,1,0.25,0,1,true],[1,2,0.4,null,0,false],[2,4,0.4,null,0,false],[1,3,0.6,3,1,false],[3,4,0.25,null,0,false],[3,5,0.6,null,0,false],[4,3,0.85,null,0,false],[5,0,0.4,0,-1,false]]',
               '[[0,1,0.4,5,1,false],[1,5,0.85,4,-1,false],[4,1,0.4,4,1,false],[2,0,0.85,1,-1,false],[2,3,0.85,null,0,false],[2,4,0.85,0,1,false],[3,0,0.25,2,-1,false],[5,2,0.4,null,0,false]]',
               '[[0,1,0.6,3,1,true],[0,2,0.85,5,1,false],[5,4,0.25,null,0,false],[1,5,0.25,0,-1,false],[2,1,0.6,1,-1,false],[2,3,0.85,4,1,false],[3,0,0.85,null,0,false],[4,2,0.85,null,0,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.4,4,-1,true],[1,0,0.4,4,1,false],[3,5,0.85,null,0,false],[1,3,0.4,3,1,false],[2,3,0.85,3,-1,false],[4,0,0.25,null,0,false],[5,2,0.85,null,0,false],[5,4,0.85,0,1,false]]',
  'spread': 2.4,
  'delay': 0.25,
  'speed': 1.5}]
QUESTIONS = [{'controls': {'population': 77,
               'contacts': 2.8624358933264484,
               'c2': 0.011796783292829379,
               'c3': 0.41014116069200557},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 92,
               'contacts': 2.0757755665854583,
               'c2': 0.046173506951324064,
               'c3': 1.2094820897553964},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 100,
               'contacts': 4.769737777238282,
               'c2': 0.05455892751178073,
               'c3': 0.7879773559828915},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 46,
               'contacts': 5.089747823256607,
               'c2': 0.04827150016148436,
               'c3': 0.9190605208533628},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 62,
               'contacts': 2.5483553309523566,
               'c2': 0.07427406184106777,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 64,
               'contacts': 5.198889949225993,
               'c2': 0.11175438444370026,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 53,
               'contacts': 4.121717130839005,
               'c2': 0.2,
               'c3': 1.392080665653602},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 54,
               'contacts': 14.0,
               'c2': 0.06014761314156179,
               'c3': 0.638203068832194},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 64,
               'contacts': 5.3907786218370095,
               'c2': 0.05155902730729533,
               'c3': 0.6133567813641836},
  'times': [24, 72]},
 {'controls': {'population': 40,
               'contacts': 2.2447010725001317,
               'c2': 0.024991409843611104,
               'c3': 0.4470778705210037},
  'times': [24, 72]},
 {'controls': {'population': 67,
               'contacts': 4.855950774934666,
               'c2': 0.10151244712173178,
               'c3': 1.173183043909105},
  'times': [24, 72]},
 {'controls': {'population': 63,
               'contacts': 4.328649730151211,
               'c2': 0.09946889025436506,
               'c3': 0.5498160140480235},
  'times': [24, 72]},
 {'controls': {'population': 400,
               'contacts': 5.093374048959396,
               'c2': 0.09874069492938209,
               'c3': 0.7318229296248333},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 5.651131842929403,
               'c2': 0.04284345309242382,
               'c3': 0.5392006868806822},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 5.890362074868366,
               'c2': 0.07753553498968259,
               'c3': 1.0157187510158985},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 400,
               'contacts': 2.5916035859496076,
               'c2': 0.1172396456425293,
               'c3': 0.8386020950744926},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3, 4, 5]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
