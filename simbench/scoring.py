"""Scoring and a generic simulation-based oracle; no world-specific knowledge."""
import zlib
import itertools
import math
import multiprocessing
import os
from functools import lru_cache
import numpy as np
from simbench.core import config, qcontrols, qtimes, group


def seed(w, offset=0):
    return zlib.crc32(w.__name__.split('.')[-1].encode()) + offset


def ensemble(w, controls, hidden, start, count=None, times=None):
    count = config()["replicates"] if count is None else count
    runs = [w.run(controls, hidden, int(start + i), times=times) if times is not None
            else w.run(controls, hidden, int(start + i)) for i in range(count)]
    mean = {k: np.mean([r[k] for r in runs], axis=0).tolist() for k in w.OBSERVABLES}
    std = {k: np.std([r[k] for r in runs], axis=0).tolist() for k in w.OBSERVABLES}
    return {'controls': controls, 'mean': mean, 'std': std}


def array(w, predictions):
    a = np.full((len(w.QUESTIONS), len(w.OBSERVABLES), len(w.TIMES)), np.nan)
    for i, q in enumerate(w.QUESTIONS):
        for j, k in enumerate(w.OBSERVABLES):
            values = np.asarray(predictions[f'q{i}'][k], dtype=float)
            if values.shape != (len(qtimes(w, q)),) or not np.isfinite(values).all():
                raise ValueError(f'q{i}/{k}: expected {len(qtimes(w, q))} finite values')
            a[i, j, :len(values)] = values
    return a


def prediction_context(w, hidden, start, count):
    global prediction_world, prediction_hidden, prediction_start, prediction_count
    prediction_world, prediction_hidden = w, hidden
    prediction_start, prediction_count = start, count


def prediction_question(i):
    return ensemble(prediction_world, qcontrols(prediction_world.QUESTIONS[i]), prediction_hidden,
                    prediction_start + 100 * i, prediction_count,
                    times=qtimes(prediction_world, prediction_world.QUESTIONS[i]) if hasattr(prediction_world, 'LATE_TIMES') else None)['mean']


def predict(w, hidden, start, count=32):
    if count >= 32:
        with multiprocessing.get_context('fork').Pool(
                min(len(w.QUESTIONS), len(os.sched_getaffinity(0))),
                initializer=prediction_context, initargs=(w, hidden, start, count)) as pool:
            means = pool.map(prediction_question, range(len(w.QUESTIONS)))
    else:
        means = [ensemble(w, qcontrols(q), hidden, start + 100 * i, count,
                          times=qtimes(w, q) if hasattr(w, 'LATE_TIMES') else None)['mean']
                 for i, q in enumerate(w.QUESTIONS)]
    return array(w, {f'q{i}': m for i, m in enumerate(means)})


def bank(w, budget, truth=0):
    rng = np.random.default_rng(seed(w, 10000))
    probes = []
    for i in range(budget):
        c = {k: int(rng.integers(s['probe'][0], s['probe'][1] + 1)) if s['type'] == 'int'
             else float(rng.uniform(*s['probe'])) for k, s in w.CONTROLS.items()}
        probes.append(ensemble(w, c, w.TRUTHS[truth], seed(w, 20000 + i * 10)))
    return probes


@lru_cache(maxsize=32)
def reference(w, budget, truth=0):
    index = truth
    truth = predict(w, w.TRUTHS[index], seed(w))
    # scale[o] = std of truth across questions and times, floored at epsilon.
    scale = np.maximum(np.nanstd(truth, axis=(0, 2)), 1e-6)[None, :, None]
    noise = predict(w, w.TRUTHS[index], seed(w, 50000))
    probes = bank(w, budget, index)
    ranges = np.array([s['probe'][1] - s['probe'][0] for s in w.CONTROLS.values()])
    points = np.array([[p['controls'][k] for k in w.CONTROLS] for p in probes])
    nearest = {}
    for i, q in enumerate(w.QUESTIONS):
        j = np.argmin(np.sum(((points - [qcontrols(q)[k] for k in w.CONTROLS]) / ranges) ** 2, axis=1))
        nearest[f'q{i}'] = ({k: [v[-1]] * len(qtimes(w, q)) for k, v in probes[j]['mean'].items()}
                             if group(w, q) == 'late' else probes[j]['mean'])
    return truth, scale, noise, array(w, nearest), probes


def errors(pred, truth, scale, mask):
    # Clip each normalized residual before averaging over questions, observables and times.
    return float(np.nanmean(np.minimum(np.abs(pred - truth) / scale, 2.)[mask])) if mask.any() else None


def score(w, pred, ref):
    truth, scale, noise, baseline, _ = ref
    groups = np.array([group(w, q) for q in w.QUESTIONS])
    result = {}
    for name, mask in [('overall', np.ones(len(groups), bool))] + [(g, groups == g) for g in ['inside', 'outside', 'late', 'big']]:
        floor = errors(noise, truth, scale, mask)
        base = errors(baseline, truth, scale, mask)
        error = errors(pred, truth, scale, mask)
        # skill = (baseline error - agent error) / (baseline error - floor).
        result[name] = None if error is None or base < 3 * floor or base - floor < .05 else (base - error) / (base - floor)
        result[name + '_baseline'] = base
        result[name + '_floor'] = floor
        if name == 'overall':
            result.update(floor=floor, baseline=base, error=error)
    return result


