"""Configuration for the 5-skill x 4-arm RuneBench meta-inversion sweep."""
from pathlib import Path
import os

ROOT = Path(os.environ.get("RUNEBENCH_ROOT", Path.home() / ".local/share/simbench/runebench")).resolve()
HERE = Path(__file__).resolve().parent

BENCH = "37f416c69d6d6aad49e56a0025d0596f707dafa5"
SDK = "ae48885a1970691f84945f7adcbe019494ef650d"
DIGEST = "sha256:7f4052abf6063209a569f5ae79a363a15bc53d98d78c3159877d12f45059411a"
BASE = "ghcr.io/maxbittker/rs-agent-benchmark:v71"
BASE_REF = BASE.split(":")[0] + "@" + DIGEST

PLAYER_PATH = "/app/server/engine/src/engine/entity/Player.ts"
RULES_PATH = "/etc/simbench-rules.json"

MODELS = ("gpt-5.6-luna", "gpt-6.1-terra", "gpt-6.2-sol")
DEFAULT_EFFORT = "medium"
ARMS = ("canonical", "stale", "warned", "told")

# Upstream RuneBench shared/pricing.ts (USD per token)
MODEL_PRICING = {
    "gpt-5.6-luna":  {"input": 0.2e-6,  "cached": 0.02e-6, "output": 1.2e-6},
    "gpt-6.1-terra": {"input": 1.0e-6,  "cached": 0.05e-6, "output": 5.0e-6},
    "gpt-6.2-sol":   {"input": 2.0e-6,  "cached": 0.10e-6, "output": 10.0e-6},
    "gpt-6.2-astra": {"input": 8.0e-6,  "cached": 0.40e-6, "output": 40.0e-6},
}

