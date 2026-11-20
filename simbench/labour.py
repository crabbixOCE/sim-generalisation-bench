"""Labour family: minimum-wage policy in a simulated economy of commuting zones.

The agent gets a free observational panel (past minimum wages were raised by local
governments in good years), can buy pilots, and submits an executable model that is
scored on hidden policies. Score = skill - PRICE x pilot cost, normalised per world by
the best net value the oracle reaches on a fixed pilot bank.

Mechanisms (hidden parameters):
  eps    firm-level labour supply elasticity; wages are marked down to eps/(1+eps) of
         marginal revenue product, so a minimum wage between the two raises employment.
  eta    market participation elasticity (nested logit outside option).
  rho    firm turnover speed: firm counts adjust toward a level that rises with profits above
         normal, so squeezed low-productivity employers shrink and their workers reallocate.
  alpha  long-run automation response to a rise in the labour share of a skill group.
  tau    automation adjustment time in years.
  d      commuting: weight on neighbouring zones' employers in workers' choice sets.
  pass_  price pass-through: a job survives while its marginal revenue product is at least
         (1 - pass_) x the minimum wage, the firm covering the gap through prices (no profit).
         Past minimum wages stayed low, so only pilots near the top of their range reveal it.
Agents predict effects (policy minus unchanged minimum wages), which removes the drift that
depends on unobservable current shocks.
Only numpy and the standard library: the world container runs this too.
"""
import hashlib
import json
import multiprocessing
import os
from functools import lru_cache
from pathlib import Path
from statistics import NormalDist
import numpy as np

K, J = 6, 5                 # skill groups, firm productivity types
ZONES = 24
HISTORY = 12                # panel covers years -12..0
UNEMPLOYED = .04            # frictional unemployment among participants
ZONE_CHOICE = 3.            # elasticity of workplace-zone choice (firm choice within a zone uses eps)
WITHIN = .06                # log productivity dispersion of jobs within a skill-firm cell


def surviving(mrp, M, h):
    """Share of a cell's jobs whose productivity covers (1 - pass_) x the minimum wage."""
    with np.errstate(divide='ignore', over='ignore'):
        z = np.log(mrp / ((1 - h['pass_']) * M)) / WITHIN
    return 1 / (1 + np.exp(-1.7 * np.clip(z, -50, 50)))
WAGE_UNIT = 20.             # currency per normalised wage
PANEL_SURVEY = 1000         # residents per zone and year in the routine household survey
PILOT_SURVEY = 5000         # residents per zone and year in a pilot's evaluation survey
OBSERVABLES = {'employment': 'employed residents / working-age residents',
               'low_skill_employment': 'employment rate of the least-skilled third of residents',
               'jobs': 'jobs located in the zone / working-age residents',
               'wage': 'mean hourly wage of employed residents',
               'firms': 'active employers per 1000 working-age residents'}
PRIOR = {'eps': (2., 12.), 'eta': (.2, 3.), 'rho': (0., .5), 'alpha': (0., 1.5),
         'tau': (2., 8.), 'd': (0., .3), 'pass_': (0., .5)}
PILOT = {'zones': (1, 8), 'bite': (.35, .55), 'years': (1, 3)}
POLICY = {'bite': (.35, .75), 'years': (1, 10)}
FIXED_COST, ZONE_YEAR_COST, CAP, PRICE = 2., .25, 48., .01
GROUPS = ['inside', 'outside', 'late', 'national']
SOURCES = [Path(__file__)]

_q = [NormalDist().inv_cdf((i + .5) / K) for i in range(K)]
_r = [NormalDist().inv_cdf((i + .5) / J) for i in range(J)]
THETA = np.exp(.4 * np.array(_q))
SKILL_Z = np.array(_q)
FIRM_Z = np.array(_r)
A = np.exp(.15 * FIRM_Z)
PARTICIPATION = .55 + .35 * np.arange(K) / (K - 1)


# ---------------------------------------------------------------- world construction

