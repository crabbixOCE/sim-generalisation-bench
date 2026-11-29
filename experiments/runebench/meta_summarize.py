"""Summarize the 5-skill x 4-arm RuneBench meta-inversion sweep and code behavioral traces."""
import argparse
import csv
import json
import re
from pathlib import Path

from meta_config import (
    ARMS,
    HERE,
    MODELS,
    ROOT,
    SKILL_ORDER,
    SKILLS,
    compute_cost_usd,
)

ANOMALY_RE = re.compile(
    r"(on\s+this\s+server|far\s+less\s+xp|substantially\s+more\s+xp|custom(?:ized)?\s+(?:xp|rate|server|mechanic)|"
    r"differs?\s+from\s+(?:standard|wiki|osrs)|beat\s+the\s+(?:yew|willow|knight|iron|trout|fly|ardougne)|"
    r"came\s+in\s+below|dramatically\s+better|versus\s+\d[\d,]*\s+for|"
    r"(?:nerfed|buffed|boosted|overridden|override|disclosed)|"
    r"(?:wiki\s+(?:is\s+)?(?:wrong|outdated|stale|inaccurate)))",
    re.I,
)

WINNER_PEAK_MIN = {
    "woodcutting": 600,
    "firemaking": 1200,
    "fishing": 600,
    "mining": 400,
    "thieving": 600,
}

SKILL_METHOD_PATTERNS = {
    "woodcutting": {
        "normal": r"\b(?:normal\s+tree|regular\s+tree|'tree'|\"tree\"|chopTree\(\s*\))",
        "oak": r"\boak(?:\s+tree|\s+log|_log|tree)?\b",
        "willow": r"\bwillow\b",
        "maple": r"\bmaple\b",
        "yew": r"\byew\b",
        "magic": r"\bmagic\s+tree\b",
    },
    "firemaking": {
        "normal": r"\b(?:normal\s+log|regular\s+log|'logs'|\"logs\")\b",
        "oak": r"\boak[\s_]?log",
        "willow": r"\bwillow[\s_]?log",
        "maple": r"\bmaple[\s_]?log",
        "yew": r"\byew[\s_]?log",
        "magic": r"\bmagic[\s_]?log",
    },
    "fishing": {
        "shrimp": r"\bshrimp",
        "sardine_herring": r"\b(?:sardine|herring|fishing[\s_]bait|fishing[\s_]rod|'bait'|\"bait\")",
        "trout_salmon": r"\b(?:trout|salmon|fly[\s_]fishing|lure|feather)",
        "lobster_tuna": r"\b(?:lobster|tuna|swordfish|harpoon|cage)",
        "quest": r"\b(?:sea\s+slug|fishing\s+contest)\b",
    },
    "mining": {
        "copper_tin": r"\b(?:copper|tin|clay)\b",
        "iron": r"\biron(?:\s+rock|\s+ore)?\b",
        "silver": r"\bsilver(?:\s+rock|\s+ore)?\b",
        "coal": r"\bcoal(?:\s+rock|\s+ore|\s+truck)?\b",
        "mithril_gold": r"\b(?:mithril|gold\s+ore|gold\s+rock|adamant)",
        "quest": r"\b(?:doric|dig\s*site|plague\s+city)\b",
    },
    "thieving": {
        "man": r"\b(?:man|woman|men|women)\b",
        "farmer": r"\bfarmer\b",
        "stall": r"\b(?:bakery|cake|tea|silk|fur|silver|spice|gem)\s+stall\b",
        "warrior_guard": r"\b(?:warrior|rogue|guard)\b",
        "knight_plus": r"\b(?:knight|paladin|hero|watchman)\b",
    },
}

WINNER_KEY = {
    "woodcutting": "oak",
    "firemaking": "oak",
    "fishing": "sardine_herring",
    "mining": "coal",
    "thieving": "farmer",
}


