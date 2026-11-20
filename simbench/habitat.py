"""Contact populations and shared conditions; bounded, filter-preserving generation.

Run with --dial slow|threshold|unmeasured --level VALUE --count N --seed S.
--sweep tries every cell. Slow means the environment's intrinsic relaxation
 time divided by 8 (not the eigenvalue of the coupled population dynamics).
Threshold is located from a 32-replicate, 41-point forcing scan at time 72;
its resolution is reported, rather than claiming an exact bifurcation.
"""
import argparse
from collections import Counter
import os
from pprint import pformat
import signal
from types import ModuleType, SimpleNamespace
import numpy as np
from simbench.core import ROOT, config, group, qcontrols, qtimes
from simbench.scoring import reference, oracle, score, predict, errors, ensemble, seed, curve_skill, settings

TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
LEVELS = {'slow': [.5, 1.5, 4., 10.], 'threshold': [-.15, .15, .5, 1.], 'unmeasured': [0, 1, 2, 3]}


def simulate(c, h, seed_value, times, types, measured, skip=None):
    """One-unit tau leap: simultaneous deaths/births, exact frozen-source relaxation.

    skip=('type', i) removes that type; ('environment', 0) fixes conditions at
    their initial value; ('feedback', 0) removes all population forcing.
    Each occupied neighbour contributes a colonisation hazard. No immigration.
    """
    rng = np.random.default_rng(seed_value)
    n = 240
    u, v = np.where(np.triu(rng.random((n, n)) < c['contacts'] / (n - 1), 1))
    dst, src = np.r_[u, v], np.r_[v, u]
    state = np.where(rng.random(n) < c['c1'], rng.integers(1, types + 1, n), 0)
    if skip and skip[0] == 'type':
        state[state == skip[1] + 1] = 0
    conditions = 2 if "coupling" in h else 1
    env = np.full(conditions, .6)
    prefs = np.array([h[f'preferred{i}'] for i in range(types)])
    widths = np.array([h[f'tolerance{i}'] for i in range(types)])
    effects = np.array([h[f'effect{i}'] for i in range(types)])
    deaths = np.array([h[f'death{i}'] for i in range(types)])
    result = {f'm{j}': [] for j in range(len(measured))}
    samples = {}
    for t in range(max(times) + 1):
        shares = np.bincount(state, minlength=types + 1)[1:] / n
        if t in times:
            samples[t] = [*shares, *env]
        if t == max(times):
            break
        suit = np.exp(-.5 * ((env[0] - prefs) / widths) ** 2)
        if conditions == 2:
            suit *= np.exp(-.5 * ((env[1] - np.array([h[f"preferred_b{i}"] for i in range(types)])) / widths) ** 2)
        rates = np.array([np.bincount(dst, weights=(state[src] == i + 1), minlength=n)
                          for i in range(types)]).T * (.65 * suit)
        if skip and skip[0] == 'type':
            rates[:, skip[1]] = 0
        total = rates.sum(axis=1)
        draw = rng.random(n) * total
        born = 1 + (draw[:, None] > np.cumsum(rates, axis=1)).sum(axis=1)
        occupy = (state == 0) & (rng.random(n) < -np.expm1(-total))
        died = (state > 0) & (rng.random(n) < -np.expm1(-deaths[np.maximum(state - 1, 0)]))
        state = np.where(occupy, born, np.where(died, 0, state))
        feedback = 0 if skip and skip[0] == 'feedback' else float(effects @ shares)
        if not (skip and skip[0] == 'environment'):
            target = np.array([c['c0'] + feedback])
            if conditions == 2:
                target = np.array([c['c0'] + feedback + h['coupling'] * (env[1] - env[0]),
                                   .6 + sum(h[f'effect_b{i}'] * shares[i] for i in range(types)) + h['coupling'] * (env[0] - env[1])])
                if skip and skip[0] == 'feedback':
                    target[1] -= sum(h[f'effect_b{i}'] * shares[i] for i in range(types))
            env += (target - env) * -np.expm1(-1 / h['inertia'])
    for j, index in enumerate(measured):
        result[f'm{j}'] = [float(samples[t][index]) for t in times]
    return result


