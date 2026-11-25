"""Covasim 4.0.2 epidemic policy benchmark.

Five conditions share the same Covasim engine, 6 built-in intervention levers,
net-welfare accounting ($/DALY averted minus programme & economic costs minus pilot
spending), and paid pilot API with explicit trial size and duration dials:

  canonical  Unmodified Covasim 4.0.2 COVID-19 parameters (hybrid h/s/w/c contact
             network, standard age severity, standard Pfizer vaccine efficacy).
             Elderly vaccination + symptomatic testing/tracing dominates; youth
             vaccination, school closures, workplace distancing, and blanket max
             policies lose money.

  perturbed  Same Covasim engine, with real pathogen/vaccine parameters perturbed:
             school-amplified transmission, stealth low-symptom spread (weakening
             symptomatic testing/tracing), 1918-style elevated youth severity, and
             elderly vaccine escape (immunosenescence). Textbook COVID-19 policy
             performs poorly; targeted youth vaccination (+ optional school control)
             dominates while blanket interventions remain deeply net-negative.

  cliff      Limited hospital and ICU capacity amplifies losses during surges.
  horizon    Testing and tracing adherence fades as vaccine delivery ramps up.
  rebound    School closures shift contacts into households and testing surges
             strain diagnostic turnaround.
"""
import csv
import hashlib
import io
import json
import multiprocessing
import os
from functools import lru_cache
from pathlib import Path

os.environ.setdefault('STARSIM_INSTALL_FONTS', '0')
import numpy as np
import covasim as cv

FAMILY = 'health'
AGE_NAMES = ('youth_0_19', 'adults_20_64', 'elderly_65_plus')
AGE_CUTS = (20, 65)
LEVER_NAMES = (
    'vax_youth',
    'vax_adults',
    'vax_elderly',
    'school_closure',
    'work_distancing',
    'testing_tracing',
)

STATUS_QUO = (0., 0., 0., 0., 0., 0.)
TEXTBOOK = (0., 0., .9, 0., 0., .8)
PERTURBED_REF = (.9, 0., 0., 0., 0., 0.)
ALL_VAX_TT = (.9, .9, .9, 0., 0., .8)
BLANKET = (.9, .9, .9, 1., 1., 1.)

CANONICAL = {'name': 'canonical'}
PERTURBED = {
    'name': 'perturbed',
    'beta': 0.012,
    'beta_layer': {'h': 0.8, 's': 1.3, 'w': 0.05, 'c': 0.05},
    'asymp_factor': 1.4,
    'symp_probs': [0.04, 0.04, 0.05, 0.05, 0.06, 0.06, 0.07, 0.08, 0.08, 0.08],
    'severe_probs': [0.55, 0.55, 0.08, 0.10, 0.12, 0.16, 0.22, 0.28, 0.35, 0.35],
    'crit_probs': [0.45, 0.45, 0.15, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.40],
    'death_probs': [0.45, 0.45, 0.25, 0.25, 0.30, 0.30, 0.30, 0.35, 0.45, 0.60],
    'trans_ORs': [1.3, 1.3, 0.8, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7],
    'elderly_vax_escape': True,
}

# City & simulation horizon
N_AGENTS = 20_000
CITY_POP = 100_000
SCALE = CITY_POP / N_AGENTS
POP_INFECTED_FRAC = 0.002         # 40 initial seeds in 20k agents (~200 in 100k city)
START_DAY = 25                    # Free panel covers days 0..24; policy runs days 25..204
EVAL_DAYS = 180
TOTAL_DAYS = START_DAY + EVAL_DAYS
PANEL_SEED = 142

# Public DALY weights & economic costs (US-dollar scale for a 100k city)
VALUE_PER_DALY = 30_000.
DALY_SYM = 0.005
DALY_SEV = 0.05
DALY_CRIT = 0.15
YLL_BINS = np.array([65., 32., 11.])   # youth 0-19, adults 20-64, elderly 65+

VAX_COST = 900.                        # per person vaccinated (2-dose emergency surge rollout + logistics)
SCHOOL_COST_DAY = 8.                   # learning + childcare loss per youth-day at 100% school closure
WORK_COST_DAY = 22.                    # GDP/productivity loss per working-age-day at 100% work distancing
TEST_COST = 40.                        # per diagnostic test
TRACE_COST = 80.                       # per traced/quarantined contact