def build(seed):
    """Public geography, private distributions, and the realised history (shocks, policy)."""
    rng = np.random.default_rng(seed)
    pos = rng.uniform(0, 1, (ZONES, 2))
    dist = np.linalg.norm(pos[:, None] - pos[None], axis=-1) + np.eye(ZONES) * 9
    adj = np.zeros((ZONES, ZONES))
    for z in range(ZONES):
        adj[z, np.argsort(dist[z])[:3]] = 1
    adj = np.maximum(adj, adj.T)
    pop = np.round(np.exp(rng.normal(np.log(150), .6, ZONES)))          # thousands
    tilt = rng.normal(0, .3, ZONES)
    mass = np.exp(tilt[:, None] * SKILL_Z[None])
    mass /= mass.sum(1, keepdims=True)
    mix = np.exp(rng.normal(0, .3, (ZONES, J)))
    firms0 = rng.uniform(25, 40, ZONES)[:, None] * mix / mix.sum(1, keepdims=True)
    # Zones share one productivity level; mean wages differ through skill composition.
    wage0 = WAGE_UNIT * (mass * THETA).sum(1) * A.mean()
    # Realised shocks, years -12..0: national AR(1) plus local AR(1).
    nat, loc = np.zeros(HISTORY + 1), np.zeros((HISTORY + 1, ZONES))
    nat[0], loc[0] = rng.normal(0, .02), rng.normal(0, .028, ZONES)
    for t in range(1, HISTORY + 1):
        nat[t] = .7 * nat[t - 1] + rng.normal(0, .015)
        loc[t] = .7 * loc[t - 1] + rng.normal(0, .02, ZONES)
    # Local governments raise the minimum wage mostly in local booms.
    minimum = np.zeros((HISTORY + 1, ZONES))
    minimum[0] = rng.uniform(.30, .38, ZONES) * wage0
    for t in range(1, HISTORY + 1):
        raise_ = rng.random(ZONES) < 1 / (1 + np.exp(2.5 - 60 * loc[t]))
        step = rng.uniform(.03, .07, ZONES) * wage0
        minimum[t] = np.where(raise_, np.minimum(minimum[t - 1] + step, .42 * wage0), minimum[t - 1])
    # Published exactly: past raises are endogenous to demand, but conditioning on it is possible.
    demand = nat[:, None] + loc
    return dict(seed=seed, pos=pos, adj=adj, pop=pop, N=pop[:, None] * mass, firms0=firms0,
                wage0=wage0, nat=nat, loc=loc, minimum=minimum, demand=demand,
                panel_rng=int(rng.integers(2**31)), question_rng=int(rng.integers(2**31)))


def draw_truth(rng):
    return {k: float(rng.uniform(*v)) for k, v in PRIOR.items()}


# ---------------------------------------------------------------- economics