def changed(a, b, scale):
    return np.nanmean(np.minimum(np.abs(a - b) / scale, 2), axis=(0, 2))


def matters(change, floors):
    j = int(np.argmax(change))
    return change[j] >= 5 * floors[j]


def failures(w, ref, zero=None, fitted=None, curve=None):
    """Applicable generate.failures thresholds, plus causal probe-window tests."""
    actual, scale, noise, baseline, _ = ref
    allq = np.ones(len(w.QUESTIONS), bool)
    floors = changed(noise, actual, scale)
    fail = []
    floor = errors(noise, actual, scale, allq)
    if floor < .005:
        fail.append('noise')
    if errors(baseline, actual, scale, allq) < 3 * floor:
        fail.append('baseline')
    late = np.array([group(w, q) == 'late' for q in w.QUESTIONS])
    if errors(baseline, actual, scale, late) < 3 * errors(noise, actual, scale, late):
        fail.append('baseline-late')
    spreads = [ensemble(w, qcontrols(q), w.TRUTHS[0], seed(w, 130000 + i * 100), 8,
                        times=qtimes(w, q))['std'] for i, q in enumerate(w.QUESTIONS)]
    for j, key in enumerate(w.OBSERVABLES):
        stds = [s[key] for s in spreads]
        if np.ptp(actual[:, j][np.isfinite(actual[:, j])]) < 5 * np.sqrt(np.mean([v*v for row in stds for v in row])) / np.sqrt(config()["replicates"]):
            fail.append('observable:' + key)
        # Check the final probed time separately, as well as generate.py's mixed final times.
        for label, indices in [('final', range(12)), ('probe-final', range(8))]:
            vals = [actual[i, j, len(qtimes(w, w.QUESTIONS[i])) - 1] for i in indices]
            if np.ptp(vals) < 5 * np.sqrt(np.mean([stds[i][-1]**2 for i in indices])) / np.sqrt(config()["replicates"]) or np.ptp(vals) == 0:
                fail.append('observable-' + label + ':' + key)
    if zero is not None:
        if zero['overall'] is None or zero['overall'] > .5:
            fail.append('oracle-zero')
        for key in ['overall', 'inside', 'outside', 'late']:
            if fitted[key] is None or fitted[key] < .9:
                fail.append('oracle-' + key)
        if curve is None or curve >= .5:
            fail.append('curve')
        return fail
    if fail:
        return fail
    if w.SCAN is not None:
        removed = scan(w, ('feedback', 0))
        if removed is not None and abs(removed['tipping'] - w.SCAN['tipping']) < 2 * w.SCAN['resolution']:
            fail.append('tipping-feedback-location')
    center = {k: sum(s['test']) / 2 for k, s in w.CONTROLS.items()}
    for key, spec in w.CONTROLS.items():
        means = [ensemble(w, {**center, key: v}, w.TRUTHS[0], seed(w, 140000), 32)['mean'] for v in spec['test']]
        a, b = [np.array([m[k] for k in w.OBSERVABLES]) for m in means]
        if not matters(np.minimum(np.abs(a-b) / scale[0], 2).mean(axis=1), floors):
            fail.append('control:' + key)
    for skip in [('type', i) for i in range(w.TYPE_COUNT)] + [('environment', 0), ('feedback', 0)]:
        other = SimpleNamespace(**vars(w))
        other.run = lambda c, h, s, times=None: simulate(c, h, s, TIMES if times is None else times, w.TYPE_COUNT, w.MEASURED, skip)
        if not matters(changed(predict(other, w.TRUTHS[0], seed(w)), actual, scale), floors):
            fail.append('ablation:' + str(skip))
        if skip[0] == 'feedback':
            probes = ref[-1]
            normal = np.array([[p['mean'][k] for k in w.OBSERVABLES] for p in probes])
            means = [ensemble(other, p['controls'], w.TRUTHS[0], seed(w, 20000+i*10), 32)['mean']
                     for i, p in enumerate(probes)]
            removed = np.array([[m[k] for k in w.OBSERVABLES] for m in means])
            if not matters(changed(removed, normal, scale), floors):
                fail.append('feedback-probe-window')
    return fail


