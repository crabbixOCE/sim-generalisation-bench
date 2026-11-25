"""Shared budget, scoring and fixed-design checks for two-choice experiments."""
import json
import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Callable


@dataclass(frozen=True)
class Experiment:
    cap: int
    price: float
    controls: dict
    choices: dict
    prior_choice: object
    answer_key: str
    response_key: str
    prompt: Callable
    mean: Callable
    draw: Callable
    sigma: float | None = None

    def validate_sample(self, request):
        if not isinstance(request, dict) or request.keys() != self.controls.keys() | {"n"}:
            raise ValueError("Supply exactly " + ", ".join([*self.controls, "n"]))
        n = request["n"]
        if type(n) is not int or not 1 <= n <= self.cap:
            raise ValueError(f"n must be an integer from 1 to {self.cap}")
        design = []
        for name, (kind, low, high) in self.controls.items():
            value = request[name]
            numeric = type(value) is int if kind is int else type(value) in (int, float)
            if not numeric or not low <= value <= high:
                raise ValueError(f"{name} must be {kind.__name__} from {low} to {high}")
            design.append(value if kind is int else float(value) + 0.0)
        return tuple(design), n

    def observe(self, seed, variant, design, offset, n):
        draws = [self.draw(seed, design, variant, i) for i in range(offset, offset + n)]
        result = draws if self.sigma is not None else sum(draws)
        return dict(zip(self.controls, design)) | {"n": n, self.response_key: result}

    def decision(self, seed, variant, choice, n):
        means = {arm: self.mean(seed, design, variant) for arm, design in self.choices.items()}
        best = max(means, key=means.get)
        gap = max(means.values()) - min(means.values())
        if gap <= 0:
            raise ValueError("The two decisions have equal expected value")
        cost = self.price * n
        value = means[choice] - cost
        regret = means[best] - value
        return {self.answer_key: choice, f"best_{self.answer_key}": best, "correct": choice == best,
                "measurements": n, "cost": cost, "value": value, "regret": regret,
                "overall": 1 - regret / gap}


def grade(w, budget, cfg, dest, timed_out, truth):
    task = w.EXPERIMENT
    answer = json.loads((dest / "predictions.json").read_text())
    if not isinstance(answer, dict) or answer.keys() != {task.answer_key}:
        raise ValueError(f"Submit a single {task.answer_key} field")
    choice = answer[task.answer_key]
    if not any(type(choice) is type(arm) and choice == arm for arm in task.choices):
        raise ValueError(f"Choose one of {tuple(task.choices)}")
    probes = [json.loads(line) for line in (dest / "probes.jsonl").read_text().splitlines()]
    n = sum(probe["n"] for probe in probes)
    if n > budget:
        raise ValueError("Logged measurements exceed the budget")
    seed = w.TRUTHS[truth]
    scores = task.decision(seed, w.VARIANT, choice, n)
    return dict(scores, world=w.__name__.split(".")[-1], truth=truth, seed=seed,
                budget=budget, probes=len(probes), run=dest.name, timed_out=timed_out,
                model=cfg["model"], effort=cfg["effort"])


def sign_power(high, low, n, sigma):
    if sigma is not None:
        return NormalDist().cdf((high - low) / (sigma * math.sqrt(2 / n)))
    hi = [math.comb(n, k) * high**k * (1 - high)**(n - k) for k in range(n + 1)]
    lo = [math.comb(n, k) * low**k * (1 - low)**(n - k) for k in range(n + 1)]
    # A tied pair of binomial counts receives half credit.
    return sum(p * (sum(lo[:k]) + lo[k] / 2) for k, p in enumerate(hi))


def check(w):
    task = w.EXPERIMENT
    prior = task.prior_choice
    alternative = next(arm for arm in task.choices if arm != prior)
    correct = prior if w.VARIANT == "canonical" else alternative
    n = task.cap // 2
    for index, seed in enumerate(w.TRUTHS):
        low, high = sorted(task.mean(seed, design, w.VARIANT) for design in task.choices.values())
        ceiling = task.decision(seed, w.VARIANT, correct, 0)
        textbook = task.decision(seed, w.VARIANT, prior, 0)
        small = sign_power(high, low, 1, task.sigma)
        full = sign_power(high, low, n, task.sigma)
        if ceiling["overall"] != 1 or full < .95:
            raise ValueError(f"Seed {seed}: direction or power check failed for {w.VARIANT}")
        bank = {}
        for arm, design in task.choices.items():
            reading = task.observe(seed, w.VARIANT, design, 0, n)[task.response_key]
            bank[arm] = sum(reading) if isinstance(reading, list) else reading
        estimate = max(bank, key=bank.get)
        score = task.decision(seed, w.VARIANT, estimate, 2 * n)["overall"]
        print(f'{w.__name__.split(".")[-1]} t={index} seed={seed} range=[{low:.4f},{high:.4f}] '
              f'gap={high-low:.4f} ceiling={ceiling["overall"]:.3f} textbook={textbook["overall"]:.3f} '
              f'power_1/{n}={small:.4f},{full:.4f} fixed={score:.3f}')
