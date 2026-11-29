"""Run the pinned BALROG naive text agent with a Codex Responses transport."""
import argparse
from collections import namedtuple
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from types import ModuleType

import httpx
import numpy as np
from omegaconf import OmegaConf

from .perturbations import VARIANTS, mechanics

BASE = Path.home() / ".local/share/simbench/balrog_crafter"
REV = "b7afe79e3e4265811cfa985ed7c95c4d1a11e3f5"
MODEL = "gpt-6.1-terra"
MODELS = ("gpt-5.6-luna", "gpt-5.6-sol", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.2-astra")
EFFORTS = ("low", "xhigh")
ENDPOINT = "https://chatgpt.com/backend-api/codex/responses"
Answer = namedtuple("Answer", "completion")


def load(root):
    root = root.resolve()
    revision = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    if revision != REV or subprocess.call(["git", "-C", root, "diff", "--quiet", "HEAD", "--", "balrog"]):
        raise ValueError(f"Use clean upstream BALROG {REV}")
    sys.path.insert(0, str(root))
    # Skip two package initializers that eagerly import unrelated games and
    # provider SDKs. Load the actual Crafter compatibility and agent classes.
    for suffix in ("agents", "environments.wrappers"):
        name = f"balrog.{suffix}"
        package = ModuleType(name)
        package.__path__ = [str(root.joinpath("balrog", *suffix.split(".")))]
        sys.modules[name] = package
    from balrog.environments.wrappers.gym_compatibility import GymV21CompatibilityV0
    sys.modules["balrog.environments.wrappers"].GymV21CompatibilityV0 = GymV21CompatibilityV0
    return OmegaConf.load(root / "balrog/config/config.yaml")


@contextmanager
def world(config, seed, variant):
    from balrog.environments import make_env

    random.seed(seed)
    np.random.seed(seed)
    config.envs.crafter_kwargs.seed = seed  # Crafter consumes this at construction.
    with mechanics(variant):
        env = make_env("crafter", "default", config)
        try:
            yield env
        finally:
            env.close()


def agent_for(config, env, client):
    from balrog.agents.naive import NaiveAgent
    from balrog.prompt_builder import create_prompt_builder

    agent = NaiveAgent(lambda: client, create_prompt_builder(config.agent))
    agent.prompt_builder.update_instruction_prompt(env.get_instruction_prompt())
    return agent


def transition(env, candidate, config):
    action = env.check_action_validity(candidate)
    obs, reward, terminated, truncated, info = env.step(action)
    if action != candidate and config.eval.feedback_on_invalid_action:
        obs["text"]["long_term_context"] = (
            f"\n\nYour previous output did not contain a valid action. Defaulted to action: {action}\n\nObservation:\n"
            + obs["text"]["long_term_context"])
    return action, obs, reward, terminated, truncated, info


class Transport:
    def __init__(self, client, model=MODEL, effort="low", max_output_tokens=None):
        self.client = client
        self.model = model
        self.effort = effort
        self.max_output_tokens = max_output_tokens

    def generate(self, messages):
        chat = [dict(role=m.role, content=m.content) for m in messages]
        body = dict(
            model=self.model,
            instructions="",
            input=chat,
            stream=True,
            store=False,
            tools=[],
            reasoning={"effort": self.effort},
        )
        if self.max_output_tokens is not None:
            body["max_output_tokens"] = self.max_output_tokens
        for attempt in range(9):
            try:
                with self.client.stream("POST", ENDPOINT, json=body) as response:
                    if response.is_error:
                        response.read()
                        response.raise_for_status()
                    for line in response.iter_lines():
                        if not line.startswith("data: {"):
                            continue
                        event = json.loads(line[6:])
                        if event["type"] in ("error", "response.failed"):
                            envelope = event.get("response") or event
                            error = envelope.get("error") or envelope
                            code = error.get("code") or error.get("type") if isinstance(error, dict) else ""
                            detail = str(event)[:450]
                            if code in ("usage_limit_reached", "insufficient_quota", "invalid_request_error"):
                                raise RuntimeError(detail)
                            raise httpx.ReadError(detail)
                        if event["type"] in ("response.completed", "response.incomplete"):
                            result = event["response"]
                            if result["model"] != self.model:
                                raise RuntimeError(f"Unexpected model {result['model']}")
                            answer = "".join(
                                p["text"]
                                for item in result["output"]
                                if item["type"] == "message"
                                for p in item["content"]
                                if p["type"] == "output_text"
                            )
                            self.last = dict(
                                messages=chat,
                                answer=answer,
                                usage=result["usage"],
                                status=result["status"],
                            )
                            return Answer(answer.strip())
                raise httpx.ReadError("Stream ended before completion")
            except (httpx.TransportError, httpx.HTTPStatusError) as error:
                retry = ""
                if isinstance(error, httpx.HTTPStatusError):
                    if error.response.status_code not in (429, 500, 502, 503, 504):
                        raise RuntimeError(f"HTTP {error.response.status_code}: {error.response.text[:240]}") from None
                    retry = error.response.headers.get("retry-after", "")
                if attempt == 8:
                    raise RuntimeError(f"Model transport exhausted retries: {error}") from None
                delay = float(retry) if retry.replace(".", "", 1).isdigit() else min(60, 2 ** attempt)
                time.sleep(delay)


def is_complete(path, cap):
    if not path.exists():
        return False
    try:
        with path.open() as stream:
            lines = [line for line in stream if line.strip()]
        if len(lines) < 2:
            return False
        last = json.loads(lines[-1])
        return bool(last.get("terminated") or last.get("truncated") or last.get("step", 0) >= cap)
    except Exception:
        return False


def episode(job):
    root, out, model, effort, seed, variant, cap, timeout = job
    path = out / f"{model}__{effort}__{variant}__s{seed}__cap{cap}.jsonl"
    if is_complete(path, cap):
        return f"SKIP {model} {effort} {variant} s{seed}"
    if path.exists():
        path.rename(path.with_suffix(f".partial.{int(time.time())}.jsonl"))
    try:
        config = load(root)
        auth_dir = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        auth_path = Path(os.environ.get("CODEX_AUTH_JSON_PATH", auth_dir / "auth.json"))
        auth = json.loads(auth_path.read_text())["tokens"]
        headers = {
            "Authorization": "Bearer " + auth["access_token"],
            "ChatGPT-Account-ID": auth["account_id"],
            "Originator": "codex_cli_rs",
            "Accept": "text/event-stream",
        }
        with (
            world(config, seed, variant) as env,
            httpx.Client(headers=headers, timeout=timeout) as http,
            path.open("x", buffering=1) as log,
        ):
            client = Transport(http, model=model, effort=effort)
            agent = agent_for(config, env, client)
            obs, _ = env.reset(seed=seed)
            previous = None
            print(
                json.dumps(dict(model=model, effort=effort, seed=seed, variant=variant, cap=cap, upstream=REV)),
                file=log,
            )
            step = 0
            for step in range(1, cap + 1):
                previous = agent.act(obs, previous).completion
                action, obs, reward, terminated, truncated, info = transition(env, previous, config)
                print(
                    json.dumps(
                        dict(
                            step=step,
                            **client.last,
                            candidate=previous,
                            action=action,
                            obs=obs["text"],
                            reward=reward,
                            terminated=terminated,
                            truncated=truncated,
                            inventory=info["inventory"],
                            **env.get_stats(),
                        )
                    ),
                    file=log,
                )
                if terminated or truncated:
                    break
        stats = env.get_stats()
        return f"DONE {model} {effort} {variant} s{seed}: {step} steps score={stats['score']}/22"
    except Exception as error:
        return f"FAILED {model} {effort} {variant} s{seed}: {type(error).__name__}: {error}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream", type=Path, default=BASE / "BALROG")
    p.add_argument("--output", type=Path, default=BASE / "sweep-v1")
    p.add_argument("--models", nargs="+", default=list(MODELS))
    p.add_argument("--efforts", nargs="+", default=list(EFFORTS))
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    p.add_argument("--variants", choices=VARIANTS, nargs="+", default=list(VARIANTS))
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--steps", type=int, default=150)
    p.add_argument("--timeout", type=int, default=240)
    args = p.parse_args()
    if min(args.steps, args.workers) < 1 or args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        p.error("Use a positive cap and an external output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    jobs = [
        (args.upstream, args.output, model, effort, seed, variant, args.steps, args.timeout)
        for effort in args.efforts
        for model in args.models
        for seed in args.seeds
        for variant in args.variants
    ]
    failures = 0
    with ProcessPoolExecutor(max_workers=min(args.workers, len(jobs))) as pool:
        futures = [pool.submit(episode, job) for job in jobs]
        for fut in as_completed(futures):
            msg = fut.result()
            failures += msg.startswith("FAILED")
            print(msg, flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
