"""One self-contained HTML page per world: the hidden microstate beside what the agent sees.

    uv run python -m simbench.viz WORLD [WORLD ...]   ->  ~/.local/share/simbench/viz/WORLD.html

trace_habitat and trace_states copy simbench.habitat.simulate and simbench.states.simulate
(skip=None) step for step, drawing random numbers in the same order, but keep every
individual's state at every tick. Each build asserts that their aggregates equal the
world's own run() output exactly, so any drift in the simulators is caught.
"""
import os
for _var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '1')
import argparse
import json
import multiprocessing
import time
from pathlib import Path
import numpy as np
from simbench.core import config, group, inside, prompt, qcontrols, qtimes, world
from simbench.scoring import ensemble, seed
from simbench.states import moves, network

OUT = Path.home() / '.local/share/simbench/viz'
END, RUNS, CORES, SCAN_POINTS = 72, 32, 4, 61
W = None  # the world being built; forked pool workers inherit it


def trace_habitat(w, c, h, seed_value):
    rng = np.random.default_rng(seed_value)
    types, n = w.TYPE_COUNT, 240
    u, v = np.where(np.triu(rng.random((n, n)) < c['contacts'] / (n - 1), 1))
    dst, src = np.r_[u, v], np.r_[v, u]
    state = np.where(rng.random(n) < c['c1'], rng.integers(1, types + 1, n), 0)
    conditions = 2 if 'coupling' in h else 1
    env = np.full(conditions, .6)
    prefs = np.array([h[f'preferred{i}'] for i in range(types)])
    widths = np.array([h[f'tolerance{i}'] for i in range(types)])
    effects = np.array([h[f'effect{i}'] for i in range(types)])
    deaths = np.array([h[f'death{i}'] for i in range(types)])
    sites, levels = [], []
    for t in range(END + 1):
        shares = np.bincount(state, minlength=types + 1)[1:] / n
        sites.append(state.copy())
        levels.append([*shares, *env])
        if t == END:
            break
        suit = np.exp(-.5 * ((env[0] - prefs) / widths) ** 2)
        if conditions == 2:
            suit *= np.exp(-.5 * ((env[1] - np.array([h[f"preferred_b{i}"] for i in range(types)])) / widths) ** 2)
        rates = np.array([np.bincount(dst, weights=(state[src] == i + 1), minlength=n)
                          for i in range(types)]).T * (.65 * suit)
        total = rates.sum(axis=1)
        draw = rng.random(n) * total
        born = 1 + (draw[:, None] > np.cumsum(rates, axis=1)).sum(axis=1)
        occupy = (state == 0) & (rng.random(n) < -np.expm1(-total))
        died = (state > 0) & (rng.random(n) < -np.expm1(-deaths[np.maximum(state - 1, 0)]))
        state = np.where(occupy, born, np.where(died, 0, state))
        feedback = float(effects @ shares)
        target = np.array([c['c0'] + feedback])
        if conditions == 2:
            target = np.array([c['c0'] + feedback + h['coupling'] * (env[1] - env[0]),
                               .6 + sum(h[f'effect_b{i}'] * shares[i] for i in range(types)) + h['coupling'] * (env[0] - env[1])])
        env += (target - env) * -np.expm1(-1 / h['inertia'])
    return (u, v), np.array(sites), np.array(levels, dtype=float)


def trace_states(w, c, h, seed_value):
    rng = np.random.default_rng(seed_value)
    n = int(c['population'])
    u, v = network(n, c['contacts'], rng)
    ends, near = np.r_[u, v], np.r_[v, u]
    degree = np.maximum(np.bincount(ends, minlength=n), 1)
    state = (rng.random(n) < c['c2']).astype(int)
    transitions = moves(h)
    count = 1 + max(max(a, b) for a, b, *_ in transitions)
    people, levels = [], []
    for t in range(END + 1):
        people.append(state.copy())
        levels.append([float(np.mean(state == s)) for s in range(count)])
        if t == END:
            break
        shares = np.array([np.bincount(ends, weights=state[near] == s, minlength=n) / degree
                           for s in range(count)])
        rates = []
        for j, (a, b, base, driver, sign, contact) in enumerate(transitions):
            rate = np.full(n, base * (c['c3'] if j == 0 else 1.))
            if driver is not None:
                rate *= 4. ** (sign * shares[driver])
            if contact:
                rate *= shares[b]
            rate *= state == a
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
    return (u, v), np.array(people), np.array(levels, dtype=float)


def job(task):
    """Trace one run; with verify, assert its aggregates equal the world's own run() exactly."""
    c, s, verify, keep = task
    h = W.TRUTHS[0]
    edges, states, levels = (trace_habitat if W.FAMILY == 'habitat' else trace_states)(W, c, h, s)
    if verify:
        for out, times in [(W.run(c, h, s), W.TIMES), (W.run(c, h, s, times=W.LATE_TIMES), W.LATE_TIMES)]:
            mine = {f'm{j}': [float(levels[t, q]) for t in times] for j, q in enumerate(W.MEASURED)}
            assert out == mine, f'trace differs from {W.__name__}.run for controls={c} seed={s}'
    return ((edges, states) if keep else None), levels


def quantities(w):
    h = w.TRUTHS[0]
    if w.FAMILY == 'habitat':
        names = [f'type {i} share' for i in range(w.TYPE_COUNT)]
        names += [f'condition {j}' for j in range(2 if 'coupling' in h else 1)]
    else:
        names = [f'state {s} share' for s in range(1 + max(max(a, b) for a, b, *_ in moves(h)))]
    label = {q: f'm{j}' for j, q in enumerate(w.MEASURED)}
    return [dict(name=x, m=label.get(i), share=x.endswith('share')) for i, x in enumerate(names)]


def summary(w):
    """Two or three plain sentences restating the module docstring's mechanism."""
    h = w.TRUTHS[0]
    if w.FAMILY == 'habitat':
        two, types = 'coupling' in h, range(w.TYPE_COUNT)
        up = ', '.join(f'type {i}' for i in types if h[f'effect{i}'] > 0) or 'none'
        down = ', '.join(f'type {i}' for i in types if h[f'effect{i}'] < 0) or 'none'
        second = (f'; a second condition (fixed inflow 0.6{f", exchanging with condition 0 at rate {h["coupling"]:g}" if h["coupling"] else ""})'
                  ' also steers colonisation') if two else ''
        return (f'240 sites on a random contact network are each empty or held by one of {w.TYPE_COUNT} types; an empty site '
                f'is colonised from its occupied neighbours, fastest when the shared condition{"s are" if two else " is"} near that '
                f'type\'s preferred level, and occupied sites die at a fixed rate. Occupied sites push condition 0 up ({up}) or '
                f'down ({down}) while c0 sets its inflow{second}. So the population and its own environment feed back on each '
                'other: the mix can hold steady over a range of c0 and then tip.')
    ms = moves(h)
    driven = sum(m[3] is not None for m in ms)
    return (f'People on a random contact network each sit in one of {1 + max(max(a, b) for a, b, *_ in ms)} states; everyone '
            'starts in state 0 except a share c2, who start in state 1. Each tick a person may take one of '
            f'{len(ms)} hidden moves ({", ".join(f"{a}→{b}" for a, b, *_ in ms)}), and {driven} of those rates are scaled up '
            'or down by the share of that person\'s contacts in a given state. c3 multiplies the rate of move 0→1'
            + (', which also needs contacts already in state 1, so it spreads by contact.' if ms[0][5] else '.'))


