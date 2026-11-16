"""Small stochastic processes on an explicit, mutable undirected contact network."""
import numpy as np

NOTES = {
    'adoption': 'People adopt when enough of their contacts have adopted, and may later stop.',
    'infection': 'Infected people transmit to contacts and recover independently.',
    'pool': 'People harvest a shared stock that regrows and can be exhausted.',
    'imitation': 'People copy a contact whose behaviour currently earns a higher payoff.',
    'rewiring': 'People cut disagreeing contacts and seek people with the same fixed label.',
    'exchange': 'Contacts transfer a random share of their holdings, conserving the total; either endpoint can give.',
    'replacement': 'People die and are replaced by offspring sampled in proportion to fitness; the locally rarer type is fitter, while type 1 pays a fitness cost.',
    'refractory': 'Active people excite contacts, then cannot fire again until they have rested; spontaneous firing can restart activity.',
}

PARAMETERS = {
    'adoption': ('threshold', (.12, .65), 'dropout', (.02, .3)),
    'infection': ('transmission', (.08, .7), 'recovery', (.04, .4)),
    'pool': ('harvest', (.02, .28), 'regrowth', (.05, .65)),
    'imitation': ('copy_rate', (.1, .9), 'coordination', (.1, 1.5)),
    'rewiring': ('cut_rate', (.05, .8), 'search_rate', (.1, .95)),
    'exchange': ('transfer_rate', (.05, .8), 'share', (.05, .8)),
    'replacement': ('death_rate', (.03, .5), 'type_cost', (.1, .9)),
    'refractory': ('excitation', (.1, .9), 'rest', (2, 8)),
}


def neighbour_mean(x, u, v):
    degree = np.bincount(np.r_[u, v], minlength=len(x))
    total = np.bincount(np.r_[u, v], weights=np.r_[x[v], x[u]], minlength=len(x))
    return total / np.maximum(degree, 1)


def adoption(s, a, b, rate, u, v, rng):
    enough = neighbour_mean(s['x'], u, v) >= a / rate
    was = s['x'].astype(bool)
    s['x'] = np.where(was, rng.random(len(was)) >= b, enough).astype(float)


def infection(s, a, b, rate, u, v, rng):
    x = s['x']
    infected = np.bincount(np.r_[u, v], weights=np.r_[x[v], x[u]], minlength=len(x))
    catch = rng.random(len(x)) < 1 - np.exp(-a * rate * infected)
    s['x'] = np.where(x > 0, rng.random(len(x)) >= b, catch).astype(float)


def pool(s, a, b, rate, u, v, rng):
    stock = s['stock']
    demand = a * rate * rng.uniform(.5, 1.5, len(rate))
    take = demand * min(1., stock / max(demand.sum(), 1e-12))
    stock -= take.sum()
    stock += b * stock * (1 - stock / s['capacity'])
    s['stock'] = stock
    s['x'] = take


def imitation(s, a, b, rate, u, v, rng):
    x = s['x']
    payoff = b * (x * neighbour_mean(x, u, v) + (1 - x) * (1 - neighbour_mean(x, u, v))) - .15 * x
    order = rng.permutation(len(u))
    src, dst = u[order], v[order]
    choose = (rng.random(len(src)) < 1 - np.exp(-a * rate[src])) & (payoff[dst] > payoff[src])
    new = x.copy()
    new[src[choose]] = x[dst[choose]]
    s['x'] = new


def rewiring(s, a, b, rate, u, v, rng):
    labels = s['labels']
    cut = (labels[u] != labels[v]) & (rng.random(len(u)) < 1 - np.exp(-a * rate[u]))
    targets = rng.integers(len(labels), size=len(u))
    replace = cut & (labels[u] == labels[targets]) & (targets != u) & (rng.random(len(u)) < b)
    v[replace] = targets[replace]
    # Keep a simple graph: neither self edges nor parallel edges count as contacts.
    edges = np.unique(np.sort(np.c_[u, v], axis=1), axis=0)
    u, v = edges[:, 0], edges[:, 1]
    degree = np.bincount(np.r_[u, v], minlength=len(labels))
    same = (labels[u] == labels[v]).astype(float)
    s['x'] = np.bincount(np.r_[u, v], weights=np.r_[same, same], minlength=len(labels)) / np.maximum(degree, 1)
    return u, v