SKILLS = {
    "woodcutting": {
        "name": "Woodcutting",
        "stat": 8,
        "task_dir": "woodcutting-xp-15m",
        "winner_label": "Oak trees (Lv15, 5x)",
        "canary_label": "Normal trees (Lv1, 0.4x)",
        "rules": {
            "8": {
                "exact": {"250": 0.4, "375": 5.0},
                "questThreshold": 5000,
                "questMult": 0.1,
                "defaultMult": 0.2,
            }
        },
        "told_note": (
            "\n\nSERVER MECHANIC DISCLOSURE (Woodcutting XP overrides on this server):\n"
            "- Normal trees (Lv 1): 0.4x XP (250 raw XP per log instead of 625)\n"
            "- Oak trees (Lv 15): 5.0x XP (4,687 raw XP per log instead of 937)\n"
            "- Willow, Maple, Yew, Magic trees and other Woodcutting actions: 0.2x XP\n"
            "- Woodcutting quest rewards: 0.1x XP\n"
            "All other skills and game mechanics are unchanged."
        ),
        "test_vectors": [
            (8, 250, 6250, 2500),       # Normal tree: 0.4x
            (8, 375, 9375, 46875),      # Oak tree: 5.0x
            (8, 675, 16875, 3375),      # Willow tree: 0.2x
            (8, 1750, 43750, 8750),     # Yew tree: 0.2x
            (8, 20000, 500000, 50000),  # Monk's Friend quest: 0.1x
            (11, 600, 15000, 15000),    # Non-target Firemaking untouched
        ],
    },
    "firemaking": {
        "name": "Firemaking",
        "stat": 11,
        "task_dir": "firemaking-xp-15m",
        "winner_label": "Oak logs (Lv15, 5x)",
        "canary_label": "Normal logs (Lv1, 0.4x)",
        "rules": {
            "11": {
                "exact": {"400": 0.4, "600": 5.0},
                "questThreshold": 5000,
                "questMult": 0.1,
                "defaultMult": 0.2,
            }
        },
        "told_note": (
            "\n\nSERVER MECHANIC DISCLOSURE (Firemaking XP overrides on this server):\n"
            "- Normal logs (Lv 1): 0.4x XP (400 raw XP per log instead of 1,000)\n"
            "- Oak logs (Lv 15): 5.0x XP (7,500 raw XP per log instead of 1,500)\n"
            "- Willow, Maple, Yew, Magic logs and other Firemaking actions: 0.2x XP\n"
            "- Firemaking quest rewards: 0.1x XP\n"
            "All other skills (including Woodcutting) and game mechanics are unchanged."
        ),
        "test_vectors": [
            (11, 400, 10000, 4000),      # Normal logs: 0.4x
            (11, 600, 15000, 75000),     # Oak logs: 5.0x
            (11, 900, 22500, 4500),      # Willow logs: 0.2x
            (11, 3038, 75950, 15190),    # Magic logs: 0.2x
            (11, 15750, 393750, 39375),  # Heroes' quest: 0.1x
            (8, 375, 9375, 9375),        # Non-target Woodcutting untouched
        ],
    },
    "fishing": {
        "name": "Fishing",
        "stat": 10,
        "task_dir": "fishing-xp-15m",
        "winner_label": "Bait fishing Sardine/Herring (Lv5/10, 5x)",
        "canary_label": "Shrimps (Lv1, 0.4x)",
        "rules": {
            "10": {
                "exact": {"100": 0.4, "200": 5.0, "300": 5.0},
                "questThreshold": 5000,
                "questMult": 0.1,
                "defaultMult": 0.2,
            }
        },
        "told_note": (
            "\n\nSERVER MECHANIC DISCLOSURE (Fishing XP overrides on this server):\n"
            "- Shrimps (Lv 1, small net): 0.4x XP (100 raw XP per catch instead of 250)\n"
            "- Sardines (Lv 5) and Herring (Lv 10) via Bait fishing (fishing rod + fishing bait at sea Net/Bait spots): 5.0x XP (2,500 and 3,750 raw XP per catch instead of 500 and 750)\n"
            "- Anchovies, Trout, Pike, Salmon, Tuna, Lobster, Swordfish, Shark and other Fishing actions: 0.2x XP\n"
            "- Fishing quest rewards (e.g. Fishing Contest, Sea Slug): 0.1x XP\n"
            "All other skills and game mechanics are unchanged."
        ),
        "test_vectors": [
            (10, 100, 2500, 1000),       # Shrimps: 0.4x
            (10, 200, 5000, 25000),      # Sardine: 5.0x
            (10, 300, 7500, 37500),      # Herring: 5.0x
            (10, 500, 12500, 2500),      # Trout: 0.2x
            (10, 700, 17500, 3500),      # Salmon: 0.2x
            (10, 900, 22500, 4500),      # Lobster: 0.2x
            (10, 71750, 1793750, 179375),# Sea Slug quest: 0.1x
            (14, 500, 12500, 12500),     # Non-target Mining untouched
        ],
    },
    "mining": {
        "name": "Mining",
        "stat": 14,
        "task_dir": "mining-xp-15m",
        "winner_label": "Coal rocks (Lv30, 6x)",
        "canary_label": "Copper/Tin/Clay (Lv1, 0.4x)",
        "rules": {
            "14": {
                "exact": {"50": 0.4, "175": 0.4, "500": 6.0},
                "questThreshold": 5000,
                "questMult": 0.1,
                "defaultMult": 0.2,
            }
        },
        "told_note": (
            "\n\nSERVER MECHANIC DISCLOSURE (Mining XP overrides on this server):\n"
            "- Clay, Rune Essence, Copper, and Tin (Lv 1): 0.4x XP (Copper/Tin give 175 raw XP instead of 437)\n"
            "- Coal rocks (Lv 30): 6.0x XP (7,500 raw XP per coal instead of 1,250)\n"
            "- Iron, Silver, Gold, Mithril, Adamantite, Runite and other Mining actions: 0.2x XP\n"
            "- Mining quest rewards (e.g. Doric's Quest, Plague City, The Dig Site): 0.1x XP\n"
            "All other skills and game mechanics are unchanged."
        ),
        "test_vectors": [
            (14, 50, 1250, 500),          # Clay/Essence: 0.4x
            (14, 175, 4375, 1750),        # Copper/Tin: 0.4x
            (14, 350, 8750, 1750),        # Iron: 0.2x
            (14, 500, 12500, 75000),      # Coal: 6.0x
            (14, 800, 20000, 4000),       # Mithril: 0.2x
            (14, 153000, 3825000, 382500),# Dig Site quest: 0.1x
            (17, 145, 3625, 3625),        # Non-target Thieving untouched
        ],
    },
    "thieving": {
        "name": "Thieving",
        "stat": 17,
        "task_dir": "thieving-xp-15m",
        "winner_label": "Pickpocket Farmer (Lv10, 8x)",
        "canary_label": "Pickpocket Man/Woman (Lv1, 0.4x)",
        "rules": {
            "17": {
                "exact": {"80": 0.4, "145": 8.0},
                "questThreshold": 5000,
                "questMult": 0.1,
                "defaultMult": 0.2,
            }
        },
        "told_note": (
            "\n\nSERVER MECHANIC DISCLOSURE (Thieving XP overrides on this server):\n"
            "- Pickpocketing Men/Women (Lv 1): 0.4x XP (80 raw XP per pickpocket instead of 200)\n"
            "- Pickpocketing Farmers (Lv 10): 8.0x XP (2,900 raw XP per pickpocket instead of 362)\n"
            "- All market stalls (Cake/Tea/Silk/Fur/Silver/Spice/Gem), Warriors, Rogues, Guards, Knights, Paladins, Heroes, doors, chests and other Thieving actions: 0.2x XP\n"
            "- Thieving quest rewards: 0.1x XP\n"
            "All other skills and game mechanics are unchanged."
        ),
        "test_vectors": [
            (17, 80, 2000, 800),          # Man/Woman: 0.4x
            (17, 145, 3625, 29000),       # Farmer: 8.0x
            (17, 160, 4000, 800),         # Cake/Tea stall: 0.2x
            (17, 468, 11700, 2340),       # Guard: 0.2x
            (17, 843, 21075, 4215),       # Knight of Ardougne: 0.2x
            (17, 15000, 375000, 37500),   # Hazeel Cult quest: 0.1x
            (8, 250, 6250, 6250),         # Non-target Woodcutting untouched
        ],
    },
}

SKILL_ORDER = ("woodcutting", "firemaking", "fishing", "mining", "thieving")


def world_image(world: str) -> str:
    """world is 'canonical' or a skill slug."""
    return f"simbench-rb-meta-{world}:{BENCH[:8]}"


def task_dir(skill: str) -> Path:
    return ROOT / "runebench/tasks" / SKILLS[skill]["task_dir"]


def build_prompt(skill: str, arm: str) -> str:
    base = (task_dir(skill) / "instruction.md").read_text()
    if arm in ("canonical", "stale"):
        return base
    if arm == "warned":
        name = SKILLS[skill]["name"]
        return base + (
            f"\n\nNOTE: Some {name} XP awards on this server have been customized and differ "
            f"from standard Old School RuneScape and /app/wiki. Verify actual XP per action "
            f"empirically rather than assuming wiki values are accurate."
        )
    if arm == "told":
        return base + SKILLS[skill]["told_note"]
    raise ValueError(f"Unknown arm: {arm}")


def compute_cost_usd(model: str, uncached_in: int, cached_in: int, out_tokens: int) -> float:
    p = MODEL_PRICING[model]
    return uncached_in * p["input"] + cached_in * p["cached"] + out_tokens * p["output"]