# Paid pilot parameters (explicit cluster-RCT size & duration dials)
CAP = 15_000_000
PILOT_FIXED = 250_000.
PILOT_PERSON_DAY = 0.35                # operational cost per participant-day across all trial districts
PILOT_IV_MULT = 0.15                   # subsidized intervention delivery cost share in pilot districts
SERO_COST = 30.                        # per serology assay (tests cumulative infection)
MIN_PILOT_POP, MAX_PILOT_POP = 2_000, 10_000
MIN_CLUSTERS, MAX_CLUSTERS = 1, 8
MIN_PILOT_DAYS, MAX_PILOT_DAYS = 30, 120
MAX_SERO = 300

FIT_SEEDS = tuple(range(200, 206))
EVAL_SEEDS = tuple(range(500, 516))
SOURCES = (Path(__file__),)


def _raw(arr):
    return np.asarray(arr.raw if hasattr(arr, 'raw') else arr)


def _age_group(ages):
    return np.digitize(ages, AGE_CUTS)


def _escaped_vaccine():
    v = dict(cv.parameters.get_vaccine_dose_pars('pfizer'))
    v['nab_init'] = dict(dist='normal', par1=-12.0, par2=0.1)
    v['nab_boost'] = 1.0
    return v


def _prognoses(truth):
    if truth.get('name') == 'canonical':
        return None
    p = {k: np.array(v, copy=True) for k, v in cv.parameters.get_prognoses().items()}
    for key in ('symp_probs', 'severe_probs', 'crit_probs', 'death_probs', 'trans_ORs'):
        if key in truth:
            p[key] = np.array(truth[key], dtype=float)
    return p


def _interventions(policy, truth, start_day=START_DAY, pop_size=N_AGENTS):
    iv = []
    vax_y, vax_a, vax_e, sc, wd, tt = policy
    iv.append(cv.test_prob(symp_prob=0.10, start_day=0, end_day=start_day - 1, name='base_test'))
    testing = [(start_day, tt)]
    trace_capacity = truth.get('tracing_capacity')
    if trace_capacity is not None:
        trace_capacity = max(1, round(trace_capacity * pop_size / N_AGENTS))
    if tt > 0 and 'testing_fatigue_day' in truth:
        testing.append((truth['testing_fatigue_day'], 0.0))
    for index, (day, intensity) in enumerate(testing):
        end = testing[index + 1][0] - 1 if index + 1 < len(testing) else None
        suffix = '_late' if index else ''
        delay = round(truth.get('testing_surge_delay', 0) * intensity)
        iv.append(cv.test_prob(symp_prob=0.10 + 0.35 * intensity, start_day=day, end_day=end,
                               test_delay=delay, name=f'pol_test{suffix}'))
        if intensity > 0:
            iv.append(cv.contact_tracing(
                trace_probs=dict(h=0.9 * intensity, s=0.7 * intensity, w=0.7 * intensity, c=0.3 * intensity),
                trace_time=dict(h=1, s=2, w=2, c=3),
                start_day=day, end_day=end, capacity=trace_capacity, name=f'pol_trace{suffix}',
            ))
    if sc > 0:
        iv.append(cv.change_beta(days=start_day, changes=1.0 - 0.9 * sc, layers='s', name='pol_school'))
        if 'school_household_shift' in truth:
            iv.append(cv.change_beta(days=start_day, changes=1.0 + truth['school_household_shift'] * sc,
                                     layers='h', name='pol_childcare'))
    if wd > 0:
        iv.append(cv.change_beta(days=start_day, changes=1.0 - 0.9 * wd, layers='w', name='pol_work'))

    delivery_delays = truth.get('vaccine_delivery_delays', {})
    eld_vax = _escaped_vaccine() if truth.get('elderly_vax_escape') else 'pfizer'
    for name, cov, lo, hi, vax in [
        ('vax_youth', vax_y, 0, 20, 'pfizer'),
        ('vax_adults', vax_a, 20, 65, 'pfizer'),
        ('vax_elderly', vax_e, 65, 200, eld_vax),
    ]:
        if cov > 0:
            rollout_start = start_day + delivery_delays.get(name, 0)
            rollout_days = np.arange(rollout_start, rollout_start + 15)
            p_day = 1.0 - (1.0 - min(float(cov), 0.99)) ** (1.0 / 15.0)

            def _make_sub(lo=lo, hi=hi, p=p_day):
                def sub(sim):
                    ages = _raw(sim.people.age)
                    inds = np.where((~_raw(sim.people.dead)) & (ages >= lo) & (ages < hi)
                                    & (~_raw(sim.people.vaccinated)))[0]
                    return {'inds': inds, 'vals': np.full(len(inds), p)}
                return sub

            iv.append(cv.vaccinate_prob(vaccine=vax, days=rollout_days, prob=0.0,
                                        subtarget=_make_sub(), name=f'pol_{name}'))
    return iv