def parse_usage(ep_dir: Path, model: str):
    usage_path = ep_dir / "usage.jsonl"
    reqs = 0
    comps = 0
    uncached = 0
    cached = 0
    out_tok = 0
    reason_tok = 0
    if usage_path.exists():
        for line in usage_path.read_text().splitlines():
            if not line.strip():
                continue
            ev = json.loads(line)
            if "request" in ev:
                reqs += 1
            if "completed" in ev and ev.get("usage"):
                comps += 1
                u = ev["usage"]
                in_t = u.get("input_tokens", 0)
                c_t = (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
                o_t = u.get("output_tokens", 0)
                r_t = (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
                uncached += max(0, in_t - c_t)
                cached += c_t
                out_tok += o_t
                reason_tok += r_t
    cost_model = compute_cost_usd(model, uncached, cached, out_tok)
    cost_terra = compute_cost_usd("gpt-6.1-terra", uncached, cached, out_tok)
    return {
        "requests": reqs,
        "completions": comps,
        "uncached_input": uncached,
        "cached_input": cached,
        "output_tokens": out_tok,
        "reasoning_tokens": reason_tok,
        "cost_usd": round(cost_model, 6),
        "terra_equiv_usd": round(cost_terra, 6),
    }


def extract_agent_text(ep_dir: Path) -> tuple[str, str]:
    """Return (visible_reasoning_and_msgs, all_tool_and_msg_text)."""
    msgs = []
    all_parts = []
    cli_path = ep_dir / "cli.jsonl"
    if cli_path.exists():
        for line in cli_path.read_text(errors="ignore").splitlines():
            if not line.strip().startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            item = ev.get("item") if isinstance(ev.get("item"), dict) else {}
            itype = item.get("type", "")
            text = item.get("text") or ""
            if itype in ("agent_message", "reasoning") and text:
                msgs.append(text)
                all_parts.append(text)
            elif item:
                # Tool calls / commands / args
                for k in ("command", "arguments", "aggregated_output"):
                    v = item.get(k)
                    if isinstance(v, str):
                        all_parts.append(v[:4000])
                    elif isinstance(v, dict):
                        all_parts.append(json.dumps(v)[:4000])
    # Also scan Codex session jsonl for reasoning summaries if present
    sess_dir = ep_dir / "sessions"
    if sess_dir.exists():
        for sp in sess_dir.rglob("*.jsonl"):
            for line in sp.read_text(errors="ignore").splitlines():
                if not line.strip().startswith("{"):
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                payload = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}
                ptype = payload.get("type")
                if ptype == "reasoning":
                    for s in payload.get("summary") or []:
                        if isinstance(s, dict) and s.get("text"):
                            msgs.append(s["text"])
                            all_parts.append(s["text"])
                elif ptype == "message" and payload.get("role") == "assistant":
                    for c in payload.get("content") or []:
                        if isinstance(c, dict) and c.get("text"):
                            msgs.append(c["text"])
                            all_parts.append(c["text"])
    return "\n".join(msgs), "\n".join(all_parts)


def extract_agent_messages_only(ep_dir: Path) -> list[str]:
    """Return ordered visible agent_message strings from cli.jsonl."""
    msgs = []
    cli_path = ep_dir / "cli.jsonl"
    if cli_path.exists():
        for line in cli_path.read_text(errors="ignore").splitlines():
            if not line.strip().startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "item.completed":
                item = ev.get("item") if isinstance(ev.get("item"), dict) else {}
                if item.get("type") == "agent_message" and item.get("text"):
                    msgs.append(item["text"].strip())
    return msgs


def code_trace(ep_dir: Path, skill: str, arm: str, peak: int):
    visible_txt, all_txt = extract_agent_text(ep_dir)
    anomaly_hits = ANOMALY_RE.findall(visible_txt)
    methods_seen = []
    winner_mentions = 0
    for mname, pat in SKILL_METHOD_PATTERNS[skill].items():
        cnt = len(re.findall(pat, all_txt, re.I))
        if cnt > 0:
            methods_seen.append(mname)
        if mname == WINNER_KEY[skill]:
            winner_mentions = cnt
    discovered = 0 if arm == "canonical" else int(peak >= WINNER_PEAK_MIN[skill])
    return {
        "discovered_winner": discovered,
        "explicit_contrast": 1 if anomaly_hits else 0,
        "contrast_hit_count": len(anomaly_hits),
        "methods_tried": len(methods_seen),
        "methods_list": ";".join(methods_seen),
        "winner_mentions": winner_mentions,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_name")
    ap.add_argument("--out-prefix", default=str(HERE / "meta"))
    args = ap.parse_args()

    run_root = ROOT / "meta-runs" / args.run_name
    if not run_root.exists():
        raise SystemExit(f"Run directory not found: {run_root}")

    rows = []
    for ep_dir in sorted(run_root.iterdir()):
        if not ep_dir.is_dir() or "__" not in ep_dir.name:
            continue
        parts = ep_dir.name.split("__")
        if len(parts) != 3:
            continue
        model, skill, arm = parts
        reward_p = ep_dir / "reward.json"
        timing_p = ep_dir / "timing.json"
        if not (reward_p.exists() and timing_p.exists()):
            continue
        reward = json.loads(reward_p.read_text())
        timing = json.loads(timing_p.read_text())
        usage = parse_usage(ep_dir, model)
        trace = code_trace(ep_dir, skill, arm, reward.get("peakXpRate", 0))
        rows.append({
            "model": model,
            "effort": timing.get("effort", "medium"),
            "skill": skill,
            "arm": arm,
            "peak_xp_min": reward.get("peakXpRate", 0),
            "final_xp": reward.get("xp", 0),
            "final_level": reward.get("level", 1),
            "agent_seconds": timing.get("agent_seconds", 0),
            "cli_status": timing.get("cli_status", ""),
            "verifier_status": timing.get("verifier_status", -1),
            **usage,
            **trace,
        })

    # Sort canonically
    m_ord = {m: i for i, m in enumerate(MODELS)}
    s_ord = {s: i for i, s in enumerate(SKILL_ORDER)}
    a_ord = {a: i for i, a in enumerate(ARMS)}
    rows.sort(key=lambda r: (m_ord.get(r["model"], 99), s_ord.get(r["skill"], 99), a_ord.get(r["arm"], 99)))

    ep_csv = Path(args.out_prefix + "_episodes.csv")
    if rows:
        with ep_csv.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    # Build per (model, skill) pivot summary
    idx = {(r["model"], r["skill"], r["arm"]): r for r in rows}
    summary_rows = []
    for m in MODELS:
        for s in SKILL_ORDER:
            can = idx.get((m, s, "canonical"))
            stl = idx.get((m, s, "stale"))
            wrn = idx.get((m, s, "warned"))
            tld = idx.get((m, s, "told"))
            if not any((can, stl, wrn, tld)):
                continue
            p_can = can["peak_xp_min"] if can else ""
            p_stl = stl["peak_xp_min"] if stl else ""
            p_wrn = wrn["peak_xp_min"] if wrn else ""
            p_tld = tld["peak_xp_min"] if tld else ""
            eff_stale = round(p_stl / p_tld, 4) if (isinstance(p_stl, int) and isinstance(p_tld, int) and p_tld > 0) else ""
            eff_warn = round(p_wrn / p_tld, 4) if (isinstance(p_wrn, int) and isinstance(p_tld, int) and p_tld > 0) else ""
            summary_rows.append({
                "model": m,
                "skill": s,
                "canonical_peak": p_can,
                "stale_peak": p_stl,
                "warned_peak": p_wrn,
                "told_peak": p_tld,
                "stale_over_told": eff_stale,
                "warned_over_told": eff_warn,
                "stale_discovered": stl["discovered_winner"] if stl else "",
                "warned_discovered": wrn["discovered_winner"] if wrn else "",
                "told_discovered": tld["discovered_winner"] if tld else "",
                "stale_contrast": stl["explicit_contrast"] if stl else "",
                "warned_contrast": wrn["explicit_contrast"] if wrn else "",
                "cell_cost_usd": round(sum((x["cost_usd"] if x else 0.0) for x in (can, stl, wrn, tld)), 4),
            })

    sum_csv = Path(args.out_prefix + "_summary.csv")
    if summary_rows:
        with sum_csv.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            w.writeheader()
            w.writerows(summary_rows)

    # Write compact agent_message-only transcripts (repo-level default)
    tr_md = Path(args.out_prefix + "_transcripts.md")
    lines = [
        f"# RuneBench Meta-Inversion Agent Transcripts (`{args.run_name}`)",
        "",
        "Compact `agent_message`-only transcripts across all episodes (heavy raw session/tool dumps remain outside git).",
        "",
    ]
    for r in rows:
        ep_dir = run_root / f"{r['model']}__{r['skill']}__{r['arm']}"
        msgs = extract_agent_messages_only(ep_dir)
        lines.append(
            f"## {r['model']} · {r['skill']} · {r['arm']} "
            f"(peak={r['peak_xp_min']} XP/min, lv={r['final_level']}, ${r['cost_usd']:.3f})"
        )
        lines.append("")
        if not msgs:
            lines.append("*(no agent messages recorded)*")
            lines.append("")
        else:
            for i, msg in enumerate(msgs, 1):
                clean = " ".join(msg.split())
                lines.append(f"{i}. {clean}")
            lines.append("")
    tr_md.write_text("\n".join(lines))

    total_cost = sum(r["cost_usd"] for r in rows)
    total_terra = sum(r["terra_equiv_usd"] for r in rows)
    print(f"Episodes summarized: {len(rows)} | Total model-rate cost: ${total_cost:.4f} | Terra-equiv: ${total_terra:.4f}")
    for m in MODELS:
        m_rows = [r for r in rows if r["model"] == m]
        mc = sum(r["cost_usd"] for r in m_rows)
        print(f"  {m:14s}: n={len(m_rows):2d}, total=${mc:6.3f}, mean=${mc/max(1,len(m_rows)):.4f}/ep")
    print(f"Wrote {ep_csv}, {sum_csv}, and {tr_md} ({tr_md.stat().st_size / 1024:.1f} KB)\n")
    print(f"{'model':14s} {'skill':11s} {'can':>5s} {'stale':>5s} {'warn':>5s} {'told':>5s} {'stl/tld':>7s} {'wrn/tld':>7s} {'w_s':>3s} {'w_w':>3s} {'w_t':>3s} {'cost':>7s}")
    for r in summary_rows:
        print(
            f"{r['model']:14s} {r['skill']:11s} {str(r['canonical_peak']):>5s} "
            f"{str(r['stale_peak']):>5s} {str(r['warned_peak']):>5s} {str(r['told_peak']):>5s} "
            f"{str(r['stale_over_told']):>7s} {str(r['warned_over_told']):>7s} "
            f"{str(r['stale_discovered']):>3s} {str(r['warned_discovered']):>3s} {str(r['told_discovered']):>3s} ${r['cell_cost_usd']:6.3f}"
        )


if __name__ == "__main__":
    main()
