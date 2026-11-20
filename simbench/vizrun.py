"""Run pages: what a saved agent run was asked, where it probed, what it predicted and where it was wrong.

    uv run python -m simbench.viz --run RUN        ->  ~/.local/share/simbench/viz/runs/RUN.html
    uv run python -m simbench.viz --compare WORLD  ->  ~/.local/share/simbench/viz/compare/WORLD.html

Truth, scale and baseline come from scoring.reference exactly as the scorer computes them. Each build
asserts that rescoring the saved predictions reproduces score.json, that the per-panel errors shown
average to each group's error, and that the dense truth curves pass exactly through the scored values.
"""
import json
import math
import numpy as np
from simbench.core import STORE, config, group, qcontrols, qtimes, world
from simbench.scoring import array, ensemble, reference, score, seed
from simbench.viz import KIT, OUT, RUNS, STYLE

GROUP_KEYS = ['overall', 'inside', 'outside', 'late', 'big']
rounded = lambda a, d=5: np.round(np.asarray(a, dtype=float), d).tolist()


def truths(w, index):
    """reference() plus the 32-run mean at every tick up to each question's last time, same seeds."""
    ref = reference(w, max(config()['budgets']), index)
    curves = []
    for i, q in enumerate(w.QUESTIONS):
        times = qtimes(w, q)
        mean = ensemble(w, qcontrols(q), w.TRUTHS[index], seed(w) + 100 * i, RUNS, list(range(max(times) + 1)))['mean']
        for j, k in enumerate(w.OBSERVABLES):
            gap = np.abs(np.array(mean[k])[times] - ref[0][i, j, :len(times)]).max()
            assert gap <= 1e-12, f'q{i}/{k}: dense truth misses the scored truth by {gap}'
        curves.append([mean[k] for k in w.OBSERVABLES])
    return ref, curves


def check(w, ref, s, pred, err):
    """Rescore the saved predictions; the shown errors must be the scorer's."""
    mine = score(w, pred, ref)
    for key in [g + x for g in GROUP_KEYS for x in ['', '_baseline', '_floor']] + ['error']:
        a, b = mine[key], s.get(key, mine[key])
        assert (a is None) == (b is None) and (a is None or math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)), \
            f'{s["run"]}: rescored {key} = {a}, score.json has {b}'
    groups = np.array([group(w, q) for q in w.QUESTIONS])
    panel, shown = np.nanmean(err, axis=2), {'overall': mine['error']}
    for g in map(str, set(groups)):
        shown[g] = float(panel[groups == g].mean())
        assert math.isclose(shown[g], np.nanmean(err[groups == g]), rel_tol=1e-12)
        if s.get(g) is not None:
            implied = s[g + '_baseline'] - s[g] * (s[g + '_baseline'] - s[g + '_floor'])
            assert math.isclose(shown[g], implied, rel_tol=1e-9, abs_tol=1e-12), f'{s["run"]}: {g} error {shown[g]} != {implied}'
    return panel, shown


def run_data(w, ref, d):
    truth, scale = ref[0], ref[1]
    s = json.loads((d / 'score.json').read_text())
    probes = [json.loads(x) for x in (d / 'probes.jsonl').read_text().splitlines() if x.strip()] \
        if (d / 'probes.jsonl').exists() else []
    pred = array(w, json.loads((d / 'predictions.json').read_text()))
    err = np.minimum(np.abs(pred - truth) / scale, 2.)
    panel, shown = check(w, ref, s, pred, err)
    said = []
    for line in (d / 'transcript.txt').read_text().splitlines() if (d / 'transcript.txt').exists() else []:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        inner = item.get('item') or {} if isinstance(item, dict) else {}
        if inner.get('type') == 'agent_message' and item.get('type') == 'item.completed':
            said.append(inner['text'])
        if isinstance(item, dict) and item.get('type') == 'assistant':   # Claude Code's transcript format
            said += [b['text'] for b in item['message'].get('content', []) if b.get('type') == 'text' and b['text'].strip()]
    nearest = [None] * len(w.QUESTIONS)
    if probes:   # the agent's probe closest to each question, by the baseline's own distance
        ranges = np.array([c['probe'][1] - c['probe'][0] for c in w.CONTROLS.values()])
        points = np.array([[p['controls'][k] for k in w.CONTROLS] for p in probes])
        nearest = [int(np.argmin((((points - [qcontrols(q)[k] for k in w.CONTROLS]) / ranges) ** 2).sum(1))) for q in w.QUESTIONS]
    n = [len(qtimes(w, q)) for q in w.QUESTIONS]
    page = OUT / 'runs' / f'{d.name}.html'
    return dict(run=d.name, model=s.get('model', 'unknown model'), effort=s.get('effort'), budget=s['budget'],
                timed_out=s.get('timed_out'), oracle=s.get('oracle'), skill={g: s.get(g) for g in GROUP_KEYS},
                base={g: s.get(g + '_baseline') for g in GROUP_KEYS}, gerr=shown,
                probes=[dict(controls=p['controls'], mean=[rounded(p['mean'][k]) for k in w.OBSERVABLES],
                             std=[rounded(p['std'][k]) for k in w.OBSERVABLES]) for p in probes],
                pred=[[rounded(pred[i, j, :n[i]]) for j in range(len(w.OBSERVABLES))] for i in range(len(n))],
                verr=[[rounded(err[i, j, :n[i]], 4) for j in range(len(w.OBSERVABLES))] for i in range(len(n))],
                err=rounded(panel, 4), nearest=nearest, said=said,
                prompt=(d / 'prompt.txt').read_text() if (d / 'prompt.txt').exists() else '',
                page=f'../runs/{d.name}.html' if page.exists() else None)


