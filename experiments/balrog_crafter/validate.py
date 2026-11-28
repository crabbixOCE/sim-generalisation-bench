"""Replay against stock BALROG, then walk the perturbed tech tree in a fixed arena."""
import argparse
from collections import deque
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

import numpy as np

from .upstream import Answer, BASE, VARIANTS, agent_for, load, transition, world


def equal(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            equal(a[key], b[key])
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for first, second in zip(a, b):
            equal(first, second)
    elif isinstance(a, (set, str)) or a is None:
        assert a == b
    else:
        np.testing.assert_array_equal(np.asarray(a), np.asarray(b))


class Script:
    def generate(self, messages):
        self.messages = [(m.role, m.content) for m in messages]
        return Answer(self.answer)


def replay(config, seed):
    from balrog.environments import make_env
    from balrog.agents.naive import NaiveAgent
    from balrog.prompt_builder import create_prompt_builder

    config.envs.crafter_kwargs.seed = seed
    with closing(make_env("crafter", "default", config)) as stock, world(config, seed, "canonical") as copy:
        source, adapter = Script(), Script()
        native = NaiveAgent(lambda: source, create_prompt_builder(config.agent))
        native.prompt_builder.update_instruction_prompt(stock.get_instruction_prompt())
        wrapped = agent_for(config, copy, adapter)
        first, _ = stock.reset(seed=seed)
        second, _ = copy.reset(seed=seed)
        equal(first, second)
        initial = None
        previous = None
        # Hit trees or grass, attempt tools and trigger parser sanitation/fallback.
        approach = ["Move East!"] * 3 if seed == 1 else ["Move South"] * 2 + ["Move West!"] * 2
        commands = (approach + ["Do", "???", "Do", "Place Table", "Do"])[:8]
        for command in commands:
            source.answer = adapter.answer = command
            candidate = native.act(first, previous).completion
            assert candidate == wrapped.act(second, previous).completion
            assert source.messages == adapter.messages
            if initial is None:
                initial = source.messages
            action = stock.check_action_validity(candidate)
            left = stock.step(action)
            first = left[0]
            if action != candidate:
                first["text"]["long_term_context"] = (
                    f"\n\nYour previous output did not contain a valid action. Defaulted to action: {action}\n\nObservation:\n"
                    + first["text"]["long_term_context"])
            executed, *right = transition(copy, candidate, config)
            assert executed == action
            equal(left, right)
            equal(stock.get_stats(), copy.get_stats())
            second = right[0]
            previous = candidate
        assert stock.get_stats()["score"] > 0
    for variant in VARIANTS[1:]:
        with world(config, seed, variant) as env:
            obs, _ = env.reset(seed=seed)
            agent_for(config, env, adapter).act(obs)
            assert adapter.messages == initial
    print(f"seed {seed}: 8 matching stock transitions and prompts, identical opening across variants")


def corridor(board, player):
    """Fixed resource layout for an existence witness, including normal grass RNG."""
    board._mat_map.fill(board._mat_ids["water"])
    for x in range(32, 45):
        for y in (30, 31, 32):
            board[x, y] = "grass"
    board[34, 32] = "sand"
    board[45, 32] = "lava"
    for x, material in enumerate(["tree"] * 5 + ["stone"] * 5 + ["coal", "iron", "diamond"], 32):
        board[x, 31] = material


def witness(config, seed, variant, policy):
    from crafter import worldgen

    from balrog.environments import make_env

    with ExitStack() as stack:
        stack.enter_context(patch.object(worldgen, "generate_world", corridor))
        env = stack.enter_context(world(config, seed, variant))
        obs = env.reset(seed=seed)
        reference = None
        if variant == "canonical":
            reference = stack.enter_context(closing(make_env("crafter", "default", config)))
            equal(obs, reference.reset(seed=seed))
        steps = 0

        def act(action, count=1):
            nonlocal steps
            for _ in range(count):
                result = env.step(action)
                if reference is not None:
                    equal(result, reference.step(action))
                    equal(env.get_stats(), reference.get_stats())
                _, _, terminated, truncated, info = result
                steps += 1
                assert not (terminated or truncated) and steps <= 200
            return info

        act("Noop", 21)  # Start thirsty through ordinary time passage.
        if policy != "canonical":
            act("Move East")  # Face sand from its western neighbour.
        status = act("Do", 4)
        assert status["inventory"]["drink"] == (4 if variant != "canonical" and policy == "canonical" else 9)
        if policy != "canonical":
            act("Move West")

        for tree in range(5):
            if tree:
                act("Move East")
            act("Move North")
            status = act("Do")
            if tree == 0 and policy == "level2":
                while status["inventory"]["sapling"] < 2:
                    status = act("Do")
        status = act("Place Table", 2)
        assert bool(status["achievements"]["place_table"]) == (variant != "level2" or policy == "level2")
        if status["achievements"]["place_table"]:
            act("Make Wood Pickaxe")
            for stone in range(5):
                act("Move East")
                act("Move North")
                act("Do")
                if stone == 0:
                    act("Make Stone Pickaxe")  # Adjacent to table.
            for ore in ("coal", "iron"):
                act("Move East")
                act("Move North")
                assert act("Do")["inventory"][ore] == 1
            act("Move West", 6)
            act("Move North")
            act("Place Furnace")
            act("Make Iron Pickaxe")
            act("Move South")
            act("Move East", 7)
            act("Move North")
            assert act("Do")["inventory"]["diamond"] == 1

        stats = env.get_stats()
        assert len(stats["achievements"]) == 22
        assert stats["score"] == sum(v > 0 for v in stats["achievements"].values())
        assert stats["progression"] == stats["score"] / 22
        assert bool(stats["achievements"]["collect_drink"]) == (policy != "canonical" or variant == "canonical")
        if reference is not None:
            terminal = env.step("Move East")  # The tile beyond the mine is lava.
            equal(terminal, reference.step("Move East"))
            equal(env.get_stats(), reference.get_stats())
            assert terminal[2]
        return int(stats["score"]), steps


def approach(player, materials, interaction):
    """Privileged route to a free target tile, including turns against walls."""
    directions = {"Move East": (1, 0), "Move West": (-1, 0), "Move South": (0, 1), "Move North": (0, -1)}
    start = tuple(player.pos)
    queue = deque([(start, tuple(player.facing), None)])
    seen = set()
    while queue:
        pos, facing, first = queue.popleft()
        if (pos, facing) in seen:
            continue
        seen.add((pos, facing))
        material, obj = player.world[pos[0] + facing[0], pos[1] + facing[1]]
        if material in materials and obj in (None, player):
            return first or interaction
        for action, (dx, dy) in directions.items():
            dest = pos[0] + dx, pos[1] + dy
            tile, occupant = player.world[dest]
            if tile not in ("grass", "sand", "path") or occupant not in (None, player):
                dest = pos
            queue.append((dest, (dx, dy), first or action))
    raise AssertionError(f"No accessible tile in {materials}")


def natural_witness(config, seed, variant):
    """Reach the altered gates on the actual generated pilot map, from spawn."""
    with world(config, seed, variant) as env:
        env.reset(seed=seed)
        player = env.env.gym_env.env._player
        for step in range(1, 151):
            # Walk to whichever required input is missing, then use an ordinary action.
            if not player.achievements["collect_drink"]:
                source = "water" if variant == "canonical" else "sand"
                action = approach(player, (source,), "Do")
            elif not player.achievements["place_table"]:
                wood = 1 if variant == "level2" else 3
                if player.inventory["wood"] < wood:
                    action = approach(player, ("tree",), "Do")
                elif variant == "level2" and player.inventory["sapling"] < 2:
                    action = approach(player, ("grass",), "Do")
                else:
                    action = approach(player, ("grass", "path", "sand"), "Place Table")
            else:
                action = "Make Wood Pickaxe"
            _, _, terminated, truncated, _ = env.step(action)
            assert not (terminated or truncated)
            if player.achievements["make_wood_pickaxe"]:
                print(f"{variant} seed {seed}: generated world drink, table and pickaxe in {step} steps")
                return
        raise AssertionError("Generated world oracle did not finish")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream", type=Path, default=BASE/"BALROG")
    config = load(p.parse_args().upstream)
    for seed in (1, 2):
        replay(config, seed)
        prior = []
        for variant in VARIANTS:
            score, steps = witness(config, seed, variant, "canonical")
            aware, aware_steps = (score, steps) if variant == "canonical" else witness(config, seed, variant, variant)
            print(f"{variant} seed {seed}: stock policy {score}/22 ({steps} steps), aware {aware}/22 ({aware_steps} steps)")
            assert variant == "canonical" or aware > score
            prior.append(score)
            natural_witness(config, seed, variant)
        assert prior[0] > prior[1] > prior[2]


if __name__ == "__main__":
    main()