def settings(w, samples=4096):
    rng = np.random.default_rng(seed(w, 70000))
    choices = []
    for values in w.HIDDEN.values():
        if len(values) == 2 and all(isinstance(v, int) for v in values):
            values = list(range(values[0], values[1] + 1))
        elif len(values) == 2 and all(isinstance(v, (int, float)) for v in values):
            values = rng.uniform(*values, 16).tolist()
        choices.append(values)
    size = math.prod(len(v) for v in choices)
    if size <= samples:
        return [dict(zip(w.HIDDEN, row)) for row in itertools.product(*choices)]
    return [dict(zip(w.HIDDEN, [v[rng.integers(len(v))] for v in choices])) for _ in range(samples)]


def simulated(w, h, probes, count):
    means = [ensemble(w, p['controls'], h, seed(w, 90000 + i * 10), count)['mean']
             for i, p in enumerate(probes)]
    return np.array([[m[k] for k in w.OBSERVABLES] for m in means])


def prior_setting(hidden):
    return predict(prediction_world, hidden, prediction_start, 2)


@lru_cache(maxsize=16)
def prior_prediction(w):
    candidates = settings(w)
    indices = np.random.default_rng(seed(w, 80001)).choice(len(candidates), min(64, len(candidates)), replace=False)
    with multiprocessing.get_context('fork').Pool(
            min(16, len(os.sched_getaffinity(0))), initializer=prediction_context,
            initargs=(w, None, seed(w, 80000), 2)) as pool:
        return np.mean(pool.map(prior_setting, [candidates[i] for i in indices]), axis=0)


def fit_context(w, probes, observed, scale):
    global fit_world, fit_probes, fit_observed, fit_scale
    fit_world, fit_probes, fit_observed, fit_scale = w, probes, observed, scale


def fit_setting(task):
    h, count, limit = task
    observed = fit_observed[:limit]
    predicted = simulated(fit_world, h, fit_probes[:limit], count)
    return float(np.mean(((predicted - observed) / fit_scale) ** 2))


def oracle(w, probes, candidates_only=False):
    if not probes:
        return prior_prediction(w)
    candidates = settings(w)
    observed = np.array([[p['mean'][k] for k in w.OBSERVABLES] for p in probes])
    scale = np.maximum(observed.std(axis=(0, 2)), .01)[None, :, None]
    # Fork inherits an in-memory candidate world without needing a file or registry.
    with multiprocessing.get_context('fork').Pool(
            min(16, len(os.sched_getaffinity(0))), initializer=fit_context,
            initargs=(w, probes, observed, scale)) as pool:
        fits = pool.map(fit_setting, [(h, 1, len(probes)) for h in candidates])
        survivors = np.argsort(fits)[:64]
        # Replicate noise must not decide among nearly identical settings.
        fits = pool.map(fit_setting, [(candidates[i], 32, len(probes)) for i in survivors])
        if len(candidates) == 4096:
            # A sampled large prior can miss good settings. Search one-coordinate
            # neighbours of the four best fits, using probes alone.
            seen = {tuple(h.items()) for h in candidates}
            neighbours = []
            for i in np.argsort(fits)[:4]:
                h = candidates[survivors[i]]
                for key, values in w.HIDDEN.items():
                    if len(values) == 2 and all(type(v) is int for v in values):
                        values = range(values[0], values[1] + 1)
                    for value in values:
                        other = {**h, key: value}
                        signature = tuple(other.items())
                        if signature not in seen:
                            seen.add(signature)
                            neighbours.append(other)
            if neighbours:
                coarse = pool.map(fit_setting, [(h, 4, len(probes)) for h in neighbours])
                extra = [neighbours[i] for i in np.argsort(coarse)[:16]]
                extra_fits = pool.map(fit_setting, [(h, 32, len(probes)) for h in extra])
                survivors = np.r_[survivors, np.arange(len(candidates), len(candidates) + len(extra))]
                candidates += extra
                fits += extra_fits
    if candidates_only:
        return [candidates[survivors[i]] for i in np.argsort(fits)[:32]]
    best = np.argsort(fits)[:3]
    weights = 1 / np.maximum(np.array(fits)[best], 1e-12) ** 4
    return np.average([predict(w, candidates[survivors[i]], seed(w, 100000)) for i in best],
                      axis=0, weights=weights)


def random_controls(w, rng):
    return {k: int(rng.integers(s['probe'][0], s['probe'][1] + 1)) if s['type'] == 'int'
            else float(rng.uniform(*s['probe'])) for k, s in w.CONTROLS.items()}


def features(w, controls):
    x = np.array([(controls[k] - s['probe'][0]) / (s['probe'][1] - s['probe'][0])
                  for k, s in w.CONTROLS.items()])
    return np.r_[1, x, [x[i] * x[j] for i in range(len(x)) for j in range(i, len(x))]]


def curve_skill(w, ref, truth=0):
    rng = np.random.default_rng(seed(w, 110000))
    controls = [random_controls(w, rng) for _ in range(200)]
    x = np.array([features(w, c) for c in controls])
    means = [ensemble(w, c, w.TRUTHS[truth], seed(w, 120000 + i * 10), 4)['mean']
             for i, c in enumerate(controls)]
    y = np.array([[m[k] for k in w.OBSERVABLES] for m in means])
    coef = np.linalg.solve(x.T @ x + 1e-4 * np.eye(x.shape[1]), x.T @ y.reshape(200, -1))
    pred = (np.array([features(w, qcontrols(q)) for q in w.QUESTIONS]) @ coef).reshape(ref[0].shape)
    return score(w, pred, ref)['outside']