def layout(n, u, v, seed_value, steps=300):
    """Fruchterman-Reingold with mild gravity, scaled into a 0..1000 square."""
    rng = np.random.default_rng(seed_value)
    p, k, heat = rng.random((n, 2)) - .5, 1 / np.sqrt(n), .08
    for _ in range(steps):
        d = p[:, None] - p[None]
        force = (d * (k * k / np.maximum((d ** 2).sum(-1), 1e-6))[..., None]).sum(1)
        e = p[u] - p[v]
        pull = e * (np.sqrt((e ** 2).sum(1)) / k)[:, None]
        np.add.at(force, u, -pull)
        np.add.at(force, v, pull)
        force -= 2 * p
        size = np.sqrt((force ** 2).sum(1)) + 1e-12
        p += force / size[:, None] * np.minimum(size, heat)[:, None]
        heat *= .985
    p -= (p.min(0) + p.max(0)) / 2
    return np.rint(500 + p / np.abs(p).max() * 500).astype(int)


def build(name):
    global W
    W = w = world(name)
    h, cfg = w.TRUTHS[0], config()
    rounded = lambda a, d=4: np.round(a, d).tolist()
    centre = {k: int(round(sum(s['probe']) / 2)) if s['type'] == 'int' else sum(s['probe']) / 2
              for k, s in w.CONTROLS.items()}
    groups = [group(w, q) for q in w.QUESTIONS]
    presets = [('Centre of probe range', centre, None)]
    for g in ['outside', 'late']:
        i = groups.index(g)
        presets.append((f'{g.title()} question q{i}', dict(qcontrols(w.QUESTIONS[i])), i))
    tip = getattr(w, 'SCAN', None) or getattr(w, 'THRESHOLD_SCAN', None)
    key = (tip or {}).get('control', 'c0' if w.FAMILY == 'habitat' else 'c3')
    if tip:
        x = round(tip['tipping'] + (w.CONTROLS[key]['test'][1] - tip['tipping']) / 3, 3)
        presets.append((f'Beyond the tipping point ({key} = {x:g})', {**centre, key: x}, None))
    xs = np.linspace(*w.CONTROLS[key]['test'], SCAN_POINTS)
    tasks = [(c, seed(w, 900000 + 1000 * p) + i, True, i == 0) for p, (_, c, _) in enumerate(presets) for i in range(RUNS)]
    tasks += [({**centre, key: float(x)}, seed(w, 950000) + i, i == 0, False) for x in xs for i in range(RUNS)]
    with multiprocessing.get_context('fork').Pool(CORES) as pool:
        results = pool.map(job, tasks, chunksize=8)
    out = []
    for p, (label, c, qi) in enumerate(presets):
        chunk = results[p * RUNS:(p + 1) * RUNS]
        (u, v), states = chunk[0][0]
        levels = np.array([r[1] for r in chunk])
        if inside(w, c):
            probe = ensemble(w, c, h, seed(w, 990000 + p), cfg['replicates'])
        else:
            k = next(k for k, s in w.CONTROLS.items() if not s['probe'][0] <= c[k] <= s['probe'][1])
            probe = {'error': f'{k} outside probe range {w.CONTROLS[k]["probe"]}'}
        out.append(dict(label=label, controls=c, question=qi, n=len(states[0]),
                        edges=np.c_[u, v].ravel().tolist(), pos=layout(len(states[0]), u, v, p).ravel().tolist(),
                        sites=[''.join(map(str, row)) for row in states], single=rounded(levels[0].T),
                        mean=rounded(levels.mean(0).T), sd=rounded(levels.std(0).T),
                        command=f"probe '{json.dumps(c)}'", probe=json.dumps(probe)))
    final = np.array([r[1][-1] for r in results[len(presets) * RUNS:]]).reshape(SCAN_POINTS, RUNS, -1)
    gauges = []
    if w.FAMILY == 'habitat':
        gauges = [[dict(pref=h[f'preferred{b}{i}'], tol=h[f'tolerance{i}'], effect=h[f'effect{b}{i}'])
                   for i in range(w.TYPE_COUNT)] for b in ['', '_b'][:2 if 'coupling' in h else 1]]
    data = dict(name=name, family=w.FAMILY, dials=w.DIALS, summary=summary(w), notes=(w.__doc__ or '').strip(),
                prompt=prompt(w, max(cfg['budgets']), cfg['timeout']), budget=max(cfg['budgets']),
                replicates=cfg['replicates'], controls=w.CONTROLS, times=w.TIMES, late=w.LATE_TIMES, end=END,
                runs=RUNS, quantities=quantities(w), empty=w.FAMILY == 'habitat', presets=out,
                questions=[dict(controls=qcontrols(q), times=qtimes(w, q), group=g) for q, g in zip(w.QUESTIONS, groups)],
                scan=dict(control=key, x=rounded(xs), mean=rounded(final.mean(1).T), sd=rounded(final.std(1).T),
                          tipping=tip and tip['tipping']),
                gauges=gauges, env=dict(inertia=h.get('inertia'), coupling=h.get('coupling')),
                moves=moves(h) if w.FAMILY == 'states' else [])
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f'{name}.html'
    path.write_text(PAGE.replace('__TITLE__', f'{name} world viewer')
                    .replace('__DATA__', json.dumps(data, separators=(',', ':')).replace('</', '<\\/')))
    return path, len(presets) * RUNS + SCAN_POINTS


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('world', nargs='*')
    parser.add_argument('--run', nargs='+', default=[], help='saved run(s) -> viz/runs/RUN.html (see simbench.vizrun)')
    parser.add_argument('--compare', nargs='+', default=[], metavar='WORLD', help='every saved run of WORLD -> viz/compare/WORLD.html')
    args = parser.parse_args()
    if not (args.world or args.run or args.compare):
        parser.error('give a world, --run RUN or --compare WORLD')
    if args.run or args.compare:
        from simbench import vizrun
    for name in args.world:
        start = time.time()
        path, checked = build(name)
        print(f'{path}  {time.time() - start:.1f}s  ({checked} runs: trace == run() exactly)', flush=True)
    for make, names in [('run_page', args.run), ('compare_page', args.compare)]:
        for name in names:
            start = time.time()
            path = getattr(vizrun, make)(name)
            print(f'{path}  {time.time() - start:.1f}s  (rescored == score.json, shown errors == scorer)', flush=True)


