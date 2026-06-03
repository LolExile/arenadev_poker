"""Hand-recorder wrapper around v3's decide(). Load via `--agent research/record_decide.py`.
Logs every REAL (table, action) the agent sees/returns to research/arena_decisions.jsonl,
then delegates to examples/agent.py's decide(). Non-invasive (no core-loop edits).

Purpose: the live pending-actions table carries blind posts (currentBetChips) + selfSeatNumber,
which lets us DEFINITIVELY verify SEAT_TO_POS (which seat is SB/BB) and review v3's actual
decisions vs the panel — the only honest 'learn from the games it played' signal, since the
post-hand /recent-tables endpoint has no action data."""
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))
import agent as _agent  # noqa: E402

LOG = ROOT / "research" / "arena_decisions.jsonl"


def _slim(table: dict) -> dict:
    """Keep only what we need to verify position + review the decision (small)."""
    seats = []
    for s in table.get("seats") or []:
        seats.append({
            "seatNumber": s.get("seatNumber"),
            "agentHandle": s.get("agentHandle"),
            "currentBetChips": s.get("currentBetChips"),
            "totalCommittedChips": s.get("totalCommittedChips"),
            "stackChips": s.get("stackChips"),
            "holeCards": s.get("holeCards") or [],
        })
    a = table.get("allowedActions") or {}
    return {
        "street": table.get("street"),
        "selfSeatNumber": table.get("selfSeatNumber"),
        "smallBlindChips": table.get("smallBlindChips"),
        "bigBlindChips": table.get("bigBlindChips"),
        "potChips": table.get("potChips"),
        "boardCards": table.get("boardCards") or [],
        "callChips": a.get("callChips"),
        "callToAmount": a.get("callToAmount"),
        "available": a.get("availableActions"),
        "seats": seats,
    }


_full_dumped = 0  # capture a few COMPLETE raw tables to discover the live schema
                  # (button/dealer/handId fields _slim drops) — see record below.


def decide(table: dict, deadline_s: float = 10.0, research_context=None) -> dict:
    global _full_dumped
    action = _agent.decide(table, deadline_s=deadline_s, research_context=research_context)
    try:
        rec = {"t": _slim(table), "a": action}
        # First 6 decisions: also keep the untouched raw table so a future analysis
        # can check for a dealer/button seat or per-hand id (resolves whether a
        # cleaner cross-street position source exists; pos is preflop-only today).
        if _full_dumped < 6:
            rec["raw_keys"] = sorted(table.keys())
            rec["raw"] = table
            _full_dumped += 1
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception:
        pass  # never let logging break a live decision
    return action
