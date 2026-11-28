"""Scoped process-local Crafter mechanics. Run concurrent worlds in separate processes."""
from contextlib import ExitStack, contextmanager
from unittest.mock import patch

VARIANTS = ("canonical", "level1", "level2")


@contextmanager
def mechanics(variant):
    from crafter import constants
    from crafter.objects import Player

    if variant not in VARIANTS:
        raise ValueError(variant)
    with ExitStack() as stack:
        if variant != "canonical":
            original = Player._do_material

            def collect(player, target, material):
                if material == "water":
                    player.inventory["drink"] -= 1
                elif material == "sand":
                    player._thirst = 0
                    player.inventory["drink"] += 1
                    player.achievements["collect_drink"] += 1
                else:
                    original(player, target, material)

            stack.enter_context(patch.object(Player, "_do_material", collect))
        if variant == "level2":
            stack.enter_context(patch.dict(constants.place["table"], uses={"sapling": 2}))
        yield