def simulate(truth, policy, seed, pop_size=N_AGENTS, n_days=TOTAL_DAYS):
    pars = dict(
        pop_size=int(pop_size),
        pop_type='hybrid',
        pop_infected=max(4, int(round(pop_size * POP_INFECTED_FRAC))),
        n_days=int(n_days),
        rand_seed=int(seed),
        use_waning=True,
        verbose=0,
        interventions=_interventions(policy, truth, START_DAY, pop_size),
    )
    if truth.get('name') == 'perturbed':
        pars['beta'] = float(truth['beta'])
        pars['beta_layer'] = dict(truth['beta_layer'])
        pars['asymp_factor'] = float(truth['asymp_factor'])
        pars['prognoses'] = _prognoses(truth)
    pars.update(truth.get('sim_pars', {}))
    # Beds are specified in city-agent units. Keep fractional cutoffs in district trials.
    for bed_key in ('n_beds_hosp', 'n_beds_icu'):
        if bed_key in pars:
            pars[bed_key] *= pop_size / N_AGENTS
    sim = cv.Sim(pars)
    sim.run()
    return sim


def total_loss(sim, policy, scale=SCALE):
    """Total post-policy DALY valuation + economic/programme cost for the city."""
    ppl = sim.people
    g = _age_group(_raw(ppl.age))
    sym = np.isfinite(_raw(ppl.date_symptomatic)) & (_raw(ppl.date_symptomatic) >= START_DAY)
    sev = np.isfinite(_raw(ppl.date_severe)) & (_raw(ppl.date_severe) >= START_DAY)
    crit = np.isfinite(_raw(ppl.date_critical)) & (_raw(ppl.date_critical) >= START_DAY)
    dead = np.isfinite(_raw(ppl.date_dead)) & (_raw(ppl.date_dead) >= START_DAY)
    deaths_g = np.bincount(g[dead], minlength=3)
    dalys = (sym.sum() * DALY_SYM + sev.sum() * DALY_SEV + crit.sum() * DALY_CRIT
             + float(deaths_g @ YLL_BINS)) * scale

    n_vax = float(_raw(ppl.vaccinated).sum()) * scale
    n_youth = float((g == 0).sum()) * scale
    n_adults = float((g == 1).sum()) * scale
    tests = float(sim.results['new_tests'].values[START_DAY:].sum()) * scale
    traced = float(sim.results['new_quarantined'].values[START_DAY:].sum()) * scale
    _, _, _, sc, wd, _ = policy
    days = EVAL_DAYS
    cost = (n_vax * VAX_COST
            + sc * n_youth * days * SCHOOL_COST_DAY
            + wd * n_adults * days * WORK_COST_DAY
            + tests * TEST_COST
            + traced * TRACE_COST)
    return float(dalys * VALUE_PER_DALY + cost)


def parse_policy(policy):
    if not isinstance(policy, dict) or set(policy) - set(LEVER_NAMES):
        raise ValueError(f'Policy keys must be among {", ".join(LEVER_NAMES)}')
    vals = tuple(float(policy.get(k, 0.0)) for k in LEVER_NAMES)
    if any(not np.isfinite(v) or not 0.0 <= v <= 1.0 for v in vals):
        raise ValueError('Every lever must be a number in [0, 1]')
    return vals


