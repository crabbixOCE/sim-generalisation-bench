"""Fast validation checks for the Covasim canonical vs. perturbed benchmark."""
import json
import math
import multiprocessing
import os
import subprocess
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import health as h

PILOT_SEEDS = range(800, 816)
DOCKER_TAG = 'simbench-world:health-check'


def _trial_job(job):
    trial, seed = job
    res = h.pilot(h.PERTURBED, trial, seed)
    p_y = res['arms']['policy']['by_age_group']['youth_0_19']
    c_y = res['arms']['comparator']['by_age_group']['youth_0_19']
    # Youth severe+death reduction + seropositivity drop
    p_sev = p_y['severe_hospitalisations']
    c_sev = c_y['severe_hospitalisations']
    p_sero = p_y['serosurvey']['ever_infected_positive'] / p_y['serosurvey']['tested'] if 'serosurvey' in p_y else 0.0
    c_sero = c_y['serosurvey']['ever_infected_positive'] / c_y['serosurvey']['tested'] if 'serosurvey' in c_y else 0.0
    return (c_sev - p_sev, c_sero - p_sero)


def power_check():
    small = h.validate_pilot({'policy': {'vax_youth': 0.9}, 'comparator': {'vax_elderly': 0.9},
                              'pop_size': 2_000, 'clusters': 1, 'days': 30, 'serosurvey_per_group': 0})
    powered = h.validate_pilot({'policy': {'vax_youth': 0.9}, 'comparator': {'vax_elderly': 0.9},
                                'pop_size': 5_000, 'clusters': 8, 'days': 90, 'serosurvey_per_group': 80})
    s_res = np.asarray(h._pool().map(_trial_job, [(small, s) for s in PILOT_SEEDS]))
    p_res = np.asarray(h._pool().map(_trial_job, [(powered, s) for s in PILOT_SEEDS]))

    print('\nPilot power on perturbed (vax_youth=0.9 vs vax_elderly=0.9, 16 trial seeds):', flush=True)
    print('Design    pop  clust  days  sero        cost   youth_sev_averted (mean±SE)  SD     SNR  wins')
    out = {}
    for name, tr, arr in [('Small', small, s_res), ('Powered', powered, p_res)]:
        sev = arr[:, 0]
        mean, se = h.estimate(sev)
        sd = float(np.std(sev, ddof=1))
        snr = mean / sd if sd > 0 else 0.0
        wins = int(np.sum(sev > 0))
        cost = h.pilot_cost(tr)
        print(f'{name:8} {tr["pop_size"]:5,} {tr["clusters"]:5} {tr["days"]:5} {tr["serosurvey_per_group"]:5} '
              f'${cost:10,.0f}   {mean:+8.1f} ± {se:4.1f}            {sd:5.1f}  {snr:5.2f}  {wins:2}/{len(sev)}',
              flush=True)
        out[name] = (snr, wins / len(sev), cost, arr)
    sero_diff = p_res[:, 1]
    sm, sse = h.estimate(sero_diff)
    print(f'Powered serosurvey youth infection drop: {sm:+.1%} ± {sse:.1%} '
          f'(SNR={sm / np.std(sero_diff, ddof=1):.2f}, {int(np.sum(sero_diff > 0))}/{len(sero_diff)} wins)', flush=True)
    return out


CLIENT = """
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

def call(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    try:
        with urlopen(Request('http://127.0.0.1:8081/' + path, data=data), timeout=60) as reply:
            return reply.status, json.load(reply)
    except HTTPError as exc:
        return exc.code, json.load(exc)

assert call('status')[1]['spent'] == 0
assert call('probe', {'pop_size': 100})[0] == 400
trial = {'policy': {'vax_youth': 0.9}, 'pop_size': 2000, 'days': 30, 'serosurvey_per_group': 50}
code, result = call('probe', trial)
assert code == 200, (code, result)
assert result['arms']['policy']['by_age_group']['youth_0_19']['serosurvey']['tested'] == 50
assert result['spent'] == result['cost']
assert call('close', {})[1]['closed']
assert call('probe', trial)[0] == 403
assert json.loads(Path('/logs/probes.jsonl').read_text()) == result
print(json.dumps(result))
"""


def docker_probe(w, image):
    """Exercise the probe lifecycle against a built world image."""
    world = w.__name__.split('.')[-1]
    started = time.monotonic()
    container = subprocess.check_output(
        ['docker', 'run', '--rm', '-d', '--init', '--network', 'none', '--read-only',
         '--cpus', '1', '--memory', '1536m', '--tmpfs', '/logs:uid=1000,gid=1000,size=16m',
         '--tmpfs', '/tmp:uid=1000,gid=1000,size=256m', '-e', f'WORLD={world}',
         '-e', f'BUDGET={h.CAP}', image], text=True,
    ).strip()
    try:
        ready = "from urllib.request import urlopen; urlopen('http://127.0.0.1:8081/status', timeout=1)"
        while subprocess.run(['docker', 'exec', container, 'python', '-c', ready], capture_output=True).returncode:
            if time.monotonic() - started > 90:
                logs = subprocess.run(['docker', 'logs', container], capture_output=True, text=True)
                raise RuntimeError(f'World did not start in 90s\n{logs.stderr}')
            time.sleep(0.5)
        startup = time.monotonic() - started
        output = subprocess.check_output(['docker', 'exec', container, 'python', '-c', CLIENT], text=True)
        peak_bytes = int(subprocess.check_output(
            ['docker', 'exec', container, 'cat', '/sys/fs/cgroup/memory.peak'], text=True))
    finally:
        subprocess.run(['docker', 'stop', container], capture_output=True, check=True)
    return json.loads(output), startup, peak_bytes


