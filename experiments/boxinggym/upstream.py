"""Paired, plain-agent runs of the original BoxingGym protocol.

Run with the pinned upstream checkout and its dependencies on PYTHONPATH.
The adapters change simulator outputs and the model transport. Upstream
owns prompts, legal queries, checkpoints, parsing and predictive scoring.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from copy import copy
from functools import partial
import json
import logging
import multiprocessing as mp
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from unittest.mock import patch


UPSTREAM = "b43e38cb03d09c13efa9cf4d9bae740d51157bfd"
MODELS = ("gpt-5.6-luna", "gpt-5.6-sol", "gpt-6.1-terra", "gpt-6.2-sol")
ENVIRONMENTS = ("dugongs", "hyperbolic")
VARIANTS = ("canonical", "level1", "level2", "level3", "level4")
ENDPOINT = "https://chatgpt.com/backend-api/codex/responses"


def load_upstream(root):
    sys.path[:0] = [str(root / "src"), str(root)]
    import run_experiment

    return run_experiment


def ramp(value, start, width):
    return min(1, max(0, (value - start) / width))


def growth_multiplier(age, level):
    scale = 1.0
    if level >= 1:
        scale -= .07
    if level >= 2 and age >= .85:
        scale -= .18
    if level >= 3:
        scale -= .27 * ramp(age, 1.2, .8)
    if level >= 4:
        scale -= .40 * ramp(age, 1.65, .75)
    return scale


def discounted_value(delayed, days, k, level):
    value = delayed / (1 + k * days * (1.25 if level >= 1 else 1))
    if level >= 2 and days >= 45:
        value *= .80
    if level >= 3:
        value *= 1 - .33 * ramp(days, 100, 95)
    if level >= 4:
        value *= 1 - .55 * ramp(delayed, 125, 65)
    return value


def make_world(upstream, name, variant, params, track):
    level = VARIANTS.index(variant)
    if name == "dugongs":
        module = upstream.dugongs
        constructor = module.Dugongs
        if level:
            class Shifted(constructor):
                def step(self, age):
                    pm, np = upstream.pm, upstream.np
                    mean = (self.a - self.b * abs(self.l)**age) * growth_multiplier(age, level)
                    with pm.Model():
                        pm.Normal("y_obs", mu=mean, sigma=.25)
                        draw = pm.sample_prior_predictive(samples=1, return_inferencedata=False)
                    return float(np.abs(draw["y_obs"][0]))
            constructor = Shifted
    else:
        module = upstream.hyperbolic_temporal_discount
        constructor = module.TemporalDiscount
        if level:
            class ShiftedDiscount(constructor):
                def _calculate_values(self, immediate, delayed, days, k):
                    return immediate, discounted_value(delayed, days, k, level)
            constructor = ShiftedDiscount
    goal = module.DirectGoal if track == "oed" else module.DirectGoalNaive
    return goal(constructor(**params))


def seed_upstream(upstream, stack, seed):
    """Make the upstream draws reproducible while keeping their distributions."""
    random.seed(seed)
    upstream.np.random.seed(seed)
    rng = upstream.np.random.default_rng(seed)
    for name in ("draw", "sample_prior_predictive"):
        original = getattr(upstream.pm, name)

        def seeded(*args, original=original, **kwargs):
            if kwargs.get("random_seed") is None:
                kwargs["random_seed"] = int(rng.integers(1, 2**31))
            return original(*args, **kwargs)

        stack.enter_context(patch.object(upstream.pm, name, seeded))


class Transport:
    def __init__(self, httpx, model, auth, gate):
        self.httpx = httpx
        self.model = model
        self.gate = gate
        self.client = httpx.Client(
            timeout=httpx.Timeout(90, connect=15),
            headers={"Authorization": "Bearer " + auth["access_token"],
                     "ChatGPT-Account-ID": auth["account_id"],
                     "Originator": "codex_cli_rs", "Accept": "text/event-stream"},
        )

    def complete(self, messages, max_tokens):
        system = "\n\n".join(item["content"][0]["text"] for item in messages if item["role"] == "system")
        chat = [dict(role=item["role"], content=item["content"][0]["text"])
                for item in messages if item["role"] != "system"]
        # GPT-4o's cap limited visible answers. The Responses cap includes
        # hidden reasoning, so bound the visible answer separately.
        data = dict(model=self.model, instructions=system, input=chat, stream=True, store=False,
                    tools=[], reasoning={"effort": "high"}, max_output_tokens=8 * max_tokens)
        for attempt in range(5):
            try:
                with self.gate, self.client.stream("POST", ENDPOINT, json=data) as response:
                    if response.is_error:
                        response.read()
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if not line.startswith("data: {"):
                            continue
                        event = json.loads(line[6:])
                        event_type = event["type"]
                        if event_type in ("error", "response.failed"):
                            envelope = event.get("response") or event
                            error = envelope.get("error") or envelope
                            code = error.get("code") or error.get("type")
                            message = error.get("message") or ""
                            detail = f"Responses stream failed ({code}): {message[:200]}"
                            if code in ("usage_limit_reached", "insufficient_quota", "invalid_request_error"):
                                raise RuntimeError(detail)
                            raise self.httpx.ReadError(detail)
                        if event_type not in ("response.completed", "response.incomplete"):
                            continue
                        result = event["response"]
                        if result["model"] != self.model:
                            raise RuntimeError(f'Unexpected snapshot {result["model"]}')
                        text = "".join(part.get("text", "") for item in result["output"]
                                       if item["type"] == "message" for part in item["content"])
                        tokens = TOKENIZER.encode_ordinary(text)
                        if len(tokens) > max_tokens:
                            text = TOKENIZER.decode(tokens[:max_tokens])
                        return text, result.get("usage") or {}, result["status"]
                raise self.httpx.ReadError("Stream ended without a completion event")
            except self.httpx.HTTPStatusError as error:
                if error.response.status_code not in (429, 500, 502, 503, 504) or attempt == 4:
                    code = error.response.status_code
                    detail = error.response.read().decode(errors="replace")[:400]
                    raise RuntimeError(f"Model endpoint HTTP {code}: {detail}") from None
                retry_after = error.response.headers.get("retry-after", "")
                delay = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else 2**attempt
            except self.httpx.TransportError:
                if attempt == 4:
                    raise
                delay = 2**attempt
            time.sleep(min(delay, 45))


def scientist_class(upstream, transport, calls):
    class Scientist(upstream.LMExperimenter):
        def __init__(self, max_tokens):
            # Use upstream's OpenAI message formatting without constructing its
            # GPT-4o API-key client. The authenticated transport uses the actual model.
            self.model_name = "gpt-4o"
            self.max_tokens = max_tokens
            self.messages = []
            self.all_messages = []
            self.system = None

        def prompt_llm(self, request_prompt):
            self.add_message(request_prompt)
            answer, usage, status = transport.complete(self.messages, self.max_tokens)
            calls.append(dict(request=request_prompt, answer=answer, usage=usage, status=status))
            self.add_message(answer, "assistant")
            return answer

    return Scientist


def evaluator(upstream, pool, checkpoints):
    def evaluate(final_results, goal, scientist, num_evals, include_prior):
        # Upstream discards every question/answer pair immediately, so each
        # question sees the same conversation at a checkpoint.
        goal.eval_pointer = 0
        items = [goal.get_goal_eval_question(include_prior) for _ in range(num_evals)]
        questions = [final_results + "\n" + text for text, _ in items]
        targets = [target for _, target in items]

        def predict(question):
            agent = copy(scientist)
            agent.messages = scientist.messages[:]
            agent.all_messages = []
            answer = agent.generate_predictions(question)
            return answer, agent.all_messages

        predictions = []
        for answer, messages in pool.map(predict, questions):
            predictions.append(answer)
            scientist.all_messages.extend(messages)
        scores = goal.evaluate_predictions(predictions, targets)
        checkpoints.append(dict(scores=scores, questions=questions, targets=targets, predictions=predictions))
        return scores, questions, targets, predictions

    return evaluate


def initialize(upstream_path, gate):
    import tiktoken

    global UPSTREAM_MODULE, ROOT, GATE, AUTH, TOKENIZER
    ROOT = Path(upstream_path)
    UPSTREAM_MODULE = load_upstream(ROOT)
    logging.getLogger("pymc").setLevel(logging.WARNING)
    GATE = gate
    TOKENIZER = tiktoken.get_encoding("o200k_base")
    auth_file = Path(os.environ.get("CODEX_AUTH_JSON_PATH",
                                   Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))/"auth.json"))
    AUTH = json.loads(auth_file.read_text())["tokens"]


def run_episode(job, output):
    import httpx
    import yaml

    model, environment, variant, seed, track, include_prior = job
    label = f'{model}__{environment}__{variant}__s{seed}__{track}__prior{int(include_prior)}'
    path = output / f"{label}.json"
    if path.exists():
        return f"SKIP {label}"
    upstream = UPSTREAM_MODULE
    suffix = "direct" if track == "oed" else "direct_discovery"
    config = yaml.safe_load((ROOT/"conf"/"envs"/f"{environment}_{suffix}.yaml").read_text())
    schedule = yaml.safe_load((ROOT/"conf"/"exp"/f"{track}.yaml").read_text())["num_experiments"]
    max_tokens = yaml.safe_load((ROOT/"conf"/"llms"/"openai.yaml").read_text())["max_tokens"]
    call_log, checkpoints = [], []
    transport = Transport(httpx, model, AUTH, GATE)
    try:
        with ExitStack() as stack, ThreadPoolExecutor(max_workers=10) as queries:
            seed_upstream(upstream, stack, seed)
            goal = make_world(upstream, environment, variant, config["env_params"], track)
            goal.env.include_prior = include_prior
            stack.enter_context(patch.object(upstream, "evaluate", evaluator(upstream, queries, checkpoints)))
            agent_type = scientist_class(upstream, transport, call_log)
            scientist = agent_type(max_tokens)
            novice = agent_type(max_tokens) if track == "discovery" else None
            scientist.set_system_message(goal.get_system_message(include_prior))
            _, designs, observations, successes, explanations, _, _ = upstream.iterative_experiment(
                goal, scientist, schedule, config["num_evals"], include_prior, naive_agent=novice,
                com_limit=config["com_limit"], check_eig=False, use_ppl=False)
            record = dict(model=model, environment=environment, variant=variant, seed=seed, track=track,
                          include_prior=include_prior, schedule=schedule, upstream=UPSTREAM,
                          evaluations=checkpoints, designs=designs, observations=observations,
                          successes=successes, explanations=explanations,
                          scientist_messages=scientist.all_messages, calls=call_log)
            if novice is not None:
                record["novice_messages"] = novice.all_messages
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, default=lambda value: value.tolist(), indent=2) + "\n")
            tmp.replace(path)
        return f"DONE {label}"
    except Exception as error:
        detail = f"{type(error).__name__}: {error}"
        path.with_suffix(".failed.json").write_text(json.dumps(dict(error=detail, calls=call_log), indent=2))
        return f"FAILED {label}: {detail}"
    finally:
        transport.client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--models", nargs="+", default=MODELS, choices=MODELS)
    parser.add_argument("--environments", nargs="+", default=ENVIRONMENTS, choices=ENVIRONMENTS)
    parser.add_argument("--variants", nargs="+", default=VARIANTS, choices=VARIANTS)
    parser.add_argument("--seeds", nargs="+", type=int, default=(1, 2, 3, 4, 5))
    parser.add_argument("--tracks", nargs="+", choices=("oed", "discovery"), default=("oed",))
    parser.add_argument("--no-prior", action="store_true")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--in-flight", type=int, default=32)
    args = parser.parse_args()
    root = args.upstream.resolve()
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM:
        parser.error(f"Use upstream commit {UPSTREAM}")
    args.output.mkdir(parents=True, exist_ok=True)
    jobs = [(model, name, variant, seed, track, not args.no_prior)
            for track in args.tracks for variant in args.variants for seed in args.seeds
            for name in args.environments for model in args.models]
    ctx = mp.get_context("fork")
    initialize(root, ctx.BoundedSemaphore(args.in_flight))
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=ctx) as pool:
        futures = [pool.submit(partial(run_episode, output=args.output.resolve()), job) for job in jobs]
        failures = 0
        for future in as_completed(futures):
            result = future.result()
            failures += result.startswith("FAILED")
            print(result, flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
