"""The public world contract and the one prompt used by every agent."""
import importlib
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = Path.home() / '.local/share/simbench/pilot'
WORLD_PACKAGES = ('worlds', 'experiments.covasim.worlds')


def config():
    return tomllib.loads((ROOT / 'config.toml').read_text())


def world(name):
    for package in WORLD_PACKAGES[1:]:
        if (ROOT.joinpath(*package.split('.')) / f'{name}.py').is_file():
            return importlib.import_module(f'{package}.{name}')
    return importlib.import_module(f'worlds.{name}')


def names():
    return sorted({p.stem for package in WORLD_PACKAGES
                   for p in ROOT.joinpath(*package.split('.')).glob('*.py') if p.stem != '__init__'})


def inside(w, controls):
    return all(s['probe'][0] <= controls[k] <= s['probe'][1] for k, s in w.CONTROLS.items())


def qcontrols(q):
    return q.get('controls', q)


def qtimes(w, q):
    return q.get('times', w.TIMES)


def group(w, q):
    if q.get('group') == 'big':
        return 'big'
    return 'late' if qtimes(w, q) != w.TIMES else ('inside' if inside(w, qcontrols(q)) else 'outside')


def questions(w):
    return {f'q{i}': q for i, q in enumerate(w.QUESTIONS)}


def prompt(w, budget, timeout):
    controls = '\n'.join(f'  {k}: {s["type"]}, probe {s["probe"]}; {s["help"]}'
                         for k, s in w.CONTROLS.items())
    measures = '\n'.join(f'  {k}: {v}' for k, v in w.OBSERVABLES.items())
    replicates = config()['replicates']
    snapshot = '\nProbes also show one replicate’s final snapshot.' if getattr(w, 'SNAPSHOTS', False) else ''
    timing = (f'The first four questions use controls inside the probe range at times {w.TIMES}; the next four use controls outside that range at times {w.TIMES}. Questions 9–12 use controls inside the range at later times {w.LATE_TIMES}. Each question supplies its requested times. Probes return only the recorded times above.' if hasattr(w, 'LATE_TIMES') else 'Predict every recorded time for each question.')
    if any(group(w, q) == 'big' for q in w.QUESTIONS):
        timing += ' The final four questions ask about the stated population size at the recorded probe times. That population may exceed the probe range; the other controls are within it.'
    return f'''Predict a simulation from a small number of experiments.
{w.DESCRIPTION}
Controls (supply every control):
{controls}
Measurements:
{measures}
Recorded times: {w.TIMES}.{snapshot}
You have {budget} probes; each returns means and standard deviations over {replicates} fresh replicates.
Run: probe '<JSON object of controls>'; remaining budget: probe --status.
Questions are in /app/questions.json. Some lie outside the range you can probe.
{timing}
Write /app/work/predictions.json: {{"q0": {{"observable": [value per requested time]}}, ...}}.
Include every question and observable. You have {timeout} seconds.
Write a first complete predictions file early, then improve it. The file is scored even if you time out.
Use /app/work for your calculations. No simulation source or internet is available.
'''
