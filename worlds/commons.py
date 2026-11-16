import numpy as np

DESCRIPTION = 'Harvesters adjust extraction effort while sharing a renewable stock with limited capacity.'
CONTROLS = {
    'n': {'type': 'int', 'probe': [8, 24], 'test': [8, 96], 'help': 'Number of harvesters.'},
    'growth': {'type': 'float', 'probe': [.5, .9], 'test': [.1, .9], 'help': 'Stock regrowth rate.'},
}
OBSERVABLES = {'stock': 'Remaining stock as fraction of capacity.',
               'payoff': 'Mean net harvest per harvester.',
               'inequality': 'Standard deviation of net harvests.'}
TIMES = [0, 4, 12, 24]
HIDDEN = {'pressure': [1, 4], 'response': [1, 4], 'shape': ['logistic', 'threshold']}
TRUTHS = [{'pressure': 4, 'response': 4, 'shape': 'threshold'}]
QUESTIONS = [
    {'n': 8, 'growth': .5}, {'n': 12, 'growth': .7}, {'n': 24, 'growth': .9}, {'n': 16, 'growth': .6},
    {'n': 48, 'growth': .7}, {'n': 96, 'growth': .9}, {'n': 12, 'growth': .3}, {'n': 24, 'growth': .1},
    {'n': 48, 'growth': .4}, {'n': 96, 'growth': .2}, {'n': 64, 'growth': .5}, {'n': 32, 'growth': .15},
]


def run(controls, hidden, seed):
    rng = np.random.default_rng(seed)
    n, growth = controls['n'], controls['growth']
    effort = rng.uniform(.03, .07, n)
    stock, payoff = .85, np.zeros(n)
    result = {k: [] for k in OBSERVABLES}
    for t in range(max(TIMES) + 1):
        if t in TIMES:
            result['stock'].append(float(stock))
            result['payoff'].append(float(payoff.mean()))
            result['inequality'].append(float(payoff.std()))
        harvest = effort * stock * hidden['pressure'] * .15
        total = harvest.sum() / 8
        harvest *= min(1., stock / max(total, 1e-12))
        payoff = harvest - .04 * effort
        stock = max(0., stock - harvest.sum() / 8)
        multiplier = stock if hidden['shape'] == 'logistic' else max(0., stock - .18)
        stock = min(1., stock + growth * multiplier * (1 - stock))
        best = effort[np.argmax(payoff)]
        effort += .04 * hidden['response'] * (best - effort) + .003 * (stock - .4)
        effort = np.clip(effort, .005, .3)
    return result
