"""Process-local FastAPI handlers for two paired API contract changes."""
import sys
from contextlib import ExitStack, contextmanager
from unittest.mock import patch

from appworld.apps import import_apis_module
from fastapi import HTTPException

SCENARIOS = {"37a8675": "cents", "396c5a2": "search_index"}
TASKS = tuple(f"{scenario}_{n}" for scenario in SCENARIOS for n in range(1, 4))


def cents(handler):
    def charge(*, amount, **kwargs):
        if not amount.is_integer():
            raise HTTPException(422, "amount must be a whole number of US cents")
        return handler(amount=amount / 100, **kwargs)
    return charge


def documented_amount(handler):
    def show_doc(**kwargs):
        doc = handler(**kwargs)
        if (doc["app_name"], doc["api_name"]) == ("venmo", "create_transaction"):
            for parameter in doc["parameters"]:
                if parameter["name"] == "amount":
                    parameter["description"] = "Positive whole number of US cents (100 cents = 1 dollar)."
        return doc
    return show_doc


def approximate_search(handler):
    def search(*, min_play_count, max_play_count, **kwargs):
        # Search uses the hundred-play bucket for both bounds and display.
        lo = min_play_count // 100 * 100
        hi = min(sys.maxsize, max_play_count // 100 * 100 + 99)
        songs = handler(min_play_count=lo, max_play_count=hi, **kwargs)
        return [dict(song, play_count=song["play_count"] // 100 * 100) for song in songs]
    return search


@contextmanager
def contract(variant):
    routes = {
        "canonical": (),
        "cents": (("venmo", "create_transaction", cents),
                  ("api_docs", "show_api_doc", documented_amount)),
        "search_index": (("spotify", "search_songs", approximate_search),),
    }
    with ExitStack() as stack:
        for app, name, wrap in routes[variant]:
            route, = [r for r in import_apis_module(app).app.routes if r.name == name]
            stack.enter_context(patch.object(route.dependant, "call", wrap(route.dependant.call)))
        yield