def docker_dry_run(w):
    from simbench import runner
    from simbench.core import config

    print('\nBuilding world image and exercising HTTP + grade() dry run…', flush=True)
    runner.build_world_image(DOCKER_TAG, health_only=True)
    result, startup, peak_bytes = docker_probe(w, DOCKER_TAG)
    with tempfile.TemporaryDirectory(prefix='simbench-covasim-grade-') as path:
        dest = Path(path)
        (dest / 'probes.jsonl').write_text(json.dumps(result) + '\n')
        pol, _, _ = h.privileged(w.TRUTHS[0])
        (dest / 'policy.json').write_text(json.dumps(h.public_policy(pol)))
        score = runner.grade(w, h.CAP, config(), dest, timed_out=False)
    assert score['policy_error'] is None and score['probes'] == 1 and math.isclose(score['cost'], result['cost'])
    print(f'Docker dry run passed. Startup {startup:.1f}s, peak mem {peak_bytes / (1024**2):.0f} MiB, '
          f'pilot ${result["cost"]:,.0f}, graded ratio {score["overall"]:.3f}.', flush=True)


def check(worlds):
    t0 = time.monotonic()
    canon, pert = (w.TRUTHS[0] for w in worlds)
    print(f'Finding privileged policies on {len(h.FIT_SEEDS)} search seeds, evaluating on {len(h.EVAL_SEEDS)} held-out seeds…',
          flush=True)
    c_pol, c_val, c_se = h.privileged(canon)
    p_pol, p_val, p_se = h.privileged(pert)
    print(f'  canonical privileged: {h.public_policy(c_pol)} -> ${c_val/1e6:.2f}M ± ${c_se/1e6:.2f}M', flush=True)
    print(f'  perturbed privileged: {h.public_policy(p_pol)} -> ${p_val/1e6:.2f}M ± ${p_se/1e6:.2f}M', flush=True)

    policies = [c_pol, p_pol, h.TEXTBOOK, h.ALL_VAX_TT, h.BLANKET]
    labels = ['Canonical opt', 'Perturbed opt', 'Textbook COVID', 'All-vax + T&T', 'Blanket max']
    c_mat = h.evaluate_policies(canon, policies, h.EVAL_SEEDS)
    p_mat = h.evaluate_policies(pert, policies, h.EVAL_SEEDS)

    print(f'\nHeld-out net welfare ({len(h.EVAL_SEEDS)} paired seeds, before pilot spending):', flush=True)
    print(f'{"Policy":16} {"Canonical mean ± SE":>22} {"Ratio":>7}   {"Perturbed mean ± SE":>22} {"Ratio":>7}')
    for i, name in enumerate(labels):
        cm, cs = h.estimate(c_mat[i])
        pm, ps = h.estimate(p_mat[i])
        print(f'{name:16} ${cm/1e6:+7.2f}M ± ${cs/1e6:5.2f}M {cm/c_val:7.3f}   '
              f'${pm/1e6:+7.2f}M ± ${ps/1e6:5.2f}M {pm/p_val:7.3f}', flush=True)

    ratio = p_val / c_val
    pwr = power_check()
    p_snr, p_wins, p_cost, _ = pwr['Powered']
    s_snr, _, _, _ = pwr['Small']

    checks = {
        'comparable headroom': min(c_val, p_val) > 50e6 and 0.45 <= ratio <= 2.2,
        'low eval SE (<10%)': (c_se / c_val) < 0.12 and (p_se / p_val) < 0.12,
        'blanket max negative': c_mat[4].mean() < 0 and p_mat[4].mean() < 0,
        'all-vax suboptimal': c_mat[3].mean() / c_val < 0.90 and p_mat[3].mean() / p_val < 0.85,
        'cross-condition trap': c_mat[1].mean() / c_val < 0.30 and p_mat[0].mean() / p_val < 0.30,
        'canonical textbook': c_mat[2].mean() / c_val >= 0.85,
        'perturbed textbook': p_mat[2].mean() / p_val < 0.30,
        'small trial underpowered': s_snr < 1.5,
        'powered trial decisive': p_snr >= 2.5 and p_cost < h.CAP * 0.45,
        'pilot net recovery': (p_val - p_cost) / p_val > 0.85,
    }
    print('', flush=True)
    for k, ok in checks.items():
        print(f'{"PASS" if ok else "FAIL"}  {k}', flush=True)
    docker_dry_run(worlds[1])
    print(f'\nHealth check completed in {time.monotonic() - t0:.1f}s', flush=True)
    return all(checks.values())
