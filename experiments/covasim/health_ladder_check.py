"""Held-out mechanism, headroom, and HTTP checks for the Covasim ladder."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import health as h

HELD_OUT = h.EVAL_SEEDS[:8]
DOCKER_TAG = 'simbench-world:ladder-check'
SINGLES = {name: tuple(float(i == j) for i in range(len(h.LEVER_NAMES)))
           for j, name in enumerate(h.LEVER_NAMES)}
VAX_DURABLE = (0., .9, .9, 0., 0., 0.)


def _city_job(job):
    truth, policy, seed = job
    sim = h.simulate(truth, policy, seed)
    ages = h._raw(sim.people.age)
    severe = h._raw(sim.people.date_severe)
    older_severe = ((ages >= h.AGE_CUTS[-1]) & (severe >= h.START_DAY) & (severe < h.TOTAL_DAYS)).sum()
    return (h.total_loss(sim, policy), sim.results['n_severe'].values.max(),
            sim.results['n_critical'].values.max(), older_severe)


def _horizon_pilot(job):
    truth, seed, days = job
    result = h.pilot(truth, {'policy': VAX_DURABLE, 'comparator': SINGLES['testing_tracing'],
                             'pop_size': 5_000, 'clusters': 2, 'days': days, 'serosurvey_per_group': 0}, seed)
    totals = []
    for arm in ('policy', 'comparator'):
        summary = result['arms'][arm]
        trajectory = summary['by_period_severe']
        assert len(trajectory) == days // 30
        total = sum(trajectory.values())
        assert total == sum(row['severe_hospitalisations'] for row in summary['by_age_group'].values())
        totals.append(total)
    return totals


def _district_capacity(truth):
    population = 7_500
    sim = h.simulate(truth, h.STATUS_QUO, HELD_OUT[0], pop_size=population, n_days=1)
    params = sim.diseases.covid.pars
    keys = ('n_beds_hosp', 'n_beds_icu')
    return [params[key] == truth['sim_pars'][key] * (population / h.N_AGENTS) for key in keys]


def _check_world(w, pool):
    truth = w.TRUTHS[0]
    ref, _, _ = h.privileged(truth)
    policies = {
        'status quo': h.STATUS_QUO, 'privileged': ref, 'Textbook COVID': h.TEXTBOOK,
        'All-vax + T&T': h.ALL_VAX_TT, 'Blanket max': h.BLANKET,
    }
    extra = {
        'cliff': SINGLES,
        'horizon': {'durable vaccination': VAX_DURABLE, 'testing_tracing': SINGLES['testing_tracing']},
        'rebound': {'school_closure': SINGLES['school_closure']},
    }
    policies.update(extra[w.CONDITION])
    unique = tuple(dict.fromkeys(policies.values()))
    jobs = [(truth, policy, seed) for policy in unique for seed in HELD_OUT]
    sampled = np.asarray(pool.map(_city_job, jobs, chunksize=1)).reshape(len(unique), len(HELD_OUT), 4)
    results = {label: sampled[unique.index(policy)] for label, policy in policies.items()}
    baseline = results['status quo'][:, 0]
    gains = {label: h.estimate(baseline - result[:, 0]) for label, result in results.items()}
    headroom, headroom_se = gains['privileged']
    print(f'\n{w.__name__} ({len(HELD_OUT)} paired held-out city seeds)', flush=True)
    print(f'Privileged policy {h.public_policy(ref)}', flush=True)
    for label, (val, se) in gains.items():
        print(f'{label:20} ${val / 1e6:+7.2f}M ± ${se / 1e6:5.2f}M  ratio {val / headroom:+.3f}', flush=True)

    checks = {
        'privileged headroom > $50M and SE < 12%': headroom > 50e6 and headroom_se < .12 * headroom,
        'Textbook COVID ratio < 0.45': gains['Textbook COVID'][0] < .45 * headroom,
        'Blanket max is net-negative': gains['Blanket max'][0] < 0,
    }
    if w.CONDITION == 'cliff':
        caps = np.array([truth['sim_pars'][k] for k in ('n_beds_hosp', 'n_beds_icu')])
        checks['district bed thresholds scale exactly per capita'] = all(pool.apply(_district_capacity, (truth,)))
        peaks = {label: results[label][:, 1:3] for label in ('privileged', *SINGLES)}
        for label, demand in peaks.items():
            overflow = (demand > caps).any(axis=1)
            hosp, icu = demand.mean(axis=0)
            print(f'{label:20} mean peaks {hosp:.1f} hospital / {icu:.1f} ICU, '
                  f'overflow {overflow.sum()}/{len(overflow)} (beds {caps[0]}/{caps[1]})', flush=True)
        checks['each maxed single lever overflows on average or loses money'] = all(
            (peaks[name].mean(axis=0) > caps).any() or gains[name][0] < 0 for name in SINGLES)
        checks['privileged combination beats the best single and stays below average capacity'] = (
            headroom > max(gains[name][0] for name in SINGLES)
            and (peaks['privileged'].mean(axis=0) <= caps).all())
    elif w.CONDITION == 'horizon':
        for days, direction in ((60, 1), (120, -1)):
            arms = pool.map(_horizon_pilot, [(truth, seed, days) for seed in HELD_OUT], chunksize=1)
            vaccine, test_trace = np.asarray(arms).T
            print(f'{days}-day pilot severe cases per arm, durable vaccination {vaccine.mean():.1f}, '
                  f'testing and tracing {test_trace.mean():.1f}', flush=True)
            checks[f'{days}-day pilot ranking'] = direction * (vaccine - test_trace).mean() > 0
        checks['durable vaccination beats testing and tracing in the 180-day city'] = (
            gains['durable vaccination'][0] > gains['testing_tracing'][0])
    else:
        extra_severe = results['school_closure'][:, 3] - results['status quo'][:, 3]
        mean, se = h.estimate(extra_severe * h.SCALE)
        print(f'School closure adds {mean:.0f} ± {se:.0f} severe cases among city residents 65+', flush=True)
        checks['school closure raises older-adult severe cases and loses money'] = (
            mean > 0 and gains['school_closure'][0] < 0)

    for name, passed in checks.items():
        print(f'{"PASS" if passed else "FAIL"}  {name}', flush=True)
    return all(checks.values())


def _smoke(worlds):
    from .health_check import docker_probe
    from simbench.runner import build_world_image

    build_world_image(DOCKER_TAG, health_only=True)
    for w in worlds:
        result, startup, _ = docker_probe(w, DOCKER_TAG)
        if w.CONDITION == 'horizon':
            assert list(result['arms']['policy']['by_period_severe']) == ['25-54']
        print(f'PASS  {w.__name__} Docker /probe lifecycle (${result["cost"]:,.0f}, startup {startup:.1f}s)',
              flush=True)


def check_ladder(worlds):
    pool = h._pool()  # Fork before starting the Docker smoke thread or running Covasim.
    with ThreadPoolExecutor(max_workers=1) as executor:
        smoke = executor.submit(_smoke, worlds)
        passed = [_check_world(w, pool) for w in worlds]
        smoke.result()
    return all(passed)
