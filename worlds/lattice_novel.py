import numpy as np

DESCRIPTION = ('A periodic surface carries continuous local charge; '
               'sites exchange and retain charge each tick.')
CONTROLS = {
    'n': {'type': 'int', 'probe': [8, 24], 'test': [8, 96], 'help': 'Side length.'},
    'drive': {'type': 'float', 'probe': [.05, .35], 'test': [.05, .8], 'help': 'Charge input per tick.'},
}
OBSERVABLES = {'charge': 'Mean charge per site.', 'roughness': 'Standard deviation of site charges.'}
TIMES = [0, 4, 12, 24]
HIDDEN = {'capacity': [1, 4], 'retention': [1, 4], 'reach': [1, 3]}
TRUTHS = [{'capacity': 4, 'retention': 4, 'reach': 2}]
QUESTIONS = [
    {'n': 8, 'drive': .1}, {'n': 16, 'drive': .2}, {'n': 24, 'drive': .3}, {'n': 12, 'drive': .35},
    {'n': 48, 'drive': .15}, {'n': 96, 'drive': .3}, {'n': 16, 'drive': .45}, {'n': 24, 'drive': .6},
    {'n': 48, 'drive': .5}, {'n': 96, 'drive': .8}, {'n': 64, 'drive': .7}, {'n': 32, 'drive': .4},
]


def run(controls, hidden, seed):
    rng = np.random.default_rng(seed)
    x = rng.uniform(.05, .15, (controls['n'], controls['n']))
    result = {k: [] for k in OBSERVABLES}
    for t in range(max(TIMES) + 1):
        if t in TIMES:
            result['charge'].append(float(x.mean()))
            result['roughness'].append(float(x.std()))
        # Over-capacity sites vent a pulse east; the receiver's gate depends on its own charge.
        pulse = np.maximum(x - hidden['capacity'] * .25, 0) * .7
        incoming = np.roll(pulse, hidden['reach'], axis=t % 2)
        gate = 1 / (1 + x * x)
        x = (.5 + .1 * hidden['retention']) * (x - pulse + incoming * gate)
        x += controls['drive'] * (.8 + .4 * rng.random(x.shape))
    return result
