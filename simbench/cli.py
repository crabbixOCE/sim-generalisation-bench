"""Benchmark commands; check is the lasting verification for world authors."""
import argparse
import fnmatch
from collections import defaultdict
import numpy as np
import asyncio
import contextlib
import io
import json
import sys
from simbench.core import STORE, config, names, prompt, questions, world
from simbench.scoring import oracle, reference, score, curve_skill


def number(value):
    return 'n/a' if value is None else f'{value:.3f}'


def result_line(s):
    if 'measurements' in s:
        return (f'{s["world"]:22} t={s["truth"]} b={s["budget"]:2} '
                f'choice={s.get("choice", s.get("age"))} correct={s["correct"]} score={s["overall"]:.3f} '
                f'value={s["value"]:.4f} measurements={s["measurements"]} cost={s["cost"]:.3f} '
                f'model={s["model"]} effort={s["effort"]} run={s["run"]}')
    return (f'{s["world"]:22} t={s.get("truth", 0)} b={s["budget"]:2} '
            f'overall={number(s["overall"])} inside={number(s.get("inside"))} '
            f'outside={number(s.get("outside"))} late={number(s.get("late"))} big={number(s.get("big"))} oracle={number(s.get("oracle"))} '
            f'model={s.get("model")} effort={s.get("effort")} run={s.get("run", "?")}'
            + (f' cost={s["cost"]:g} value={number(s["value"])} net={number(s["net"])}' if 'net' in s else ''))


def family(name):
    return getattr(world(name), 'FAMILY', None)


def is_health(name):
    return getattr(world(name), 'FAMILY', None) == 'health'


HEALTH_WORLDS = ('cv_canonical', 'cv_perturbed', 'cv_cliff', 'cv_horizon', 'cv_rebound')