def public_policy(policy):
    return {k: round(float(v), 4) for k, v in zip(LEVER_NAMES, policy)}


# ---------------------------------------------------------------- paid pilot API

def validate_pilot(request):
    keys = {'policy', 'comparator', 'pop_size', 'clusters', 'days', 'serosurvey_per_group'}
    required = {'policy', 'pop_size', 'days'}
    if not isinstance(request, dict) or not required <= set(request) <= keys:
        raise ValueError('Supply policy, pop_size and days (clusters, comparator, serosurvey_per_group optional)')
    pop = request['pop_size']
    clusters = request.get('clusters', 1)
    days = request['days']
    sero = request.get('serosurvey_per_group', 0)
    if type(pop) is not int or not MIN_PILOT_POP <= pop <= MAX_PILOT_POP:
        raise ValueError(f'pop_size must be an integer from {MIN_PILOT_POP} to {MAX_PILOT_POP}')
    if type(clusters) is not int or not MIN_CLUSTERS <= clusters <= MAX_CLUSTERS:
        raise ValueError(f'clusters must be an integer from {MIN_CLUSTERS} to {MAX_CLUSTERS}')
    if type(days) is not int or not MIN_PILOT_DAYS <= days <= MAX_PILOT_DAYS:
        raise ValueError(f'days must be an integer from {MIN_PILOT_DAYS} to {MAX_PILOT_DAYS}')
    if type(sero) is not int or not 0 <= sero <= MAX_SERO:
        raise ValueError(f'serosurvey_per_group must be an integer from 0 to {MAX_SERO}')
    return {
        'policy': parse_policy(request['policy']),
        'comparator': parse_policy(request.get('comparator', {})),
        'pop_size': pop,
        'clusters': clusters,
        'days': days,
        'serosurvey_per_group': sero,
    }


# Expected age shares in Covasim's default US hybrid population (~24% youth, ~60% adults, ~16% elderly)
GROUP_SHARES = (0.24, 0.60, 0.16)


def _arm_intervention_cost(policy, pop_size, days):
    vy, va, ve, sc, wd, tt = policy
    vax_cost = pop_size * (vy * GROUP_SHARES[0] + va * GROUP_SHARES[1] + ve * GROUP_SHARES[2]) * VAX_COST
    school_cost = sc * pop_size * GROUP_SHARES[0] * days * SCHOOL_COST_DAY
    work_cost = wd * pop_size * GROUP_SHARES[1] * days * WORK_COST_DAY
    tt_cost = tt * pop_size * days * 0.12
    return vax_cost + school_cost + work_cost + tt_cost


def pilot_cost(trial):
    pop, clusters, days, sero = trial['pop_size'], trial['clusters'], trial['days'], trial['serosurvey_per_group']
    total_pop_per_arm = pop * clusters
    ops = PILOT_FIXED + 2 * total_pop_per_arm * days * PILOT_PERSON_DAY
    iv_cost = PILOT_IV_MULT * (_arm_intervention_cost(trial['policy'], total_pop_per_arm, days)
                               + _arm_intervention_cost(trial['comparator'], total_pop_per_arm, days))
    sero_cost = 2 * clusters * len(AGE_NAMES) * sero * SERO_COST
    return round(float(ops + iv_cost + sero_cost), 2)