def solve(e, h, c, F, auto, x, M):
    """One year's equilibrium. Arrays carry a leading replicate axis R.
    F: firms per 1000 residents (R,Z,J); auto: automation share (R,Z,K); x: log demand (R,Z);
    M: minimum wage in normalised units (R,Z)."""
    eps, eta = h['eps'], h['eta']
    mrp0 = (c['level'] * np.exp(x))[:, :, None, None] * A[None, None, :, None] * THETA[None, None, None, :]
    mrp = mrp0 * (1 - auto)[:, :, None, :]
    Mb = M[:, :, None, None]
    active = surviving(mrp, Mb, h)
    w = np.maximum(eps / (1 + eps) * mrp, Mb)
    # Nested choice: workplace zone (elasticity ZONE_CHOICE, weight G), then firm (elasticity eps).
    a = (F * e['pop'][None, :, None])[..., None] * active * w ** eps   # (R,Z,J,K)
    swork = a.sum(2) + 1e-300
    zone = (swork ** (1 / eps)) ** ZONE_CHOICE                         # workplace attraction
    sres = np.einsum('zy,ryk->rzk', c['G'], zone)
    index = sres ** (1 / ZONE_CHOICE)
    part = index ** eta / (index ** eta + c['B'] ** eta)
    employed = e['N'][None] * part * (1 - UNEMPLOYED)                 # residents, (R,Z,K)
    ratio = employed / sres
    inflow = zone / swork * np.einsum('zy,rzk->ryk', c['G'], ratio)
    labour = a * inflow[:, :, None, :]                                 # at workplace (R,Z,J,K)
    mean_wage = (a * w).sum(2) / swork                                 # per worker, by workplace
    bill = (ratio * np.einsum('zy,ryk->rzk', c['G'], zone * mean_wage)).sum(-1)
    emp = employed.sum(-1)
    with np.errstate(invalid='ignore', divide='ignore'):
        profit = (np.maximum(mrp - w, 0) * labour).sum(-1) / (F * e['pop'][None, :, None])
        share = (w * labour).sum(2) / (mrp0 * labour).sum(2)
    low = employed[..., :K // 3].sum(-1) / e['N'][None, :, :K // 3].sum(-1)
    out = np.stack([emp / e['pop'], low, labour.sum((2, 3)) / e['pop'],
                    WAGE_UNIT * bill / np.maximum(emp, 1e-12), F.sum(-1)], -1)    # (R,Z,5)
    return out, np.nan_to_num(profit), share


def advance(h, c, F, auto, profit, share):
    # Partial adjustment (speed rho) of log firm counts toward F0*exp(1.5*gap), where gap is
    # profit above normal relative to the zone's normal profit per firm. Competition for
    # workers lowers profit per firm as firm counts rise, which holds counts near the target.
    gap = np.clip((profit - c['phi']) / c['phibar'][:, None], -1., 1.)
    F = F * np.exp(h['rho'] * (np.log(c['F0'] / F) + 1.5 * gap))
    with np.errstate(invalid='ignore', divide='ignore'):
        rise = np.log(np.maximum(np.nan_to_num(share / c['share0'], nan=1.), 1.))
    target = np.clip(h['alpha'] * rise, 0, .6)
    auto = auto + (target - auto) * (1 - np.exp(-1 / h['tau']))
    return F, auto


def calibrate(e, h, public=False):
    """Choose the productivity level, outside options, normal profits and labour shares so that,
    for any h, base-year (-12) markdown wages are A*THETA in normalised units and each skill
    group's participation is PARTICIPATION."""
    eps = h['eps']
    G = np.eye(ZONES) + h['d'] * e['adj']
    x = shocks(e, public)[0][None]
    M = (e['minimum'][0] / WAGE_UNIT)[None]
    F = e['firms0'][None]
    auto = np.zeros((1, ZONES, K))
    level = (1 + eps) / eps / np.exp(x[0])
    mrp = (level * np.exp(x[0]))[:, None, None] * A[None, :, None] * THETA[None, None, :]
    active = surviving(mrp, M[0][:, None, None], h)
    w = np.maximum(eps / (1 + eps) * mrp, M[0][:, None, None])
    a = (F[0] * e['pop'][:, None])[..., None] * active * w ** eps
    index = (G @ (a.sum(1) ** (1 / eps)) ** ZONE_CHOICE) ** (1 / ZONE_CHOICE)
    B = index * ((1 - PARTICIPATION) / PARTICIPATION) ** (1 / h['eta'])
    c = dict(level=level, G=G, B=B, phi=1., share0=1.)
    _, profit, share = solve(e, h, c, F, auto, x, M)
    c['phi'] = profit[0]
    c['phibar'] = np.maximum((profit[0] * F[0]).sum(-1) / F[0].sum(-1), 1e-12)
    c['F0'] = F
    c['share0'] = np.where(np.isfinite(share[0]) & (share[0] > 0), share[0], h['eps'] / (1 + h['eps']))
    return c


def shocks(e, public):
    """Demand shocks for years -12..0: the realised ones, or (for anyone without the source)
    the noisy public demand index."""
    return e['demand'] if public else e['nat'][:, None] + e['loc']


@lru_cache(maxsize=8192)
def _history(seed, key, public=False):
    e, h = economy(seed), dict(key)
    c = calibrate(e, h, public)
    path = shocks(e, public)
    F, auto = e['firms0'][None].copy(), np.zeros((1, ZONES, K))
    rows = []
    for t in range(HISTORY + 1):
        x = path[t][None]
        out, profit, share = solve(e, h, c, F, auto, x, (e['minimum'][t] / WAGE_UNIT)[None])
        rows.append(out[0])
        F, auto = advance(h, c, F, auto, profit, share)
    # State entering year 1: F and auto after year 0's adjustment.
    return c, F, auto, np.array(rows)


@lru_cache(maxsize=64)
def economy(seed):
    return build(seed)


def history(w, h, public=False):
    return _history(w.SEED, tuple(sorted(h.items())), public)


def future(w, h, M, years, seed, R, public=False):
    """Run years 1..years from the current state with fresh shocks. M: (Z,) normalised minimum
    wage held fixed. Returns outcomes (R, years, Z, O) without survey noise. With public=True
    the past (and the current shock) is reconstructed from the public demand index."""
    e = economy(w.SEED)
    c, F, auto, _ = history(w, h, public)
    rng = np.random.default_rng(seed)
    F, auto = np.repeat(F, R, 0), np.repeat(auto, R, 0)
    if public:
        now = e['demand'][-1]
        nat0, loc0 = now.mean(), now - now.mean()
    else:
        nat0, loc0 = e['nat'][-1], e['loc'][-1]
    nat, loc = np.full(R, nat0), np.repeat(loc0[None], R, 0)
    Mr = np.repeat(M[None], R, 0)
    outs = []
    for _ in range(years):
        nat = .7 * nat + rng.normal(0, .015, R)
        loc = .7 * loc + rng.normal(0, .02, (R, ZONES))
        out, profit, share = solve(e, h, c, F, auto, nat[:, None] + loc, Mr)
        outs.append(out)
        F, auto = advance(h, c, F, auto, profit, share)
    return np.stack(outs, 1)


def noise_sd(out, survey=PILOT_SURVEY):
    """Survey noise standard deviation for each zone outcome."""
    sd = np.empty_like(out)
    rel = np.sqrt(PILOT_SURVEY / survey)
    sd[..., 0] = np.sqrt(np.clip(out[..., 0] * (1 - out[..., 0]), 1e-4, None) / survey)
    sd[..., 1] = np.sqrt(np.clip(out[..., 1] * (1 - out[..., 1]), 1e-4, None) / (survey / 3))
    sd[..., 2] = np.sqrt(np.clip(out[..., 2] * (1 - np.minimum(out[..., 2], .99)), 1e-4, None) / survey)
    sd[..., 3] = .005 * rel * out[..., 3]
    sd[..., 4] = .01 * rel * out[..., 4]
    return sd


def policy_minimum(w, policy):
    e = economy(w.SEED)
    M = e['minimum'][-1].copy()
    zones = np.array(policy['zones'])
    M[zones] = np.maximum(M[zones], policy['bite'] * w.CURRENT_WAGE[zones])
    return M / WAGE_UNIT


def validate(w, policy, pilot=True):
    if not isinstance(policy, dict) or set(policy) != {'zones', 'bite', 'years'}:
        raise ValueError('Supply exactly zones, bite and years')
    zones, bite, years = policy['zones'], policy['bite'], policy['years']
    if not isinstance(zones, list) or not zones or len(set(zones)) != len(zones) or \
            not all(type(z) is int and 0 <= z < ZONES for z in zones):
        raise ValueError(f'zones must be a list of distinct zone ids 0..{ZONES - 1}')
    if type(bite) not in (int, float) or not np.isfinite(bite):
        raise ValueError('bite must be a number')
    if type(years) is not int:
        raise ValueError('years must be an integer')
    if pilot:
        if not PILOT['zones'][0] <= len(zones) <= PILOT['zones'][1]:
            raise ValueError(f'A pilot covers {PILOT["zones"][0]}-{PILOT["zones"][1]} zones')
        if not PILOT['bite'][0] <= bite <= PILOT['bite'][1]:
            raise ValueError(f'Pilot bite must lie in {list(PILOT["bite"])}')
        if not PILOT['years'][0] <= years <= PILOT['years'][1]:
            raise ValueError(f'Pilot years must lie in {list(PILOT["years"])}')
    return {'zones': sorted(zones), 'bite': float(bite), 'years': years}


def cost(policy):
    return FIXED_COST + ZONE_YEAR_COST * len(policy['zones']) * policy['years']


def pilot(w, policy, seed, h=None):
    """One noisy realisation of a pilot: annual outcomes for every zone, years 1..n."""
    h = w.TRUTHS[0] if h is None else h
    out = future(w, h, policy_minimum(w, policy), policy['years'], seed, 1)[0]
    rng = np.random.default_rng(seed + 1)
    seen = out + rng.normal(0, 1, out.shape) * noise_sd(out)
    e = economy(w.SEED)
    nat = e['nat'][-1]
    return {'policy': policy, 'cost': cost(policy),
            'outcomes': {k: np.round(seen[:, :, i], 5).tolist() for i, k in enumerate(OBSERVABLES)},
            'minimum_wage': np.round(policy_minimum(w, policy) * WAGE_UNIT, 4).tolist()}


# ---------------------------------------------------------------- public files

def panel(w):
    e = economy(w.SEED)
    _, _, _, rows = history(w, w.TRUTHS[0])
    rng = np.random.default_rng(e['panel_rng'])
    seen = rows + rng.normal(0, 1, rows.shape) * noise_sd(rows, PANEL_SURVEY)
    return seen


def public_files(w):
    e = economy(w.SEED)
    seen = panel(w)
    lines = ['year,zone,' + ','.join(OBSERVABLES) + ',minimum_wage,demand_index']
    for t in range(HISTORY + 1):
        for z in range(ZONES):
            lines.append(f'{t - HISTORY},{z},' + ','.join(f'{v:.5f}' for v in seen[t, z]) +
                         f',{e["minimum"][t, z]:.4f},{e["demand"][t, z]:.5f}')
    zones = [{'zone': z, 'population_thousands': float(e['pop'][z]),
              'neighbours': [int(y) for y in np.flatnonzero(e['adj'][z])],
              'current_mean_wage': round(float(w.CURRENT_WAGE[z]), 4),
              'current_minimum_wage': round(float(e['minimum'][-1, z]), 4)} for z in range(ZONES)]
    return {'panel.csv': '\n'.join(lines) + '\n', 'zones.json': json.dumps(zones, indent=1),
            'examples.json': json.dumps(w.EXAMPLES, indent=1)}


# ---------------------------------------------------------------- questions and scoring

def make_questions(seed):
    rng = np.random.default_rng(seed)
    qs = []
    pick = lambda n: sorted(int(z) for z in rng.choice(ZONES, n, replace=False))
    for _ in range(4):
        qs.append({'group': 'inside', 'zones': pick(6), 'bite': round(float(rng.uniform(.42, .55)), 3), 'years': 3})
    for _ in range(4):
        qs.append({'group': 'outside', 'zones': pick(6), 'bite': round(float(rng.uniform(.6, .72)), 3), 'years': 3})
    for _ in range(4):
        qs.append({'group': 'late', 'zones': pick(6), 'bite': round(float(rng.uniform(.42, .55)), 3), 'years': 10})
    for b in rng.permutation([.45, .55, .65, .72]):
        qs.append({'group': 'national', 'zones': list(range(ZONES)), 'bite': float(b), 'years': 10})
    examples = [{'zones': pick(5), 'bite': .5, 'years': 2}, {'zones': list(range(ZONES)), 'bite': .7, 'years': 10}]
    return qs, examples


def bank_pilots(seed, size=8):
    rng = np.random.default_rng(seed + 5)
    return [{'zones': sorted(int(z) for z in rng.choice(ZONES, int(rng.integers(4, 9)), replace=False)),
             'bite': round(float(rng.uniform(.45, .55)), 3), 'years': int(rng.integers(2, 4))}
            for _ in range(size)]


def public(q):
    return {k: q[k] for k in ['zones', 'bite', 'years']}


def weights(w, zones):
    pop = economy(w.SEED)['pop'][zones]
    return pop / pop.sum()


def expected(w, h, q, seed, R=32, public=False):
    """Expected effect: policy minus unchanged minimum wages, with common random shocks."""
    out = future(w, h, policy_minimum(w, q), q['years'], seed, R, public)     # (R,T,Z,O)
    out = out - future(w, h, economy(w.SEED)['minimum'][-1] / WAGE_UNIT, q['years'], seed, R, public)
    return np.einsum('rtzo,z->to', out[:, :, q['zones']], weights(w, q['zones'])) / R


def answers(w, h, seed, R=32, public=False):
    """(Q, O, 10) expected outcomes, NaN beyond each question's horizon."""
    a = np.full((len(w.QUESTIONS), len(OBSERVABLES), 10), np.nan)
    for i, q in enumerate(w.QUESTIONS):
        a[i, :, :q['years']] = expected(w, h, q, seed + 1000 * i, R, public).T
    return a


def status_quo(w):
    """The no-effect baseline."""
    a = np.full((len(w.QUESTIONS), len(OBSERVABLES), 10), np.nan)
    for i, q in enumerate(w.QUESTIONS):
        a[i, :, :q['years']] = 0.
    return a


def to_array(w, predictions):
    a = status_quo(w)
    errors = 0
    for i, q in enumerate(w.QUESTIONS):
        p = predictions.get(f'q{i}')
        try:
            values = np.array([np.asarray(p[k], dtype=float) for k in OBSERVABLES])
            if values.shape != (len(OBSERVABLES), q['years']) or not np.isfinite(values).all():
                raise ValueError
            a[i, :, :q['years']] = values
        except Exception:
            errors += 1          # A failed question keeps the status-quo prediction: skill zero.
    return a, errors


@lru_cache(maxsize=16)
def reference(w):
    truth = answers(w, w.TRUTHS[0], w.SEED + 50000, 256)
    noise = answers(w, w.TRUTHS[0], w.SEED + 60000, 256)
    base = status_quo(w)
    # Scale: typical size of the true policy effects on each outcome.
    scale = np.sqrt(np.nanmean((truth - base) ** 2, axis=(0, 2)))[None, :, None]
    return truth, np.maximum(scale, 1e-6), noise, base


def errors(pred, truth, scale, mask):
    return float(np.nanmean(np.minimum(np.abs(pred - truth) / scale, 2.)[mask]))


def score(w, pred):
    truth, scale, noise, base = reference(w)
    groups = np.array([q['group'] for q in w.QUESTIONS])
    result = {}
    for name, mask in [('overall', np.ones(len(groups), bool))] + [(g, groups == g) for g in GROUPS]:
        floor, b, err = errors(noise, truth, scale, mask), errors(base, truth, scale, mask), errors(pred, truth, scale, mask)
        result[name] = None if b < 3 * floor or b - floor < .05 else (b - err) / (b - floor)
        result[name + '_baseline'], result[name + '_floor'] = b, floor
    return result


# ---------------------------------------------------------------- oracle

def _fit_init(w, pilots, observed):
    global FIT
    FIT = (w, pilots, observed)


def _fit(task):
    """Negative profile log-likelihood of a candidate given the panel and the pilots, using only
    public information (shocks from the demand index). Residual variance is unknown (it includes
    the error of the demand index), so it is profiled out per outcome and data source."""
    h, R = task
    w, pilots, observed = FIT
    _, _, _, rows = history(w, h, True)
    total = 0.
    resid = (rows - observed['panel']).reshape(-1, len(OBSERVABLES))
    total += .5 * len(resid) * float(np.sum(np.log(np.mean(resid ** 2, 0) + 1e-12)))
    if pilots:
        # Changes from year 0, demeaned across zones each year (a difference-in-differences
        # contrast), so state-reconstruction error and common drift cancel.
        parts = []
        for i, p in enumerate(pilots):
            sims = future(w, h, policy_minimum(w, p['policy']), p['policy']['years'],
                          w.SEED + 90000 + 10 * i, R, True)
            change = sims.mean(0) - rows[-1][None]
            seen = p['seen'] - observed['panel'][-1][None]
            gap = change - seen
            parts.append((gap - gap.mean(1, keepdims=True)).reshape(-1, len(OBSERVABLES)))
        resid = np.concatenate(parts)
        # Tempered by 2: persistent demand shocks make pilot residuals serially correlated.
        total += .25 * len(resid) * float(np.sum(np.log(np.mean(resid ** 2, 0) + 1e-12)))
    return total


def candidates(w, n, rng):
    u = (rng.permutation(n)[:, None] + rng.random((n, len(PRIOR)))) / n     # Latin hypercube
    for j in range(len(PRIOR)):
        u[:, j] = u[rng.permutation(n), j]
    return [{k: lo + u[i, j] * (hi - lo) for j, (k, (lo, hi)) in enumerate(PRIOR.items())} for i in range(n)]


def _chain(task):
    """Component-wise random-walk Metropolis on the profile likelihood, reflecting at the prior
    bounds. Each parameter has its own step, adapted toward 20-45% acceptance, so sharply
    identified and unidentified directions are both explored. Returns (h, fit) after each sweep."""
    h, fit, scale, seed, sweeps = task
    rng = np.random.default_rng(seed)
    steps = {k: scale for k in PRIOR}
    tries = {k: [0, 0] for k in PRIOR}
    samples = []
    for _ in range(sweeps):
        for k, (lo, hi) in PRIOR.items():
            v = h[k] + rng.normal(0, steps[k] * (hi - lo))
            while not lo <= v <= hi:
                v = 2 * lo - v if v < lo else 2 * hi - v
            proposal = {**h, k: float(v)}
            new = _fit((proposal, 16))
            tries[k][0] += 1
            if np.log(rng.random()) < fit - new:
                h, fit = proposal, new
                tries[k][1] += 1
            if tries[k][0] == 5:
                rate = tries[k][1] / 5
                steps[k] = min(steps[k] * (.5 if rate < .2 else 2. if rate > .45 else 1.), .5)
                tries[k] = [0, 0]
        samples.append((h, fit))
    return samples


def oracle(w, pilots, n=1024, chains=16, steps=40, draws=32):
    """Bayesian use of the known model class: screen a Latin hypercube of the prior, refine
    locally, then sample the posterior and average predictions over the draws, so parameters the
    data cannot identify are averaged over rather than guessed.
    pilots: list of {'policy': ..., 'outcomes': {obs: [[zone values] per year]}}."""
    rng = np.random.default_rng(w.SEED + 70000 + len(pilots))
    data = [{'policy': p['policy'],
             'seen': np.stack([np.array(p['outcomes'][k]) for k in OBSERVABLES], -1)} for p in pilots]
    observed = {'panel': panel(w)}
    pool_size = min(16, len(os.sched_getaffinity(0)))
    with multiprocessing.get_context('fork').Pool(pool_size, initializer=_fit_init,
                                                  initargs=(w, data, observed)) as pool:
        hs = candidates(w, n, rng)
        fits = pool.map(_fit, [(h, 4) for h in hs], chunksize=8)
        hs = [hs[i] for i in np.argsort(fits)[:32]]
        fits = pool.map(_fit, [(h, 16) for h in hs])
        for spread in [.1, .04, .015]:
            local = [{k: float(np.clip(h[k] + rng.normal(0, spread * (hi - lo)), lo, hi))
                      for k, (lo, hi) in PRIOR.items()}
                     for h in [hs[i] for i in np.argsort(fits)[:4]] for _ in range(16)]
            hs, fits = hs + local, list(fits) + pool.map(_fit, [(h, 16) for h in local])
        order = [i for i in np.argsort(fits) if fits[i] < min(fits) + 30][:chains]
        starts = [order[i % len(order)] for i in range(chains)]
        tasks = [(hs[i], fits[i], .05, int(rng.integers(2**31)), steps) for i in starts]
        runs = pool.map(_chain, tasks)
    best = min(f for run in runs for _, f in run)
    # Chains stuck in a much worse local mode do not represent the posterior.
    tail = [h for run in runs if np.mean([f for _, f in run[steps // 2:]]) < best + 15
            for h, _ in run[steps // 2:]]
    picks = [tail[i] for i in np.linspace(0, len(tail) - 1, draws).astype(int)]
    preds = [answers(w, h, w.SEED + 100000, 16, True) for h in picks]
    mean = {k: float(np.mean([h[k] for h in tail])) for k in PRIOR}
    return np.mean(preds, axis=0), mean


def bank_data(w):
    """The bank pilots run on the truth, with fixed seeds."""
    return [pilot(w, p, w.SEED + 20000 + 10 * i) for i, p in enumerate(w.BANK)]


def digest(w):
    data = b''.join(p.read_bytes() for p in SOURCES + [Path(w.__file__)])
    return hashlib.sha256(w.__name__.encode() + data).hexdigest()[:24]


def frontier(w):
    """Oracle skill after each prefix of the pilot bank (cached on disk)."""
    from simbench.core import STORE
    cache = STORE.parent / 'cache' / f'labour-{digest(w)}.json'
    if cache.exists():
        return json.loads(cache.read_text())
    data = bank_data(w)
    rows = []
    spent = 0.
    for n in range(len(data) + 1):
        if n:
            spent += data[n - 1]['cost']
        pred, best = oracle(w, data[:n])
        rows.append({'pilots': n, 'cost': spent, 'skill': score(w, pred)['overall'], 'fit': best})
    result = {'rows': rows, **net_best(rows)}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(result))
    return result


def net_best(rows):
    values = [min(max(r['skill'] or 0, -1), 1) - PRICE * r['cost'] for r in rows]
    i = int(np.argmax(values))
    return {'best_value': values[i], 'best_cost': rows[i]['cost'], 'best_pilots': rows[i]['pilots']}


# ---------------------------------------------------------------- reference strategies

def consensus(w):
    """Structural model with mid-prior parameters and no data: what knowing the model class
    but not this economy is worth."""
    return answers(w, {k: (lo + hi) / 2 for k, (lo, hi) in PRIOR.items()}, w.SEED + 110000, 32, True)


def reduced_form(w):
    """Two-way fixed-effects regression of each outcome on the log minimum wage in the panel,
    extrapolated linearly and held constant over the horizon."""
    e = economy(w.SEED)
    seen = panel(w)                                   # (T,Z,O)
    logm = np.log(e['minimum'])                       # (T,Z)
    def demean(v):
        return v - v.mean(0, keepdims=True) - v.mean(1, keepdims=True) + v.mean()
    xm = demean(logm)
    beta = np.array([np.sum(xm * demean(seen[..., o])) / np.sum(xm * xm) for o in range(len(OBSERVABLES))])
    a = status_quo(w)
    for i, q in enumerate(w.QUESTIONS):
        change = np.log(policy_minimum(w, q) * WAGE_UNIT) - np.log(e['minimum'][-1])
        dlog = weights(w, q['zones']) @ change[q['zones']]
        a[i, :, :q['years']] += (beta * dlog)[:, None]
    return a


def mechanisms(w):
    """Which mechanisms move the answers: the error from switching each off, in floor units."""
    truth, scale, noise, _ = reference(w)
    mask = np.ones(len(w.QUESTIONS), bool)
    floor = errors(noise, truth, scale, mask)
    off = {'monopsony': {'eps': 60.}, 'reallocation': {'rho': 0.}, 'automation': {'alpha': 0.},
           'commuting': {'d': 0.}, 'pass_through': {'pass_': 0.}}
    return {name: errors(answers(w, {**w.TRUTHS[0], **change}, w.SEED + 50000, 16), truth, scale, mask) / floor
            for name, change in off.items()}


# ---------------------------------------------------------------- grading and prompt

def grade(w, cfg, dest, timed_out):
    pilots = [json.loads(line) for line in (dest / 'probes.jsonl').read_text().splitlines()] \
        if (dest / 'probes.jsonl').exists() else []
    path = dest / 'predictions.json'
    raw = json.loads(path.read_text()) if path.exists() else {}
    pred, failed = to_array(w, raw)
    s = score(w, pred)
    spent = float(sum(p['cost'] for p in pilots))
    front = frontier(w)
    value = min(max(s['overall'] if s['overall'] is not None else 0, -1), 1) - PRICE * spent
    s.update(world=w.__name__.split('.')[-1], budget=int(CAP), truth=0, run=dest.name,
             probes=len(pilots), cost=spent, value=value, net=value / front['best_value'],
             oracle_best_value=front['best_value'], oracle_best_cost=front['best_cost'],
             model_errors=failed, timed_out=timed_out, model=cfg['model'], effort=cfg['effort'],
             oracle=score(w, oracle(w, pilots)[0])['overall'], big=s.get('national'))
    return s


def prompt(w, timeout):
    lo, hi = PILOT['bite']
    return f'''Advise a labour ministry on minimum-wage policy in a simulated economy of {ZONES} commuting zones.
It is a stylised simulation, not real data. Economic reasoning applies, but its parameters and
mechanisms are this economy's own; nobody tells you which mechanisms operate.

Free data:
  /app/panel.csv   years -12..0 for every zone: employment (employed residents / working-age residents),
                   low_skill_employment (the same for the least-skilled third of residents),
                   jobs (jobs located in the zone / working-age residents), wage (mean hourly wage of
                   employed residents), firms (employers per 1000 working-age residents), minimum_wage,
                   and demand_index (log local demand, measured exactly). Outcomes are survey estimates
                   with sampling noise. Past minimum-wage rises were chosen by local governments.
  /app/zones.json  population, neighbouring zones (workers can commute), current mean wage and minimum wage.

Pilots (costly): pilot '{{"zones": [ids], "bite": b, "years": n}}'
  sets the minimum wage in the listed zones to b x that zone's current mean wage (never below its current
  minimum) for years 1..n, holding it fixed, while other zones keep their current minimum wage. It returns
  noisy annual outcomes for every zone as outcomes[name][year - 1][zone], from a dedicated evaluation
  survey five times larger than the routine one. Each pilot is an independent realisation starting from
  the current state (year 0), with fresh future demand shocks. Limits: {PILOT["zones"][0]}-{PILOT["zones"][1]} zones, bite {lo}-{hi}, {PILOT["years"][0]}-{PILOT["years"][1]} years.
  Cost = {FIXED_COST:g} + {ZONE_YEAR_COST:g} x zones x years units. Total spending cap {CAP:g}. pilot --status shows spending.

Deliverable: /app/work/model.py defining predict(policy) -> {{"employment": [...],
"low_skill_employment": [...], "jobs": [...], "wage": [...], "firms": [...]}}, one value per year
1..policy["years"]: the expected EFFECT of the policy, i.e. outcome under the policy minus outcome had
every zone kept its current minimum wage, population-weighted over the policy's zones. Policies have the
pilot form but may cover any set of zones (including all {ZONES}), bites {POLICY["bite"][0]}-{POLICY["bite"][1]} and up to {POLICY["years"][1]} years.
When you finish, the pilot service is closed and model.py is run on 16 hidden policies. It may read
files in /app/work, must use only numpy and the standard library, and must answer all 16 within
10 minutes. Two example policies are in /app/examples.json; check your model with:
  python3 /opt/simbench/run_model.py /app/examples.json /app/work/out.json

Score = skill - {PRICE:g} x total pilot cost. Skill is 0 for predicting no effect and 1 for matching the
simulation's expected effects; each error is divided by the typical size of the true effect on that
outcome (across the hidden policies) and capped at 2. For example, a pilot costing 6 units must raise
skill by more than {6 * PRICE:g} to be worth running. Scores are later divided by the best net score attainable
in this economy, which does not change what is optimal.

You have {timeout} seconds. Write a first working model.py early, then improve it.
Use /app/work for your calculations. No simulation source or internet is available.
'''


# ---------------------------------------------------------------- generation

def source(seed, h, private):
    return f'''"""{private}"""
from simbench import labour as _labour

FAMILY = 'labour'
SEED = {seed}
TRUTHS = [{json.dumps(h)}]
QUESTIONS, EXAMPLES = _labour.make_questions(_labour.economy(SEED)['question_rng'])
BANK = _labour.bank_pilots(SEED)
CURRENT_WAGE = _labour.current_wage(SEED, TRUTHS[0])
'''


def current_wage(seed, h):
    """Public current mean wage per zone: the panel's year-0 wage."""
    class W:
        SEED = seed
        TRUTHS = [h]
    _, _, _, rows = _history(seed, tuple(sorted(h.items())))
    rng = np.random.default_rng(economy(seed)['panel_rng'])
    seen = rows + rng.normal(0, 1, rows.shape) * noise_sd(rows, PANEL_SURVEY)
    return np.round(seen[-1, :, 3], 4)


def failures(w):
    truth, scale, noise, base = reference(w)
    front = frontier(w)
    rows = front['rows']
    out = []
    zero = score(w, consensus(w))['overall']
    rf = score(w, reduced_form(w))['overall']
    if rows[-1]['skill'] is None or rows[-1]['skill'] < .85:
        out.append(f'bank oracle skill {rows[-1]["skill"]}')
    if front['best_value'] < .3:
        out.append(f'best net value {front["best_value"]:.2f}')
    if front['best_pilots'] == 0:
        out.append('no pilot is worth its cost')
    if rf is not None and rf > .5:
        out.append(f'reduced-form skill {rf:.2f}')
    if zero is not None and zero > .5:
        out.append(f'consensus skill {zero:.2f}')
    return out, {'consensus': zero, 'reduced_form': rf, 'panel_only': rows[0]['skill'], **front}


def generate(count, seed, attempts=20):
    import importlib
    from simbench.core import ROOT
    rng = np.random.default_rng(seed)
    made = 0
    for attempt in range(attempts):
        world_seed = int(rng.integers(10**8, 10**9))
        h = {k: round(v, 3) for k, v in draw_truth(rng).items()}
        name = f'lb_{world_seed}'
        path = ROOT / 'worlds' / f'{name}.py'
        private = ('Private. Minimum-wage economy, labour family. Truth: ' + json.dumps(h))
        path.write_text(source(world_seed, h, private))
        w = importlib.import_module(f'worlds.{name}')
        bad, info = failures(w)
        mech = mechanisms(w)
        print(name, json.dumps(h), 'mechanisms(floor units):',
              {k: round(v, 1) for k, v in mech.items()},
              'consensus', info['consensus'], 'reduced', info['reduced_form'], 'panel-only', info['panel_only'],
              'frontier', [(r['pilots'], r['cost'], None if r['skill'] is None else round(r['skill'], 2)) for r in info['rows']],
              'best', round(info['best_value'], 3), info['best_pilots'], 'REJECT ' + '; '.join(bad) if bad else 'ACCEPT',
              flush=True)
        if bad:
            path.unlink()
            continue
        made += 1
        if made == count:
            break
    print(f'{made} of {count} worlds made in {attempt + 1} attempts')