STYLE = r''':root{color-scheme:light;--page:#f9f9f7;--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;--axis:#c3c2b7;--border:rgba(11,11,11,.1);--wash:#eeede8;--probe:#e3e2db;--empty:#cfcec7;--edge:rgba(11,11,11,.15);
--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s4:#eda100;--s5:#e87ba4;--s6:#008300;--s7:#6250d6;--s8:#e34948}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--page:#0d0d0d;--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--muted:#898781;--grid:#2c2c2a;--axis:#383835;--border:rgba(255,255,255,.1);--wash:#252524;--probe:#30302e;--empty:#4b4b48;--edge:rgba(255,255,255,.13);
--s1:#3987e5;--s2:#d95926;--s3:#199e70;--s4:#c98500;--s5:#d55181;--s6:#008300;--s7:#9085e9;--s8:#e66767}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1240px;margin:0 auto;padding:20px 20px 64px}
h1{font-size:22px;margin:0}h2{font-size:17px;margin:0 0 4px}h3{font-size:14px;margin:20px 0 4px}
section{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px 20px;margin:14px 0}
.lede,.note{color:var(--ink2);margin:0 0 12px;max-width:85ch}.note{font-size:12.5px;margin:8px 0 0}
.tag{font-size:11px;font-weight:600;letter-spacing:.03em;text-transform:uppercase;border:1px solid var(--axis);border-radius:999px;padding:1px 8px;color:var(--ink2);margin-left:8px;vertical-align:2px;white-space:nowrap}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--page);border:1px solid var(--border);border-radius:8px;padding:10px 12px;margin:0}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--page);border:1px solid var(--border);border-radius:4px;padding:0 4px}
details{margin-top:10px}summary{cursor:pointer;color:var(--ink2);font-size:13px}
.meta{color:var(--ink2);margin-top:2px}.meta b{color:var(--ink);font-weight:600}
.bar{position:sticky;top:6px;z-index:5;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;box-shadow:0 2px 10px rgba(0,0,0,.08)}
button{font:inherit;font-size:13px;color:var(--ink);background:var(--page);border:1px solid var(--axis);border-radius:6px;padding:4px 10px;cursor:pointer}
button[aria-pressed=true]{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.seg{display:flex;flex-wrap:wrap;gap:6px}
#timeline{flex:1 1 360px;min-width:260px;height:46px;cursor:pointer;touch-action:none;outline-offset:2px}
#tick{font-variant-numeric:tabular-nums;min-width:58px;font-weight:600}
#pdesc{flex-basis:100%;font-size:12.5px;color:var(--ink2)}
.banner{margin:0 0 12px;padding:8px 12px;border-radius:8px;border-left:4px solid var(--axis);background:var(--page);font-size:13px;min-height:2.6em}
.banner.unobs{background:var(--wash);border-left-color:var(--ink)}
.micro{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(280px,1fr);gap:22px;align-items:start}
.probebox{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:6px 22px;margin-top:16px}.probebox h3{grid-column:1/-1;margin:0}
@media (max-width:920px){.micro,.probebox{grid-template-columns:1fr}}
canvas{width:100%;max-width:640px;aspect-ratio:1;display:block}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--ink2);margin:6px 0}
.legend span{display:inline-flex;align-items:center;gap:5px}
.sw{flex:none;overflow:visible}
.side .h{font-weight:600;font-size:13px;margin:4px 0 6px;display:flex;align-items:center;gap:6px}
.srow{display:grid;grid-template-columns:16px 60px 64px 1fr 74px;white-space:nowrap;gap:6px;align-items:center;font-size:12.5px;margin:3px 0}
.srow .sm{color:var(--muted)}.srow .sval{text-align:right;font-variant-numeric:tabular-nums}
.track{height:8px;background:var(--wash);border-radius:4px;overflow:hidden}.fill{height:100%;border-radius:4px}
.gauge{margin-top:14px}.mv{font-size:12.5px;display:flex;align-items:center;gap:4px;margin:3px 0;color:var(--ink2)}
.panels{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px 18px}
.ptitle{font-size:12.5px;display:flex;gap:6px;align-items:center;min-height:20px}
.strip{margin:6px 0 10px}.strip .ptitle b{font-weight:600}
.chart{display:block;overflow:visible;max-width:100%}
.chart .grid{stroke:var(--grid)}.chart .axis{stroke:var(--axis)}
.chart text{fill:var(--muted);font-size:11px;font-variant-numeric:tabular-nums}.chart text.lab{fill:var(--ink2)}
.chart .unobs{fill:var(--wash)}.chart .probe{fill:var(--probe)}
.chart .late{stroke:var(--s7);opacity:.75}.chart .ln{fill:none;stroke-linejoin:round;stroke-linecap:round}
.chart .ring{fill:var(--surface);stroke-width:2}.chart .dot{fill:var(--ink);stroke:var(--surface);stroke-width:1.5}
.chart .whisk{stroke:var(--ink);stroke-width:1.2}.chart .cursor{stroke:var(--ink);opacity:.5}
.chart .hair{stroke:var(--ink2)}.chart .mk{stroke:var(--surface);stroke-width:1.5}
.chart .tipping{stroke:var(--ink2);stroke-dasharray:4 3}.chart .handle{fill:var(--ink);stroke:var(--surface);stroke-width:2}
table{border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums;margin-top:6px}
th,td{padding:3px 10px;border-bottom:1px solid var(--grid);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}
.scroll{overflow-x:auto}
#tip{position:fixed;z-index:10;pointer-events:none;display:none;background:var(--surface);color:var(--ink);border:1px solid var(--border);border-radius:8px;padding:6px 10px;font-size:12.5px;box-shadow:0 4px 14px rgba(0,0,0,.15);max-width:320px}
#tip span{color:var(--ink2)}
'''