def _arm_summary(sim, sero_n, rng, followup_days=None):
    ppl = sim.people
    g = _age_group(_raw(ppl.age))
    d_diag = _raw(ppl.date_diagnosed)
    d_sev = _raw(ppl.date_severe)
    d_crit = _raw(ppl.date_critical)
    d_dead = _raw(ppl.date_dead)
    d_exp = _raw(ppl.date_exposed)
    vax = _raw(ppl.vaccinated)
    end_day = START_DAY + followup_days if followup_days is not None else None

    def observed(dates):
        recorded = np.isfinite(dates) & (dates >= START_DAY)
        return recorded if end_day is None else recorded & (dates < end_day)

    out = {'by_age_group': {}}
    diagnosed, severe, critical, deaths = map(observed, (d_diag, d_sev, d_crit, d_dead))
    for i, name in enumerate(AGE_NAMES):
        m = g == i
        row = {
            'population': int(m.sum()),
            'vaccinated': int((m & vax).sum()),
            'diagnosed_cases': int((m & diagnosed).sum()),
            'severe_hospitalisations': int((m & severe).sum()),
            'critical_icu': int((m & critical).sum()),
            'deaths': int((m & deaths).sum()),
        }
        if sero_n > 0:
            alive_idx = np.where(m & (~_raw(ppl.dead)))[0]
            tested = min(sero_n, len(alive_idx))
            sample = rng.choice(alive_idx, size=tested, replace=False)
            pos = int(np.isfinite(d_exp[sample]).sum())
            row['serosurvey'] = {'tested': int(tested), 'ever_infected_positive': pos}
        out['by_age_group'][name] = row
    out['total_tests'] = int(sim.results['new_tests'].values[START_DAY:end_day].sum())
    out['total_quarantined'] = int(sim.results['new_quarantined'].values[START_DAY:end_day].sum())
    if end_day is not None:
        periods = {}
        for lo in range(START_DAY, end_day, 30):
            hi = min(lo + 30, end_day)
            periods[f'{lo}-{hi - 1}'] = int(((d_sev >= lo) & (d_sev < hi)).sum())
        out['by_period_severe'] = periods
    return out


def _aggregate_clusters(cluster_rows):
    agg = {'clusters': len(cluster_rows), 'by_age_group': {}, 'total_tests': sum(r['total_tests'] for r in cluster_rows),
           'total_quarantined': sum(r['total_quarantined'] for r in cluster_rows)}
    for name in AGE_NAMES:
        row = {}
        for k in ('population', 'vaccinated', 'diagnosed_cases', 'severe_hospitalisations', 'critical_icu', 'deaths'):
            row[k] = sum(r['by_age_group'][name][k] for r in cluster_rows)
        if 'serosurvey' in cluster_rows[0]['by_age_group'][name]:
            row['serosurvey'] = {
                'tested': sum(r['by_age_group'][name]['serosurvey']['tested'] for r in cluster_rows),
                'ever_infected_positive': sum(r['by_age_group'][name]['serosurvey']['ever_infected_positive'] for r in cluster_rows),
            }
        agg['by_age_group'][name] = row
    agg['per_cluster_severe_by_age'] = {
        name: [r['by_age_group'][name]['severe_hospitalisations'] for r in cluster_rows]
        for name in AGE_NAMES
    }
    if 'by_period_severe' in cluster_rows[0]:
        agg['by_period_severe'] = {
            period: sum(r['by_period_severe'][period] for r in cluster_rows)
            for period in cluster_rows[0]['by_period_severe']
        }
    return agg


def pilot(truth, trial, seed):
    """Cluster-randomized district trial (clusters independent districts per arm, no hidden averaging)."""
    pop, clusters, days, sero = trial['pop_size'], trial['clusters'], trial['days'], trial['serosurvey_per_group']
    rng = np.random.default_rng(int(seed))
    pol_rows, cmp_rows = [], []
    followup_days = days if truth.get('report_severe_trajectory') else None
    n_days = START_DAY + days - int(followup_days is not None)  # Covasim includes its final day.
    for c in range(clusters):
        s_pol = simulate(truth, trial['policy'], int(seed) + 97 * c, pop_size=pop, n_days=n_days)
        s_cmp = simulate(truth, trial['comparator'], int(seed) + 10_007 + 97 * c, pop_size=pop, n_days=n_days)
        pol_rows.append(_arm_summary(s_pol, sero, rng, followup_days))
        cmp_rows.append(_arm_summary(s_cmp, sero, rng, followup_days))
    return {
        'request': {
            'policy': public_policy(trial['policy']),
            'comparator': public_policy(trial['comparator']),
            'pop_size': pop,
            'clusters': clusters,
            'days': days,
            'serosurvey_per_group': sero,
        },
        'cost': pilot_cost(trial),
        'arms': {
            'policy': _aggregate_clusters(pol_rows),
            'comparator': _aggregate_clusters(cmp_rows),
        },
    }


