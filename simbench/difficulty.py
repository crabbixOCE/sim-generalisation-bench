"""Separate measures of difficulty, computed from the fixed experimental bank."""
import math
import hashlib
import json
import os
import inspect
from pathlib import Path
from simbench.core import ROOT, STORE
from functools import lru_cache
import numpy as np
from simbench.core import config, group, names, world
from simbench.scoring import reference, oracle, score, predict, seed, curve_skill

columns = ['parts', 'hidden', 'bits', 'probes_needed', 'ambiguity', 'curve(out)', 'baseline(out)', 'baseline(late)', 'baseline(big)']


@lru_cache(maxsize=None)
def difficulty(w, truth=0):
    # Absent measures stay unavailable in correlations. This search is expensive; invalidate on world, implementation, or config changes.
    # Only the settings that change the numbers enter the key, so switching model keeps the cache.
    files = {Path(w.__file__),
             *(ROOT / 'simbench' / f'{name}.py' for name in ['core', 'scoring', 'difficulty'])}
    files.update(Path(inspect.getsourcefile(f)) for f in vars(w).values()
                 if inspect.isfunction(f) and f.__module__.startswith(('worlds.', 'simbench.')))
    files = sorted(files)
    settings = json.dumps({k: config()[k] for k in ['replicates', 'budgets']}).encode()
    digest = hashlib.sha256(w.__name__.encode() + settings + b''.join(p.read_bytes() for p in files)).hexdigest()
    cache = STORE.parent / 'cache' / f'{digest}-t{truth}.json'
    if cache.exists():
        return json.loads(cache.read_text())
    ref = reference(w, max(config()['budgets']), truth)
    bits = 0.
    for values in w.HIDDEN.values():
        size = (values[1] - values[0] + 1 if len(values) == 2 and all(type(v) is int for v in values)
                else float('inf') if len(values) == 2 and all(isinstance(v, (float, int)) for v in values) else len(values))
        bits += math.log2(size)
    needed = 13
    for n in [0, 1, 2, 3, 4, 6, 8, 12]:
        result = score(w, oracle(w, ref[-1][:n]), ref)
        if result['overall'] is not None and result['overall'] >= .9:
            needed = n
            break
    candidates = oracle(w, ref[-1], candidates_only=True)
    predictions = np.array([predict(w, h, seed(w, 100000), 32) for h in candidates])
    held = np.array([group(w, q) in ('outside', 'late', 'big') for q in w.QUESTIONS])
    # Each held-out question has equal weight, including the shorter late questions.
    uncertainty = np.std(predictions, axis=0) / ref[1]
    ambiguity = float(np.nanmean(uncertainty, axis=(1, 2))[held].mean())
    row = dict(zip(columns, [getattr(w, 'PARTS', None), getattr(w, 'HIDDEN_PARTS', None), bits,
                             needed, ambiguity, curve_skill(w, ref, truth),
                             result['outside_baseline'], result['late_baseline'], result['big_baseline']]))
    row.update(family=getattr(w, 'FAMILY', None), dials=getattr(w, 'DIALS', {}))
    cache.parent.mkdir(parents=True, exist_ok=True)
    temporary = cache.with_suffix(f'.{os.getpid()}.tmp')
    temporary.write_text(json.dumps(row))
    temporary.replace(cache)
    return row


def ranks(values):
    values = np.asarray(values)
    return np.array([(np.sum(values < v) + (np.sum(values == v) - 1) / 2) for v in values])


def correlations(rows):
    print('Spearman correlations within model and budget (only available measures):', flush=True)
    available = set(names())
    for model, budget in sorted({(s.get('model'), s['budget']) for s in rows}, key=str):
        selected = [s for s in rows if (s.get('model'), s['budget']) == (model, budget)
                    and s['world'] in available
                    and getattr(world(s['world']), 'FAMILY', None) not in ('labour', 'health')]
        metrics = [difficulty(world(s['world']), s.get('truth', 0)) for s in selected]
        measures = columns + sorted({k for d in metrics for k in d.get('dials', {})})
        for column in measures:
            outputs = []
            for target in ['overall', 'outside', 'late', 'big']:
                pairs = [(d.get(column, d.get('dials', {}).get(column)), s.get(target))
                         for s, d in zip(selected, metrics)]
                pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
                rho = None
                if len(pairs) >= 2:
                    x, y = map(ranks, zip(*pairs))
                    if x.std() and y.std():
                        rho = float(np.corrcoef(x, y)[0, 1])
                if pairs:
                    outputs.append(f'{target}={rho:.3f}(n={len(pairs)})' if rho is not None
                                   else f'{target}=n/a(n={len(pairs)})')
            if outputs:
                print(f'{model} b={budget} {column}: ' + ' '.join(outputs), flush=True)
