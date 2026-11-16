import numpy as np

DESCRIPTION = 'Binary adoption evolves on a random undirected network; nodes can adopt or cease adopting.'
CONTROLS = {
    'n': {'type': 'int', 'probe': [100, 300], 'test': [100, 1200], 'help': 'Number of nodes.'},
    'k': {'type': 'float', 'probe': [3., 7.], 'test': [3., 16.], 'help': 'Expected degree.'},
    'seed': {'type': 'float', 'probe': [.1, .4], 'test': [.1, .4], 'help': 'Initial adopted fraction.'},
}
OBSERVABLES = {'adopted': 'Fraction of nodes adopting.',
               'pairs': 'Fraction of edges with two adopting endpoints.'}
TIMES = [0, 4, 12, 24]
HIDDEN = {'threshold': [1, 4], 'dropout': [0, 3], 'mode': ['count', 'fraction']}
TRUTHS = [{'threshold': 2, 'dropout': 1, 'mode': 'fraction'}]
QUESTIONS = [
    {'n': 100, 'k': 3., 'seed': .2}, {'n': 200, 'k': 5., 'seed': .3},
    {'n': 300, 'k': 7., 'seed': .4}, {'n': 250, 'k': 6., 'seed': .1},
    {'n': 600, 'k': 5., 'seed': .2}, {'n': 1200, 'k': 7., 'seed': .3},
    {'n': 150, 'k': 10., 'seed': .2}, {'n': 300, 'k': 16., 'seed': .4},
    {'n': 600, 'k': 12., 'seed': .3}, {'n': 1200, 'k': 16., 'seed': .1},
    {'n': 900, 'k': 9., 'seed': .4}, {'n': 450, 'k': 14., 'seed': .2},
]


def run(controls, hidden, seed):
    rng = np.random.default_rng(seed)
    n, k = controls['n'], controls['k']
    edges = np.triu(rng.random((n, n)) < k / (n - 1), 1)
    u, v = np.where(edges)
    degree = np.bincount(np.r_[u, v], minlength=n)
    adopted = rng.random(n) < controls['seed']
    result = {key: [] for key in OBSERVABLES}
    for t in range(max(TIMES) + 1):
        if t in TIMES:
            result['adopted'].append(float(adopted.mean()))
            result['pairs'].append(float((adopted[u] & adopted[v]).mean()) if len(u) else 0.)
        count = np.bincount(np.r_[u, v], weights=np.r_[adopted[v], adopted[u]], minlength=n)
        signal = count if hidden['mode'] == 'count' else count / np.maximum(degree, 1) * 5
        new = signal >= hidden['threshold']
        adopted = np.where(adopted, rng.random(n) >= hidden['dropout'] * .12, new)
    return result
