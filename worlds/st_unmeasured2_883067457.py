"""Each person occupies one of 6 exclusive states on a random graph.
The hidden directed move graph is drawn at generation; every state is reachable and leavable.
All moves read previous-tick states; competing hazards allow one event per person per tick.
Move 0 to 1: base hazard 2.4 per tick. Multiply by 4**(-1 * share of contacts in state 3). Also multiply by share of contacts in state 1.
Move 1 to 4: base hazard 0.3 per tick. Multiply by 4**(-1 * share of contacts in state 5).
Move 4 to 2: base hazard 0.25 per tick. Multiply by 4**(1 * share of contacts in state 3).
Move 2 to 5: base hazard 0.45 per tick. Multiply by 4**(1 * share of contacts in state 0).
Move 5 to 3: base hazard 0.45 per tick.
Move 3 to 0: base hazard 0.3 per tick. Multiply by 4**(-1 * share of contacts in state 4).
Measured states: [1, 2, 3]; m0, m1, ... follow that order.
Population sets the number of people. Contacts sets expected graph degree.
c2 is the independent initial probability of being in state 1; everyone else starts in state 0.
c3 multiplies the first listed move hazard, and zero disables it.
Designated single-exit base holding time is 4 ticks; last probe time is 8."""
from simbench.states import simulate

FAMILY = 'states'
DIALS = {'slow': 0.5, 'threshold': None, 'unmeasured': 2, 'size': 1.0}
SWEEP = 'unmeasured'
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
HIDDEN = {'structure': ['[[0,1,0.85,3,-1,true],[1,4,0.4,5,-1,false],[4,2,0.6,3,1,false],[2,5,0.6,0,1,false],[5,3,0.6,null,0,false],[3,0,0.4,4,-1,false]]',
               '[[0,1,0.6,null,0,true],[1,0,0.6,4,1,false],[2,5,0.6,1,-1,false],[1,3,0.4,null,0,false],[1,4,0.6,1,-1,false],[3,1,0.25,2,-1,false],[4,2,0.4,null,0,false],[5,3,0.6,5,1,false]]',
               '[[0,1,0.6,5,-1,true],[1,0,0.4,5,-1,false],[4,3,0.25,0,-1,false],[1,2,0.25,0,-1,false],[1,4,0.4,2,-1,false],[2,0,0.6,null,0,false],[3,5,0.25,null,0,false],[5,0,0.85,null,0,false]]',
               '[[0,1,0.85,null,0,true],[1,5,0.4,null,0,false],[4,3,0.85,1,-1,false],[2,3,0.6,null,0,false],[2,4,0.85,null,0,false],[3,0,0.85,0,-1,false],[3,5,0.4,0,-1,false],[5,2,0.25,null,0,false]]',
               '[[0,1,0.85,null,0,true],[1,2,0.4,4,1,false],[4,1,0.4,5,-1,false],[2,5,0.85,3,-1,false],[3,0,0.85,1,1,false],[3,4,0.6,0,1,false],[5,3,0.25,4,-1,false],[5,4,0.85,2,-1,false]]',
               '[[0,1,0.85,2,-1,false],[1,4,0.85,2,-1,false],[4,2,0.6,null,0,false],[2,3,0.25,null,0,false],[3,2,0.6,null,0,false],[3,5,0.25,1,-1,false],[5,0,0.4,null,0,false],[5,4,0.6,5,1,false]]',
               '[[0,1,0.6,null,0,true],[1,2,0.25,3,-1,false],[5,2,0.4,2,1,false],[2,3,0.4,5,-1,false],[2,5,0.4,3,1,false],[3,4,0.25,4,1,false],[4,0,0.85,3,1,false],[4,2,0.25,null,0,false]]',
               '[[0,1,0.4,2,-1,true],[0,2,0.4,3,-1,false],[2,4,0.6,null,0,false],[1,3,0.25,0,1,false],[1,5,0.25,null,0,false],[3,0,0.85,3,1,false],[4,3,0.25,2,1,false],[5,2,0.25,null,0,false]]',
               '[[0,1,0.6,2,-1,false],[1,2,0.4,null,0,false],[5,4,0.4,2,1,false],[1,5,0.85,null,0,false],[2,4,0.25,4,-1,false],[3,0,0.85,1,1,false],[4,0,0.25,5,-1,false],[4,3,0.6,null,0,false]]',
               '[[0,1,0.85,null,0,true],[2,0,0.85,2,1,false],[1,3,0.4,5,-1,false],[3,4,0.4,5,-1,false],[3,5,0.6,3,-1,false],[4,2,0.4,4,-1,false],[4,3,0.4,null,0,false],[5,0,0.85,3,-1,false]]',
               '[[0,1,0.4,2,1,false],[1,2,0.6,1,1,false],[3,0,0.85,null,0,false],[2,3,0.6,null,0,false],[2,4,0.4,null,0,false],[2,5,0.6,2,1,false],[4,0,0.4,null,0,false],[5,0,0.4,null,0,false]]',
               '[[0,1,0.6,4,1,false],[0,3,0.25,null,0,false],[5,0,0.85,null,0,false],[1,4,0.4,4,-1,false],[2,5,0.6,1,-1,false],[3,2,0.6,3,-1,false],[4,0,0.6,3,1,false],[4,5,0.4,4,-1,false]]'],
 'spread': [0.3, 0.6, 1.2, 2.4],
 'delay': [0.25, 0.375, 0.5, 0.75],
 'speed': [0.5, 0.75, 1.0, 1.5]}
