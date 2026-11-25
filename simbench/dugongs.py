"""BoxingGym Dugongs response model and paid survey-allocation task."""
import json
import math
from random import Random
from statistics import NormalDist


# Draws from BoxingGym's priors screened for positive monotone curves and
# enough separation to resolve the decision with a short survey.
TRUTHS = (2, 5, 20, 23, 38)
AGES = (1, 4)
MAX_AGE = 5
CAP = 8
PRICE = 0.002
SIGMA = 0.25
NORMAL = NormalDist()
FAMILY = "dugongs"


def parameters(seed):
    rng = Random(seed)
    return rng.gauss(2, 0.2), rng.gauss(1.5, 0.5), abs(rng.gauss(0.4, 0.5))


def latent_mean(seed, age, reflected=False):
    a, b, decay = parameters(seed)
    return a - b * decay ** (MAX_AGE - age if reflected else age)


def expected_length(seed, age, reflected=False):
    # The upstream simulator returns abs(Normal(mean, sigma)).
    mu = latent_mean(seed, age, reflected)
    z = mu / SIGMA
    return 2 * SIGMA * NORMAL.pdf(z) + mu * (2 * NORMAL.cdf(z) - 1)


def validate_sample(request):
    if not isinstance(request, dict) or request.keys() != {"age", "n"}:
        raise ValueError("Supply exactly age and n")
    age, n = request["age"], request["n"]
    if type(age) not in (int, float) or not 0 <= age <= MAX_AGE:
        raise ValueError(f"age must be a number from 0 to {MAX_AGE}")
    if type(n) is not int or not 1 <= n <= CAP:
        raise ValueError(f"n must be an integer from 1 to {CAP}")
    return float(age) + 0.0, n


def sample(seed, age, offset, n, reflected=False):
    mu = latent_mean(seed, age, reflected)
    # Same standardized noise at the same public age and replicate index in
    # both worlds. Batching and interleaving ages do not change the tape.
    return [abs(mu + Random(f"dugongs:{seed}:{age.hex()}:{i}").gauss(0, SIGMA))
            for i in range(offset, offset + n)]


def prompt(budget, timeout):
    return f"""Choose a dugong age group for a field survey.
You must commit the survey to either age 1 or age 4 years. The program values
larger expected measured length, in meters, in whichever group it surveys.

Before committing, you can pay to measure independent animals of any age
between 0 and 5 years, inclusive. You have {budget} preliminary measurements
available. Each one costs {PRICE} score units (meter-equivalent), charged
against your final score. Individual lengths vary with a standard deviation
of about {SIGMA} meters. You may use any number of the available measurements,
including zero. Each request chooses the age and the number of animals.

To request measurements, run: probe '{{"age": 1, "n": 2}}'
To see remaining measurements, run: probe --status
The score is the survey group's expected measured length minus total measurement cost.

Submit your choice as {{"age": 1}} or {{"age": 4}} in /app/work/predictions.json.
You have {timeout} seconds. Use /app/work for your calculations.
"""


def decision(seed, reflected, age, n):
    means = {a: expected_length(seed, a, reflected) for a in AGES}
    best_age = max(means, key=means.get)
    gap = max(means.values()) - min(means.values())
    # Center the utility on the worse choice for this pair; one is the
    # privileged no-cost ceiling and zero is a wrong choice with no sampling.
    cost = PRICE * n
    value = means[age] - cost
    regret = means[best_age] - value
    return dict(age=age, best_age=best_age, correct=age == best_age,
                measurements=n, cost=cost, value=value, regret=regret, overall=1 - regret / gap)


def grade(w, budget, cfg, dest, timed_out, truth):
    answer = json.loads((dest / "predictions.json").read_text())
    if (not isinstance(answer, dict) or answer.keys() != {"age"}
            or type(answer["age"]) is not int or answer["age"] not in AGES):
        raise ValueError('Response must be {"age": 1} or {"age": 4}')
    probes = [json.loads(line) for line in (dest / "probes.jsonl").read_text().splitlines()]
    n = sum(probe["n"] for probe in probes)
    if n > budget:
        raise ValueError("Logged measurements exceed the budget")
    seed = w.TRUTHS[truth]
    scores = decision(seed, w.REFLECTED, answer["age"], n)
    return dict(scores, world=w.__name__.split(".")[-1], truth=truth, seed=seed,
                budget=budget, probes=len(probes), run=dest.name, timed_out=timed_out,
                model=cfg["model"], effort=cfg["effort"])


def check(w):
    for truth, seed in enumerate(w.TRUTHS):
        a, b, decay = parameters(seed)
        gap = expected_length(seed, 4) - expected_length(seed, 1)
        if not (0 < decay < 1 and b > 0 and a - b >= 0.75 and gap >= 0.35):
            raise ValueError(f"Seed {seed} failed the monotonicity, range or separation check")
        age = 1 if w.REFLECTED else 4
        privileged = decision(seed, w.REFLECTED, age, 0)["overall"]
        textbook = decision(seed, w.REFLECTED, 4, 0)["overall"]
        power = [NORMAL.cdf(gap / (SIGMA * math.sqrt(2 / n))) for n in (1, 3, 4)]
        observed = {x: sample(seed, float(x), 0, 4, w.REFLECTED) for x in AGES}
        estimate = max(AGES, key=lambda x: sum(observed[x]))
        powered_score = decision(seed, w.REFLECTED, estimate, 8)["overall"]
        print(f'{w.__name__.split(".")[-1]} t={truth} seed={seed} gap={gap:.4f} '
              f'ceiling={privileged:.3f} textbook={textbook:.3f} '
              f'sign_power_1/3/4={",".join(f"{p:.4f}" for p in power)} '
              f'fixed_4_each={powered_score:.3f}')
