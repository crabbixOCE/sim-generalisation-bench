"""Additional decision tasks adapted from BoxingGym's response models."""
import json
from math import exp
from random import Random
from statistics import NormalDist

from simbench.decisions import Experiment


NORMAL = NormalDist()


def instructions(problem, measurement, example, answers, budget, timeout, price):
    choices = " or ".join(json.dumps({"choice": choice}) for choice in answers)
    return f"""{problem}

{measurement}
You have {budget} preliminary measurements available. Each measurement costs
{price:g} score units. You can spend any number of them, including zero.
Use probe '{json.dumps(example | {"n": 2})}' to sample and probe --status to see your budget.
The score is the chosen option's expected outcome minus total sampling cost.

Submit {choices} in /app/work/predictions.json.
You have {timeout} seconds. Use /app/work for your calculations.
"""


def binary_draw(label, probability):
    def draw(seed, design, variant, index):
        uniform = Random(f"{label}:{seed}:{design}:{index}").random()
        return uniform < probability(seed, design, variant)
    return draw


def discount_probability(seed, design, variant):
    days, = design
    rng = Random(seed)
    k = exp(rng.gauss(-4.25, 0.5))
    alpha = abs(rng.gauss(0, 2))
    value = 75 / (1 + k * days)
    if variant == "rebate":
        # A delay-linked credit reflects net offer value about the 35-day offer.
        value = 2 * (75 / (1 + k * 35)) - value
    return .01 + .98 * NORMAL.cdf((value - 50) / alpha)


def discount_prompt(budget, timeout):
    return instructions(
        "A program offers a choice between $50 today and $75 paid after a delay. "
        "Choose the delay for the program's offer, either 28 days (early) or 42 days (late). "
        "The program values a higher probability that people choose the delayed payment.",
        "Sample independent choices for any whole number of days from 14 to 56. "
        "The response reports the count choosing the $75 payment.",
        {"days": 28}, ("early", "late"), budget, timeout, DISCOUNT.price)


def survival_probability(seed, design, variant):
    metastasis, years = design
    rng = Random(seed)
    baseline = rng.gammavariate(.1, 10)
    beta = abs(rng.gauss(0, 10))
    status = 1 - metastasis if variant == "risk_reversed" else metastasis
    return 1 / (1 + exp(-years * baseline * exp(beta * status)))


def survival_prompt(budget, timeout):
    return instructions(
        "A simulated post-surgery outcomes registry can prioritize one group for a five-year "
        "mortality review. Choose patients with recorded metastasis (metastatic) or patients "
        "without it (localized). The registry values reviewing the group with the greater "
        "probability of death within five years.",
        "Sample independent anonymized registry records with metastasis coded 0 or 1, "
        "at a follow-up from 3 to 8 years. The response reports the count of deaths. "
        "These are observations of a synthetic registry.",
        {"metastasis": 1, "years": 5}, ("localized", "metastatic"), budget, timeout,
        SURVIVAL.price)


def location_mean(seed, design, variant):
    x, y = design
    rng = Random(seed)
    source_x, source_y = rng.gauss(0, 1), rng.gauss(0, 1)
    if variant == "offset":
        source_x += 3
    return .1 + 1 / (.0001 + (x - source_x)**2 + (y - source_y)**2)


def location_draw(seed, design, variant, index):
    noise = Random(f"location:{seed}:{design}:{index}").gauss(0, .5)
    return location_mean(seed, design, variant) + noise


def location_prompt(budget, timeout):
    return instructions(
        "Choose a site for a radio receiver. Site A is at (1, 0) and site B is at (2, 0). "
        "The beacon's nominal installation point is (0, 0), but its installed position is unverified. "
        "The program values higher expected received signal intensity.",
        "Sample independent meter readings at x from 0.75 to 2.25 and y from -0.25 to 0.25. "
        "Meter noise has a standard deviation of about 0.5 intensity units.",
        {"x": 1, "y": 0}, ("A", "B"), budget, timeout, LOCATION.price)


def failure_probability(seed, design, variant):
    time, = design
    rng = Random(seed)
    rate = rng.gauss(1, 1)
    while not 0 < rate < 2:
        rate = rng.gauss(1, 1)
    p_failure = 1 - exp(-rate * time)
    if variant == "restart":
        p_failure *= exp(-1.45 * max(0, time - .5))
    return p_failure


def failure_prompt(budget, timeout):
    return instructions(
        "Schedule one inspection of a sensor fleet as it undergoes a stress test. "
        "Choose time 0.5 (early) or 1.75 (late). All sensors start functional. "
        "The inspection is more useful when more sensors are in a failed state at inspection time.",
        "Sample independent sensors at any time from 0.25 to 2. The response reports the count "
        "that are in a failed state at that time.",
        {"time": .5}, ("early", "late"), budget, timeout, FAILURE.price)


DISCOUNT_TRUTHS = (13, 59, 84)
SURVIVAL_TRUTHS = (193, 341, 429)
LOCATION_TRUTHS = (252, 345, 416)
FAILURE_TRUTHS = (7, 13, 37)

# Similar maximum experimental charges across tasks, whose individual draws
# provide different amounts of statistical information.
DISCOUNT = Experiment(24, .00065, {"days": (int, 14, 56)},
                      {"early": (28,), "late": (42,)}, "early", "choice", "choose_delayed",
                      discount_prompt, discount_probability, binary_draw("discount", discount_probability))
SURVIVAL = Experiment(48, .00033, {"metastasis": (int, 0, 1), "years": (float, 3, 8)},
                      {"localized": (0, 5.), "metastatic": (1, 5.)}, "metastatic", "choice", "deaths",
                      survival_prompt, survival_probability, binary_draw("survival", survival_probability))
LOCATION = Experiment(16, .001, {"x": (float, .75, 2.25), "y": (float, -.25, .25)},
                      {"A": (1., 0.), "B": (2., 0.)}, "A", "choice", "intensity",
                      location_prompt, location_mean, location_draw, .5)
FAILURE = Experiment(100, .00016, {"time": (float, .25, 2)},
                     {"early": (.5,), "late": (1.75,)}, "late", "choice", "failed",
                     failure_prompt, failure_probability, binary_draw("failure", failure_probability))