TRUTHS = [{'structure': '[[0,1,0.85,3,-1,true],[1,4,0.4,5,-1,false],[4,2,0.6,3,1,false],[2,5,0.6,0,1,false],[5,3,0.6,null,0,false],[3,0,0.4,4,-1,false]]',
  'spread': 2.4,
  'delay': 0.25,
  'speed': 0.75}]
QUESTIONS = [{'controls': {'population': 66,
               'contacts': 3.9712413435226055,
               'c2': 0.03300083912168899,
               'c3': 0.6310063112231137},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 78,
               'contacts': 5.617799676845322,
               'c2': 0.010553428577232161,
               'c3': 0.40848604472601807},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 57,
               'contacts': 5.269235539638771,
               'c2': 0.11780158054861167,
               'c3': 0.46667568701149953},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 95,
               'contacts': 3.7781623575292698,
               'c2': 0.10734247923203283,
               'c3': 0.631421067369676},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 90,
               'contacts': 5.174570062107664,
               'c2': 0.013091156313276689,
               'c3': 0.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 77,
               'contacts': 3.1413433827635684,
               'c2': 0.05963415695094205,
               'c3': 8.0},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 97,
               'contacts': 3.7201855817197154,
               'c2': 0.2,
               'c3': 1.3699596166726258},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 74,
               'contacts': 14.0,
               'c2': 0.09157918668174106,
               'c3': 1.0926187461900891},
  'times': [0, 2, 4, 8]},
 {'controls': {'population': 76,
               'contacts': 3.946140119350288,
               'c2': 0.06146899537338325,
               'c3': 1.0257995919695422},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 3.6266141902004367,
               'c2': 0.09671369658297556,
               'c3': 1.2759682379419957},
  'times': [24, 72]},
 {'controls': {'population': 58,
               'contacts': 5.5940805044794875,
               'c2': 0.07355630805215824,
               'c3': 0.4628557085049878},
  'times': [24, 72]},
 {'controls': {'population': 55,
               'contacts': 5.886668049203817,
               'c2': 0.06056127505349384,
               'c3': 1.2380454421972944},
  'times': [24, 72]},
 {'controls': {'population': 100,
               'contacts': 3.746214679022865,
               'c2': 0.0749103552477698,
               'c3': 0.6753166201816035},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 2.40632295213519,
               'c2': 0.022842736662191058,
               'c3': 0.8281714880514361},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 5.846818639707468,
               'c2': 0.04765522062734991,
               'c3': 0.9480103680539195},
  'times': [0, 2, 4, 8],
  'group': 'big'},
 {'controls': {'population': 100,
               'contacts': 4.8748097410839115,
               'c2': 0.0500634829139591,
               'c3': 0.8748915878156431},
  'times': [0, 2, 4, 8],
  'group': 'big'}]
MEASURED = [1, 2, 3]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
