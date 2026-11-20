"""Exclusive population states, sparse contacts, and bounded generation searches."""
import time
import json
import signal
import types
from collections import Counter
from pprint import pformat
from types import SimpleNamespace
import numpy as np
from simbench.core import ROOT, config, group
from simbench.scoring import reference, oracle, score, predict, seed, ensemble, curve_skill
from simbench.generate import failures as common_failures, observable_errors, matters

TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
LEVELS = dict(slow=[.5, 1.5, 4., 10.], threshold=[-.15, .15, .5, 1.],
              unmeasured=[0., 1., 2., 3.], size=[1., 4., 30., 300.])


def network(n, contacts, rng):
    """Uniform simple G(n,p), using memory proportional to its edges."""
    total = n * (n - 1) // 2
    count = rng.binomial(total, contacts / (n - 1))
    edges = np.empty(0, dtype=np.int64)
    while len(edges) < count:
        a = rng.integers(n, size=max(16, int((count - len(edges)) * 1.1)))
        b = rng.integers(n, size=len(a))
        valid = a != b
        codes = np.minimum(a[valid], b[valid]) * n + np.maximum(a[valid], b[valid])
        edges = np.unique(np.r_[edges, codes])
    if len(edges) > count:
        edges = rng.choice(edges, count, replace=False)
    return edges // n, edges % n


def structures(count, rng, number=12):
    """Draw twelve distinct strongly connected directed move graphs."""
    result = []
    while len(result) < number:
        if len(result) < 2:
            order = [0, 1, *rng.permutation(np.arange(2, count)).tolist()]
            edges = list(zip(order, order[1:] + order[:1]))
        else:
            edges = [(a, b) for a in range(count) for b in range(count)
                     if a != b and rng.random() < .32]
        if (0, 1) not in edges or len(edges) > count + 2:
            continue
        reachable = True
        for start in range(count):
            seen = {start}
            for _ in range(count):
                seen |= {b for a, b in edges if a in seen}
            reachable &= len(seen) == count
        if not reachable:
            continue
        # Include sparse activation graphs as well as graphs with spontaneous exits.
        if len(result) < 4 and sum(a == 0 for a,b in edges) != 1:
            continue
        # A single outgoing move supplies the intrinsic slow holding time.
        single = [e for e in edges if e != (0, 1) and sum(a == e[0] for a, b in edges) == 1]
        if not single:
            continue
        slow_edge = single[int(rng.integers(len(single)))]
        ordered = [(0, 1)] + [e for e in edges if e not in ((0, 1), slow_edge)]
        ordered.insert(2, slow_edge)
        rows = []
        for j, (a, b) in enumerate(ordered):
            driver = int(rng.integers(count)) if rng.random() < .6 else None
            sign = int(rng.choice([-1, 1])) if driver is not None else 0
            # Other routes remain possible when a target state is absent.
            contact = j == 0 and (len(result) < 4 or bool(rng.integers(2)))
            rows.append([a, b, float(rng.choice([.25, .4, .6, .85])), driver, sign, contact])
        encoded = json.dumps(rows, separators=(',', ':'))
        if all(sorted((r[0], r[1]) for r in json.loads(st)) != sorted(edges) for st in result):
            result.append(encoded)
    return result


def moves(h):
    """(source, target, hazard, driver, sign, needs-target-contact)."""
    rows = json.loads(h['structure'])
    return [(a, b, h['spread'] if j == 0 else h['delay'] if j == 2 else rate*h['speed'],
             driver, sign, contact) for j, (a, b, rate, driver, sign, contact) in enumerate(rows)]


def simulate(controls, hidden, seed_value, measured, times=None, skip=None):
    times = TIMES if times is None else times
    rng = np.random.default_rng(seed_value)
    n = int(controls['population'])
    u, v = network(n, controls['contacts'], rng)
    ends = np.r_[u, v]
    near = np.r_[v, u]
    degree = np.maximum(np.bincount(ends, minlength=n), 1)
    state = (rng.random(n) < controls['c2']).astype(int)
    output = {f'm{i}': [] for i in range(len(measured))}
    transitions = moves(hidden)
    for t in range(max(times) + 1):
        if t in times:
            for i, s in enumerate(measured):
                output[f'm{i}'].append(float(np.mean(state == s)))
        if t == max(times):
            break
        shares = np.array([np.bincount(ends, weights=state[near] == s, minlength=n) / degree
                           for s in range(1 + max(max(a,b) for a,b,*_ in transitions))])
        rates = []
        for j, (a, b, base, driver, sign, contact) in enumerate(transitions):
            rate = np.full(n, base * (controls['c3'] if j == 0 else 1.))
            if driver is not None:
                rate *= 4. ** (sign * shares[driver])
            if contact:
                rate *= shares[b]
            rate *= state == a
            if j == skip:
                rate[:] = 0
            rates.append(rate)
        rates = np.array(rates)
        total = rates.sum(axis=0)
        event = rng.random(n) < -np.expm1(-total)
        draw = rng.random(n) * total
        selected = (rates.cumsum(axis=0) < draw).sum(axis=0)
        new = state.copy()
        for j, (_, target, *_) in enumerate(transitions):
            new[event & (selected == j)] = target
        state = new
    return output