def health_check(selected=HEALTH_WORLDS):
    from experiments.covasim.health_check import check
    from experiments.covasim.health_ladder_check import check_ladder

    legacy = HEALTH_WORLDS[:2]
    ladder = [world(n) for n in HEALTH_WORLDS[2:] if n in selected]
    legacy_ok = check([world(n) for n in legacy]) if any(n in selected for n in legacy) else True
    return (check_ladder(ladder) if ladder else True) and legacy_ok


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd in ['task', 'run']:
        p = sub.add_parser(cmd)
        p.add_argument('world', choices=names())
        p.add_argument('--truth', type=int, default=0)
        p.add_argument('--budget', type=int, help='Probe count; dollars for health worlds (default: their cap)')
        if cmd == 'run':
            p.add_argument('--model')
            p.add_argument('--effort')
    sub.add_parser('check').add_argument('world', nargs='?', choices=names())
    p = sub.add_parser('pilot')
    p.add_argument('pattern', nargs='?', default='cv_*')
    p.add_argument('--parallel', type=int)
    p.add_argument('--model')
    p.add_argument('--effort')
    p.add_argument('--repeats', type=int, default=1, help='Runs per world, truth and budget')
    sub.add_parser('rescore')
    p = sub.add_parser('health-check', help='Validity checks for the health (realism-paradox) worlds')
    p.add_argument('--ladder', action='store_true', help='Check just the three perturbation ladder worlds')
    p = sub.add_parser('generate')
    p.add_argument('--hidden', type=int, default=0)
    p.add_argument('--parts', type=int, required=True)
    p.add_argument('--count', type=int, required=True)
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--attempts', type=int, default=40)
    p = sub.add_parser('generate-states')
    p.add_argument('--dial', required=True, choices=['slow', 'threshold', 'unmeasured', 'size'])
    p.add_argument('--level', required=True, type=float)
    p.add_argument('--count', required=True, type=int)
    p.add_argument('--seed', default=0, type=int)
    p = sub.add_parser('generate-labour')
    p.add_argument('--count', required=True, type=int)
    p.add_argument('--seed', default=0, type=int)
    p.add_argument('--attempts', default=20, type=int)
    sub.add_parser('difficulty').add_argument('world', nargs='?', choices=names())
    sub.add_parser('results')
    sub.add_parser('show').add_argument('run', help='Start of a run folder name, e.g. schelling-b12')
    args = parser.parse_args()
    cfg = config()
    if args.command in ['task', 'run']:
        if args.budget is None:
            args.budget = budgets(args.world, cfg)[-1] if is_health(args.world) else 12
        if is_health(args.world):
            from experiments.covasim import health
            if not 0 <= args.budget <= health.CAP:
                parser.error(f'Health budgets are dollars from 0 to {health.CAP:,.0f}')
        elif family(args.world) != 'labour' and not 0 <= args.budget <= max(budgets(args.world, cfg)):
            parser.error('Budget must be between zero and the largest budget for this world')
    if args.command in ['task', 'run'] and not 0 <= args.truth < len(world(args.world).TRUTHS):
        parser.error('Truth index is outside this world’s TRUTHS')
    if args.command == 'task' and family(args.world) == 'labour':
        from simbench import labour
        w = world(args.world)
        print(labour.prompt(w, cfg['timeout']), end='')
        for name, text in labour.public_files(w).items():
            print(f'\n/app/{name}\n' + (text if len(text) < 3000 else text[:3000] + '...'))
    elif args.command == 'task' and is_health(args.world):
        from experiments.covasim import health
        w = world(args.world)
        print(health.prompt(w, args.budget, cfg['timeout']), end='')
        for name, text in health.public_files(w).items():
            print(f'\n/app/{name}\n' + (text if len(text) < 3000 else text[:3000] + '...'))
    elif args.command == 'health-check':
        raise SystemExit(0 if health_check(HEALTH_WORLDS[2:] if args.ladder else HEALTH_WORLDS) else 1)
    elif args.command == 'task':
        w = world(args.world)
        if hasattr(w, 'EXPERIMENT'):
            print(w.EXPERIMENT.prompt(args.budget, cfg['timeout']), end='')
        else:
            print(prompt(w, args.budget, cfg['timeout']), end='')
            print('\n/app/questions.json\n' + json.dumps(questions(w), indent=2))
    elif args.command == 'generate':
        from simbench.generate import generate
        generate(args.parts, args.count, args.seed, args.attempts, args.hidden)
    elif args.command == 'generate-labour':
        from simbench.labour import generate
        generate(args.count, args.seed, args.attempts)
    elif args.command == 'generate-states':
        from simbench.states import generate
        generate(args.dial, args.level, args.count, args.seed)
    elif args.command == 'difficulty':
        from simbench.difficulty import difficulty, columns
        print('world truth FAMILY DIALS ' + ' '.join(columns))
        for name in [args.world] if args.world else names():
            w = world(name)
            if getattr(w, 'FAMILY', None) in ('labour', 'health') or hasattr(w, 'EXPERIMENT'):
                continue  # These decision tasks have their own checks.
            for t in range(len(w.TRUTHS)):
                row = difficulty(w, t)
                print(name, t, row.get('family') or 'n/a', json.dumps(row.get('dials', {}), separators=(',', ':')), ' '.join('>12' if k == 'probes_needed' and row[k] == 13 else number(row[k]) for k in columns), flush=True)
    elif args.command == 'check':
        if not args.world or not hasattr(world(args.world), 'EXPERIMENT'):
            print('world                   truth floor baseline oracle(0) oracle(bank) curve(out) skill(overall/inside/outside/late/big) valid')
        selected = [args.world] if args.world else names()
        if any(is_health(n) for n in selected):
            health_check(selected)
        for name in selected:
            w = world(name)
            if getattr(w, 'FAMILY', None) == 'health':
                continue
            if hasattr(w, 'EXPERIMENT'):
                from simbench import decisions
                decisions.check(w)
                continue
            if getattr(w, 'FAMILY', None) == 'labour':
                from simbench import labour
                bad, info = labour.failures(w)
                print(f'{name:23} labour consensus={number(info["consensus"])} reduced_form={number(info["reduced_form"])} '
                      f'frontier=' + ','.join(f'{r["pilots"]}:{r["cost"]:g}:{number(r["skill"])}' for r in info['rows']) +
                      f' best_value={info["best_value"]:.3f}@{info["best_cost"]:g} {"yes" if not bad else "no " + "; ".join(bad)}',
                      flush=True)
                continue
            for truth in range(len(w.TRUTHS)):
                ref = reference(w, max(cfg['budgets']), truth)
                zero = score(w, oracle(w, []), ref)
                fitted = score(w, oracle(w, ref[-1]), ref)
                curve = curve_skill(w, ref, truth)
                valid = (zero['overall'] is not None and zero['overall'] <= .5
                         and fitted['overall'] is not None and fitted['overall'] >= .9
                         and zero['baseline'] >= 3 * zero['floor'])
                if getattr(w, 'PARTS', 0):
                    from simbench.generate import failures
                    valid &= not failures(w, truth, ref, zero, fitted, curve)
                if getattr(w, 'FAMILY', None) == 'habitat':
                    from simbench.habitat import failures as habitat_failures
                    valid &= not habitat_failures(w, ref)
                    valid &= not habitat_failures(w, ref, zero, fitted, curve)
                if getattr(w, 'FAMILY', None) == 'states':
                    from simbench.states import failures as state_failures
                    valid &= not state_failures(w, truth, ref, zero, fitted, curve)
                print(f'{name:23} {truth} {zero["floor"]:.4f} {zero["baseline"]:.4f} '
                      f'{number(zero["overall"])} {number(fitted["overall"])} {number(curve)} '
                      f'{number(fitted["overall"])}/{number(fitted["inside"])}/{number(fitted["outside"])}/{number(fitted["late"])}/{number(fitted["big"])} '
                      f'{"yes" if valid else "no"}', flush=True)
    elif args.command == 'rescore':
        from simbench.runner import grade
        count = 0
        folders = sorted({p.parent for pat in ('*/predictions.json', '*/policy.json', '*/score.json')
                          for p in STORE.glob(pat)})
        for folder in folders:
            old = json.loads((folder / 'score.json').read_text()) if (folder / 'score.json').exists() else {}
            import re
            match = re.fullmatch(r'(.+?)(?:-t(\d+))?-b(\d+)-(.+)', folder.name)
            if not match:
                continue
            name, truth, budget, _ = match.groups()
            if name not in names():
                print(f'Skipped {folder.name}: world source unavailable; saved score preserved.', flush=True)
                continue
            if not is_health(name) and not (folder / 'predictions.json').exists():
                continue
            cfg_run = {**cfg, **{k: old[k] for k in ['model', 'effort'] if k in old}}
            s = grade(world(name), int(budget), cfg_run, folder, old.get('timed_out', False),
                      old.get('truth', int(truth or 0)))
            (folder / 'score.json').write_text(json.dumps(s, indent=2))
            print(result_line(s), flush=True)
            count += 1
        print(f'Rescored {count} runs.')
    elif args.command == 'show':
        matches = sorted(p for p in STORE.glob(args.run + '*') if p.is_dir())
        if len(matches) != 1:
            parser.error(f'Run prefix matches {len(matches)} folders; use a unique prefix')
        show(matches[0])
    elif args.command == 'results':
        groups = defaultdict(list)
        decisions = defaultdict(list)
        all_rows = []
        for path in sorted(STORE.glob('*/score.json')):
            s = json.loads(path.read_text())
            s['run'] = path.parent.name
            w = world(s['world']) if s['world'] in names() else None
            print(result_line(s) + (f' FAMILY={w.FAMILY} DIALS={getattr(w, 'DIALS', {})}' if hasattr(w, 'FAMILY') else ''))
            if 'measurements' in s:
                decisions[(s['model'], s['world'], s['budget'])].append(s)
                continue
            all_rows.append(s)
            parts = getattr(world(s['world']), 'PARTS', 0) if s['world'] in names() else None
            groups[(s.get('model'), parts, s['budget'])].append(s)
        print('Mean skill by model, parts (hand-written = 0), budget:')
        for (model, parts, budget), rows in sorted(groups.items(), key=lambda item: str(item[0])):
            means = [number(float(np.mean(v))) if (v := [s[k] for s in rows if s.get(k) is not None]) else 'n/a'
                     for k in ['overall', 'inside', 'outside', 'late', 'big']]
            print(f'{model} parts={parts} b={budget} overall={means[0]} inside={means[1]} outside={means[2]} late={means[3]} big={means[4]}')
        for (model, name, budget), rows in sorted(decisions.items()):
            mean_score = np.mean([s['overall'] for s in rows])
            mean_cost = np.mean([s['cost'] for s in rows])
            correct = sum(s['correct'] for s in rows)
            print(f'{model} {name} b={budget} mean_score={mean_score:.3f} '
                  f'mean_cost={mean_cost:.3f} correct={correct}/{len(rows)}')

        levels = defaultdict(list)
        for s in all_rows:
            if s['world'] in names():
                w = world(s['world'])
                for dial, level in getattr(w, 'DIALS', {}).items():
                    if s.get('overall') is not None:
                        levels[(s.get('model'), s['budget'], getattr(w, 'FAMILY', 'unspecified'), dial, level)].append(s['overall'])
        for key, values in sorted(levels.items(), key=str):
            print('Mean skill model/budget/family/dial/level:', *key, number(float(np.mean(values))), f'n={len(values)}')
        from simbench.difficulty import correlations
        correlations(all_rows)

    else:
        from simbench.runner import build_images, build_claude_image, claude, run
        cfg.update({k: getattr(args, k) or cfg[k] for k in ['model', 'effort']})
        build_images()
        if claude(cfg):
            build_claude_image()
        if args.command == 'run':
            jobs = [(args.world, args.truth, budgets(args.world, cfg)[0] if family(args.world) == 'labour' else args.budget)]
        else:
            # Resumable: run each world, truth and budget until it has --repeats scores with this model and effort.
            from collections import Counter
            done = [json.loads(p.read_text()) for p in STORE.glob('*/score.json')]
            done = Counter((s['world'], s.get('truth', 0), s['budget']) for s in done
                           if (s.get('model'), s.get('effort')) == (cfg['model'], cfg['effort']))
            jobs = [(n, t, b) for n in names() if fnmatch.fnmatchcase(n, args.pattern)
                    for t in range(min(cfg['truths'], len(world(n).TRUTHS)))
                    for b in budgets(n, cfg) for _ in range(max(0, args.repeats - done[(n, t, b)]))]
            print(f'{sum(done.values())} already scored, {len(jobs)} to run', flush=True)
        asyncio.run(run_all(jobs, cfg, args.command == 'pilot' and args.parallel or cfg['parallel']))


