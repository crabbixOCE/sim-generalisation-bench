"""Draw compositions without relaxing any acceptance filter."""
import types
from collections import Counter
from pprint import pformat
from types import SimpleNamespace
import numpy as np
from simbench.core import ROOT, config, qcontrols, qtimes, group
from simbench.parts import NOTES, PARAMETERS, run
from simbench.scoring import (reference, oracle, score, predict, seed, errors,
                              curve_skill, ensemble)


TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]


def observable_errors(predicted, actual, scale):
    return np.nanmean(np.minimum(np.abs(predicted - actual) / scale, 2), axis=(0, 2))


def matters(change, floors):
    j = int(np.argmax(change))
    return change[j] >= 5 * floors[j]


def failures(w, truth, ref, zero=None, fitted=None, curve=None, stop_early=False):
    failed = []
    actual, scale, noise, baseline, _ = ref
    mask = np.ones(len(w.QUESTIONS), bool)
    floor = errors(noise, actual, scale, mask)
    floors = observable_errors(noise, actual, scale)
    if zero is not None and (zero['overall'] is None or zero['overall'] > .5):
        failed.append('oracle-zero')
    if fitted is not None and (fitted['overall'] is None or fitted['overall'] < .9):
        failed.append('oracle-bank')
    if errors(baseline, actual, scale, mask) < 3 * floor:
        failed.append('baseline')
    if floor < .005:
        failed.append('noise')
    spreads = [ensemble(w, qcontrols(q), w.TRUTHS[truth], seed(w, 130000 + i * 100), 8, times=qtimes(w, q))['std']
               for i, q in enumerate(w.QUESTIONS)]
    for j, key in enumerate(w.OBSERVABLES):
        stds = [item[key] for item in spreads]
        if np.ptp(actual[:, j][np.isfinite(actual[:, j])]) == 0 or np.ptp(actual[:, j][np.isfinite(actual[:, j])]) < 5 * np.sqrt(np.mean([v*v for row in stds for v in row])) / np.sqrt(config()["replicates"]):
            failed.append('observable:' + key)
        final = np.array([actual[i, j, len(qtimes(w, q)) - 1] for i, q in enumerate(w.QUESTIONS)])
        if np.ptp(final) == 0 or np.ptp(final) < 5 * np.sqrt(np.mean([row[-1]**2 for row in stds])) / np.sqrt(config()["replicates"]):
            failed.append('observable-final:' + key)
    late = np.array([group(w, q) == 'late' for q in w.QUESTIONS])
    if late.any():
        if errors(baseline, actual, scale, late) < 3 * errors(noise, actual, scale, late):
            failed.append('baseline-late')
        if fitted is not None and (fitted['late'] is None or fitted['late'] < .9):
            failed.append('oracle-late')
    if failed and stop_early:
        return failed
    center = {k: int(sum(s['test']) / 2) if s['type'] == 'int' else sum(s['test']) / 2
              for k, s in w.CONTROLS.items()}
    for key, spec in w.CONTROLS.items():
        means = [ensemble(w, {**center, key: value}, w.TRUTHS[truth], seed(w, 140000), 32)['mean']
                 for value in spec['test']]
        difference = np.array([[m[k] for k in w.OBSERVABLES] for m in means])
        change = np.minimum(np.abs(difference[1] - difference[0]) / scale[0], 2).mean(axis=1)
        if not matters(change, floors):
            failed.append('control:' + key)
    if failed and stop_early:
        return failed
    for i in range(w.PARTS):
        ablated = SimpleNamespace(**vars(w))
        ablated.run = lambda c, h, s, times=None, i=i: w.simulate_visible(c, h, s, times, skip=i)
        if not matters(observable_errors(predict(ablated, w.TRUTHS[truth], seed(w)), actual, scale), floors):
            failed.append(f'part:{i}')
    if failed and stop_early:
        return failed
    if w.PARTS >= 2:
        h = w.TRUTHS[truth]
        rng = np.random.default_rng(seed(w, 150000))
        keys = [key for key in w.HIDDEN if key.startswith(('source', 'direction'))]
        seen = {tuple(h[key] for key in keys)}
        for _ in range(3):
            while True:
                wiring = tuple(rng.choice(w.HIDDEN[key]) for key in keys)
                if wiring not in seen:
                    break
            seen.add(wiring)
            other = {**h, **dict(zip(keys, wiring))}
            if not matters(observable_errors(predict(w, other, seed(w)), actual, scale), floors):
                failed.append('wiring')
                break
    if zero is not None and (curve is None or curve >= .5):
        failed.append('curve')
    return failed