KIT = r'''const $ = s => document.querySelector(s), NS = 'http://www.w3.org/2000/svg';
const GROUPS = ['inside', 'outside', 'late', 'big'];
const GCOL = {inside: 'var(--ink2)', outside: 'var(--s8)', late: 'var(--s7)', big: 'var(--s2)'};
const GSHAPE = {inside: 0, outside: 3, late: 2, big: 1};
const SHAPES = [null, [[-.85,-.85],[.85,-.85],[.85,.85],[-.85,.85]], [[0,-1.2],[1.1,.8],[-1.1,.8]],
  [[0,-1.25],[1.25,0],[0,1.25],[-1.25,0]], [[0,1.2],[1.1,-.8],[-1.1,-.8]],
  [[-.4,-1.1],[.4,-1.1],[.4,-.4],[1.1,-.4],[1.1,.4],[.4,.4],[.4,1.1],[-.4,1.1],[-.4,.4],[-1.1,.4],[-1.1,-.4],[-.4,-.4]]];
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const col = i => `var(--s${i + 1})`;
const fmt = v => (+v).toFixed(Math.abs(v) >= 10 ? 1 : 3);
const tf = t => Math.abs(t) < 1e-9 ? '0' : String(+t.toPrecision(3));

function el(tag, a, parent, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in a) e.setAttribute(k, a[k]);
  if (text != null) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
function div(cls, parent, text, tag) {
  const e = document.createElement(tag || 'div');
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
function shape(k, x, y, r, style, parent) {
  if (!SHAPES[k]) return el('circle', {cx: x, cy: y, r, style}, parent);
  return el('path', {d: 'M' + SHAPES[k].map(([a, b]) => `${(x + a * r).toFixed(1)},${(y + b * r).toFixed(1)}`).join('L') + 'Z', style}, parent);
}
function swatch(k, color, parent) { const s = el('svg', {width: 14, height: 14, class: 'sw'}, parent); shape(k, 7, 7, 5, `fill:${color}`, s); return s; }
function lineKey(style, parent, w) { const s = el('svg', {width: w || 22, height: 10, class: 'sw'}, parent); el('line', {x1: 1, x2: (w || 22) - 1, y1: 5, y2: 5, style}, s); return s; }
function legend(box, items) {
  box.replaceChildren();
  for (const [draw, text] of items) { const s = div('', box, null, 'span'); draw(s); s.append(text); }
}
function ticks(lo, hi, n) {
  if (!(hi - lo > 1e-9)) hi = lo + 1;
  const raw = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(raw)), e = raw / mag;
  const step = mag * (e < 1.5 ? 1 : e < 3 ? 2 : e < 7 ? 5 : 10), out = [];
  for (let v = Math.floor(lo / step + 1e-9) * step; v <= Math.ceil(hi / step - 1e-9) * step + step / 2; v += step) out.push(+v.toFixed(10));
  return out;
}
function frame(parent, w, h, xd, yt, xt) {
  const m = {l: 12 + 6.4 * Math.max(...yt.map(t => tf(t).length)), r: 12, t: 10, b: 22}, yd = [yt[0], yt[yt.length - 1]];
  const svg = el('svg', {width: w, height: h, class: 'chart'}, parent), back = el('g', {}, svg);
  const X = v => m.l + (v - xd[0]) / (xd[1] - xd[0]) * (w - m.l - m.r);
  const Y = v => m.t + (yd[1] - Math.max(yd[0], Math.min(yd[1], v))) / (yd[1] - yd[0]) * (h - m.t - m.b);
  for (const t of yt) { el('line', {x1: m.l, x2: w - m.r, y1: Y(t), y2: Y(t), class: 'grid'}, svg); el('text', {x: m.l - 6, y: Y(t) + 3.5, 'text-anchor': 'end'}, svg, tf(t)); }
  el('line', {x1: m.l, x2: w - m.r, y1: h - m.b, y2: h - m.b, class: 'axis'}, svg);
  for (const t of xt) el('text', {x: X(t), y: h - 6, 'text-anchor': 'middle'}, svg, tf(t));
  return {svg, back, X, Y, m, w, h, top: m.t, bot: h - m.b};
}
const pts = (xs, ys, f) => xs.map((x, i) => `${f.X(x).toFixed(1)},${f.Y(ys[i]).toFixed(1)}`);
const path = (xs, ys, f) => 'M' + pts(xs, ys, f).join('L');
const band = (xs, m, s, f) => 'M' + pts(xs, m.map((v, i) => v + s[i]), f).join('L') + 'L' + pts(xs, m.map((v, i) => v - s[i]), f).reverse().join('L') + 'Z';
const tip = $('#tip');
function showTip(ev, rows) {
  tip.replaceChildren();
  for (const [strong, rest] of rows) { const d = div('', tip); if (strong) { div('', d, strong, 'b'); d.append(' '); } div('', d, rest, 'span'); }
  tip.style.display = 'block';
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(ev.clientX + 14, innerWidth - r.width - 8) + 'px';
  tip.style.top = (ev.clientY + 14 + r.height > innerHeight ? ev.clientY - r.height - 10 : ev.clientY + 14) + 'px';
}
const hideTip = () => { tip.style.display = 'none'; };
function hover(f, xs, rows) {
  const hair = el('line', {y1: f.top, y2: f.bot, class: 'hair', visibility: 'hidden'}, f.svg);
  const hit = el('rect', {x: f.m.l, y: f.top, width: f.w - f.m.l - f.m.r, height: f.bot - f.top, fill: 'transparent'}, f.svg);
  hit.addEventListener('pointermove', ev => {
    const px = ev.clientX - f.svg.getBoundingClientRect().left;
    let i = 0;
    for (let k = 1; k < xs.length; k++) if (Math.abs(f.X(xs[k]) - px) < Math.abs(f.X(xs[i]) - px)) i = k;
    for (const a of ['x1', 'x2']) hair.setAttribute(a, f.X(xs[i]));
    hair.setAttribute('visibility', 'visible');
    showTip(ev, rows(i));
  });
  hit.addEventListener('pointerleave', () => { hair.setAttribute('visibility', 'hidden'); hideTip(); });
}
'''

PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
''' + STYLE + r'''</style></head>
<body><main>
<header><h1 id="name"></h1><div class="meta" id="meta"></div></header>
<section><h2>What is really going on<span class="tag">hidden from the agent</span></h2>
<p class="lede" id="summary"></p><p class="note" id="measured"></p>
<details><summary>Full hidden notes (the world file's module docstring)</summary><pre id="notes"></pre></details></section>
<section><h2>What the agent is told<span class="tag">verbatim</span></h2>
<p class="lede" id="toldnote"></p><pre id="prompt"></pre></section>
<div id="runs">
<div class="bar"><div class="seg" id="presets" role="group" aria-label="Run setting"></div>
<button id="play" type="button">Play</button><span id="tick"></span>
<svg id="timeline" role="slider" tabindex="0" aria-label="Tick" aria-valuemin="0" aria-valuemax="72"></svg>
<div id="pdesc"></div></div>
<section><h2>One run, up close<span class="tag">hidden from the agent</span></h2>
<p class="lede" id="microlede"></p><div class="banner" id="banner" aria-live="polite"></div>
<div class="micro"><div><canvas id="net" aria-label="Contact network, nodes coloured by state"></canvas><div class="legend" id="netlegend"></div><p class="note" id="bignote"></p></div>
<div class="side" id="side"></div></div></section>
<section><h2>What the agent sees instead</h2>
<p class="lede">Every quantity in the simulation for the selected setting, ticks 0 to 72. The agent can only ever obtain the measured ones, as means and spreads over a few fresh runs, at ticks 0, 2, 4 and 8.</p>
<div class="legend" id="agglegend"></div>
<div class="panels" id="panels"></div>
<div class="probebox"><h3>One probe, as the agent receives it</h3><div><pre id="probecmd"></pre><pre id="probeout" style="margin-top:6px"></pre></div><p class="note" id="probenote" style="margin:0"></p></div>
<details><summary>Table: 32-run mean ± sd at the probe and late times</summary><div class="scroll" id="aggtable"></div></details></section>
</div>
<section><h2>Where the questions sit</h2>
<p class="lede">Each control's probe range (shaded) inside its wider test range, with every question's setting. The agent can probe only inside the shaded band; outside questions push one control past it, late questions stay inside it but ask about ticks 24 and 72.</p>
<div class="legend" id="qlegend"></div><div id="strips"></div>
<h3 id="scantitle"></h3><p class="note" id="scannote" style="margin:0 0 8px"></p><div class="panels" id="scan"></div>
<details><summary>Table: all questions</summary><div class="scroll" id="qtable"></div></details></section>
</main><div id="tip" role="tooltip"></div>
<script type="application/json" id="data">__DATA__</script>
<script>
'use strict';
const D = JSON.parse(document.getElementById('data').textContent);
''' + KIT + r'''
const Q = D.quantities, END = D.end, TT = Array.from({length: END + 1}, (_, t) => t);
let P = 0, T = 0, timer = null, cursors = [], net = null, bars = [], handle = null, gaugeMarks = [];
const digit = c => String(D.empty ? c + 1 : c);              // category index -> site character
const catOf = ch => D.empty ? +ch - 1 : +ch;                  // site character -> category (-1 empty)
const label = q => q.m ? `${q.m} (${q.name})` : `${q.name}: not measured`;
const cats = Q.map((q, i) => i).filter(i => Q[i].share);
const qkey = (i, parent) => lineKey(`stroke:${col(i)};stroke-width:2;${Q[i].m ? '' : 'stroke-dasharray:4 3'}`, parent);
function phase(t) {
  if (D.times.includes(t)) return 'probe time';
  return t < D.times[D.times.length - 1] ? 'between probe times, never reported' : 'after tick 8, never observed';
}

function yAxis(q, ...series) {   // series: [values, spreads]; shares always start at 0
  let lo = Infinity, hi = -Infinity;
  for (const [v, s] of series) v.forEach((x, k) => { lo = Math.min(lo, x - (s ? s[k] : 0)); hi = Math.max(hi, x + (s ? s[k] : 0)); });
  return q.share ? ticks(0, Math.min(1, hi), 4) : ticks(lo, hi, 4);
}

function header() {
  $('#name').textContent = D.name;
  const meta = $('#meta');
  div('', meta, 'family ', 'span'); div('', meta, D.family, 'b');
  for (const [k, v] of Object.entries(D.dials)) { meta.append(' · ' + k + ' '); div('', meta, v == null ? 'none' : String(v), 'b'); }
  $('#summary').textContent = D.summary;
  const un = Q.filter(q => !q.m).map(q => q.name);
  let text = 'Measured: ' + Q.filter(q => q.m).map(q => `${q.m} = ${q.name}`).join(', ') + '. Not measured: ' + (un.join(', ') || 'nothing') + '.';
  if (!D.empty && un.length === 1) text += ` (${un[0]} still equals 1 minus the measured shares.)`;
  if (D.empty) text += ' Empty sites are not a separate measurement.';
  $('#measured').textContent = text + ' The agent sees only the labels m0, m1, …, never these meanings.';
  $('#notes').textContent = D.notes;
  $('#prompt').textContent = D.prompt;
  const told = $('#toldnote'); told.append('This is what ');
  div('', told, `simbench task ${D.name} --budget ${D.budget}`, 'code');
  told.append(' prints (the pilot budget), minus the questions JSON that follows it; those questions are plotted under “Where the questions sit”.');
  const big = D.questions.map((q, i) => [q, i]).filter(([q]) => q.group === 'big');
  if (big.length) $('#bignote').textContent = `Questions ${big.map(([, i]) => 'q' + i).join(', ')} (the “big” group) ask about a population of ${[...new Set(big.map(([q]) => q.controls.population))].join(', ')}, beyond the probe range ${JSON.stringify(D.controls.population.probe)}, at ticks 0–8. Those networks are not drawn here.`;
  $('#microlede').textContent = D.empty
    ? `Every site of one run (seed fixed) at the selected setting: ${D.presets[0].n} sites, coloured and shaped by occupant type; empty sites are small grey dots. Ringed sites changed at this tick. The agent never sees any of this.`
    : 'Every person of one run (seed fixed) at the selected setting, coloured and shaped by state. Ringed people changed state at this tick. The agent never sees any of this.';
  const pb = $('#presets');
  D.presets.forEach((pr, i) => { const b = div('', pb, pr.label, 'button'); b.type = 'button'; b.onclick = () => { P = i; renderAll(); }; });
  legend($('#agglegend'), [
    [s => lineKey('stroke:var(--ink2);stroke-width:2', s), `${D.runs}-run mean (solid: measured, dashed: not measured)`],
    [s => lineKey('stroke:var(--ink2);stroke-width:8;opacity:.18', s), '±1 sd across those runs'],
    [s => lineKey('stroke:var(--ink2);stroke-width:1;opacity:.7', s), 'the single run drawn above'],
    [s => { const g = el('svg', {width: 12, height: 12, class: 'sw chart'}, s); el('circle', {cx: 6, cy: 6, r: 3.5, class: 'dot'}, g); }, `example probe: ${D.replicates}-run mean ± sd at ticks ${D.times.join(', ')}`],
    [s => { const g = el('svg', {width: 14, height: 14, class: 'sw chart'}, s); el('circle', {cx: 7, cy: 7, r: 4.5, class: 'ring', style: 'stroke:var(--ink2)'}, g); }, 'asked by the question (scored against the mean)'],
    [s => lineKey('stroke:var(--wash);stroke-width:10', s, 16), 'after tick 8: never observed'],
    [s => lineKey('stroke:var(--s7);stroke-width:1.5', s, 10), `late question ticks ${D.late.join(', ')}`]]);
  legend($('#qlegend'), GROUPS.filter(g => D.questions.some(q => q.group === g)).map(g => [s => swatch(GSHAPE[g], GCOL[g], s), g])
    .concat([[s => lineKey('stroke:var(--probe);stroke-width:10', s, 16), 'probe range'], [s => { const g = el('svg', {width: 12, height: 12, class: 'sw chart'}, s); el('path', {d: 'M6,2L10,10L2,10Z', style: 'fill:var(--ink)'}, g); }, 'selected run setting']]));
}

function renderTimeline() {
  const svg = $('#timeline'); svg.replaceChildren();
  const w = svg.getBoundingClientRect().width, X = t => 10 + t / END * (w - 20);
  svg.classList.add('chart');
  el('rect', {x: X(8), y: 16, width: X(END) - X(8), height: 12, rx: 2, class: 'unobs'}, svg);
  el('line', {x1: X(0), x2: X(END), y1: 22, y2: 22, class: 'axis', 'stroke-width': 2}, svg);
  el('line', {x1: X(0), x2: X(8), y1: 22, y2: 22, style: 'stroke:var(--ink2);stroke-width:4;stroke-linecap:round'}, svg);
  for (const t of D.late) el('line', {x1: X(t), x2: X(t), y1: 14, y2: 30, class: 'late', 'stroke-width': 2}, svg);
  for (const t of D.times) el('circle', {cx: X(t), cy: 22, r: 2.5, class: 'dot'}, svg);
  for (const t of [0, 8, 24, 48, 72]) el('text', {x: X(t), y: 43, 'text-anchor': 'middle'}, svg, t);
  if (X(8) - X(0) > 74) el('text', {x: X(4), y: 10, 'text-anchor': 'middle', class: 'lab'}, svg, 'probe window');
  el('text', {x: (X(8) + X(END)) / 2, y: 10, 'text-anchor': 'middle', class: 'lab'}, svg, `after tick 8: never observed, only asked about at ${D.late.join(' and ')}`);
  handle = [el('circle', {cy: 22, r: 7, class: 'handle'}, svg), X];
  const set = ev => setT(Math.round((ev.clientX - svg.getBoundingClientRect().left - 10) / (w - 20) * END));
  svg.onpointerdown = ev => { svg.setPointerCapture(ev.pointerId); stop(); set(ev); };
  svg.onpointermove = ev => { if (ev.buttons) set(ev); };
}
$('#timeline').addEventListener('keydown', ev => {
  const step = {ArrowLeft: -1, ArrowRight: 1, ArrowDown: -1, ArrowUp: 1, PageDown: -8, PageUp: 8}[ev.key];
  if (step != null || ev.key === 'Home' || ev.key === 'End') { ev.preventDefault(); stop(); setT(ev.key === 'Home' ? 0 : ev.key === 'End' ? END : T + step); }
});

function drawNet() {
  const cv = $('#net'), pr = D.presets[P], size = cv.clientWidth, dpr = devicePixelRatio || 1;
  if (!size) return;
  const key = [P, size, dpr, css('--edge')].join();
  if (!net || net.key !== key) {
    cv.width = cv.height = Math.round(size * dpr);
    const pad = 12, s = (size - 2 * pad) / 1000, px = [], py = [], deg = new Array(pr.n).fill(0);
    for (let i = 0; i < pr.n; i++) { px.push(pad + pr.pos[2 * i] * s); py.push(pad + pr.pos[2 * i + 1] * s); }
    const off = document.createElement('canvas'); off.width = off.height = cv.width;
    const g = off.getContext('2d'); g.scale(dpr, dpr);
    g.strokeStyle = css('--edge'); g.lineWidth = Math.min(1, 6 / Math.max(1, pr.edges.length / pr.n)) * .9;
    g.beginPath();
    for (let k = 0; k < pr.edges.length; k += 2) { const a = pr.edges[k], b = pr.edges[k + 1]; deg[a]++; deg[b]++; g.moveTo(px[a], py[a]); g.lineTo(px[b], py[b]); }
    g.stroke();
    net = {key, off, px, py, deg, r: Math.max(2.6, Math.min(5.5, size / Math.sqrt(pr.n) / 4.2))};
  }
  const g = cv.getContext('2d'), row = pr.sites[T], prev = pr.sites[Math.max(0, T - 1)], r = net.r;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.drawImage(net.off, 0, 0); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.lineWidth = 1.5; g.strokeStyle = css('--surface');
  for (const c of [-1, ...cats]) {
    g.fillStyle = c < 0 ? css('--empty') : css(`--s${c + 1}`); g.beginPath();
    for (let i = 0; i < pr.n; i++) {
      if (catOf(row[i]) !== c) continue;
      const k = c < 0 ? 0 : c, x = net.px[i], y = net.py[i], rr = c < 0 ? r * .55 : r;
      g.moveTo(x + (SHAPES[k] ? SHAPES[k][0][0] * rr : rr), y + (SHAPES[k] ? SHAPES[k][0][1] * rr : 0));
      if (SHAPES[k]) { for (const [a, b] of SHAPES[k]) g.lineTo(x + a * rr, y + b * rr); g.closePath(); } else g.arc(x, y, rr, 0, 2 * Math.PI);
    }
    if (c >= 0) g.stroke();
    g.fill();
  }
  g.strokeStyle = css('--ink'); g.lineWidth = 1; g.globalAlpha = .7; g.beginPath();
  for (let i = 0; i < pr.n; i++) if (row[i] !== prev[i]) { g.moveTo(net.px[i] + r + 2.5, net.py[i]); g.arc(net.px[i], net.py[i], r + 2.5, 0, 2 * Math.PI); }
  g.stroke(); g.globalAlpha = 1;
}
$('#net').addEventListener('pointermove', ev => {
  if (!net) return;
  const b = ev.currentTarget.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top, pr = D.presets[P];
  let best = -1, dist = 144;
  for (let i = 0; i < pr.n; i++) { const d = (net.px[i] - x) ** 2 + (net.py[i] - y) ** 2; if (d < dist) { dist = d; best = i; } }
  if (best < 0) return hideTip();
  const c = catOf(pr.sites[T][best]);
  showTip(ev, [[`${D.empty ? 'site' : 'person'} ${best}`, c < 0 ? 'empty' : Q[c].name.replace(' share', '')], ['', `${net.deg[best]} contacts`]]);
});
$('#net').addEventListener('pointerleave', hideTip);

function renderSide() {
  const side = $('#side'); side.replaceChildren();
  const head = div('h', side);
  legend($('#netlegend'), [...cats.map(c => [s => swatch(c, col(c), s), Q[c].name.replace(' share', '')]), ...(D.empty ? [[s => swatch(0, 'var(--empty)', s), 'empty']] : [])]);
  bars = [...cats, ...(D.empty ? [-1] : [])].map(c => {
    const row = div('srow', side);
    swatch(c < 0 ? 0 : c, c < 0 ? 'var(--empty)' : col(c), row);
    div('', row, c < 0 ? 'empty' : Q[c].name.replace(' share', ''));
    div('sm', row, c < 0 ? 'derived' : Q[c].m || 'not meas.');
    const fill = div('fill', div('track', row)); fill.style.background = c < 0 ? 'var(--empty)' : col(c);
    return {c, fill, val: div('sval', row), head};
  });
  gaugeMarks = [];
  D.gauges.forEach((types, j) => {
    const qi = cats.length + j, box = div('gauge', side), h = div('h', box);
    qkey(qi, h); h.append(label(Q[qi]));
    const w = box.clientWidth, top = 18, rowH = 14, height = top + types.length * rowH + 22;
    let lo = Infinity, hi = -Infinity;
    for (const t of types) { lo = Math.min(lo, t.pref - t.tol); hi = Math.max(hi, t.pref + t.tol); }
    for (const pr of D.presets) for (const v of pr.single[qi].concat(pr.mean[qi])) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    const xt = ticks(lo, hi, 5), X = v => 84 + (v - xt[0]) / (xt[xt.length - 1] - xt[0]) * (w - 96);
    const svg = el('svg', {width: w, height, class: 'chart'}, box), base = top + types.length * rowH;
    el('line', {x1: X(xt[0]), x2: X(xt[xt.length - 1]), y1: base, y2: base, class: 'axis'}, svg);
    for (const t of xt) el('text', {x: X(t), y: base + 14, 'text-anchor': 'middle'}, svg, tf(t));
    types.forEach((t, i) => {
      const y = top + i * rowH + 4, arrow = t.effect > 0 ? '↑' : t.effect < 0 ? '↓' : '·';
      el('text', {x: 0, y: y + 4, class: 'lab'}, svg, `type ${i} ${arrow}${Math.abs(t.effect).toFixed(2)}`);
      el('line', {x1: X(t.pref - t.tol), x2: X(t.pref + t.tol), y1: y, y2: y, class: 'ln', style: `stroke:${col(i)};stroke-width:5;opacity:.35`}, svg);
      shape(i, X(t.pref), y, 3.5, `fill:${col(i)}`, svg).classList.add('mk');
    });
    const mark = el('line', {y1: top - 6, y2: base, style: 'stroke:var(--ink);stroke-width:2'}, svg);
    const txt = el('text', {y: top - 8, 'text-anchor': 'middle', class: 'lab'}, svg);
    gaugeMarks.push([qi, X, mark, txt]);
  });
  if (D.gauges.length) div('note', side, `Each type colonises fastest while a condition sits inside its band (preferred level ± tolerance). Arrows: how hard each type's occupied share pushes that condition. Condition 0 relaxes toward c0 + Σ push × share (inflow c0 = ${tf(D.presets[P].controls.c0)}, time constant ${D.env.inertia}${D.gauges.length > 1 ? `; exchange with condition 1 at rate ${D.env.coupling}` : ''}).`, 'p');
  if (D.moves.length) {
    div('h', side, 'Hidden moves (hazard per tick)');
    D.moves.forEach(([a, b, rate, driver, sign, contact], j) => {
      const row = div('mv', side);
      swatch(a, col(a), row); row.append('→'); swatch(b, col(b), row);
      row.append(` ${+rate.toFixed(3)}${j === 0 ? ' × c3' : ''}${driver != null ? ` × 4^(${sign > 0 ? '+' : '−'}share of contacts in ${driver})` : ''}${contact ? ` × share of contacts in ${b}` : ''}`);
    });
  }
}
function updateSide() {
  const row = D.presets[P].sites[T], n = row.length, counts = {};
  for (const ch of row) counts[ch] = (counts[ch] || 0) + 1;
  for (const b of bars) {
    const k = counts[b.c < 0 ? '0' : digit(b.c)] || 0;
    b.fill.style.width = (100 * k / n) + '%'; b.val.textContent = `${(k / n).toFixed(3)} (${k})`;
  }
  if (bars.length) bars[0].head.textContent = `${D.empty ? 'Site' : 'State'} shares at tick ${T}`;
  for (const [qi, X, mark, txt] of gaugeMarks) {
    const v = D.presets[P].single[qi][T];
    for (const a of ['x1', 'x2']) mark.setAttribute(a, X(v));
    txt.setAttribute('x', X(v)); txt.textContent = `now ${fmt(v)}`;
  }
}

function renderPanels() {
  const box = $('#panels'), pr = D.presets[P], probe = JSON.parse(pr.probe);
  const q0 = pr.question == null ? null : D.questions[pr.question], asked = q0 ? q0.times : [];
  box.replaceChildren(); cursors = [];
  Q.forEach((q, i) => {
    const cell = div('', box), head = div('ptitle', cell);
    qkey(i, head); head.append(label(q));
    const pv = probe.mean && q.m ? [[probe.mean[q.m], probe.std[q.m]]] : [];
    const f = frame(cell, cell.clientWidth, 156, [0, END], yAxis(q, [pr.mean[i], pr.sd[i]], [pr.single[i]], ...pv), [0, 8, 24, 48, 72]);
    el('rect', {x: f.X(8), y: f.top, width: f.X(END) - f.X(8), height: f.bot - f.top, class: 'unobs'}, f.back);
    if (i === 0) el('text', {x: f.X(END) - 4, y: f.top + 11, 'text-anchor': 'end', class: 'lab'}, f.svg, 'never observed');
    for (const t of D.late) el('line', {x1: f.X(t), x2: f.X(t), y1: f.top, y2: f.bot, class: 'late'}, f.svg);
    for (const t of D.times) el('line', {x1: f.X(t), x2: f.X(t), y1: f.bot, y2: f.bot + 4, class: 'axis'}, f.svg);
    const dash = q.m ? '' : 'stroke-dasharray:5 3;', mean = pr.mean[i], sd = pr.sd[i];
    el('path', {d: band(TT, mean, sd, f), style: `fill:${col(i)};opacity:.16`}, f.svg);
    el('path', {d: path(TT, pr.single[i], f), class: 'ln', style: `stroke:${col(i)};stroke-width:1;opacity:.65;${dash}`}, f.svg);
    el('path', {d: path(TT, mean, f), class: 'ln', style: `stroke:${col(i)};stroke-width:2;${dash}`}, f.svg);
    for (const t of q.m ? asked : []) el('circle', {cx: f.X(t), cy: f.Y(mean[t]), r: 5, class: 'ring', style: `stroke:${GCOL[q0.group]}`}, f.svg);
    if (probe.mean && q.m) D.times.forEach((t, k) => {
      const v = probe.mean[q.m][k], s = probe.std[q.m][k];
      el('line', {x1: f.X(t), x2: f.X(t), y1: f.Y(v - s), y2: f.Y(v + s), class: 'whisk'}, f.svg);
      el('circle', {cx: f.X(t), cy: f.Y(v), r: 3.5, class: 'dot'}, f.svg);
    });
    cursors.push([el('line', {y1: f.top, y2: f.bot, class: 'cursor'}, f.svg), f.X]);
    hover(f, TT, t => {
      const rows = [[`tick ${t}`, phase(t)], [`${fmt(mean[t])} ± ${fmt(sd[t])}`, `${D.runs}-run mean ± sd`], [fmt(pr.single[i][t]), 'the run drawn above']];
      const k = D.times.indexOf(t);
      if (probe.mean && q.m && k >= 0) rows.push([`${fmt(probe.mean[q.m][k])} ± ${fmt(probe.std[q.m][k])}`, 'example probe']);
      if (q.m && asked.includes(t)) rows.push(['asked', `by q${pr.question}; scored against the ${D.runs}-run mean`]);
      return rows;
    });
  });
  $('#probecmd').textContent = '$ ' + pr.command;
  $('#probeout').textContent = pr.probe;
  $('#probenote').textContent = probe.error
    ? 'This setting lies outside the probe range, so the probe service refuses it. The agent can only reason its way here from probes inside the range.'
    : `That is all a probe returns: ${D.replicates} fresh runs (new seeds each time), measured quantities only, at ticks ${D.times.join(', ')}. No individuals, no names, nothing after tick 8.${q0 && q0.group === 'late' ? ` Question q${pr.question} asks about ticks ${q0.times.join(' and ')} at exactly these controls.` : ''}`;
  const tab = div('', null, null, 'table'), times = D.times.concat(D.late), hr = div('', tab, null, 'tr');
  div('', hr, 'quantity', 'th'); for (const t of times) div('', hr, 'tick ' + t, 'th');
  Q.forEach((q, i) => { const tr = div('', tab, null, 'tr'); div('', tr, label(q), 'td'); for (const t of times) div('', tr, `${fmt(pr.mean[i][t])} ± ${fmt(pr.sd[i][t])}`, 'td'); });
  $('#aggtable').replaceChildren(tab);
}

function renderStrips() {
  const box = $('#strips'), present = GROUPS.filter(g => D.questions.some(q => q.group === g)), pr = D.presets[P];
  box.replaceChildren();
  for (const [k, s] of Object.entries(D.controls)) {
    const wrap = div('strip', box), head = div('ptitle', wrap);
    div('', head, k, 'b'); head.append(`${s.help} Probe [${s.probe.map(tf).join(', ')}], test [${s.test.map(tf).join(', ')}].`);
    const w = wrap.clientWidth, rowH = 16, top = 24, base = top + present.length * rowH, height = base + 34;
    const X = v => 66 + (v - s.test[0]) / (s.test[1] - s.test[0]) * (w - 66 - 34);
    const svg = el('svg', {width: w, height, class: 'chart'}, wrap);
    el('rect', {x: X(s.probe[0]), y: top - 10, width: X(s.probe[1]) - X(s.probe[0]), height: base - top + 10, rx: 3, class: 'probe'}, svg);
    el('text', {x: (X(s.probe[0]) + X(s.probe[1])) / 2, y: top - 13, 'text-anchor': 'middle', class: 'lab'}, svg, 'probe range');
    el('line', {x1: X(s.test[0]), x2: X(s.test[1]), y1: base, y2: base, class: 'axis'}, svg);
    for (const v of s.test) { el('line', {x1: X(v), x2: X(v), y1: top - 10, y2: base + 4, class: 'axis'}, svg); el('text', {x: X(v), y: base + 15, 'text-anchor': 'middle', class: 'lab'}, svg, tf(v)); }
    for (const v of ticks(s.test[0], s.test[1], 6)) if (v > s.test[0] && v < s.test[1] && Math.abs(X(v) - X(s.test[1])) > 24 && Math.abs(X(v) - X(s.test[0])) > 24) el('text', {x: X(v), y: base + 15, 'text-anchor': 'middle'}, svg, tf(v));
    present.forEach((g, r) => { el('text', {x: 0, y: top + r * rowH + 4, class: 'lab'}, svg, g); el('line', {x1: X(s.test[0]), x2: X(s.test[1]), y1: top + r * rowH, y2: top + r * rowH, class: 'grid'}, svg); });
    const labels = {};
    D.questions.forEach((q, qi) => {
      const v = q.controls[k], y = top + present.indexOf(q.group) * rowH;
      shape(GSHAPE[q.group], X(v), y, 4.5, `fill:${GCOL[q.group]}`, svg).classList.add('mk');
      const hit = el('circle', {cx: X(v), cy: y, r: 9, fill: 'transparent'}, svg);
      hit.addEventListener('pointermove', ev => showTip(ev, [[`q${qi}`, `${q.group}, ticks ${q.times.join(', ')}`], ...Object.entries(q.controls).map(([c, x]) => [tf(x), c + (c === k ? ' (this strip)' : '')])]));
      hit.addEventListener('pointerleave', hideTip);
      if (v < s.probe[0] || v > s.probe[1]) (labels[[y, Math.round(X(v))]] = labels[[y, Math.round(X(v))]] || [X(v), y, []])[2].push('q' + qi);
    });
    for (const [x, y, names] of Object.values(labels)) el('text', {x: x > w - 70 ? x - 9 : x + 9, y: y + 4, 'text-anchor': x > w - 70 ? 'end' : 'start', class: 'lab'}, svg, names.join(', '));
    const x = X(pr.controls[k]);
    el('path', {d: `M${x},${base + 18}L${x + 5},${base + 27}L${x - 5},${base + 27}Z`, style: 'fill:var(--ink)'}, svg);
  }
}

function renderScan() {
  const sc = D.scan, s = D.controls[sc.control], box = $('#scan'), pr = D.presets[P];
  box.replaceChildren();
  $('#scantitle').textContent = `Tick-72 value of every quantity as ${sc.control} sweeps its whole test range`;
  $('#scannote').textContent = `${D.runs}-run means ± sd at ${sc.x.length} settings of ${sc.control}; other controls at the centre of their probe ranges. The shaded band is all the agent can probe (and only up to tick 8).` + (sc.tipping ? ` Dashed line: the generator's tipping point, ${sc.control} ≈ ${tf(sc.tipping)}.` : '') + ' Ticks under each axis: the questions’ values of ' + sc.control + '.';
  const xt = ticks(s.test[0], s.test[1], 5).filter(v => v >= s.test[0] - 1e-9 && v <= s.test[1] + 1e-9);
  Q.forEach((q, i) => {
    const cell = div('', box), head = div('ptitle', cell);
    qkey(i, head); head.append(label(q));
    const f = frame(cell, cell.clientWidth, 150, s.test, yAxis(q, [sc.mean[i], sc.sd[i]]), xt);
    el('rect', {x: f.X(s.probe[0]), y: f.top, width: f.X(s.probe[1]) - f.X(s.probe[0]), height: f.bot - f.top, class: 'probe'}, f.back);
    if (i === 0) el('text', {x: f.X(s.probe[1]) + 4, y: f.top + 11, class: 'lab'}, f.svg, '← probe range');
    if (sc.tipping) el('line', {x1: f.X(sc.tipping), x2: f.X(sc.tipping), y1: f.top, y2: f.bot, class: 'tipping'}, f.svg);
    for (const qq of D.questions) el('line', {x1: f.X(qq.controls[sc.control]), x2: f.X(qq.controls[sc.control]), y1: f.bot + 1, y2: f.bot + 6, style: `stroke:${GCOL[qq.group]};stroke-width:2`}, f.svg);
    const dash = q.m ? '' : 'stroke-dasharray:5 3;';
    el('path', {d: band(sc.x, sc.mean[i], sc.sd[i], f), style: `fill:${col(i)};opacity:.16`}, f.svg);
    el('path', {d: path(sc.x, sc.mean[i], f), class: 'ln', style: `stroke:${col(i)};stroke-width:2;${dash}`}, f.svg);
    const x = f.X(pr.controls[sc.control]);
    el('line', {x1: x, x2: x, y1: f.top, y2: f.bot, class: 'cursor'}, f.svg);
    hover(f, sc.x, k => [[`${sc.control} = ${tf(sc.x[k])}`, sc.x[k] < s.probe[0] || sc.x[k] > s.probe[1] ? 'outside the probe range' : 'inside the probe range'], [`${fmt(sc.mean[i][k])} ± ${fmt(sc.sd[i][k])}`, 'at tick 72']]);
  });
  const tab = div('', null, null, 'table'), hr = div('', tab, null, 'tr'), keys = Object.keys(D.controls);
  for (const c of ['question', 'group', ...keys, 'ticks']) div('', hr, c, 'th');
  D.questions.forEach((q, i) => { const tr = div('', tab, null, 'tr'); for (const c of ['q' + i, q.group, ...keys.map(k => tf(q.controls[k])), q.times.join(', ')]) div('', tr, c, 'td'); });
  $('#qtable').replaceChildren(tab);
}

function setT(t) {
  T = Math.max(0, Math.min(END, t));
  $('#tick').textContent = 'tick ' + T;
  const svg = $('#timeline'); svg.setAttribute('aria-valuenow', T); svg.setAttribute('aria-valuetext', `tick ${T}, ${phase(T)}`);
  if (handle) handle[0].setAttribute('cx', handle[1](T));
  for (const [line, X] of cursors) for (const a of ['x1', 'x2']) line.setAttribute(a, X(T));
  const b = $('#banner'), last = D.times[D.times.length - 1];
  b.className = 'banner' + (T > last ? ' unobs' : '');
  b.textContent = D.times.includes(T)
    ? `Tick ${T} is a probe time. A probe here returns only the mean and spread of the measured quantities over ${D.replicates} fresh runs, never this picture.`
    : T < last ? `Tick ${T} is inside the probe window, but probes report only ticks ${D.times.join(', ')}; the agent never sees tick ${T}.`
    : `After tick ${last}: never observed. The agent cannot probe past tick ${last}; it is only asked about ticks ${D.late.join(' and ')}${D.late.includes(T) ? `, and this is one of them` : ''}.`;
  drawNet(); updateSide();
}
function stop() { clearInterval(timer); timer = null; $('#play').textContent = 'Play'; }
$('#play').onclick = () => {
  if (timer) return stop();
  if (T >= END) setT(0);
  $('#play').textContent = 'Pause';
  timer = setInterval(() => T >= END ? stop() : setT(T + 1), 140);
};
function renderAll() {
  const pr = D.presets[P];
  document.querySelectorAll('#presets button').forEach((b, i) => b.setAttribute('aria-pressed', i === P));
  const q = pr.question == null ? null : D.questions[pr.question];
  $('#pdesc').textContent = Object.entries(pr.controls).map(([k, v]) => {
    const s = D.controls[k], out = v < s.probe[0] || v > s.probe[1];
    return `${k} = ${tf(v)}${out ? ' (outside the probe range)' : ''}`;
  }).join(' · ') + (q ? ` · question q${pr.question} asks ticks ${q.times.join(', ')}` : ' · not a question') + ` · ${D.runs} seeded runs`;
  net = null;
  renderTimeline(); renderSide(); renderPanels(); renderStrips(); renderScan(); setT(T);
}
header(); renderAll();
let resizing;
addEventListener('resize', () => { clearTimeout(resizing); resizing = setTimeout(renderAll, 150); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderAll);
</script></body></html>
'''

if __name__ == '__main__':
    main()