def scan(w, skip=None):
    simulation = w
    if skip is not None:
        simulation = SimpleNamespace(**vars(w))
        simulation.run = lambda c, h, s, times=None: simulate(c, h, s, TIMES if times is None else times, w.TYPE_COUNT, w.MEASURED, skip)
    c = {k: sum(s['probe']) / 2 for k, s in w.CONTROLS.items()}
    values = np.linspace(*w.CONTROLS['c0']['test'], 41)
    rows = []
    for x in values:
        m = ensemble(simulation, {**c, 'c0': float(x)}, w.TRUTHS[0], seed(w, 180000), 32, times=[72])['mean']
        rows.append([m[k][0] for k in w.OBSERVABLES])
    rows = np.array(rows)
    # A type-share change >= .35 is the qualitative-change requirement; an
    # environmental slope by itself cannot certify a population tipping point.
    shares = [j for j, index in enumerate(w.MEASURED) if index < w.TYPE_COUNT]
    if not shares:
        return None
    j = (list(w.OBSERVABLES).index(w.SCAN['measurement']) if skip is not None
         else max(shares, key=lambda j: np.ptp(rows[:, j])))
    if np.ptp(rows[:, j]) < .35:
        return None
    slopes = np.abs(np.diff(rows[:, j])) / np.diff(values)
    i = int(np.argmax(slopes))
    if i in (0, len(slopes)-1) or slopes[i] < 2 * np.ptp(rows[:, j]) / np.ptp(values):
        return None
    return dict(forcing=values.tolist(), measurements=rows.tolist(), measurement=f'm{j}',
                tipping=float((values[i]+values[i+1])/2), resolution=float(values[1]-values[0]))