def describe(parts, truths, outcomes=None, hidden_indices=(), control_map=None, measurement_map=None):
    lines = ['People live on a random undirected contact network; each pair is connected',
             'independently with the stated expected degree. Initial states and events vary',
             'between runs. All processes read the preceding tick for their cross-effects.',
             'Binary states and contact similarity supply signals in [0, 1]. Harvest and',
             'holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.',
             'An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;',
             'for adoption this divides the threshold. Where supplied, effort multiplies the selected',
             'process rate (or divides its adoption threshold).']
    lines += [f'{i}: {NOTES[kind]}' for i, kind in enumerate(parts)]
    lines.append(f'Unmeasured part indices: {list(hidden_indices)}.')
    lines.append(f'Controls (public name -> physical input): {control_map}.')
    lines.append(f'Measurements (public name -> part output): {measurement_map}.')
    lines += ['Outputs: adoption, infection, imitation and replacement report the fraction in state 1;',
              'rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.',
              'Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.',
              'Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.',
              'For a single part the second output is mean harvest (pool), median holding (exchange),',
              'active fraction (refractory), or individual-state standard deviation (otherwise).',
              'Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.']
    signals = {'adoption': 'Being an adopter', 'infection': 'Being infected',
               'pool': 'A larger last harvest', 'imitation': 'Using behaviour 1',
               'rewiring': 'A greater share of same-label contacts',
               'exchange': 'A larger holding', 'replacement': 'Having type 1',
               'refractory': 'Being active'}
    targets = {'adoption': 'readiness to adopt', 'infection': 'transmission rate',
               'pool': 'harvesting effort', 'imitation': 'copying rate',
               'rewiring': 'link-cutting rate', 'exchange': 'transfer rate',
               'replacement': 'death rate', 'refractory': 'excitation rate'}
    for j, h in enumerate(truths):
        lines.append(f'Truth {j}:')
        for i, kind in enumerate(parts):
            a, _, b, _ = PARAMETERS[kind]
            lines.append(f'  {kind}: {a}={h[a + str(i)]:.4g}, {b}={h[b + str(i)]:.4g}.')
            if len(parts) > 1:
                source = parts[int(h[f'source{i}'][1:])]
                effect = 'raises' if h[f'direction{i}'] == 'raise' else 'lowers'
                lines.append(f'  {signals[source]} {effect} that person’s {targets[kind]}.')
        if outcomes is not None:
            values = outcomes[j]
            for index, kind in enumerate(measurement_map.values() if measurement_map else parts):
                inside = values[:4, index, -1]
                outside = values[4:8, index, -1]
                lines.append(f'  At the last time, {kind} spans {inside.min():.3g} to '
                             f'{inside.max():.3g} inside and {outside.min():.3g} to '
                             f'{outside.max():.3g} outside (32-run means).')
        if 'adoption' in parts or 'infection' in parts or 'refractory' in parts:
            lines.append('  Contacts supply the exposure that can sustain activity; sparse')
            lines.append('  networks and small initial groups can instead lose all activity.')
        if 'pool' in parts:
            lines.append('  Larger populations draw on the same 80-unit stock, so extraction')
            lines.append('  can outrun regrowth and leave little stock or harvest.')
        if 'imitation' in parts or 'replacement' in parts:
            lines.append('  Contacts and the initial majority alter who prospers and whose')
            lines.append('  behaviour or offspring spreads; small groups can lose a type.')
        if 'rewiring' in parts:
            lines.append('  Repeated cuts separate labels; the initial label balance controls')
            lines.append('  how many similar people a search can find.')
        if 'exchange' in parts:
            lines.append('  Transfers change inequality while keeping the total holding fixed;')
            lines.append('  contact density changes the opportunities to transfer.')
    return '\n'.join(lines)


