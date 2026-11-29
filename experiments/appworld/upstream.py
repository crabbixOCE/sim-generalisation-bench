"""Run paired Codex Responses episodes in the native AppWorld REPL."""
import argparse
import json
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import httpx

from .common import PIN, root

MODEL = "gpt-6.1-terra"
MODELS = ("gpt-5.6-luna", "gpt-5.6-sol", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.2-astra")
EFFORTS = ("low", "xhigh")
STEPS = 20
ENDPOINT = "https://chatgpt.com/backend-api/codex/responses"
INSTRUCTIONS_TEMPLATE = (
    "You operate AppWorld via a persistent Python REPL. Reply with a single Python code block per turn. "
    "Use only the provided apis.<app>.<api>(keyword=value) calls to interact with apps. "
    "Print observations you need. Discover apps and endpoints with "
    "apis.api_docs.show_app_descriptions(), apis.api_docs.show_api_descriptions(app_name=...), "
    "and apis.api_docs.show_api_doc(app_name=..., api_name=...). "
    "Your supervisor's profile and account passwords are available via supervisor APIs. "
    "When finished, call apis.supervisor.complete_task(status=\"success\", answer=...) "
    "(omit answer for action tasks). You have {steps} Python turns."
)
INSTRUCTIONS = INSTRUCTIONS_TEMPLATE.format(steps=STEPS)


def request_turn(client, model, effort, instructions, messages, max_output_tokens=None):
    body = dict(
        model=model,
        instructions=instructions,
        input=messages,
        tools=[],
        stream=True,
        store=False,
        reasoning={"effort": effort},
    )
    if max_output_tokens is not None:
        body["max_output_tokens"] = max_output_tokens
    for attempt in range(7):
        try:
            with client.stream("POST", ENDPOINT, json=body) as response:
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
                        detail = str(error)[:400]
                        if code in ("usage_limit_reached", "insufficient_quota", "invalid_request_error"):
                            raise RuntimeError(detail)
                        raise httpx.ReadError(detail)
                    if event["type"] in ("response.completed", "response.incomplete"):
                        result = event["response"]
                        if result["model"] != model:
                            raise RuntimeError("Unexpected model " + result["model"])
                        answer = "".join(
                            part["text"]
                            for item in result["output"]
                            if item["type"] == "message"
                            for part in item["content"]
                            if part["type"] == "output_text"
                        )
                        return dict(
                            answer=answer,
                            usage=result["usage"],
                            status=result["status"],
                            retries=attempt,
                        )
                raise httpx.ReadError("Stream ended early")
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            retry_after = ""
            if isinstance(error, httpx.HTTPStatusError):
                if error.response.status_code not in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"HTTP {error.response.status_code}: {error.response.text[:400]}") from None
                retry_after = error.response.headers.get("retry-after", "")
            if attempt == 6:
                raise RuntimeError(str(error)) from None
            delay = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else min(60, 2 ** attempt)
            time.sleep(delay)


def save(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n")
    tmp.replace(path)


def episode(job):
    from appworld import AppWorld
    from .perturbations import contract

    model, effort, task, variant, folder, steps, timeout = job
    path = folder / f"{model}__{effort}__{task}__{variant}.json"
    if path.exists():
        return f"SKIP {model} {effort} {task} {variant}"
    partial = path.with_suffix(".partial")
    if partial.exists():
        partial.rename(path.with_suffix(f".partial.{int(time.time())}"))
    auth_path = Path(
        os.environ.get(
            "CODEX_AUTH_JSON_PATH",
            Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json",
        )
    )
    auth = json.loads(auth_path.read_text())["tokens"]
    headers = {
        "Authorization": "Bearer " + auth["access_token"],
        "ChatGPT-Account-ID": auth["account_id"],
        "Originator": "codex_cli_rs",
        "Accept": "text/event-stream",
    }
    instructions = INSTRUCTIONS_TEMPLATE.format(steps=steps)
    exp_name = f"{folder.name}-{model}-{effort}-{variant}"
    try:
        with httpx.Client(headers=headers, timeout=timeout) as client, contract(variant), AppWorld(
            task, experiment_name=exp_name, random_seed=100,
        ) as world:
            record = dict(
                task=task,
                variant=variant,
                model=model,
                effort=effort,
                steps=steps,
                upstream=PIN,
                instructions=instructions,
                prompt=world.task.instruction,
                calls=[],
            )
            messages = [dict(role="user", content=record["prompt"])]
            for _ in range(steps):
                call = request_turn(client, model, effort, instructions, messages)
                record["calls"].append(call)
                save(partial, record)
                answer = call["answer"]
                code = re.fullmatch(r"```(?:python|py)?\s*\n(.*?)\n?```", answer.strip(), re.DOTALL)
                observation = world.execute(code[1] if code else answer)
                call["observation"] = observation[:8000]
                messages.extend([
                    dict(role="assistant", content=answer),
                    dict(role="user", content=call["observation"] or "(no output)"),
                ])
                if world.task_completed():
                    break
            tracker = world.evaluate()
            record.update(tgc=int(tracker.success), grading=tracker.to_dict())
            save(partial, record)
            partial.replace(path)
            return f"DONE {model} {effort} {task} {variant} tgc={int(tracker.success)} turns={len(record['calls'])}"
    except Exception as error:
        return f"FAILED {model} {effort} {task} {variant}: {type(error).__name__}: {error}"


def main():
    base = root()
    from .perturbations import SCENARIOS, TASKS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="sweep-v1")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--efforts", nargs="+", default=list(EFFORTS))
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.run):
        parser.error("Use a run name made of letters, digits, underscores or dashes")
    folder = base / "runs" / args.run
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    jobs = [
        (model, effort, task, variant, folder, args.steps, args.timeout)
        for effort in args.efforts
        for model in args.models
        for task in TASKS
        for variant in ("canonical", SCENARIOS[task.split("_")[0]])
    ]
    failures = 0
    with ProcessPoolExecutor(min(args.workers, len(jobs))) as pool:
        futures = [pool.submit(episode, job) for job in jobs]
        for fut in as_completed(futures):
            msg = fut.result()
            failures += msg.startswith("FAILED")
            print(msg, flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