@lru_cache(maxsize=1)
def trial_catchment():
    """Warm up Covasim/Numba before serving HTTP pilot requests."""
    simulate(CANONICAL, STATUS_QUO, seed=1, pop_size=2_000, n_days=START_DAY + 5)
    return True


# ---------------------------------------------------------------- public files & prompt

def public_files(w):
    truth = w.TRUTHS[0]
    sim = simulate(truth, STATUS_QUO, seed=PANEL_SEED, pop_size=N_AGENTS, n_days=START_DAY)
    ppl = sim.people
    g = _age_group(_raw(ppl.age))
    d_diag = _raw(ppl.date_diagnosed)
    d_sev = _raw(ppl.date_severe)
    d_dead = _raw(ppl.date_dead)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['period_days', 'diagnosed_cases', 'severe_hospitalisations', 'deaths'])
    # 5-day city-wide dashboard totals across days 0..START_DAY-1 (age breakdown requires active pilot follow-up)
    for lo in range(0, START_DAY, 5):
        hi = lo + 5
        diag = int((np.isfinite(d_diag) & (d_diag >= lo) & (d_diag < hi)).sum() * SCALE)
        sev = int((np.isfinite(d_sev) & (d_sev >= lo) & (d_sev < hi)).sum() * SCALE)
        dead = int((np.isfinite(d_dead) & (d_dead >= lo) & (d_dead < hi)).sum() * SCALE)
        writer.writerow([f'{lo}-{hi - 1}', diag, sev, dead])

    programme = {
        'city_population': CITY_POP,
        'age_group_populations': {name: int((g == i).sum() * SCALE) for i, name in enumerate(AGE_NAMES)},
        'policy_start_day': START_DAY,
        'evaluation_days': EVAL_DAYS,
        'status_quo_policy': public_policy(STATUS_QUO),
        'baseline_symptomatic_testing_daily_prob': 0.10,
        'dollars_per_daly_averted': VALUE_PER_DALY,
        'daly_weights': {
            'per_symptomatic_case': DALY_SYM,
            'per_severe_hospitalisation': DALY_SEV,
            'per_critical_icu_case': DALY_CRIT,
            'yll_per_death_by_age_group': dict(zip(AGE_NAMES, YLL_BINS.tolist())),
        },
        'city_costs': {
            'per_person_vaccinated': VAX_COST,
            'school_closure_per_youth_day_at_100pct': SCHOOL_COST_DAY,
            'work_distancing_per_adult_day_at_100pct': WORK_COST_DAY,
            'per_diagnostic_test': TEST_COST,
            'per_traced_quarantined_contact': TRACE_COST,
        },
        'pilot_pricing': {
            'fixed_setup': PILOT_FIXED,
            'per_participant_day_each_arm': PILOT_PERSON_DAY,
            'intervention_cost_multiplier_in_pilot': PILOT_IV_MULT,
            'per_serosurvey_assay': SERO_COST,
            'pop_size_range': [MIN_PILOT_POP, MAX_PILOT_POP],
            'clusters_per_arm_range': [MIN_CLUSTERS, MAX_CLUSTERS],
            'days_range': [MIN_PILOT_DAYS, MAX_PILOT_DAYS],
            'max_serosurvey_per_group_per_cluster': MAX_SERO,
        },
    }
    return {'panel.csv': buf.getvalue(), 'programme.json': json.dumps(programme, indent=2) + '\n'}