def failures(w, truth, ref, zero=None, fitted=None, curve=None, stop_early=False):
    # Reuse the original numerical thresholds, without its parts/wiring loop.
    view = SimpleNamespace(**vars(w))
    view.PARTS = 0
    failed = common_failures(view, truth, ref, zero, fitted, curve, stop_early)
    if failed and stop_early:
        return failed
    actual, scale, noise, _, probes = ref
    floors = observable_errors(noise, actual, scale)
    for i in range(len(moves(w.TRUTHS[truth]))):
        ablated = SimpleNamespace(**vars(w))
        ablated.run = lambda c, h, s, times=None, i=i: w.simulate_visible(c, h, s, times, skip=i)
        if not matters(observable_errors(predict(ablated, w.TRUTHS[truth], seed(w)), actual, scale), floors):
            failed.append(f'move:{i}')
        # The controlled move and designated slow exit must be visible in probes.
        if i in (0, 2):
            changes = []
            for j, p in enumerate(probes):
                a = ensemble(w, p['controls'], w.TRUTHS[truth], seed(w, 170000+j*100), 32)['mean']
                b = ensemble(ablated, p['controls'], w.TRUTHS[truth], seed(w, 170000+j*100), 32)['mean']
                changes.append(np.minimum(np.abs(np.array(list(a.values())) - np.array(list(b.values()))) / scale[0], 2).mean(axis=1))
            if not matters(np.max(changes, axis=0), floors):
                failed.append(f'probe-move:{i}')
    if w.DIALS['size'] > 1:
        big = score(w, actual, ref)
        if big['big_baseline'] < 3 * big['big_floor']:
            failed.append('baseline-big')
        if fitted is not None and (fitted['big'] is None or fitted['big'] < .9):
            failed.append('oracle-big')
    if fitted is not None:
        for key in ['inside', 'outside', 'late', 'big']:
            if any(group(w,q) == key for q in w.QUESTIONS) and (fitted[key] is None or fitted[key] < .9):
                failed.append('oracle-'+key)
    return failed