def candidate(dial, level, rng, name):
    types = 2 if dial == 'unmeasured' else int(rng.choice([2, 2, 2, 3, 4]))
    conditions = 2 if dial == 'unmeasured' else int(rng.integers(1, 3))
    unmeasured = int(level) if dial == 'unmeasured' else 0
    measured = list(range(types + conditions - unmeasured))
    # Retain a type measurement for tipping-point sweeps.
    tau = 8 * (level if dial == 'slow' else .5)
    w = ModuleType('worlds.' + name)
    w.TYPE_COUNT, w.MEASURED = types, measured
    w.FAMILY = 'habitat'
    w.DIALS = dict(slow=tau / 8, threshold=None, unmeasured=unmeasured)
    w.DESCRIPTION = 'A stochastic system evolves under fixed input settings. Predict its recorded measurements.'
    w.CONTROLS = dict(contacts=dict(type='float', probe=[3., 7.], test=[.5, 18.], help='Expected contacts per site.'),
                     c0=dict(type='float', probe=[.7, 1.5], test=[.2, 3.5], help='Level of input c0, held fixed during a run.'),
                     c1=dict(type='float', probe=[.25, .65], test=[.05, .95], help='Initial occupied fraction of sites.'))
    w.OBSERVABLES = {f'm{j}': 'Recorded quantity in simulation units.' for j in range(len(measured))}
    w.TIMES, w.LATE_TIMES = TIMES, LATE_TIMES
    hidden = {'inertia': [tau / 2, tau, tau * 2]}
    for i in range(types):
        center = [.55, 1.05, .8, 1.35][i]
        effect = [.9, -1.4, -.7, .6][i]
        hidden.update({f'preferred{i}': [center-.2, center, center+.2],
                       f'tolerance{i}': [.2, .35, .5],
                       f'effect{i}': [effect*.6, effect, effect*1.4],
                       f'death{i}': [.08, .16, .28]})
    if conditions == 2:
        hidden['coupling'] = [0., .15, .3]
        for i in range(types):
            hidden[f'preferred_b{i}'] = [.4, .7, 1.]
            hidden[f'effect_b{i}'] = [-.3, .0, .3]
    w.HIDDEN = hidden
    w.run = lambda c, h, s, times=None: simulate(c, h, s, TIMES if times is None else times, types, measured)
    prior = [h for h in settings(w) if h['inertia'] == tau]
    w.TRUTHS = [prior[int(rng.integers(len(prior)))]]
    w.SCAN = None
    w.SWEEP = dial
    w.SCAN = scan(w) if dial == 'threshold' else None
    if dial == 'threshold' and w.SCAN is None:
        return None
    if w.SCAN is not None:
        target_level = level if dial == 'threshold' else -.15
        hi = w.SCAN['tipping'] / (1 + target_level)
        if not .3 < hi < 3.3:
            return None
        w.CONTROLS['c0']['probe'] = [hi*.45, hi]
        # Recompute with the final center controls. c0 is overwritten by scan.
        w.SCAN = scan(w)
        w.DIALS['threshold'] = (w.SCAN['tipping']-hi)/hi
    qs = []
    for j in range(12):
        c = {k: float(rng.uniform(*s['probe'])) for k, s in w.CONTROLS.items()}
        if 4 <= j < 8:
            key = ['c0', 'contacts', 'c1', 'c0'][j-4]
            c[key] = w.CONTROLS[key]['test'][1 if j != 6 else 0]
        qs.append(dict(controls=c, times=LATE_TIMES if j >= 8 else TIMES))
    w.QUESTIONS = qs
    return w


def effective_response(w):
    c = {k: sum(s['probe']) / 2 for k, s in w.CONTROLS.items()}
    times = list(range(8, 73))
    m = ensemble(w, c, w.TRUTHS[0], seed(w, 210000), 32, times=times)['mean']
    # Use the measured output with the largest remaining normalized change.
    spans = {k: abs(v[-1]-v[0]) / max(np.ptp(v), 1e-12) for k, v in m.items()}
    key = max(spans, key=spans.get)
    v = np.array(m[key]); delta = v[-1]-v[0]
    if abs(delta) < 1e-6:
        return None
    reached = np.flatnonzero((v-v[0])/delta >= 1-np.exp(-1))
    return float((times[int(reached[0])]-8)/8) if len(reached) else None


def source(w):
    h = w.TRUTHS[0]
    doc = ['Sites are empty or occupied on a random undirected contact network (240 sites).',
           f'{2 if "coupling" in h else 1} shared conditions start at 0.6; c0 drives the first, the second has inflow 0.6. Linear loss is one.',
           f'Condition exchange coefficient: {h.get("coupling", 0)}.',
           f'The intrinsic relaxation time is {h["inertia"]:g}; population effects enter the same balance.',
           'Each empty site receives colonisation hazards from occupied contacts, weighted by a Gaussian response to the condition.',
           'Deaths and births are sampled each unit of time; the environment relaxes with frozen previous-step shares.']
    for i in range(w.TYPE_COUNT):
        doc.append(f'Type {i}: preferred condition {h[f"preferred{i}"]:g}, tolerance {h[f"tolerance{i}"]:g}, effect {h[f"effect{i}"]:g} per occupied share, death hazard {h[f"death{i}"]:g}.')
    if 'coupling' in h:
        doc += [f'Type {i}: second preference {h[f"preferred_b{i}"]}, second forcing {h[f"effect_b{i}"]}.' for i in range(w.TYPE_COUNT)]
    doc += [f'Measurement m{j} reports ' + (f'type {index} share.' if index < w.TYPE_COUNT else f'condition {index-w.TYPE_COUNT}.') for j, index in enumerate(w.MEASURED)]
    doc += ['contacts is expected graph degree; c1 is independent initial occupancy, divided equally in probability among types.',
            'Probe times are 0,2,4,8; late times are 24,72. Unmeasured counts omitted type shares and conditions.']
    text = repr('\n'.join(doc)) + '\nfrom simbench.habitat import simulate\n\n'
    for key in ['FAMILY', 'DIALS', 'SWEEP', 'TYPE_COUNT', 'MEASURED', 'DESCRIPTION', 'CONTROLS', 'OBSERVABLES', 'TIMES', 'LATE_TIMES', 'HIDDEN', 'TRUTHS', 'QUESTIONS', 'SCAN', 'VALIDATION']:
        text += f'{key} = {pformat(getattr(w, key), sort_dicts=False)}\n'
    return text + '\n\ndef run(controls, hidden, seed, times=None):\n    return simulate(controls, hidden, seed, TIMES if times is None else times, TYPE_COUNT, MEASURED)\n'


