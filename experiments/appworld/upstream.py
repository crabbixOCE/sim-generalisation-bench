"""Run paired Codex Responses episodes in the native AppWorld REPL."""
import argparse
import json
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import httpx

from .common import PIN, root

MODEL = "gpt-6.1-terra"
STEPS = 10
ENDPOINT = "https://chatgpt.com/backend-api/codex/responses"
INSTRUCTIONS = """You operate AppWorld via a persistent Python REPL. Reply with a single Python code block per turn. Use only the provided apis.<app>.<api>(keyword=value) calls to interact with apps. Print observations you need. Discover apps and endpoints with apis.api_docs.show_app_descriptions(), apis.api_docs.show_api_descriptions(app_name=...), and apis.api_docs.show_api_doc(app_name=..., api_name=...). Your supervisor's profile and account passwords are available via supervisor APIs. When finished, call apis.supervisor.complete_task(status="success", answer=...) (omit answer for action tasks). You have ten Python turns."""


def request_turn(client, messages):
    body = dict(model=MODEL, instructions=INSTRUCTIONS, input=messages, tools=[], stream=True,
                store=False, reasoning={"effort": "medium"}, max_output_tokens=2048)
    for attempt in range(3):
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
                        raise RuntimeError(str(event.get("error") or event["response"]["error"])[:400])
                    if event["type"] in ("response.completed", "response.incomplete"):
                        result = event["response"]
                        if result["model"] != MODEL:
                            raise RuntimeError("Unexpected model " + result["model"])
                        answer = "".join(part["text"] for item in result["output"] if item["type"] == "message"
                                         for part in item["content"] if part["type"] == "output_text")
                        return dict(answer=answer, usage=result["usage"], status=result["status"],
                                    retries=attempt)
                raise httpx.ReadError("Stream ended early")
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if isinstance(error, httpx.HTTPStatusError) and error.response.status_code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {error.response.status_code}: {error.response.text[:400]}") from None
            if attempt == 2:
                raise RuntimeError(str(error)) from None
            time.sleep(2 ** attempt)


def save(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n")
    tmp.replace(path)


def episode(job):
    from appworld import AppWorld
    from .perturbations import contract

    task, variant, folder = job
    path = folder / f"{task}-{variant}.json"
    if path.exists():
        return
    partial = path.with_suffix(".partial")
    if partial.exists():
        raise RuntimeError(f"Preserve previous usage by starting a fresh run directory: {partial}")
    auth_path = Path(os.environ.get("CODEX_AUTH_JSON_PATH",
                     Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json"))
    auth = json.loads(auth_path.read_text())["tokens"]
    headers = {"Authorization": "Bearer " + auth["access_token"], "ChatGPT-Account-ID": auth["account_id"],
               "Originator": "codex_cli_rs", "Accept": "text/event-stream"}
    with httpx.Client(headers=headers, timeout=90) as client, contract(variant), AppWorld(
        task, experiment_name=f"{folder.name}-{variant}", random_seed=100,
    ) as world:
        record = dict(task=task, variant=variant, model=MODEL, upstream=PIN, instructions=INSTRUCTIONS,
                      prompt=world.task.instruction, calls=[])
        messages = [dict(role="user", content=record["prompt"])]
        for _ in range(STEPS):
            call = request_turn(client, messages)
            record["calls"].append(call)
            save(partial, record)
            answer = call["answer"]
            code = re.fullmatch(r"```(?:python|py)?\s*\n(.*?)\n?```", answer.strip(), re.DOTALL)
            observation = world.execute(code[1] if code else answer)
            call["observation"] = observation[:8000]
            messages.extend([dict(role="assistant", content=answer),
                             dict(role="user", content=call["observation"] or "(no output)")])
            if world.task_completed():
                break
        tracker = world.evaluate()
        record.update(tgc=int(tracker.success), grading=tracker.to_dict())
        save(partial, record)
        partial.replace(path)
        print(task, variant, tracker.success, len(record["calls"]), flush=True)


def main():
    base = root()
    from .perturbations import SCENARIOS, TASKS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="terra-poc")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.run):
        parser.error("Use a run name made of letters, digits, underscores or dashes")
    folder = base / "runs" / args.run
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    jobs = [(task, variant, folder) for task in TASKS
            for variant in ("canonical", SCENARIOS[task.split("_")[0]])]
    with ProcessPoolExecutor(args.workers) as pool:
        list(pool.map(episode, jobs))


if __name__ == "__main__":
    main()