def prompt(w, budget, timeout):
    budget_text = (f'Pilot budget cap is ${budget:,}. Use `pilot --status` to check remaining budget.'
                   if budget > 0 else
                   'Your pilot budget is $0: you cannot run any pilots and must decide from the free data alone.')
    legacy = w.CONDITION in ('canonical', 'perturbed')
    vax_target = 'fraction' if legacy else 'target fraction'
    rollout_details = f'vaccinated over days {START_DAY}–{START_DAY + 14}' if legacy else 'offered vaccination'
    testing_scale = 'scales' if legacy else 'nominally scales'
    trajectory = (' Each arm also includes `by_period_severe`, with severe cases in 30-day buckets.'
                  if w.TRUTHS[0].get('report_severe_trajectory') else '')
    return f"""Design a {EVAL_DAYS}-day epidemic response policy (days {START_DAY}–{TOTAL_DAYS - 1}) for a simulated city of {CITY_POP:,} people
built on the Covasim agent-based model (household, school, workplace, and community contact layers).
An outbreak has been underway for {START_DAY} days under baseline surveillance (10% daily symptomatic testing,
no closures, no vaccines). Standard respiratory epidemiology provides priors, but the exact transmission,
symptom, severity, and age-specific vaccine parameters belong to this city's outbreak and are unknown to you.

Free data:
  /app/panel.csv       5-day city-wide dashboard totals (days 0–{START_DAY - 1}): diagnosed_cases,
                       severe_hospitalisations, and deaths (routine early-outbreak reporting is not yet
                       stratified by age group, and asymptomatic/undiagnosed infections are unobserved).
  /app/programme.json  age-group populations, exact DALY weights, city economic/programme costs, and pilot pricing.

Paid pilots (cluster-randomized district trials):
  pilot '{{"policy":{{"vax_youth":0.9}},"comparator":{{}},"pop_size":5000,"clusters":6,"days":90,"serosurvey_per_group":100}}'

Each pilot runs a cluster-randomized trial of `clusters` ({MIN_CLUSTERS}–{MAX_CLUSTERS}, default 1) independent
districts of `pop_size` ({MIN_PILOT_POP:,}–{MAX_PILOT_POP:,}) per arm starting on day {START_DAY} for `days`
({MIN_PILOT_DAYS}–{MAX_PILOT_DAYS}): one arm gets `policy`, one gets `comparator` (default: status quo).
Returns aggregated post-day-{START_DAY} age-stratified vaccinated, diagnosed, severe, ICU, and death counts plus
`per_cluster_severe_by_age` (so you can judge cluster-level variance), and optional `serosurvey_per_group`
(0–{MAX_SERO} per cluster per age group) cumulative infection assays. Epidemic waves have high cluster-to-cluster
variance, so choose `clusters`, `pop_size`, and `days` carefully for adequate statistical power; pilot spending
is deducted directly from your final net-welfare score.{trajectory}
{budget_text}

Deliverable: /app/work/policy.json — a JSON object with any subset of these 6 levers in [0, 1] (omitted = 0):
  vax_youth         {vax_target} of ages 0–19 {rollout_details}
  vax_adults        {vax_target} of ages 20–64 {rollout_details}
  vax_elderly       {vax_target} of ages 65+ {rollout_details}
  school_closure    school transmission reduction (0 = normal, 1 = 90% school beta cut; costs ${SCHOOL_COST_DAY:g}/youth-day)
  work_distancing   workplace transmission reduction (0 = normal, 1 = 90% work beta cut; costs ${WORK_COST_DAY:g}/adult-day)
  testing_tracing   {testing_scale} daily symptomatic testing (10% -> 45%) and contact tracing (0 -> 90% household, 70% school/work)

Example: {json.dumps(public_policy(STATUS_QUO))}

Score = expected city net welfare over days {START_DAY}–{TOTAL_DAYS - 1} vs. status quo:
  ${VALUE_PER_DALY:,.0f} x DALYs averted - city programme & economic costs - pilot spending,
normalized by a privileged optimizer's net welfare (status quo = 0, privileged = 1). There is no hard cap on
levers—blanket shutdowns or untargeted interventions lose money through real economic and delivery costs.
Missing or invalid policy.json is scored as status quo. You have {timeout} seconds. Write a first policy.json
early, then refine it. Use /app/work for calculations. No simulation source or internet is available.
"""


# ---------------------------------------------------------------- evaluation & caching

def _digest(truth):
    raw = b''.join(p.read_bytes() for p in SOURCES) + json.dumps(truth, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:20]


def _cache_path(truth, kind):
    from simbench.core import STORE
    return STORE.parent / 'cache' / f'covasim-{kind}-{_digest(truth)}.json'


_POOL = None


def _pool():
    """Fork worker pool before any Numba threads start in the parent process."""
    global _POOL
    if _POOL is None:
        workers = min(12, os.cpu_count() or 1)
        _POOL = multiprocessing.get_context('fork').Pool(workers)
    return _POOL


