"""BoxingGym Dugongs response model and paid survey-allocation task."""
from random import Random
from statistics import NormalDist
from simbench.decisions import Experiment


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


def latent_mean(seed, age, variant="canonical"):
    a, b, decay = parameters(seed)
    if variant == "reflected":
        age = MAX_AGE - age
    mean = a - b * decay ** age
    change = 2 * b * (decay - decay**4)
    if variant == "late_loss":
        return mean - change * min(1, max(0, (age - 2) / 2))
    if variant == "young_cohort":
        return mean + change * max(0, 1 - abs(age - 1))
    return mean


def expected_length(seed, design, variant):
    # The upstream simulator returns abs(Normal(mean, sigma)).
    mu = latent_mean(seed, design[0], variant)
    z = mu / SIGMA
    return 2 * SIGMA * NORMAL.pdf(z) + mu * (2 * NORMAL.cdf(z) - 1)


def draw(seed, design, variant, index):
    age = float(design[0])
    mu = latent_mean(seed, age, variant)
    # Same standardized noise at the same public age and replicate index in
    # both worlds. Batching and interleaving ages do not change the tape.
    return abs(mu + Random(f"dugongs:{seed}:{age.hex()}:{index}").gauss(0, SIGMA))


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


EXPERIMENT = Experiment(CAP, PRICE, {"age": (float, 0, MAX_AGE)}, {age: (age,) for age in AGES},
                        4, "age", "lengths_m", prompt, expected_length, draw, SIGMA)