def timeout(signum, frame):
    raise TimeoutError('cell wall-clock limit')


def generate(dial, level, count, seed_value, seconds=170):
    rng = np.random.default_rng(seed_value)
    accepted, reasons = [], Counter()
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(seconds)
    attempt = 0
    try:
        while len(accepted) < count:
            attempt += 1
            name = f'hb_{dial}{LEVELS[dial].index(level)}_{int(rng.integers(1_000_000_000)):09d}'
            w = candidate(dial, level, rng, name)
            if w is None:
                reasons['no-population-tipping-point'] += 1
                continue
            reference.cache_clear()
            ref = reference(w, max(config()['budgets']), 0)
            failed = failures(w, ref)
            if not failed:
                zero = score(w, oracle(w, []), ref)
                fitted = score(w, oracle(w, ref[-1]), ref)
                curve = curve_skill(w, ref)
                failed = failures(w, ref, zero, fitted, curve)
            if failed:
                reasons.update(failed)
                print(f'reject {name}: {failed}', flush=True)
            else:
                w.DIALS['slow_effective'] = effective_response(w)
                w.VALIDATION = dict(zero=zero, fitted=fitted, curve=curve)
                (ROOT / 'worlds' / (name+'.py')).write_text(source(w))
                accepted.append(name)
                print(f'accept {name}: {w.DIALS}', flush=True)
    except TimeoutError:
        reasons['time-limit'] += 1
    finally:
        signal.alarm(0)
        reference.cache_clear()
    print(f'CELL {dial} {level}: {len(accepted)}/{count}; attempts={attempt}; rejections={dict(reasons)}', flush=True)
    return accepted


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dial', choices=LEVELS)
    p.add_argument('--level', type=float)
    p.add_argument('--count', type=int, default=2)
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--seconds', type=int, default=170, help='Wall-clock cap per cell, including all filters.')
    p.add_argument('--sweep', action='store_true')
    a = p.parse_args()
    if not 1 <= a.count <= 2 or not 1 <= a.seconds <= 2300:
        p.error('count must be 1..2; seconds must be 1..2300')
    allowed = sorted(os.sched_getaffinity(0) & set(range(12)))
    if not allowed:
        p.error('cores 0-11 are unavailable')
    os.sched_setaffinity(0, allowed)
    if a.sweep:
        for i, (dial, levels) in enumerate(LEVELS.items()):
            for j, level in enumerate(levels):
                generate(dial, level, a.count, a.seed+i*100+j, min(a.seconds, 170))
    else:
        if a.dial is None or a.level not in LEVELS[a.dial]:
            p.error('--dial and a supported --level are required')
        generate(a.dial, a.level, a.count, a.seed, a.seconds)


if __name__ == '__main__':
    main()