def world_data(w, name, ref, curves):
    truth, scale, _, baseline, bank = ref
    err = np.minimum(np.abs(baseline - truth) / scale, 2.)
    questions = []
    for i, q in enumerate(w.QUESTIONS):
        n = len(qtimes(w, q))
        questions.append(dict(controls=qcontrols(q), times=qtimes(w, q), group=group(w, q), curve=[rounded(c) for c in curves[i]],
                              truth=[rounded(truth[i, j, :n]) for j in range(len(w.OBSERVABLES))],
                              baseline=[rounded(baseline[i, j, :n]) for j in range(len(w.OBSERVABLES))],
                              verr=[rounded(err[i, j, :n], 4) for j in range(len(w.OBSERVABLES))],
                              base_err=rounded(np.nanmean(err[i], axis=1), 4)))
    link = lambda p, rel: rel if p.exists() else None
    return dict(world=name, controls=w.CONTROLS, obs=list(w.OBSERVABLES), times=w.TIMES, late=getattr(w, 'LATE_TIMES', []),
                runs_n=RUNS, replicates=config()['replicates'], bank=len(bank), scale=rounded(scale[0, :, 0], 4),
                questions=questions, worldpage=link(OUT / f'{name}.html', f'../{name}.html'),
                comparepage=link(OUT / 'compare' / f'{name}.html', f'../compare/{name}.html'))


def write(folder, name, title, data):
    path = OUT / folder / f'{name}.html'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PAGE.replace('__TITLE__', title)
                    .replace('__DATA__', json.dumps(data, separators=(',', ':')).replace('</', '<\\/')))
    return path


def run_page(run):
    found = [d for d in STORE.glob(run + '*') if (d / 'score.json').exists()]
    d = STORE / run if (STORE / run / 'score.json').exists() else found[0] if len(found) == 1 else None
    assert d, f'{run}: {len(found)} scored runs in {STORE} match'
    s = json.loads((d / 'score.json').read_text())
    w = world(s['world'])
    ref, curves = truths(w, s.get('truth', 0))
    r = run_data(w, ref, d)
    return write('runs', d.name, f'{s["world"]} · {r["model"].split("/")[-1]} run', {**world_data(w, s['world'], ref, curves), 'runs': [r]})


def compare_page(name):
    dirs = sorted(d for d in STORE.glob(name + '-*') if (d / 'score.json').exists() and (d / 'predictions.json').exists())
    assert dirs, f'no scored runs of {name} in {STORE}'
    index = {json.loads((d / 'score.json').read_text()).get('truth', 0) for d in dirs}
    assert len(index) == 1, f'{name}: runs use different hidden truths {index}'
    w = world(name)
    ref, curves = truths(w, index.pop())
    runs = sorted((run_data(w, ref, d) for d in dirs), key=lambda r: (r['model'], r['run']))
    return write('compare', name, f'{name} · runs compared', {**world_data(w, name, ref, curves), 'runs': runs, 'compare': True})


PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
''' + STYLE + r'''a{color:var(--s1)}
.tiles{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 6px}
.tile{background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:6px 12px;min-width:124px}
.tile.bad{border-left:4px solid var(--s2)}
.tile .k{font-size:12px;color:var(--ink2)}.tile .v{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.3}
.tile .s{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
#panels{grid-template-columns:repeat(auto-fill,minmax(270px,1fr));margin-top:10px}
.card{border:1px solid var(--border);border-radius:8px;padding:6px 8px 0;scroll-margin-top:10px}
.chead{margin:-6px -8px 6px;padding:5px 8px 3px;border-radius:7px 7px 0 0;border-bottom:1px solid var(--border)}
.card .ptitle{justify-content:space-between;flex-wrap:wrap}.card .sub{font-size:11.5px;color:var(--muted);min-height:17px}
.err{font-weight:600;font-variant-numeric:tabular-nums}.err span{font-weight:400;color:var(--ink2)}
.emap td{text-align:center;cursor:pointer;min-width:46px;border:2px solid var(--surface);border-radius:4px}
.emap th{text-align:center;font-weight:600}.emap th.rl{text-align:left;font-weight:400;color:var(--ink2)}
.emap td.base{color:var(--ink2)}
.controls{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin-top:14px}
ul.misses{margin:0 0 12px;padding-left:20px;max-width:110ch}ul.misses li{margin:3px 0}
ol.said{margin:0;padding-left:24px}ol.said li{margin:0 0 8px;white-space:pre-wrap;overflow-wrap:anywhere;max-width:100ch}
</style></head>
<body><main>
<header><h1 id="name"></h1><div class="meta" id="meta"></div><div class="tiles" id="tiles"></div>
<div class="scroll" id="runtable"></div><p class="note" id="skillnote"></p></header>
<section><h2>What the agent was asked</h2><p class="lede" id="askedlede"></p>
<details><summary>The prompt, verbatim</summary><pre id="prompt"></pre></details>
<details><summary>Table: all questions</summary><div class="scroll" id="qtable"></div></details></section>
<section><h2>Where it probed</h2><p class="lede" id="design"></p><div class="legend" id="slegend"></div><div id="strips"></div>
<div class="scroll" id="ptable"></div></section>
<section><h2>Where it was wrong</h2><p class="lede" id="wronglede"></p><ul class="misses" id="misses"></ul>
<div class="scroll"><table class="emap" id="emap"></table></div>
<div class="controls"><div class="seg" id="order" role="group" aria-label="Panel order"></div><div class="legend" id="plegend"></div></div>
<div class="panels" id="panels"></div></section>
<section id="saidbox"><h2>What the agent said</h2><p class="lede">Its messages, in order (commands and their output omitted).</p><ol class="said" id="said"></ol></section>
</main><div id="tip" role="tooltip"></div>
<script type="application/json" id="data">__DATA__</script>
<script>
'use strict';
const D = JSON.parse(document.getElementById('data').textContent);
''' + KIT + r'''
const R = D.runs, ONE = !D.compare, OBS = D.obs, QS = D.questions, KEYS = Object.keys(D.controls);
const LAST = D.times[D.times.length - 1], MODELS = [...new Set(R.map(r => r.model))];
const PRESENT = GROUPS.filter(g => QS.some(q => q.group === g));
const rcol = r => ONE ? 'var(--s1)' : col(MODELS.indexOf(r.model));
const rname = r => {
  const same = R.filter(x => x.model === r.model), name = r.model.split('/').pop();
  return same.length > 1 ? `${name} #${same.indexOf(r) + 1}` : name;
};
const num = v => v == null ? '–' : (+v).toFixed(2);
const heat = e => `color-mix(in srgb, var(--s2) ${Math.round(Math.min(e, 2) / 2 * 60)}%, var(--surface))`;
const qerr = (i, j) => R.reduce((a, r) => a + r.err[i][j], 0) / R.length;
const isLate = q => Math.max(...q.times) > LAST;
const outside = (q, k) => q.controls[k] < D.controls[k].probe[0] || q.controls[k] > D.controls[k].probe[1];
const where = q => KEYS.map(k => `${k} ${tf(q.controls[k])}${outside(q, k) ? ' (outside)' : ''}`).join(' · ');
const link = (parent, text, href) => { const a = div('', parent, text, 'a'); a.href = href; return a; };
let ORDER = 'error';

function header() {
  const r = R[0], meta = $('#meta');
  $('#name').textContent = ONE ? `${D.world}: one ${rname(r)} run` : `${D.world}: every saved run`;
  const add = (k, v) => { if (meta.childNodes.length) meta.append(' · '); meta.append(k ? k + ' ' : ''); div('', meta, String(v), 'b'); };
  if (ONE) { add('model', r.model); add('effort', r.effort ?? '–'); add('budget', `${r.budget} probes, ${r.probes.length} used`); if (r.timed_out) add('', 'timed out'); }
  else { add('runs', R.length); add('models', MODELS.join(', ')); }
  for (const [text, href] of [['world page', D.worldpage], ['all runs on this world', ONE && D.comparepage]]) if (href) { meta.append(' · '); link(meta, text, href); }
  if (ONE) { meta.append(' · '); div('', meta, r.run, 'code'); }
  if (ONE) {
    const tiles = $('#tiles');
    for (const g of ['overall', ...PRESENT]) {
      const t = div('tile', tiles); div('k', t, `skill, ${g}`); div('v', t, num(r.skill[g]));
      div('s', t, `error ${num(r.gerr[g])} · baseline ${num(r.base[g])}`);
      if (r.skill[g] != null && r.skill[g] < 0) t.classList.add('bad');
    }
    const t = div('tile', tiles); div('k', t, 'oracle skill, overall'); div('v', t, num(r.oracle)); div('s', t, 'best-fit simulator, same probes');
  } else {
    const tab = div('', null, null, 'table'), hr = div('', tab, null, 'tr');
    for (const c of ['run', 'effort', 'probes', ...['overall', ...PRESENT].map(g => `skill ${g}`), 'oracle', '']) div('', hr, c, 'th');
    for (const r of R) {
      const tr = div('', tab, null, 'tr'), td = div('', tr, null, 'td');
      lineKey(`stroke:${rcol(r)};stroke-width:3`, td, 18); td.append(' ' + rname(r)); td.title = r.run;
      for (const v of [r.effort ?? '–', `${r.probes.length} of ${r.budget}`, ...['overall', ...PRESENT].map(g => num(r.skill[g])), num(r.oracle)]) div('', tr, v, 'td');
      const last = div('', tr, null, 'td');
      if (r.page) link(last, 'run page', r.page); else last.textContent = r.run.split('-').pop().slice(0, 13);
    }
    $('#runtable').replaceChildren(tab);
  }
  $('#skillnote').textContent = `Skill 1 means errors as small as replicate noise allows; 0 means no better than the baseline, which copies the nearest of ${D.bank} random probes (for late questions it holds that probe's tick-${LAST} value); below 0 means worse than that. Error per value = |prediction − truth| ÷ the measurement's scale (${OBS.map((k, j) => `${k} ${D.scale[j]}`).join(', ')}), capped at 2. Truth is the mean of ${D.runs_n} runs at the question's controls.` + (ONE ? ' The oracle fits the simulator\'s hidden settings to the same probe results.' : '');
  $('#askedlede').textContent = `${QS.length} questions (${PRESENT.map(g => `${QS.filter(q => q.group === g).length} ${g}`).join(', ')}), each asking for ${OBS.join(' and ')}. Inside and outside questions ask ticks ${D.times.join(', ')}; outside ones push a control past its probe range. Late questions sit inside the probe range but ask ticks ${D.late.join(' and ')}, long after tick ${LAST}, the last a probe reports. Budget: ${R[0].budget} probes, each the mean ± sd of ${D.replicates} fresh runs at ticks ${D.times.join(', ')}.`;
  $('#prompt').textContent = R[0].prompt || '(prompt.txt missing)';
  const tab = div('', null, null, 'table'), hr = div('', tab, null, 'tr');
  for (const c of ['question', 'group', ...KEYS, 'ticks', ...(ONE ? ['nearest probe'] : [])]) div('', hr, c, 'th');
  QS.forEach((q, i) => {
    const tr = div('', tab, null, 'tr');
    for (const c of ['q' + i, q.group, ...KEYS.map(k => tf(q.controls[k]) + (outside(q, k) ? ' (outside)' : '')), q.times.join(', '), ...(ONE ? [R[0].nearest[i] == null ? '–' : '#' + (R[0].nearest[i] + 1)] : [])]) div('', tr, c, 'td');
  });
  $('#qtable').replaceChildren(tab);
}

function design() {
  const box = $('#design');
  if (!ONE) { box.textContent = `Each control's probe range (shaded) inside its test range. One row of dots per run shows where that run probed; the rows below mark the questions by group.`; return; }
  const P = R[0].probes, pos = (k, v) => (v - D.controls[k].probe[0]) / (D.controls[k].probe[1] - D.controls[k].probe[0]);
  if (!P.length) { box.textContent = 'The agent ran no probes.'; return; }
  const parts = KEYS.map(k => {
    const vs = [...new Set(P.map(p => p.controls[k]))], span = Math.max(...vs.map(v => pos(k, v))) - Math.min(...vs.map(v => pos(k, v)));
    return vs.length > 1 ? `${k}: ${vs.length} values, covering ${Math.round(100 * span)}% of its probe range` : `${k}: held at ${tf(vs[0])}`;
  });
  const corner = P.filter(p => KEYS.every(k => { const x = pos(k, p.controls[k]); return x < .02 || x > .98; })).length;
  const centre = P.filter(p => KEYS.every(k => Math.abs(pos(k, p.controls[k]) - .5) < .1)).length;
  const oneAtATime = P.slice(1).filter(p => KEYS.filter(k => p.controls[k] !== P[0].controls[k]).length === 1).length;
  box.textContent = `${P.length} of ${R[0].budget} probes used. ${parts.join('; ')}. ${corner} probe${corner === 1 ? '' : 's'} at a corner of the probe box (every control at an end of its range), ${centre} near its centre; ${oneAtATime} of the other ${P.length - 1} differ from probe #1 in exactly one control.`;
  const tab = div('', null, null, 'table'), hr = div('', tab, null, 'tr');
  for (const c of ['probe', ...KEYS, ...OBS.map(k => `${k} at tick ${LAST}`)]) div('', hr, c, 'th');
  P.forEach((p, n) => {
    const tr = div('', tab, null, 'tr'); div('', tr, '#' + (n + 1), 'td');
    for (const k of KEYS) {
      const td = div('', tr, null, 'td'), g = el('svg', {width: 84, height: 12, class: 'chart', style: 'display:inline-block;vertical-align:-1px;margin-right:8px'}, td);
      el('rect', {x: 0, y: 3, width: 84, height: 6, rx: 3, class: 'probe'}, g);
      el('circle', {cx: 5 + Math.max(0, Math.min(1, pos(k, p.controls[k]))) * 74, cy: 6, r: 4, class: 'dot'}, g);
      td.append(tf(p.controls[k]));
    }
    OBS.forEach((k, j) => { const m = p.mean[j].length - 1; div('', tr, `${fmt(p.mean[j][m])} ± ${fmt(p.std[j][m])}`, 'td'); });
  });
  $('#ptable').replaceChildren(tab);
}

function strips() {
  const box = $('#strips'), rows = [...R.map(r => ({label: ONE ? 'probes' : rname(r), r})), ...PRESENT.map(g => ({label: g, g}))];
  box.replaceChildren();
  legend($('#slegend'), [...R.map(r => [s => swatch(0, rcol(r), s), ONE ? 'agent probe (numbered in order)' : `${rname(r)} probes`]),
    ...PRESENT.map(g => [s => swatch(GSHAPE[g], GCOL[g], s), `${g} question`]), [s => lineKey('stroke:var(--probe);stroke-width:10', s, 16), 'probe range']]);
  for (const [k, s] of Object.entries(D.controls)) {
    const wrap = div('strip', box), head = div('ptitle', wrap);
    div('', head, k, 'b'); head.append(`${s.help} Probe [${s.probe.map(tf).join(', ')}], test [${s.test.map(tf).join(', ')}].`);
    const lw = ONE ? 66 : 150, w = wrap.clientWidth, rowH = 20, top = 26, base = top + (rows.length - 1) * rowH + 10, height = base + 22;
    const X = v => lw + (v - s.test[0]) / (s.test[1] - s.test[0]) * (w - lw - 34);
    const svg = el('svg', {width: w, height, class: 'chart'}, wrap);
    el('rect', {x: X(s.probe[0]), y: top - 12, width: X(s.probe[1]) - X(s.probe[0]), height: base - top + 12, rx: 3, class: 'probe'}, svg);
    el('text', {x: (X(s.probe[0]) + X(s.probe[1])) / 2, y: top - 15, 'text-anchor': 'middle', class: 'lab'}, svg, 'probe range');
    el('line', {x1: X(s.test[0]), x2: X(s.test[1]), y1: base, y2: base, class: 'axis'}, svg);
    for (const v of s.test) { el('line', {x1: X(v), x2: X(v), y1: top - 12, y2: base + 4, class: 'axis'}, svg); el('text', {x: X(v), y: base + 15, 'text-anchor': 'middle', class: 'lab'}, svg, tf(v)); }
    for (const v of ticks(s.test[0], s.test[1], 6)) if (v > s.test[0] && v < s.test[1] && Math.abs(X(v) - X(s.test[1])) > 24 && Math.abs(X(v) - X(s.test[0])) > 24) el('text', {x: X(v), y: base + 15, 'text-anchor': 'middle'}, svg, tf(v));
    rows.forEach((row, ri) => {
      const y = top + ri * rowH;
      el('text', {x: 0, y: y + 4, class: 'lab'}, svg, row.label);
      el('line', {x1: X(s.test[0]), x2: X(s.test[1]), y1: y, y2: y, class: 'grid'}, svg);
      const marks = new Map();
      if (row.r) row.r.probes.forEach((p, n) => marks.set(p.controls[k], [...(marks.get(p.controls[k]) || []), n]));
      for (const [v, ns] of marks) {
        shape(0, X(v), y, 5, `fill:${rcol(row.r)}`, svg).classList.add('mk');
        if (ONE) el('text', {x: X(v) + 8, y: y - 3, class: 'lab', style: 'font-size:10.5px'}, svg, ns.map(n => n + 1).join(','));
        const hit = el('circle', {cx: X(v), cy: y, r: 9, fill: 'transparent'}, svg);
        hit.addEventListener('pointermove', ev => showTip(ev, [[`${ONE ? '' : rname(row.r) + ' '}probe ${ns.map(n => '#' + (n + 1)).join(', ')}`, ''], ...ns.slice(0, 3).map(n => ['', KEYS.map(c => `${c} ${tf(row.r.probes[n].controls[c])}`).join(' · ')])]));
        hit.addEventListener('pointerleave', hideTip);
      }
      if (row.g) QS.forEach((q, qi) => {
        if (q.group !== row.g) return;
        shape(GSHAPE[q.group], X(q.controls[k]), y, 4.5, `fill:${GCOL[q.group]}`, svg).classList.add('mk');
        const hit = el('circle', {cx: X(q.controls[k]), cy: y, r: 9, fill: 'transparent'}, svg);
        hit.addEventListener('pointermove', ev => showTip(ev, [[`q${qi}`, `${q.group}, ticks ${q.times.join(', ')}`], ['', where(q)],
          ...(ONE && R[0].nearest[qi] != null ? [['', `nearest agent probe: #${R[0].nearest[qi] + 1}`]] : [])]));
        hit.addEventListener('pointerleave', hideTip);
      });
    });
  }
}

function yTicks(j) {
  let lo = Infinity, hi = -Infinity;
  const see = v => { if (Number.isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } };
  for (const q of QS) { q.curve[j].forEach(see); q.baseline[j].forEach(see); }
  for (const r of R) for (const p of r.probes) p.mean[j].forEach(see);
  const L = lo, H = hi, span = H - L || 1;
  for (const r of R) for (const p of r.pred) p[j].forEach(v => see(Math.max(L - span, Math.min(H + span, v))));
  return ticks(lo >= 0 ? 0 : lo, hi, 4);
}

function panels() {
  const box = $('#panels'), YT = OBS.map((_, j) => yTicks(j)), items = [];
  QS.forEach((q, i) => OBS.forEach((k, j) => items.push({i, j, e: qerr(i, j)})));
  if (ORDER === 'error') items.sort((a, b) => b.e - a.e);
  box.replaceChildren();
  for (const {i, j, e} of items) {
    const q = QS[i], late = isLate(q), near = ONE && R[0].nearest[i] != null ? R[0].probes[R[0].nearest[i]] : null;
    const card = div('card', box), top = div('chead', card), head = div('ptitle', top);
    card.id = `p-q${i}-${OBS[j]}`; top.style.background = heat(e);
    const left = div('', head, null, 'span'); swatch(GSHAPE[q.group], GCOL[q.group], left); left.append(` q${i} · ${OBS[j]} · ${q.group}`);
    const right = div('err', head, null, 'span');
    if (ONE) { right.append(`error ${num(e)} `); div('', right, `baseline ${num(q.base_err[j])}`, 'span'); }
    else { for (const r of R) { lineKey(`stroke:${rcol(r)};stroke-width:3`, right, 12); right.append(` ${num(r.err[i][j])} `); } div('', right, `base ${num(q.base_err[j])}`, 'span'); }
    div('sub', top, where(q));
    const xmax = Math.max(...q.times, LAST), f = frame(card, card.clientWidth - 16, 150, [0, xmax], YT[j], late ? [0, LAST, 24, 48, 72].filter(t => t <= xmax) : D.times);
    if (late) {
      el('rect', {x: f.X(LAST), y: f.top, width: f.X(xmax) - f.X(LAST), height: f.bot - f.top, class: 'unobs'}, f.back);
      el('text', {x: f.X(xmax) - 4, y: f.top + 11, 'text-anchor': 'end', class: 'lab'}, f.svg, `never observed after tick ${LAST}`);
    }
    const TT = q.curve[j].map((_, t) => t);
    if (near) {
      el('path', {d: path(D.times, near.mean[j], f), class: 'ln', style: 'stroke:var(--s1);stroke-width:1.5;opacity:.4;stroke-dasharray:1 3'}, f.svg);
      D.times.forEach((t, m) => el('circle', {cx: f.X(t), cy: f.Y(near.mean[j][m]), r: 2.5, style: 'fill:var(--s1);opacity:.45'}, f.svg));
    }
    el('path', {d: path(q.times, q.baseline[j], f), class: 'ln', style: 'stroke:var(--muted);stroke-width:1.5;stroke-dasharray:5 3'}, f.svg);
    q.times.forEach((t, a) => el('circle', {cx: f.X(t), cy: f.Y(q.baseline[j][a]), r: 3, style: 'fill:var(--surface);stroke:var(--muted);stroke-width:1.5'}, f.svg));
    el('path', {d: path(TT, q.curve[j], f), class: 'ln', style: 'stroke:var(--ink);stroke-width:2'}, f.svg);
    for (const r of R) {
      const p = r.pred[i][j];
      if (ONE) q.times.forEach((t, a) => el('line', {x1: f.X(t), x2: f.X(t), y1: f.Y(q.truth[j][a]), y2: f.Y(p[a]), style: 'stroke:var(--s2);stroke-width:2.5;opacity:.7'}, f.svg));
      el('path', {d: path(q.times, p, f), class: 'ln', style: `stroke:${rcol(r)};stroke-width:2`}, f.svg);
      q.times.forEach((t, a) => el('circle', {cx: f.X(t), cy: f.Y(p[a]), r: 4, class: 'mk', style: `fill:${rcol(r)}`}, f.svg));
    }
    q.times.forEach((t, a) => el('circle', {cx: f.X(t), cy: f.Y(q.truth[j][a]), r: 3.5, class: 'dot'}, f.svg));
    const xs = [...new Set([...(near || late ? D.times : []), ...q.times])].sort((a, b) => a - b);
    hover(f, xs, n => {
      const t = xs[n], a = q.times.indexOf(t), m = D.times.indexOf(t);
      const rows = [[`tick ${t}`, t > LAST ? 'never observed' : m >= 0 ? 'a probe tick' : ''], [fmt(q.curve[j][t]), `truth${a >= 0 ? ' (scored)' : ''}`]];
      if (a >= 0) { for (const r of R) rows.push([fmt(r.pred[i][j][a]), `${ONE ? 'agent' : rname(r)} prediction, error ${num(r.verr[i][j][a])}`]); rows.push([fmt(q.baseline[j][a]), `baseline, error ${num(q.verr[j][a])}`]); }
      if (near && m >= 0) rows.push([`${fmt(near.mean[j][m])} ± ${fmt(near.std[j][m])}`, `agent's nearest probe, #${R[0].nearest[i] + 1}`]);
      return rows;
    });
  }
}

function errors() {
  const tab = $('#emap'); tab.replaceChildren();
  const h1 = div('', tab, null, 'tr'), h2 = div('', tab, null, 'tr');
  div('', h1, null, 'th'); div('', h2, null, 'th');
  for (const g of PRESENT) { const th = div('', h1, g, 'th'); th.colSpan = QS.filter(q => q.group === g).length; th.style.color = GCOL[g]; }
  QS.forEach((q, i) => div('', h2, 'q' + i, 'th'));
  const row = (label, values, base, tipText) => {
    const tr = div('', tab, null, 'tr'); div('rl', tr, label, 'th');
    values.forEach((v, i) => {
      const td = div(base ? 'base' : '', tr, num(v), 'td'); td.style.background = heat(v);
      td.onclick = () => $(`#p-q${i}-${label.split(' ').pop()}`).scrollIntoView({behavior: 'smooth'});
      td.onpointermove = ev => showTip(ev, tipText(i)); td.onpointerleave = hideTip;
    });
  };
  for (const r of R) OBS.forEach((k, j) => row(ONE ? k : `${rname(r)} ${k}`, QS.map((q, i) => r.err[i][j]), false,
    i => [[`q${i} ${k}`, `${QS[i].group}, ticks ${QS[i].times.join(', ')}`], [num(r.err[i][j]), `${ONE ? 'agent' : rname(r)} error`], [num(QS[i].base_err[j]), 'baseline error'], ['', 'click to see the panel']]));
  OBS.forEach((k, j) => row(`baseline ${k}`, QS.map(q => q.base_err[j]), true, i => [[`q${i} ${k}`, ''], [num(QS[i].base_err[j]), 'baseline error'], ['', 'click to see the panel']]));
  $('#wronglede').textContent = `Error for every question and measurement (mean over the question's ticks; 0 is perfect, 2 is the cap), shaded darker where it is worse; the baseline's rows below for reference. Click a cell to jump to its panel.`;
  const ul = $('#misses'); ul.replaceChildren();
  if (!ONE) { ul.remove(); return; }
  const r = R[0], worst = QS.flatMap((q, i) => OBS.map((k, j) => [r.err[i][j], i, j])).sort((a, b) => b[0] - a[0]).slice(0, 3);
  for (const [e, i, j] of worst) {
    const q = QS[i], near = r.nearest[i] == null ? '' : ` Its nearest probe (#${r.nearest[i] + 1}) read ${fmt(r.probes[r.nearest[i]].mean[j][D.times.length - 1])} at tick ${LAST}.`;
    const li = div('', ul, null, 'li'); div('', li, `q${i} ${OBS[j]} (${q.group}), error ${num(e)} vs baseline ${num(q.base_err[j])}: `, 'b');
    li.append(`predicted ${r.pred[i][j].map(fmt).join(', ')} at ticks ${q.times.join(', ')}; truth ${q.truth[j].map(fmt).join(', ')}.${near}`);
  }
}

function controls() {
  const box = $('#order');
  for (const [key, text] of [['error', 'Worst first'], ['question', 'Question order']]) {
    const b = div('', box, text, 'button'); b.type = 'button';
    b.onclick = () => { ORDER = key; box.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); panels(); };
    b.setAttribute('aria-pressed', key === ORDER);
  }
  legend($('#plegend'), [
    [s => lineKey('stroke:var(--ink);stroke-width:2', s), `truth (${D.runs_n}-run mean; dots are scored)`],
    ...(ONE ? [[s => lineKey('stroke:var(--s1);stroke-width:2', s), 'agent prediction'], [s => lineKey('stroke:var(--s2);stroke-width:3;opacity:.7', s, 10), 'its miss']]
      : MODELS.map((m, n) => [s => lineKey(`stroke:${col(n)};stroke-width:2`, s), m.split('/').pop()])),
    [s => lineKey('stroke:var(--muted);stroke-width:1.5;stroke-dasharray:5 3', s), 'baseline'],
    ...(ONE ? [[s => lineKey('stroke:var(--s1);stroke-width:1.5;opacity:.5;stroke-dasharray:1 3', s), 'its nearest probe']] : []),
    [s => lineKey('stroke:var(--wash);stroke-width:10', s, 16), `after tick ${LAST}: never observed`]]);
  const said = $('#said');
  if (!ONE) $('#saidbox').remove();
  else if (!R[0].said.length) said.replaceWith(div('note', null, 'No agent messages found in transcript.txt.', 'p'));
  else for (const text of R[0].said) div('', said, text, 'li');
}

header(); design(); controls(); errors(); strips(); panels();
let resizing;
addEventListener('resize', () => { clearTimeout(resizing); resizing = setTimeout(() => { strips(); panels(); }, 150); });
</script></body></html>
'''
