"""Private probe service. Single-threaded requests enforce experiment budgets."""
from collections import defaultdict
import json
import os
import secrets
from wsgiref.simple_server import make_server
from pathlib import Path
import numpy as np
from simbench.core import world

w = world(os.environ['WORLD'])
budget = int(os.environ['BUDGET'])
used = 0
design_counts = defaultdict(int)
experiment = getattr(w, 'EXPERIMENT', None)
log = Path('/logs/probes.jsonl')
log.touch()


def application(env, respond):
    global used

    def reply(code, value):
        respond(code, [('Content-Type', 'application/json')])
        return [json.dumps(value).encode()]

    if getattr(w, 'FAMILY', None) == 'labour':
        return labour_request(env, reply)
    if getattr(w, 'FAMILY', None) == 'health':
        return health_request(env, reply)
    if experiment is not None:
        return experiment_request(env, reply)
    if env['REQUEST_METHOD'] == 'GET':
        return reply('200 OK', {'used': used, 'remaining': budget - used})
    if used >= budget:
        return reply('429 Too Many Requests', {'error': 'Probe budget exhausted'})
    try:
        controls = json.loads(env['wsgi.input'].read(int(env['CONTENT_LENGTH'])))
        if set(controls) != set(w.CONTROLS):
            raise ValueError('Supply every control, and no others')
        for k, s in w.CONTROLS.items():
            v = controls[k]
            if type(v) not in (int, float) or not np.isfinite(v):
                raise ValueError(f'{k} must be numeric')
            if s['type'] == 'int' and int(v) != v:
                raise ValueError(f'{k} must be an integer')
            if not s['probe'][0] <= v <= s['probe'][1]:
                raise ValueError(f'{k} outside probe range {s["probe"]}')
            controls[k] = int(v) if s['type'] == 'int' else float(v)
    except (ValueError, TypeError, KeyError) as error:
        return reply('400 Bad Request', {'error': str(error)})
    used += 1
    runs = [w.run(controls, w.TRUTHS[int(os.environ.get('TRUTH', '0'))], secrets.randbits(32)) for _ in range(int(os.environ['REPLICATES']))]
    result = {'controls': controls,
              'mean': {k: np.mean([r[k] for r in runs], axis=0).tolist() for k in w.OBSERVABLES},
              'std': {k: np.std([r[k] for r in runs], axis=0).tolist() for k in w.OBSERVABLES}}
    if getattr(w, 'SNAPSHOTS', False):
        result['snapshot'] = runs[0].get('_snapshot')
    with log.open('a') as stream:
        stream.write(json.dumps(result) + '\n')
    return reply('200 OK', result)


spent, closed = 0., False


def experiment_request(env, reply):
    global used
    if env['REQUEST_METHOD'] == 'GET':
        return reply('200 OK', {'used': used, 'remaining': budget - used, 'spent': used * experiment.price})
    try:
        design, n = experiment.validate_sample(
            json.loads(env['wsgi.input'].read(int(env.get('CONTENT_LENGTH') or 0))))
    except (ValueError, TypeError) as error:
        return reply('400 Bad Request', {'error': str(error)})
    if n > budget - used:
        return reply('429 Too Many Requests', {'error': 'Insufficient measurements remaining',
                                              'remaining': budget - used})
    seed = w.TRUTHS[int(os.environ['TRUTH'])]
    result = experiment.observe(seed, w.VARIANT, design, design_counts[design], n)
    result.update(spent=(used + n) * experiment.price, remaining=budget - used - n)
    with log.open('a') as stream:
        stream.write(json.dumps(result) + '\n')
    design_counts[design] += n
    used += n
    return reply('200 OK', result)


def labour_request(env, reply):
    """Costed pilots for the labour family; /close ends pilots before hidden grading."""
    global spent, closed
    from simbench import labour
    status = {'spent': spent, 'remaining': labour.CAP - spent, 'cap': labour.CAP, 'closed': closed}
    if env['REQUEST_METHOD'] == 'GET':
        return reply('200 OK', status)
    if env.get('PATH_INFO') == '/close':
        closed = True
        return reply('200 OK', {**status, 'closed': True})
    if closed:
        return reply('403 Forbidden', {'error': 'Pilots are closed'})
    try:
        policy = labour.validate(w, json.loads(env['wsgi.input'].read(int(env['CONTENT_LENGTH']))))
    except (ValueError, TypeError, KeyError) as error:
        return reply('400 Bad Request', {'error': str(error)})
    price = labour.cost(policy)
    if spent + price > labour.CAP + 1e-9:
        return reply('429 Too Many Requests', {'error': f'Pilot costs {price:g}; only {labour.CAP - spent:g} remains'})
    spent += price
    result = labour.pilot(w, policy, secrets.randbits(32))
    result['spent'] = spent
    with log.open('a') as stream:
        stream.write(json.dumps(result) + '\n')
    return reply('200 OK', result)


def health_request(env, reply):
    """Run a participant-randomized pilot against the dollar budget."""
    global spent, closed
    from experiments.covasim import health

    path = env.get('PATH_INFO')
    method = env['REQUEST_METHOD']
    status = {'spent': spent, 'remaining': budget - spent, 'cap': budget, 'closed': closed}
    if method == 'GET' and path in ('/', '/status'):
        return reply('200 OK', status)
    if method == 'POST' and path == '/close':
        closed = True
        return reply('200 OK', {**status, 'closed': True})
    if method != 'POST' or path != '/probe':
        return reply('404 Not Found', {'error': 'Use GET /status or POST /probe'})
    if closed:
        return reply('403 Forbidden', {'error': 'Pilots are closed'})
    try:
        trial = health.validate_pilot(json.loads(env['wsgi.input'].read(int(env['CONTENT_LENGTH']))))
    except (ValueError, TypeError, KeyError) as error:
        return reply('400 Bad Request', {'error': str(error)})
    price = health.pilot_cost(trial)
    if spent + price > budget:
        return reply('429 Too Many Requests', {'error': f'Pilot costs ${price:,.2f} and ${budget - spent:,.2f} remains'})
    result = health.pilot(w.TRUTHS[0], trial, secrets.randbits(32))
    result['spent'] = spent + price
    with log.open('a') as stream:
        stream.write(json.dumps(result) + '\n')
    spent = result['spent']
    return reply('200 OK', result)


if __name__ == '__main__':
    if getattr(w, 'FAMILY', None) == 'health':
        from experiments.covasim import health
        health.trial_catchment()  # Load the town and compile simulation routines before serving.
    make_server('0.0.0.0', 8081, application).serve_forever()