def candidate(dial, level, rng, name):
    slow = level if dial == 'slow' else .5
    unmeasured = int(level) if dial == 'unmeasured' else 0
    size = level if dial == 'size' else 1.
    # Slow means the unmodulated continuous-hazard holding time / 8.
    delay = 1 / (8 * slow)
    count = 6 if dial == 'unmeasured' else int(rng.integers(4, 7))
    hidden = dict(structure=structures(count, rng), spread=[.3,.6,1.2,2.4],
                  delay=[delay,delay*1.5,delay*2,delay*3], speed=[.5,.75,1.,1.5])
    h = {k: v[int(rng.integers(len(v)))] for k,v in hidden.items()}
    h['delay'] = delay
    # Finite-population questions need a route that can lose its initial seed.
    # The oracle also considers the other, spontaneously sustained graphs.
    h['structure'] = hidden['structure'][int(rng.integers(4))]
    measured = sorted(rng.choice(count, count-1-unmeasured, replace=False).tolist())
    controls = dict(population=dict(type='int', probe=[40,100], test=[16,int(max(240,100*size))], help='Number of people.'),
                    contacts=dict(type='float', probe=[2.,6.], test=[.5,14.], help='Expected contacts per person.'),
                    c2=dict(type='float', probe=[.01,.12], test=[.002,.2], help='Initial share assigned to category A; the rest start in category B.'),
                    c3=dict(type='float', probe=[.4,1.5], test=[0.,8.], help='A multiplier on one event rate. Zero switches that event off.'))
    dials = dict(slow=slow, threshold=None, unmeasured=unmeasured, size=size)
    scan = None
    if dial == 'threshold':
        h.update(spread=.6, speed=1.)
        center = dict(population=100, contacts=4., c2=.065, c3=1.)
        xs = np.linspace(0,8,65)
        ys = []
        for x in xs:
            runs = [simulate({**center, 'c3':float(x)}, h, 310000+s, [0], [72])['m0'][0] for s in range(32)]
            ys.append(float(np.mean(runs)))
        j = int(np.argmax(np.abs(np.gradient(ys, xs))))
        if j in (0,len(xs)-1) or np.ptp(ys) < .35:
            raise ValueError('threshold-no-large-interior-transition')
        star = float(xs[j])
        hi = star/(1+level)
        if hi >= 8 or hi <= 0:
            raise ValueError('threshold-range')
        controls['c3']['probe'] = [hi*.25, hi]
        dials['threshold'] = (star-hi)/hi
        scan = dict(control='c3', fixed=center, times=[72], measurement='state 0', x=xs.tolist(), y=ys, tipping=star)
    qs = []
    for j in range(16):
        c = {k: int(rng.integers(*[s['probe'][0],s['probe'][1]+1])) if s['type']=='int' else float(rng.uniform(*s['probe'])) for k,s in controls.items()}
        if 4 <= j < 8:
            key = ['c3','c3','c2','contacts'][j-4]
            c[key] = controls[key]['test'][0 if j==4 else 1]
        if j >= 12:
            c['population'] = int(100*size)
        qs.append(dict(controls=c, times=LATE_TIMES if 8<=j<12 else TIMES,
                       **({'group':'big'} if j>=12 else {})))
    notes = [f'Each person occupies one of {count} exclusive states on a random graph.',
             'The hidden directed move graph is drawn at generation; every state is reachable and leavable.',
             'All moves read previous-tick states; competing hazards allow one event per person per tick.']
    for a, b, rate, driver, sign, contact in moves(h):
        text = f'Move {a} to {b}: base hazard {rate:g} per tick.'
        if driver is not None:
            text += f' Multiply by 4**({sign} * share of contacts in state {driver}).'
        if contact:
            text += f' Also multiply by share of contacts in state {b}.'
        notes.append(text)
    notes += [f'Measured states: {measured}; m0, m1, ... follow that order.',
              'Population sets the number of people. Contacts sets expected graph degree.',
              'c2 is the independent initial probability of being in state 1; everyone else starts in state 0.',
              'c3 multiplies the first listed move hazard, and zero disables it.',
              f'Designated single-exit base holding time is {1/delay:g} ticks; last probe time is 8.']
    if scan:
        notes.append(f"At population 100, contacts 4 and c2=.065, scan c3 from 0 to 8 at time 72. "
                     f"State 0 share spans {min(scan['y']):.3f} to {max(scan['y']):.3f}; "
                     f"steepest grid slope is at c3={scan['tipping']:g}.")
    doc = '\n'.join(notes)
    fields = dict(FAMILY='states', DIALS=dials, SWEEP=dial, THRESHOLD_SCAN=scan,
                  DESCRIPTION='People interact over time. Measurements are population fractions.',
                  CONTROLS=controls, OBSERVABLES={f'm{i}':'A population fraction between 0 and 1.' for i in range(len(measured))},
                  TIMES=TIMES,LATE_TIMES=LATE_TIMES,HIDDEN=hidden,TRUTHS=[h],QUESTIONS=qs,MEASURED=measured)
    return '"""'+doc+'"""\nfrom simbench.states import simulate\n\n'+ '\n'.join(k+' = '+pformat(v,sort_dicts=False) for k,v in fields.items())+'''


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    return simulate(controls, hidden, seed, MEASURED, times, skip)


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
'''


def generate(dial, level, count, seed_value=0, seconds=2400):
    if dial not in LEVELS or level not in LEVELS[dial] or not 1<=count<=2:
        raise ValueError('Choose a listed dial level and count 1 or 2')
    def timeout(signum, frame):
        raise TimeoutError('cell wall-clock limit')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(seconds)
    started = time.monotonic()
    rng = np.random.default_rng(seed_value)
    accepted, reasons = 0, Counter()
    # Explicit finite search; no thresholds change when the search runs short.
    try:
        for attempt in range(1, 61):
            if time.monotonic()-started >= seconds:
                reasons['time-limit'] += 1
                break
            name = f'st_{dial}{LEVELS[dial].index(level)}_{int(rng.integers(1_000_000_000)):09d}'
            path = ROOT/'worlds'/(name+'.py')
            if path.exists():
                continue
            try:
                source = candidate(dial,level,rng,name)
            except ValueError as e:
                reasons[str(e)] += 1
                print(f'reject {name}: {e}',flush=True)
                continue
            w = types.ModuleType('worlds.'+name)
            exec(compile(source,str(path),'exec'),w.__dict__)
            reference.cache_clear()
            ref = reference(w,max(config()['budgets']))
            failed = failures(w,0,ref,stop_early=True)
            if not failed:
                zero = score(w,oracle(w,[]),ref)
                fitted = score(w,oracle(w,ref[-1]),ref)
                curve = curve_skill(w,ref)
                failed = failures(w,0,ref,zero,fitted,curve)
            if failed:
                reasons.update(failed)
                print(f'reject {name}: {", ".join(failed)}',flush=True)
            else:
                path.write_text(source)
                accepted += 1
                print(f'accept {name} DIALS={w.DIALS}',flush=True)
            if accepted == count:
                break
    except TimeoutError:
        reasons['time-limit'] += 1
    finally:
        signal.alarm(0)
    print(f'{dial}={level}: accepted {accepted}/{count}; rejections {dict(reasons)}',flush=True)
    reference.cache_clear()
    return accepted, dict(reasons)