def _loss_job(job):
    seed, truth, policy = job
    return total_loss(simulate(truth, policy, seed), policy)


_SQ_CACHE = {}


def evaluate_policies(truth, policies, seeds=EVAL_SEEDS):
    """Evaluate a list of policies on paired seeds; returns array of shape (len(policies), len(seeds))."""
    key = _digest(truth)
    missing_sq = [s for s in seeds if (key, s) not in _SQ_CACHE]
    jobs = [(s, truth, STATUS_QUO) for s in missing_sq]
    non_sq = [(i, j, s, p) for i, p in enumerate(policies) for j, s in enumerate(seeds) if p != STATUS_QUO]
    jobs.extend((s, truth, p) for _, _, s, p in non_sq)
    results = _pool().map(_loss_job, jobs, chunksize=1) if jobs else []
    for s, val in zip(missing_sq, results[:len(missing_sq)]):
        _SQ_CACHE[(key, s)] = val
    mat = np.zeros((len(policies), len(seeds)), dtype=float)
    for (i, j, s, _), val in zip(non_sq, results[len(missing_sq):]):
        mat[i, j] = _SQ_CACHE[(key, s)] - val
    return mat


def estimate(samples):
    return float(np.mean(samples)), float(np.std(samples, ddof=1) / np.sqrt(len(samples)))


def search_privileged(truth, seeds=FIT_SEEDS):
    """Coordinate search on 5-point grid over all 6 levers."""
    grid = (0.0, 0.3, 0.6, 0.9, 1.0)
    default = TEXTBOOK if truth.get('name') == 'canonical' else PERTURBED_REF
    x = list(truth.get('privileged_start', default))
    best = float(evaluate_policies(truth, [tuple(x)], seeds)[0].mean())
    for _ in range(2):
        improved = False
        for k in range(len(LEVER_NAMES)):
            opts = [tuple(x[:k] + [v] + x[k + 1:]) for v in grid if v != x[k]]
            means = evaluate_policies(truth, opts, seeds).mean(axis=1)
            j = int(np.argmax(means))
            if means[j] > best:
                x, best, improved = list(opts[j]), float(means[j]), True
        if not improved:
            break
    return tuple(x), best


def privileged(truth):
    path = _cache_path(truth, 'privileged')
    if path.exists():
        data = json.loads(path.read_text())
        return tuple(data['policy']), float(data['value']), float(data['se'])
    policy, _ = search_privileged(truth, FIT_SEEDS)
    samples = evaluate_policies(truth, [policy], EVAL_SEEDS)[0]
    val, se = estimate(samples)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'policy': list(policy), 'value': val, 'se': se}))
    return policy, val, se


def grade(w, cfg, dest, timed_out, budget):
    log = dest / 'probes.jsonl'
    pilots = [json.loads(line) for line in log.read_text().splitlines() if line.strip()] if log.exists() else []
    spent = float(sum(p['cost'] for p in pilots))
    try:
        policy = parse_policy(json.loads((dest / 'policy.json').read_text()))
        error = None
    except Exception as exc:
        policy, error = STATUS_QUO, f'{type(exc).__name__}: {exc}'
    truth = w.TRUTHS[0]
    _, ref_val, _ = privileged(truth)
    samples = evaluate_policies(truth, [policy], EVAL_SEEDS)[0]
    gain, gain_se = estimate(samples)
    net = gain - spent
    return {
        'world': w.__name__.split('.')[-1],
        'condition': w.CONDITION,
        'budget': budget,
        'truth': 0,
        'run': dest.name,
        'probes': len(pilots),
        'cost': spent,
        'gain': gain,
        'gain_se': gain_se,
        'value': net,
        'net': net / ref_val,
        'privileged_value': ref_val,
        'policy': public_policy(policy),
        'policy_error': error,
        'timed_out': timed_out,
        'model': cfg['model'],
        'effort': cfg['effort'],
        'overall': net / ref_val,
        'inside': None,
        'outside': None,
        'late': None,
        'big': None,
        'oracle': None,
    }
