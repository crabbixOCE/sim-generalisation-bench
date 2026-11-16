import numpy as np

DESCRIPTION = 'Two cell states and empty sites occupy a square periodic surface; cells can change position.'
CONTROLS = {
    'n': {'type': 'int', 'probe': [8, 24], 'test': [8, 96], 'help': 'Side length.'},
    'a': {'type': 'float', 'probe': [0., .6], 'test': [0., .9], 'help': 'Response setting.'},
    'd': {'type': 'float', 'probe': [.65, .9], 'test': [.65, .9], 'help': 'Occupied fraction.'},
}
OBSERVABLES = {'similarity': 'Mean same-state fraction among occupied neighbours (radius one).',
               'movement': 'Fraction of cells that changed position during the last step.'}
TIMES = [0, 4, 12, 24]
HIDDEN = {'radius': [1, 3], 'destination': ['random', 'nearest'], 'offset': [0, 2]}
TRUTHS = [{'radius': 1, 'destination': 'random', 'offset': 0}]
QUESTIONS = [
    {'n': 12, 'a': .15, 'd': .75}, {'n': 16, 'a': .3, 'd': .85},
    {'n': 24, 'a': .45, 'd': .7}, {'n': 8, 'a': .6, 'd': .9},
    {'n': 48, 'a': .3, 'd': .8}, {'n': 96, 'a': .45, 'd': .8},
    {'n': 16, 'a': .7, 'd': .8}, {'n': 24, 'a': .8, 'd': .7},
    {'n': 48, 'a': .65, 'd': .85}, {'n': 96, 'a': .9, 'd': .8},
    {'n': 64, 'a': .75, 'd': .75}, {'n': 32, 'a': .85, 'd': .9},
]


def fractions(x, radius):
    occupied = np.zeros(x.shape)
    same = np.zeros(x.shape)
    for i in range(-radius, radius + 1):
        for j in range(-radius, radius + 1):
            if i or j:
                y = np.roll(x, (i, j), (0, 1))
                occupied += y != 0
                same += (y == x) & (y != 0)
    return same / np.maximum(occupied, 1)


def run(controls, hidden, seed):
    rng = np.random.default_rng(seed)
    n, a, d = (controls[k] for k in ('n', 'a', 'd'))
    x = rng.choice([0, 1, 2], (n, n), p=[1 - d, d / 2, d / 2])
    result = {k: [] for k in OBSERVABLES}
    moved = 0.
    for t in range(max(TIMES) + 1):
        if t in TIMES:
            result['similarity'].append(float(fractions(x, 1)[x != 0].mean()))
            result['movement'].append(moved)
        if t == max(TIMES):
            break
        sources = np.flatnonzero((x != 0) & (fractions(x, hidden['radius']) < a + .15 * hidden['offset']))
        vacancies = np.flatnonzero(x == 0)
        rng.shuffle(sources)
        rng.shuffle(vacancies)
        count = min(len(sources), len(vacancies))
        sources, dest = sources[:count], vacancies[:count]
        if hidden['destination'] == 'nearest':
            available = vacancies.copy()
            chosen = []
            for source in sources:
                delta = np.abs(np.array(divmod(source, n))[:, None] - np.array(divmod(available, n)))
                distance = np.minimum(delta, n - delta).sum(axis=0)
                j = int(np.argmin(distance))
                chosen.append(available[j])
                available[j] = available[-1]
                available = available[:-1]
            dest = np.array(chosen, dtype=int)
        x.flat[dest] = x.flat[sources]
        x.flat[sources] = 0
        moved = count / max(1, np.count_nonzero(x))
    result['_snapshot'] = '\n'.join(''.join('.AB'[v] for v in row) for row in x)
    return result