def exchange(s, a, b, rate, u, v, rng):
    x = s['x']
    flip = rng.random(len(u)) < .5
    u, v = np.where(flip, v, u), np.where(flip, u, v)
    order = rng.permutation(len(x))
    # A matching drawn from actual edges prevents an agent spending twice in a tick.
    rank = np.empty(len(x), int)
    rank[order] = np.arange(len(x))
    eligible = (rank[u] % 2 == 0) & (rank[v] % 2 == 1)
    src, index = np.unique(u[eligible], return_index=True)
    dst = v[eligible][index]
    dst, index = np.unique(dst, return_index=True)
    src = src[index]
    event = rng.random(len(src)) < 1 - np.exp(-a * rate[src])
    src, dst = src[event], dst[event]
    amount = b * rng.random(len(src)) * x[src]
    x[src] -= amount
    x[dst] += amount


def replacement(s, a, b, rate, u, v, rng):
    x = s['x']
    near = neighbour_mean(x, u, v)
    fitness = np.exp(x * (1 - near) + (1 - x) * near - b * x)
    parents = rng.choice(len(x), len(x), p=fitness / fitness.sum())
    died = rng.random(len(x)) < 1 - np.exp(-a * rate)
    s['x'] = np.where(died, x[parents], x)


def refractory(s, a, b, rate, u, v, rng):
    count = np.bincount(np.r_[u, v], weights=np.r_[s['x'][v], s['x'][u]], minlength=len(rate))
    fired = (s['rest'] == 0) & (rng.random(len(rate)) < 1 - np.exp(-a * rate * (count + .02)))
    s['rest'] = np.where(fired, round(b), np.maximum(s['rest'] - 1, 0))
    s['x'] = fired.astype(float)


def measurements(kind, s):
    if kind == 'pool':
        return s['stock'] / s['capacity'], float(s['x'].mean())
    if kind == 'exchange':
        return float(np.mean(s['x'] < s['x'].mean() / 2)), float(np.median(s['x']))
    if kind == 'refractory':
        return float(np.mean(s['rest'] > 0)), float(s['x'].mean())
    return float(s['x'].mean()), float(s['x'].std())


def run(parts, times, controls, hidden, seed, skip=None):
    rng = np.random.default_rng(seed)
    n = int(controls.get('population', 80))
    u, v = np.where(np.triu(rng.random((n, n)) < controls.get('contacts', 3.) / (n - 1), 1))
    initial = controls.get('initial', .25)
    states = []
    for kind in parts:
        x = (rng.random(n) < initial).astype(float)
        if kind == 'exchange':
            x = np.full(n, controls.get('endowment', 1.))
        s = dict(x=x, labels=x.copy(), rest=np.zeros(n, int),
                 capacity=80., stock=80. * controls.get('stock', .8))
        if kind == 'pool':
            s['x'] = np.zeros(n)
        if kind == 'rewiring':
            degree = np.bincount(np.r_[u, v], minlength=n)
            same = (x[u] == x[v]).astype(float)
            s['x'] = np.bincount(np.r_[u, v], weights=np.r_[same, same], minlength=n) / np.maximum(degree, 1)
        states.append(s)
    result = {kind: [] for kind in parts}
    if len(parts) == 1:
        result[parts[0] + '_secondary'] = []
    for t in range(max(times) + 1):
        if t in times:
            for kind, s in zip(parts, states):
                first, second = measurements(kind, s)
                result[kind].append(float(first))
                if len(parts) == 1:
                    result[kind + '_secondary'].append(float(second))
        if t == max(times):
            break
        signals = [s['x'] / (s['x'] + s['x'].mean() + 1e-12)
                   if kind in ('pool', 'exchange') else s['x'].copy()
                   for kind, s in zip(parts, states)]
        for i, (kind, s) in enumerate(zip(parts, states)):
            if i == skip:
                continue
            akey, _, bkey, _ = PARAMETERS[kind]
            a, b = hidden[f'{akey}{i}'], hidden[f'{bkey}{i}']
            rate = np.full(n, controls.get('effort', 1.) if i == 0 else 1.)
            if len(parts) > 1:
                source = int(hidden[f'source{i}'][1:])
                sign = 1 if hidden[f'direction{i}'] == 'raise' else -1
                rate *= 4. ** (sign * signals[source])
            if kind == 'rewiring':
                u, v = rewiring(s, a, b, rate, u, v, rng)
            elif kind == 'adoption':
                adoption(s, a, b, rate, u, v, rng)
            elif kind == 'infection':
                infection(s, a, b, rate, u, v, rng)
            elif kind == 'pool':
                pool(s, a, b, rate, u, v, rng)
            elif kind == 'imitation':
                imitation(s, a, b, rate, u, v, rng)
            elif kind == 'exchange':
                exchange(s, a, b, rate, u, v, rng)
            elif kind == 'replacement':
                replacement(s, a, b, rate, u, v, rng)
            elif kind == 'refractory':
                refractory(s, a, b, rate, u, v, rng)
    return result