def candidate(k, rng, name, hidden_count=0):
    parts = rng.choice(list(NOTES), k, replace=False).tolist()
    hidden = {}
    for i, kind in enumerate(parts):
        a, arange, b, brange = PARAMETERS[kind]
        levels = 24 if k == 1 else 4
        hidden[a + str(i)] = np.linspace(*arange, levels).tolist()
        hidden[b + str(i)] = (list(range(2, 9)) if kind == 'refractory'
                              else np.linspace(*brange, levels).tolist())
        if k > 1:
            hidden[f'source{i}'] = [f'p{j}' for j in range(k) if i != j]
            hidden[f'direction{i}'] = ['raise', 'lower']
    # Refractory delays are integer physical ticks; enlarge its other axis for K=1.
    if k == 1 and parts[0] == 'refractory':
        hidden['excitation0'] = np.linspace(.1, .9, 72).tolist()
    truths = [{key: values[int(rng.integers(len(values)))] for key, values in hidden.items()}
              for _ in range(40)]
    controls = {}
    if 'pool' in parts:
        controls['population'] = dict(type='int', probe=[40, 100], test=[24, 240], help='Number of people drawing on the fixed 80-unit pool.')
    if any(p != 'pool' for p in parts):
        controls['contacts'] = dict(type='float', probe=[2., 5.], test=[.5, 14.], help='Expected contacts per person in the initial undirected graph. Population is 80 unless supplied.')
    if any(p not in ('pool', 'exchange') for p in parts):
        controls['initial'] = dict(type='float', probe=[.1, .4], test=[.02, .85], help='Independent initial probability of state 1 (fixed label 1 for link selection).')
    if 'pool' in parts and len(controls) < 4:
        controls['stock'] = dict(type='float', probe=[.5, .9], test=[.05, 1.], help='Initial renewable stock as a fraction of its fixed capacity of 80 units.')
    if parts == ['exchange']:
        controls['endowment'] = dict(type='float', probe=[.5, 1.5], test=[.1, 4.], help='Initial holding per person.')
    if len(controls) < 3:
        controls['effort'] = dict(type='float', probe=[.5, 1.5], test=[.1, 4.], help=f'Per-person effort multiplying the {parts[0]} event rate; for adoption it divides the required neighbour fraction.')
    hidden_indices = sorted(rng.choice(k, hidden_count, replace=False).tolist())
    outputs = [p for i, p in enumerate(parts) if i not in hidden_indices]
    if k == 1:
        outputs.append(parts[0] + '_secondary')
    measurement_map = {f'm{i}': p for i, p in enumerate(outputs)}
    observations = {m: ('A non-negative population-level quantity.' if p.endswith('_secondary')
                        else 'A population-level fraction between 0 and 1.') for m, p in measurement_map.items()}
    helps = {'population': 'Number of people.', 'contacts': 'Expected contacts per person.',
             'initial': 'Initial probability that a person starts in state 1.',
             'stock': 'Initial amount of a shared quantity, as a fraction of capacity.',
             'endowment': 'Mean initial amount per person.', 'effort': 'A multiplier on the rate of one process.'}
    control_map = {key if key in ('population', 'contacts') else f'c{i}': key for i, key in enumerate(controls)}
    controls = {public: {**controls[key], 'help': helps[key]} for public, key in control_map.items()}
    qs = []
    for j in range(12):
        q = {key: int(rng.integers(s['probe'][0], s['probe'][1] + 1)) if s['type'] == 'int'
             else float(rng.uniform(*s['probe'])) for key, s in controls.items()}
        if 4 <= j < 8:
            key = list(controls)[(j - 4) % len(controls)]
            spec = controls[key]
            q[key] = spec['test'][(j // len(controls)) % 2]
        qs.append({'controls': q, 'times': LATE_TIMES if j >= 8 else TIMES})
    return f'''"""{describe(parts, truths, hidden_indices=hidden_indices, control_map=control_map, measurement_map=measurement_map)}"""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = {k}
HIDDEN_PARTS = {hidden_count}
HIDDEN_INDICES = {hidden_indices!r}
COMPOSITION = {parts!r}
CONTROL_MAP = {control_map!r}
MEASUREMENT_MAP = {measurement_map!r}
CONTROLS = {pformat(controls, sort_dicts=False)}
OBSERVABLES = {pformat(observations, sort_dicts=False)}
TIMES = {TIMES!r}
LATE_TIMES = {LATE_TIMES!r}
HIDDEN = {pformat(hidden, sort_dicts=False)}
TRUTHS = {pformat(truths, sort_dicts=False)}
QUESTIONS = {pformat(qs, sort_dicts=False)}


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {{CONTROL_MAP[k]: v for k, v in controls.items()}}, hidden, seed, skip=skip)
    return {{m: values[p] for m, p in MEASUREMENT_MAP.items()}}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
'''


def generate(k, count, seed_value, attempts=40, hidden_count=0):
    if not 1 <= k <= 8 or count < 1 or attempts < 1 or not 0 <= hidden_count < k:
        raise ValueError('parts must be 1..8; count and attempts must be positive')
    rng = np.random.default_rng(seed_value)
    accepted, reasons = 0, Counter()
    truths_accepted = truths_drawn = truths_tested = 0
    for attempt in range(1, attempts + 1):
        name = f'gen_p{k}h{hidden_count}_{int(rng.integers(1_000_000_000)):09d}'
        path = ROOT / 'worlds' / (name + '.py')
        if path.exists():
            continue
        source = candidate(k, rng, name, hidden_count)
        w = types.ModuleType('worlds.' + name)
        exec(compile(source, str(path), 'exec'), w.__dict__)
        candidates = w.TRUTHS
        truths_drawn += len(candidates)
        accepted_truths, outcomes = [], []
        for draw, h in enumerate(candidates, 1):
            w.TRUTHS = [h]
            reference.cache_clear()
            ref = reference(w, max(config()['budgets']), 0)
            failed = failures(w, 0, ref, stop_early=True)
            if not failed:
                zero = score(w, oracle(w, []), ref)
                fitted = score(w, oracle(w, ref[-1]), ref)
                curve = curve_skill(w, ref, 0)
                failed = failures(w, 0, ref, zero, fitted, curve)
            truths_tested += 1
            if failed:
                reasons.update(failed)
                print(f'reject {name} candidate={draw}: {", ".join(failed)}', flush=True)
            else:
                accepted_truths.append(h)
                outcomes.append(ref[0])
                truths_accepted += 1
                print(f'truth {name} candidate={draw}: accepted {len(accepted_truths)}/3', flush=True)
            if len(accepted_truths) == 3:
                break
        if len(accepted_truths) == 3:
            source = source.replace(w.__doc__, describe(w.COMPOSITION, accepted_truths, outcomes, w.HIDDEN_INDICES, w.CONTROL_MAP, w.MEASUREMENT_MAP), 1)
            start = source.index('TRUTHS = ')
            end = source.index('QUESTIONS = ', start)
            source = source[:start] + 'TRUTHS = ' + pformat(accepted_truths, sort_dicts=False) + '\n' + source[end:]
            path.write_text(source)
            accepted += 1
            print(f'accept {name} ({accepted}/{attempt})', flush=True)
        reference.cache_clear()
        if accepted >= count:
            break
    print(f'K={k} H={hidden_count}: compositions accepted {accepted}/{attempt}; truths accepted {truths_accepted}/{truths_drawn} drawn ({truths_tested} evaluated); rejections {dict(reasons)}', flush=True)