def budgets(name, cfg):
    if family(name) == 'labour':
        from simbench import labour
        return [int(labour.CAP)]
    if is_health(name):
        from experiments.covasim import health
        return [0, int(health.CAP)]      # zero-experiment (prior only) and the full pilot budget
    experiment = getattr(world(name), 'EXPERIMENT', None)
    if experiment is not None:
        return [0, experiment.cap]
    return cfg['budgets']


def show(run):
    """Print a saved run as readable text: what the agent said, ran and saw."""
    clip = lambda text, n: text if len(text) <= n else f'{text[:n]}\n   ... [{len(text) - n} more characters]'
    print(f'RUN {run.name}\n\nPROMPT\n{(run / "prompt.txt").read_text()}')
    for line in (run / 'transcript.txt').read_text().splitlines():
        if not line.startswith('{'):
            continue
        event = json.loads(line)
        item = event.get('item', {})
        if event['type'] == 'turn.completed':
            print(f'\nTOKENS {event["usage"]}')
        elif event['type'] != 'item.completed':
            continue
        elif item['type'] == 'agent_message':
            print(f'\nAGENT: {item["text"].strip()}')
        elif item['type'] == 'command_execution':
            command = item['command'].removeprefix('/bin/bash -lc ').strip('\'"')
            print(f'\n$ {clip(command, 3000)}\n{clip(item["aggregated_output"].rstrip(), 1500)}')
    if (run / 'score.json').exists():
        s = json.loads((run / 'score.json').read_text())
        print('\nSCORE ' + result_line({**s, 'run': run.name}))


async def run_all(jobs, cfg, parallel):
    from simbench.runner import run

    if any(is_health(name) for name, _, _ in jobs):
        from experiments.covasim import health
        health._pool()  # Fork before generating any public panels in the parent.
    out, limit = sys.stdout, asyncio.Semaphore(parallel)

    async def one(name, truth, budget):
        async with limit:
            try:
                line = result_line(await run(world(name), budget, cfg, truth))
            except Exception as error:
                line = f'{name} b={budget}: FAILED {type(error).__name__}: {str(error)[-300:]}'
            print(line, file=out, flush=True)   # Each run reports as soon as it finishes.

    with contextlib.redirect_stdout(io.StringIO()):   # Harbor's own progress output is noise.
        await asyncio.gather(*(one(n, t, b) for n, t, b in jobs))
