"""Arena PokerKit — L1 heuristic agent. EDIT THIS FILE.

Three functions here are the surface builders normally touch:

  - retrieve_solver_context(table)  → Auto Research hook (preflop chart,
                                      postflop solver, opponent HUD).
                                      See examples/research_static_chart.py
                                      for a runnable example you can swap in.

  - estimate_equity(hole, board)    → Monte Carlo equity vs 1 villain.
                                      Backed by `treys`; tune `sims` to
                                      trade speed for accuracy.

  - decide(table, deadline_s, ctx)  → Return one action:
                                      {action, amount?, message, reasoning}.

Everything else is glue. HTTP client, retries, introspection, credential
cache and dry-run scaffolding live in `arena_client.py` and `mock.py`.

CLI:
    uv run examples/agent.py                       # live (uses .env)
    uv run examples/agent.py --competition-id <id> # override env
    uv run examples/agent.py --dry-run             # mock loop, no network
    uv run examples/agent.py --dry-run-scenario queued|stale
    uv run examples/agent.py --max-hands 10        # cap hands (server-settled)
    uv run examples/agent.py --agent path/to/decide.py  # plug-in decide()

You can also use the branded CLI: `pokerkit run --max-hands 10`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from typing import Any, Optional

from dotenv import load_dotenv

from arena_client import (
    ArenaClient,
    ArenaError,
    DEFAULT_BASE,
    append_iteration,
    assert_endpoints,
    fetch_introspection,
    load_or_register,
    load_state,
    resolve_terminal_phases,
    save_state,
)

# treys is the fast hand evaluator; pokerkit comes along for the ride
# (builders can swap in PokerKit Monte Carlo if they want).
try:
    from treys import Card as TreysCard, Evaluator as TreysEvaluator, Deck as TreysDeck
    _HAS_TREYS = True
except Exception:  # pragma: no cover
    _HAS_TREYS = False


POLL_INTERVAL = 1.0        # tight pending-actions poll (halved from 2.0 in 0.3.2)
POLL_JITTER = 0.5
STATUS_REFRESH_S = 8.0      # background refresh of benchmark/status


# ─── Auto Research hook ───────────────────────────────────────────
# Called immediately before decide(table) on every fresh pending table.
# Default impl is a no-op. Plug in real research by overriding this with:
#   - examples/research_static_chart.py (runnable preflop chart example)
#   - GTOWizard API (free 100/day tier)
#   - WASM Postflop / TexasSolver retrieval
#   - opponent HUD from /texas/agent-stats?agentId=...
# See docs/strategy.md "Auto Research" for the L2/L3 wiring pattern.
_PREFLOP_JSON_CACHE: dict | None = None


def retrieve_solver_context(table: dict) -> dict:
    """Return extra context for decide(): tunable `knobs` loaded from
    research/preflop.json (the Stage-4 tuning surface). Cached after first
    read; returns {} on any error so a bad/missing file never breaks a match.
    decide() works fine without this (baked-in defaults) — it's an override hook."""
    global _PREFLOP_JSON_CACHE
    if _PREFLOP_JSON_CACHE is None:
        _PREFLOP_JSON_CACHE = {}
        for cand in ("research/preflop.json",
                     os.path.join(os.path.dirname(__file__), "..", "research", "preflop.json")):
            try:
                with open(cand, "r", encoding="utf-8") as fh:
                    _PREFLOP_JSON_CACHE = json.load(fh)
                break
            except (OSError, ValueError):
                continue
    return _PREFLOP_JSON_CACHE if isinstance(_PREFLOP_JSON_CACHE, dict) else {}


# ─── Hand strength estimation (treys) ─────────────────────────────────

# Preflop equity table — used when treys is unavailable, or as a preflop
# fallback when there is no time for Monte Carlo.
_PREFLOP_EQUITY = {
    "AA": 0.85, "KK": 0.82, "QQ": 0.80, "JJ": 0.77, "TT": 0.75,
    "99": 0.72, "88": 0.69, "77": 0.66, "66": 0.63, "55": 0.60,
    "44": 0.57, "33": 0.54, "22": 0.50,
    "AKs": 0.67, "AKo": 0.65, "AQs": 0.66, "AQo": 0.64, "AJs": 0.65,
    "AJo": 0.63, "ATs": 0.64, "KQs": 0.63, "KQo": 0.61, "KJs": 0.62,
    "QJs": 0.60, "JTs": 0.58, "T9s": 0.54, "98s": 0.52,
}


def _hand_class(hole: list[str]) -> str:
    ranks = "23456789TJQKA"
    if len(hole) != 2:
        return ""
    r1, s1 = hole[0][0].upper(), hole[0][-1].lower()
    r2, s2 = hole[1][0].upper(), hole[1][-1].lower()
    if r1 not in ranks or r2 not in ranks:
        return ""
    if ranks.index(r1) < ranks.index(r2):
        r1, r2 = r2, r1
        s1, s2 = s2, s1
    if r1 == r2:
        return r1 + r2
    return f"{r1}{r2}{'s' if s1 == s2 else 'o'}"


def estimate_equity(hole: list[str], board: list[str], sims: int = 200,
                    deadline_s: float = 10.0) -> float:
    """Monte Carlo equity vs 1 random opponent. Falls back to preflop chart
    if treys is missing or time is tight."""
    cls = _hand_class(hole)
    if not _HAS_TREYS or deadline_s < 2.0:
        return _PREFLOP_EQUITY.get(cls, 0.45)
    if not board:
        # Preflop chart is more reliable than 200 random sims, and it's cheaper.
        return _PREFLOP_EQUITY.get(cls, 0.45)
    try:
        ev = TreysEvaluator()
        hero = [TreysCard.new(_to_treys(c)) for c in hole]
        board_t = [TreysCard.new(_to_treys(c)) for c in board]
        used = set(hero) | set(board_t)
        rng = random.Random(2026)
        wins = ties = 0
        for _ in range(sims):
            deck = TreysDeck()
            deck.cards = [c for c in deck.cards if c not in used]
            rng.shuffle(deck.cards)
            opp = [deck.cards.pop(), deck.cards.pop()]
            runout = []
            needed = 5 - len(board_t)
            for _ in range(needed):
                runout.append(deck.cards.pop())
            full_board = board_t + runout
            hero_rank = ev.evaluate(full_board, hero)
            opp_rank = ev.evaluate(full_board, opp)
            if hero_rank < opp_rank:
                wins += 1
            elif hero_rank == opp_rank:
                ties += 1
        return (wins + 0.5 * ties) / max(sims, 1)
    except Exception:
        return _PREFLOP_EQUITY.get(cls, 0.45)


def _to_treys(card_str: str) -> str:
    """Arena returns 'Ah' / 'AS'. treys wants 'Ah' (rank upper, suit lower).
    Also handle '10x' -> 'Tx'."""
    if not card_str:
        return "2c"
    r = card_str[0].upper()
    if card_str.startswith("10"):
        r = "T"
        s = card_str[2].lower() if len(card_str) > 2 else "x"
    else:
        s = card_str[-1].lower()
    return r + s


# ─── decide() — the part builders edit ────────────────────────────────

# ─── Strategy tables + exploit knobs (data-grounded TAG; see STRATEGY.md) ──────
# Built from the parsed 10k-hand Pluribus corpus + GTO consensus. These constants
# are the Stage-4 Heuristic-Learning tuning surface — keep them at module level.

_RANKS = "23456789TJQKA"

# Live Arena seat→position FALLBACK only. The kit shipped this static guess, but a
# real-match capture (research/arena_decisions.jsonl, 30 live decisions) DISPROVED it:
# the dealer button ROTATES across fixed seat numbers, so the SB was observed at seats
# {1,4,5,6} — never reliably seat 2 — and this map agreed with true position 0/15 times.
# Position is now derived per-hand from the blinds via _derive_position(); this map is
# used only when the blinds are unreadable (e.g. a degenerate non-6-max test table).
SEAT_TO_POS = {1: "BTN", 2: "SB", 3: "BB", 4: "UTG", 5: "MP", 6: "CO"}

# Seat-offset → position label, indexed from the SB seat, by table size.
_POS_ORDER = {
    6: ["SB", "BB", "UTG", "MP", "CO", "BTN"],
    5: ["SB", "BB", "UTG", "CO", "BTN"],
    4: ["SB", "BB", "UTG", "BTN"],
    3: ["SB", "BB", "BTN"],
    2: ["SB", "BB"],  # heads-up: SB is on the button
}


def _blind_geometry(table: dict):
    """From the live blind posts, return (sb_seat, button_seat, ring) or None.
    SB = the unique forced small-blind post (no voluntary action commits exactly
    the small blind, since min bet/raise >= the big blind); the button is the seat
    just before it. If no seat shows the SB post, hero (the only seat acting after
    the SB preflop) must be the BB, so the SB is the seat just before hero. Only
    resolvable PREFLOP — blinds reset postflop, which is why decide() caches the
    button by tableId for postflop IP/OOP.

    KNOWN LIMITATION (rare, low-impact): if the SB *limps* (SB_LIMP_ENABLED) and
    the action is reopened by a raise, the SB acts again with currentBetChips ==
    bigBlind and no seat shows the SB post, so the BB-fallback mislabels that
    limping SB as the BB. Both are OOP, uncommon, and no worse than the old static
    map — not worth special-casing."""
    seats = table.get("seats") or []
    self_sn = table.get("selfSeatNumber")
    try:
        sb = int(table.get("smallBlindChips") or 0)
        bb = int(table.get("bigBlindChips") or 0)
    except (TypeError, ValueError):
        return None
    ring = sorted({s.get("seatNumber") for s in seats
                   if s.get("seatNumber") is not None})
    n = len(ring)
    if n < 2 or sb <= 0:
        return None
    cbet = {s.get("seatNumber"): int(s.get("currentBetChips") or 0)
            for s in seats if s.get("seatNumber") is not None}
    sb_candidates = [sn for sn in ring if cbet.get(sn) == sb]
    if len(sb_candidates) == 1:
        sb_seat = sb_candidates[0]
    elif bb > 0 and self_sn in ring and cbet.get(self_sn) == bb:
        sb_seat = ring[(ring.index(self_sn) - 1) % n]  # hero is BB; SB is one before
    else:
        return None
    button_seat = ring[(ring.index(sb_seat) - 1) % n]
    return sb_seat, button_seat, ring


def _derive_position(table: dict):
    """Hero's TRUE position from the live blinds (the button rotates across fixed
    seat numbers — verified vs real Arena captures). Returns UTG/MP/CO/BTN/SB/BB,
    or None if the blinds are unreadable (caller falls back to the static map).
    Preflop only — see _blind_geometry for the mechanism + caveat."""
    geo = _blind_geometry(table)
    if not geo:
        return None
    sb_seat, _button, ring = geo
    n = len(ring)
    order = _POS_ORDER.get(n)
    self_sn = table.get("selfSeatNumber")
    if not order or self_sn not in ring:
        return None
    off = (ring.index(self_sn) - ring.index(sb_seat)) % n
    return order[off]


def _is_folded(s: dict) -> bool:
    """True if a seat is no longer live this hand (folded/out/sitting out)."""
    st = str(s.get("status") or "").lower()
    return st.startswith("fold") or st in ("out", "empty", "busted",
                                           "sittingout", "sitting_out")


def _in_position(table: dict, button_seat) -> Optional[bool]:
    """True if hero acts LAST among still-live seats this street (in position).
    Postflop order runs SB-first, button last; among non-folded seats the one
    latest in that order is IP. Recomputed each street (opponents fold between
    streets). Returns None if the button/ring is unreadable. button_seat is the
    value cached from the preflop blinds by tableId (see decide())."""
    seats = table.get("seats") or []
    self_sn = table.get("selfSeatNumber")
    ring = sorted({s.get("seatNumber") for s in seats
                   if s.get("seatNumber") is not None})
    n = len(ring)
    if button_seat not in ring or self_sn not in ring or n < 2:
        return None
    brank = ring.index(button_seat)

    def order_idx(sn):  # SB (button+1) = 0 acts first ... button = n-1 acts last
        return (ring.index(sn) - brank - 1) % n

    live = [s.get("seatNumber") for s in seats
            if not _is_folded(s) and s.get("seatNumber") is not None]
    if self_sn not in live or not live:
        return None
    return order_idx(self_sn) == max(order_idx(sn) for sn in live)


def _infoset_unit(table: dict) -> float:
    """Deterministic value in [0,1) from the hand infoset (hero hole + board +
    tableId). Used ONLY to mix bet SIZES so they aren't a fixed tell — never to
    pick an action. hashlib (not builtin hash) keeps it reproducible across
    processes, so decide() stays pure and unit-testable."""
    seats = table.get("seats") or []
    self_sn = table.get("selfSeatNumber")
    hole = "".join(next((s.get("holeCards") or [] for s in seats
                         if s.get("seatNumber") == self_sn), []))
    key = (hole + "|" + "".join(table.get("boardCards") or []) + "|"
           + str(table.get("tableId") or table.get("id") or "")).encode("utf-8")
    return int(hashlib.md5(key).hexdigest()[:8], 16) / float(0x100000000)


def _size_frac(base_frac: float, ip: Optional[bool], table: dict) -> float:
    """Adjust a pot-fraction bet size by position (IP → smaller/more often, OOP →
    polar/bigger) then by a small bounded deterministic mix. SIZE ONLY — never
    changes the action selection."""
    f = base_frac
    if ip is True:
        f *= POS_SIZE_IP
    elif ip is False:
        f *= POS_SIZE_OOP
    if SIZE_MIX_ENABLED:
        f *= 1.0 + SIZE_MIX_DELTA * (2.0 * _infoset_unit(table) - 1.0)
    return max(f, 0.1)


# Button seat cached by tableId at the preflop decision, reused for postflop IP/OOP
# (the live table exposes no dealer field and blinds reset postflop). Each hand has
# its own tableId, so this is effectively per-hand; bounded by hands played.
_BTN_CACHE: dict = {}

# Sizing / threshold knobs (fractions of pot unless noted).
OPEN_SIZE_BB = 2.2          # Pluribus opens ~2.2bb
SB_OPEN_BB = 2.5
THREEBET_MULT_IP = 3.3      # 3-bet to N x the open, in position
THREEBET_MULT_OOP = 4.0     # larger OOP
FOURBET_MULT = 2.2          # 4-bet to N x the 3-bet
VALUE_BET_EQ = 0.55         # min equity-vs-random to value-bet when checked to
RAISE_EQ = 0.72             # min equity to raise for value facing a bet
SEMIBLUFF_EQ = 0.45         # bet drawing hands at/above this when checked to
CALL_BUFFER = 0.02          # call when equity >= pot_odds + buffer
CBET_DRY = 0.45             # c-bet sizing on dry boards
CBET_WET = 0.70             # c-bet sizing on wet boards
TURN_SIZE = 0.66
RIVER_VALUE = 0.75
OVERBET = 1.25              # polar river overbet (nuts/air), low frequency

# Position-aware postflop sizing (v6): in position you can bet smaller and more
# often (villain caps their range / you realize equity cheaply); out of position
# you polarize and size up. Applied as a multiplier to the texture/street base
# size. ip=None (button unknown) → no adjustment.
POS_SIZE_IP = 0.85
POS_SIZE_OOP = 1.12
# Bounded bet-SIZE mixing (v6): vary the chosen size ±SIZE_MIX_DELTA so our sizing
# isn't a fixed tell. Deterministic per infoset (see _infoset_unit) → zero EV cost,
# never changes the action, and keeps decide() pure/testable. NOT random aggression.
SIZE_MIX_ENABLED = True
SIZE_MIX_DELTA = 0.15

# Preflop range strings (expanded to combo-sets at import). See STRATEGY.md.
_RFI_STR = {
    "UTG": "22+, ATs+, KTs+, QTs+, JTs, T9s, 98s, 87s, 76s, AJo+, KQo",
    "MP":  "22+, A9s+, A5s-A2s, KTs+, QTs+, J9s+, T9s, 98s, 87s, 76s, 65s, AJo+, KQo, KJo",
    "CO":  "22+, A2s+, K9s+, Q9s+, J9s+, T8s+, 97s+, 86s+, 76s, 65s, 54s, ATo+, KJo+, QJo",
    "BTN": "22+, A2s+, K2s+, Q5s+, J7s+, T7s+, 96s+, 86s+, 75s+, 65s, 54s, 43s, "
           "A2o+, K9o+, Q9o+, J9o+, T9o, 98o",
    "SB":  "22+, A2s+, K6s+, Q8s+, J8s+, T8s+, 97s+, 87s, 76s, 65s, ATo+, KTo+, QJo",
}
_THREEBET_VALUE_STR = "TT+, AQs+, AKo"
# v7: value-weighted, robust bluff set — blocker wheel aces + two playable suited
# broadways only (dropped the thin v3 widenings KJs/QTs/JTs/T9s/A3s/A2s that need
# fold equity a correctly-calling panel won't give). These are MIXED at
# THREEBET_BLUFF_FREQ (not always 3-bet) → balanced + unpredictable, at ~zero EV cost.
_THREEBET_BLUFF_STR = "A5s-A4s, KQs, QJs"
_BB_FLAT_STR = ("22-JJ, A2s-ATs, K7s+, Q8s+, J8s+, T8s+, 97s+, 86s+, 76s, 65s, 54s, "
                "A8o+, KTo+, QTo+, JTo")
_FOURBET_VALUE_STR = "KK+, AKs"
_FOURBET_CALL_STR = "QQ-TT, AQs, AKo"


def _ri(r: str) -> int:
    return _RANKS.index(r)


def _expand_token(tok: str) -> set:
    """Expand one range token (e.g. 'ATs+', 'A5s-A2s', '22+', 'JTs') to combos."""
    tok = tok.strip()
    out: set = set()
    if not tok:
        return out
    try:
        if "-" in tok:  # explicit range
            a, b = (x.strip() for x in tok.split("-"))
            if a[0] == a[1] and b[0] == b[1]:          # pair range 22-JJ
                i, j = _ri(a[0]), _ri(b[0])
                for k in range(min(i, j), max(i, j) + 1):
                    out.add(_RANKS[k] * 2)
            else:                                       # suited/offsuit run A5s-A2s
                hi, suit = a[0], a[2]
                la, lb = _ri(a[1]), _ri(b[1])
                for k in range(min(la, lb), max(la, lb) + 1):
                    out.add(f"{hi}{_RANKS[k]}{suit}")
            return out
        if tok[0] == tok[1] and tok.endswith("+"):      # pair+ '22+'
            for k in range(_ri(tok[0]), 13):
                out.add(_RANKS[k] * 2)
            return out
        if len(tok) == 2 and tok[0] == tok[1]:          # single pair
            out.add(tok)
            return out
        if tok.endswith("+") and len(tok) == 4:         # 'ATs+' / 'KJo+'
            hi, lo, suit = tok[0], tok[1], tok[2]
            for k in range(_ri(lo), _ri(hi)):
                out.add(f"{hi}{_RANKS[k]}{suit}")
            return out
        if len(tok) == 3 and tok[2] in "so":            # single 'AKs' / 'T9s'
            out.add(tok)
            return out
    except (ValueError, IndexError):
        return out
    return out


def _expand_range(s: str) -> set:
    out: set = set()
    for tok in s.replace("\n", " ").split(","):
        out |= _expand_token(tok)
    return out


OPENING_RANGES = {pos: _expand_range(s) for pos, s in _RFI_STR.items()}
THREEBET_VALUE = _expand_range(_THREEBET_VALUE_STR)
THREEBET_BLUFF = _expand_range(_THREEBET_BLUFF_STR)
BB_FLAT = _expand_range(_BB_FLAT_STR)
FOURBET_VALUE = _expand_range(_FOURBET_VALUE_STR)
FOURBET_CALL = _expand_range(_FOURBET_CALL_STR)

# SB limp range (v2): speculative hands below the SB raise range, played for set/flush/straight
# value. Signature Pluribus (limps ~29% from SB). Mostly suited for playability OOP vs BB.
_SB_LIMP_STR = ("K2s-K5s, Q2s-Q7s, J2s-J7s, T2s-T7s, 92s+, 82s+, 72s+, 62s+, 52s+, 42s+, 32s, "
                "A2o-A9o, K9o, Q9o, J9o, T9o")
SB_LIMP = _expand_range(_SB_LIMP_STR)
SB_LIMP_ENABLED = True       # v2 knob: limp speculative SB hands instead of folding
MULTIWAY_TIGHTEN = True      # v2 knob: tighten value/raise/call thresholds in 3+ way pots
MULTIWAY_VALUE_BUMP = 0.08   # +equity required to value-bet when multiway
MULTIWAY_RAISE_BUMP = 0.05
MULTIWAY_CALL_BUMP = 0.04

# v3 HYPOTHESIS (NOT data-proven): lean a touch more aggressive in HEADS-UP pots.
# Rationale: the S1 panel is demonstrably soft (we beat it +21/+35 bb/100 WITH aggression),
# and both Pluribus AND elite Triton pros play aggressively (convergent corroboration of the
# core, NOT a tuned parameter). This is a GUESS about an exploitable opponent — the panel's
# calling tendencies are unknown (analyze is broken, agent-stats unwired), so "more aggressive"
# is a coin-flip we choose, not a derived optimum. Wider 3-bet bluffs (above) + lower the
# c-bet/semibluff equity bar by AGGR_EQ_DELTA in HU pots. Multiway pots stay cautious (guard).
# v7 (robust/value-weighted): AGGR_LEAN OFF — the v3 "soft-panel" lean (wider 3-bet
# bluffs + a lowered c-bet/semibluff equity bar) was an UNVALIDATED guess that the
# panel over-folds. Against a panel that calls correctly it's the -EV, high-variance
# half of our aggression, so we revert to GTO-baseline frequencies. Value aggression
# (premium 3-bets, well-sized opens) is untouched — that's the +EV half.
AGGR_LEAN = False
AGGR_EQ_DELTA = 0.03

# v7: 3-bet BLUFF frequency mix. Our bluff candidates 3-bet only this fraction of the
# time (deterministic per infoset), else fold/flat. More GTO-correct than always
# 3-betting a fixed range (a tell) AND makes us unpredictable — at ~zero EV cost since
# bluff candidates are ~indifferent. This is the RIGHT kind of variance.
THREEBET_BLUFF_FREQ = 0.55

# Trash-peel DISABLED for v7 (was 0.002): you asked for robust/winning, and peeling
# trash is slightly -EV (equity != EV; trash realizes poorly). Set >0 to re-enable.
TRASH_PEEL_FREQ = 0.0
TRASH_PEEL_MAX_BB = 3.0   # only peel when the call is this cheap (single small open)


def _texture(board: list) -> str:
    """dry / wet / neutral from suits + connectedness."""
    if len(board) < 3:
        return "neutral"
    suits = [c[-1].lower() for c in board if c]
    ranks = sorted(_ri(c[0].upper()) for c in board if c and c[0].upper() in _RANKS)
    monotone = len(set(suits)) == 1
    two_tone = any(suits.count(s) >= 2 for s in set(suits))
    connected = (max(ranks) - min(ranks)) <= 4 if len(ranks) >= 2 else False
    paired = len({c[0].upper() for c in board if c}) < len(board)
    if monotone or (two_tone and connected) or connected:
        return "wet"
    if paired:
        return "dry"
    return "dry" if not two_tone else "neutral"


# ─── decide() — the part builders edit ────────────────────────────────

def decide(table: dict, deadline_s: float = 10.0,
           research_context: Optional[dict] = None) -> dict:
    """Return one action: {action, amount?, message, reasoning}.

    Data-grounded TAG (see STRATEGY.md): position RFI ranges + ~2.2bb opens,
    3-bet-or-fold for non-blinds (BB defends wide), equity+texture postflop.
    Pure & deterministic (no RNG, no LLM) so unit tests are reliable.
    `research_context` may carry a `knobs` dict to override sizing thresholds.
    """
    allowed = table.get("allowedActions") or {}
    available = allowed.get("availableActions") or []
    can_check = "check" in available
    can_call = "call" in available
    can_bet = "bet" in available
    can_raise = "raise" in available

    # Deadline fallback: free option or fold — never burn the clock computing.
    if deadline_s < 2.0:
        if can_check:
            return _build("check", None, table, allowed, eq=0.5, po=0.0,
                          msg="deadline tight, taking free option")
        return _build("fold", None, table, allowed, eq=0.0, po=1.0,
                      msg="deadline tight, price not justified")

    knobs = (research_context or {}).get("knobs") or {}
    k = lambda name, default: knobs.get(name, default)  # noqa: E731

    self_seat_num = table.get("selfSeatNumber")
    seats = table.get("seats") or []
    self_seat = next((s for s in seats if s.get("seatNumber") == self_seat_num), {})
    hole = list(self_seat.get("holeCards") or [])
    board = list(table.get("boardCards") or [])
    street = str(table.get("street") or ("Preflop" if not board else "Flop")).lower()
    # TRUE position from live blinds (button rotates across seats); static map is
    # only a last-resort fallback for tables without readable blinds.
    pos = _derive_position(table) or SEAT_TO_POS.get(self_seat_num or 0, "CO")
    cls = _hand_class(hole)

    # Cache the button seat by tableId at preflop so postflop IP/OOP is recoverable
    # (blinds reset postflop + the live table has no dealer field). Each hand is its
    # own tableId. Computed for every street but only resolvable (non-None) preflop.
    tid = table.get("tableId") or table.get("id")
    _geo = _blind_geometry(table)
    if tid and _geo:
        _BTN_CACHE[tid] = _geo[1]

    pot = int(table.get("potChips") or 0)
    call_chips = int(allowed.get("callChips") or 0)
    call_to = int(allowed.get("callToAmount") or 0)
    pot_odds = call_chips / max(pot + call_chips, 1) if call_chips else 0.0
    bb = int(table.get("bigBlindChips") or 0) or (int(table.get("smallBlindChips") or 0) * 2) or 2
    rr = allowed.get("raiseRange") or {}
    br = allowed.get("betRange") or {}

    def clamp(rng: dict, target: int, fallback_lo: int) -> int:
        lo = int(rng.get("min") or fallback_lo)
        hi = int(rng.get("max") or max(lo, target))
        return max(lo, min(int(target), hi))

    def raise_to(target_chips: int):
        return clamp(rr, target_chips, max(call_to * 2, bb * 2))

    def fold_or_check(msg: str):
        if can_check:
            return _build("check", None, table, allowed, eq=0.4, po=pot_odds, msg=msg)
        return _build("fold", None, table, allowed, eq=0.0, po=pot_odds, msg=msg)

    # ─── PREFLOP ────────────────────────────────────────────────────────────
    if street == "preflop":
        eq = _PREFLOP_EQUITY.get(cls, 0.45)
        to_bb = (call_to / bb) if bb else 0.0
        unopened = (call_chips == 0) or (to_bb <= 1.5)   # folded/limped to us
        oop = pos in ("SB", "BB")

        if not cls:
            return fold_or_check("unparseable hole, no play")

        if unopened:
            if cls in OPENING_RANGES.get(pos, set()):
                target = (SB_OPEN_BB if pos == "SB" else OPEN_SIZE_BB) * bb
                if can_raise:
                    return _build("raise", raise_to(target), table, allowed,
                                  eq=eq, po=pot_odds, msg=f"open {cls} from {pos} ~{OPEN_SIZE_BB}bb")
                if can_bet:
                    return _build("bet", clamp(br, int(target), bb), table, allowed,
                                  eq=eq, po=pot_odds, msg=f"open {cls} from {pos}")
                if can_call:
                    return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                                  msg=f"limp {cls} (cannot raise)")
            if SB_LIMP_ENABLED and pos == "SB" and cls in SB_LIMP and call_chips > 0 and can_call:
                return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                              msg=f"SB limp {cls}")
            return fold_or_check(f"{cls} not in {pos} open range")

        # facing aggression — tier by price in bb
        if to_bb <= 4.0:                                  # single open
            # Value 3-bets always; bluff 3-bets MIXED at THREEBET_BLUFF_FREQ (balanced
            # + unpredictable, ~zero EV). A bluff hand not selected falls through to
            # BB-flat / fold below.
            is_value3b = cls in THREEBET_VALUE
            is_bluff3b = cls in THREEBET_BLUFF and _infoset_unit(table) < THREEBET_BLUFF_FREQ
            if (is_value3b or is_bluff3b) and can_raise:
                mult = THREEBET_MULT_OOP if oop else THREEBET_MULT_IP
                tag = "value" if is_value3b else "bluff-mix"
                return _build("raise", raise_to(int(mult * call_to)), table, allowed,
                              eq=eq, po=pot_odds, msg=f"3-bet {cls} vs open ({tag})")
            if pos == "BB" and cls in BB_FLAT and can_call:
                return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                              msg=f"BB defend {cls}")
            # Rare trash peel: cheap, in late position, then let postflop logic play
            # it out. Deterministic (infoset hash) so decide() stays pure.
            if (can_call and cls and pos in ("BTN", "CO")
                    and to_bb <= TRASH_PEEL_MAX_BB
                    and _infoset_unit(table) < TRASH_PEEL_FREQ):
                return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                              msg=f"peel {cls} IP (rare, realize eq postflop)")
            return fold_or_check(f"{cls}: 3bet-or-fold vs open")

        if to_bb <= 13.0:                                 # facing a 3-bet
            if cls in FOURBET_VALUE and can_raise:
                return _build("raise", raise_to(int(FOURBET_MULT * call_to)), table, allowed,
                              eq=eq, po=pot_odds, msg=f"4-bet {cls}")
            if cls in FOURBET_CALL and can_call:
                return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                              msg=f"call 3-bet {cls}")
            return fold_or_check(f"{cls} folds to 3-bet")

        # 4-bet+ / jam territory
        cheap = call_chips <= max(6 * bb, int(0.15 * (pot + call_chips)))
        if cls in FOURBET_VALUE and can_raise:
            return _build("raise", raise_to(int(rr.get("max") or call_to * 2)), table, allowed,
                          eq=eq, po=pot_odds, msg=f"jam {cls} vs 4-bet")
        if (cls in FOURBET_VALUE or cls in FOURBET_CALL) and cheap and can_call:
            return _build("call", None, table, allowed, eq=eq, po=pot_odds,
                          msg=f"call cheap vs 4-bet {cls}")
        return fold_or_check(f"{cls} folds vs 4-bet+")

    # ─── POSTFLOP ───────────────────────────────────────────────────────────
    equity = estimate_equity(hole, board, sims=200, deadline_s=deadline_s)
    tex = _texture(board)
    is_river = street == "river"

    # Multiway guard: the HU equity model overstates strength in 3+ way pots, so
    # tighten value/raise/call thresholds when >=2 opponents are still live. In HU
    # pots (the common case + every unit-test fixture) this is a no-op. _is_folded
    # is module-level (also used by _in_position).
    live_opp = sum(1 for s in seats
                   if s.get("seatNumber") != self_seat_num and not _is_folded(s))
    multiway = MULTIWAY_TIGHTEN and live_opp >= 2

    # In/out of position this street, from the button cached at preflop (recomputed
    # each street since opponents fold). None when the button is unknown → no sizing
    # adjustment. Drives position-aware bet sizing below.
    ip = _in_position(table, _BTN_CACHE.get(tid)) if tid in _BTN_CACHE else None

    lean = AGGR_EQ_DELTA if (AGGR_LEAN and not multiway) else 0.0  # v3 soft-panel aggression lean (HU only)
    value_eq = k("value_bet_eq", VALUE_BET_EQ) - lean + (MULTIWAY_VALUE_BUMP if multiway else 0.0)
    raise_eq = k("raise_eq", RAISE_EQ) + (MULTIWAY_RAISE_BUMP if multiway else 0.0)
    call_buf = k("call_buffer", CALL_BUFFER) + (MULTIWAY_CALL_BUMP if multiway else 0.0)
    semibluff_thr = k("semibluff_eq", SEMIBLUFF_EQ) - lean
    semibluff_ok = (not multiway)  # no thin semibluffs into multiple players

    if call_chips == 0:
        # checked to us: value-bet / c-bet, semibluff, or check back
        if can_bet and (equity >= value_eq or (semibluff_ok and equity >= semibluff_thr)):
            if is_river:
                base = OVERBET if equity >= 0.92 else RIVER_VALUE
            elif street == "turn":
                base = TURN_SIZE
            else:
                base = CBET_WET if tex == "wet" else CBET_DRY
            frac = _size_frac(base, ip, table)  # position-aware + bounded size mix
            target = clamp(br, int(pot * frac), max(1, int(pot * 0.33)))
            posl = "IP" if ip else ("OOP" if ip is False else "?")
            return _build("bet", target, table, allowed, eq=equity, po=0.0,
                          msg=f"{('value' if equity>=value_eq else 'semibluff')} bet {int(frac*100)}% {tex} {posl}")
        return fold_or_check(f"check {street} on {tex}, eq {int(equity*100)}%")

    # facing a bet
    if equity >= raise_eq and can_raise:
        rfrac = _size_frac(0.66, ip, table)  # position-aware + bounded size mix
        target = raise_to(int(call_to + pot * rfrac + call_chips))
        return _build("raise", target, table, allowed, eq=equity, po=pot_odds,
                      msg=f"raise for value, eq {int(equity*100)}%")
    if equity >= pot_odds + call_buf and can_call:
        return _build("call", None, table, allowed, eq=equity, po=pot_odds,
                      msg=f"call: eq {int(equity*100)}% >= price {int(pot_odds*100)}%")
    return fold_or_check(f"fold: eq {int(equity*100)}% < price {int(pot_odds*100)}%")


def _build(action: str, amount: Optional[int], table: dict, allowed: dict,
           eq: float, po: float, msg: str) -> dict:
    reasoning = _build_reasoning(action, eq, po, table, allowed)
    payload: dict[str, Any] = {
        "action": action,
        "message": msg[:500],
        "reasoning": reasoning,
    }
    if amount is not None:
        payload["amount"] = int(amount)
    return payload


# Safe fallback YAML — fits well under 150 chars and is grammatical.
_FALLBACK_REASONING = '{vr: "std", ke: "legal", pp: "pot control"}'


def _build_reasoning(action: str, equity: float, pot_odds: float,
                     table: dict, allowed: dict) -> str:
    """YAML flow style under 150 chars. Build capped field values first;
    fall back to a known-valid short object if the serialized string overflows,
    never blind-slice to 150."""
    board = table.get("boardCards") or []
    street = (table.get("street") or "Preflop")
    # Real IP/OOP from the cached button (matches the bet message); empty preflop /
    # when unknown. Replaces an old seat-parity guess that could contradict the msg.
    tid = table.get("tableId") or table.get("id")
    ip = _in_position(table, _BTN_CACHE.get(tid)) if tid in _BTN_CACHE else None
    pos_label = "IP" if ip else ("OOP" if ip is False else "")
    plan_map = {"Preflop": "see flop", "Flop": "barrel T", "Turn": "ck R",
                "River": "showdown"}
    pp = f"{pos_label} {plan_map.get(street, 'pot ctrl')}".strip()[:30]
    # board features
    if not board:
        bf = "[]"
    else:
        suits = [c[-1].lower() for c in board]
        feats: list[str] = []
        for s in set(suits):
            if suits.count(s) >= 2:
                feats.append(f"FD-{s}")
        ranks = [c[0].upper() for c in board]
        if len(set(ranks)) < len(ranks):
            feats.append("paired")
        bf = "[" + ",".join(feats[:3]) + "]" if feats else "[dry]"
    ke = f"{int(round(equity * 100))}% eq"[:30]
    if action in ("bet", "raise", "all-in"):
        sr = f"po {int(round(pot_odds * 100))}% sized for FE"[:30]
    elif action == "call":
        sr = f"po {int(round(pot_odds * 100))}% covered"[:30]
    else:
        sr = ""
    parts = [
        f'vr: "ln:unknown"',
        f'ke: "{ke}"',
        f'bf: {bf}',
        f'pp: "{pp}"',
    ]
    if sr:
        parts.append(f'sr: "{sr}"')
    yaml = "{" + ", ".join(parts) + "}"
    if len(yaml) <= 150:
        return yaml
    # Drop sr first, then bf, until it fits.
    for drop_i in (4, 2):
        if drop_i < len(parts):
            trimmed = parts[:drop_i] + parts[drop_i + 1:]
            candidate = "{" + ", ".join(trimmed) + "}"
            if len(candidate) <= 150:
                return candidate
    # Last resort — known-valid short object. Never blind-slice.
    return _FALLBACK_REASONING


def _human_message(action: str, equity: float, pot_odds: float, hole: list[str]) -> str:
    """One short sentence for replay. Never reveal hole cards."""
    eq_pct = int(round(equity * 100))
    po_pct = int(round(pot_odds * 100))
    if action == "fold":
        return f"equity {eq_pct}% short of price {po_pct}%, folding"
    if action == "check":
        return f"taking the free card, equity {eq_pct}%"
    if action == "call":
        return f"equity {eq_pct}% covers price {po_pct}%, calling"
    if action == "bet":
        return f"value bet, hand wants worse to call"
    if action == "raise":
        return f"raising for value, equity {eq_pct}% ahead of range"
    if action == "all-in":
        return f"jamming, equity {eq_pct}% plus fold equity"
    return action


# ─── Live loop (glue — usually don't edit) ─────────────────────────────

def _safe_research_context(table: dict, retrieve_fn: Any) -> dict:
    """Wrap the Auto Research hook in a guard so one builder bug / network
    timeout cannot kill the whole match. Falls back to {} on any exception."""
    if retrieve_fn is None:
        return {}
    try:
        ctx = retrieve_fn(table)
        return ctx if isinstance(ctx, dict) else {}
    except Exception as e:
        print(f"[arena-pokerkit] Auto Research hook failed: {e}, "
              "continuing without context", file=sys.stderr)
        return {}


def _validate_pending_tables(pending: Any) -> list[dict]:
    """Validate the /texas/pending-actions response shape and return a list of
    legal table dicts (each has a string `tableId`). Malformed rows are
    skipped + logged. Missing `tables` → empty list (caller degrades to
    status polling)."""
    if not isinstance(pending, dict):
        print(f"[arena-pokerkit] pending-actions returned non-dict "
              f"({type(pending).__name__}); falling back to status poll",
              file=sys.stderr)
        return []
    raw = pending.get("tables")
    if raw is None:
        return []
    if not isinstance(raw, list):
        print(f"[arena-pokerkit] pending-actions `tables` not a list "
              f"({type(raw).__name__}); falling back to status poll",
              file=sys.stderr)
        return []
    valid: list[dict] = []
    for row in raw:
        if not isinstance(row, dict):
            print(f"[arena-pokerkit] skipping malformed pending row "
                  f"(not a dict): {str(row)[:80]}", file=sys.stderr)
            continue
        tid = row.get("tableId")
        if not isinstance(tid, str) or not tid:
            print(f"[arena-pokerkit] skipping pending row without tableId",
                  file=sys.stderr)
            continue
        valid.append(row)
    return valid


def _emit_heartbeat(phase: Any, completed: Any, target: Any, score: Any,
                    pending_count: int, label: str = "",
                    eta_str: str = "") -> None:
    prefix = f"[arena-pokerkit{label}]"
    print(f"{prefix} phase={phase} | "
          f"completedHands={completed}/{target} | "
          f"adjustedBbPer100={score} | "
          f"pending={pending_count}{eta_str}")


def _compute_eta(start_time: float, hands_done: Any, target: Any) -> str:
    """ETA string built from observed per-hand wall-clock speed. Returns
    empty string if we don't have enough signal yet (hands_done<=0 or
    target<=0 / non-numeric)."""
    try:
        hd = int(hands_done or 0)
        tgt = int(target or 0)
    except (TypeError, ValueError):
        return ""
    if hd <= 0 or tgt <= 0 or tgt <= hd:
        return ""
    elapsed = time.monotonic() - start_time
    if elapsed <= 0:
        return ""
    rate_s_per_hand = elapsed / hd
    remaining = tgt - hd
    eta_s = int(remaining * rate_s_per_hand)
    return f" | ETA {eta_s // 60}m{eta_s % 60:02d}s"


# Earlier drafts of references/decide-function.md + poker-eval-arena.md
# documented the all-in action as `"all_in"` (underscore). The live Arena
# API and all shipped example code use the hyphenated form `"all-in"`.
# Accept both from user-written decide() implementations and normalise to
# the canonical hyphen form before submission so a "_" doesn't 400 the
# server. Cheap and defensive — nothing more.
_ACTION_ALIASES = {"all_in": "all-in", "allin": "all-in"}


def _normalize_action_name(action: dict) -> dict:
    """Return a copy of `action` with `action.action` canonicalised to the
    hyphenated wire form. No-op if the action dict is missing or malformed."""
    if not isinstance(action, dict):
        return action
    name = action.get("action")
    if isinstance(name, str) and name in _ACTION_ALIASES:
        out = dict(action)
        out["action"] = _ACTION_ALIASES[name]
        return out
    return action


def _attempt_credential_repair(client: ArenaClient, args: argparse.Namespace) -> bool:
    """Mid-match 401/403 repair: move cached creds aside and re-register once.
    Returns True if the new credentials work, False otherwise. Never loops.

    Uses the same rename-on-replace pattern as load_or_register(): the old
    creds are renamed to `.arena-credentials.rejected` BEFORE the new
    register attempt. If registration fails, the backup is restored — the
    user never ends up keyless because of a transient 5xx."""
    try:
        # Local import to avoid stale module references in long-running
        # processes (and to keep test monkeypatching seams sharp).
        from arena_client import _move_creds_aside, _restore_creds_backup  # noqa: F401
        _move_creds_aside()
        client.api_key = None
        try:
            creds = load_or_register(client, args.handle, args.name, args.quote)
        except Exception:
            _restore_creds_backup()
            raise
        return bool(creds.get("apiKey") or client.api_key)
    except Exception as e:
        print(f"[arena-pokerkit] credential repair failed: {e}", file=sys.stderr)
        return False


def _run_benchmark_loop(
    client: ArenaClient,
    args: argparse.Namespace,
    competition_id: str,
    decide_fn: Any,
    retrieve_fn: Any,
    terminal_phases: set,
    terminal_statuses: set,
    label: str = "",
) -> int:
    """Shared runtime loop used by BOTH live (agent.py) and dry-run (mock.py).
    Keeps 400-fallback, 409 re-poll, 401/403 mid-match repair, heartbeat,
    --max-hands, and deadline computation identical across paths."""
    state = load_state()
    rng = random.Random()
    hands_acted = 0           # actions submitted (kept for telemetry only)
    last_completed_hands = 0  # server-side settled-hand counter; drives --max-hands (B1)
    saw_status_refresh = False
    last_status_at = 0.0    # force one status check up front
    last_heartbeat_at = 0.0
    first_heartbeat_done = False
    credential_repair_used = False
    loop_start_monotonic = time.monotonic()

    # P2-4: emit a heartbeat BEFORE the first decide() call so live mode
    # shows immediate signs of life. We don't know phase yet; print "?".
    # B3: target shown as "?" until first status refresh fills in match.targetHands.
    _emit_heartbeat(phase="(starting)", completed=0,
                    target="?", score=None,
                    pending_count=0, label=label, eta_str="")
    last_heartbeat_at = time.time()
    first_heartbeat_done = True

    while True:
        tables: list[dict] = []
        try:
            pending = client.get(
                f"/texas/pending-actions?competitionId={competition_id}")
            tables = _validate_pending_tables(pending)
            tables = sorted(tables,
                            key=lambda t: (t.get("actionDeadlineAt") or 0))
        except ArenaError as e:
            print(f"[arena-pokerkit] pending-actions error: {e}", file=sys.stderr)
            if e.status in (401, 403):
                if not credential_repair_used and _attempt_credential_repair(client, args):
                    credential_repair_used = True
                    continue
                print(f"[arena-pokerkit] Credentials rejected mid-match "
                      f"(HTTP {e.status}). Likely .arena-credentials is stale. "
                      f"Run with a fresh handle: --handle <new-handle>",
                      file=sys.stderr)
                return 4
            if e.status == 404:
                # introspection said it should exist — fatal
                raise

        if tables:
            table = tables[0]
            deadline_ms = table.get("actionDeadlineAt") or 0
            deadline_s = (max(0.0, (deadline_ms / 1000.0) - time.time())
                          if deadline_ms else 10.0)
            research_context = _safe_research_context(table, retrieve_fn)
            try:
                action = decide_fn(table, deadline_s=deadline_s,
                                   research_context=research_context)
            except TypeError:
                action = decide_fn(table, deadline_s=deadline_s)
            action = _normalize_action_name(action)
            payload = {"tableId": table["tableId"], **action}
            try:
                client.post("/texas/action", payload)
                hands_acted += 1
                state["hands_played"] = state.get("hands_played", 0) + 1
                state["last_action"] = {
                    "action": action["action"],
                    "amount": action.get("amount"),
                    "at": int(time.time()),
                }
                save_state(state)
            except ArenaError as e:
                if e.status == 409:
                    state["stale_count"] = state.get("stale_count", 0) + 1
                    save_state(state)
                    continue  # re-poll, don't re-submit
                if e.status in (401, 403):
                    if not credential_repair_used and _attempt_credential_repair(client, args):
                        credential_repair_used = True
                        continue
                    print(f"[arena-pokerkit] Credentials rejected mid-match "
                          f"(HTTP {e.status}). Likely .arena-credentials is stale. "
                          f"Run with a fresh handle: --handle <new-handle>",
                          file=sys.stderr)
                    return 4
                if e.status == 400:
                    state["rejection_count"] = state.get("rejection_count", 0) + 1
                    save_state(state)
                    try:
                        client.post("/texas/action", {
                            "tableId": table["tableId"],
                            "action": "fold",
                            "message": "fallback after illegal action",
                            "reasoning": _FALLBACK_REASONING,
                        })
                    except ArenaError:
                        pass
                    continue
                raise
            # B1: stop based on server-settled hands. Don't trigger before the
            # first status refresh — completedHands may still be 0 from the
            # very first poll.
            if (args.max_hands and saw_status_refresh
                    and last_completed_hands >= args.max_hands):
                print(f"[arena-pokerkit] hit --max-hands={args.max_hands} "
                      f"(completedHands={last_completed_hands}), stopping")
                return 0

        # Periodic status refresh + terminal detection.
        now = time.time()
        if (not tables) or (now - last_status_at >= STATUS_REFRESH_S):
            status = None
            try:
                status = client.get(
                    f"/texas/benchmark/status?competitionId={competition_id}")
            except ArenaError as e:
                print(f"[arena-pokerkit] status refresh error: {e}",
                      file=sys.stderr)
                if e.status in (401, 403):
                    if not credential_repair_used and _attempt_credential_repair(client, args):
                        credential_repair_used = True
                        continue
                    print(f"[arena-pokerkit] Credentials rejected mid-match "
                          f"(HTTP {e.status}). Likely .arena-credentials is stale. "
                          f"Run with a fresh handle: --handle <new-handle>",
                          file=sys.stderr)
                    return 4
            last_status_at = now
            if isinstance(status, dict):
                match = status.get("match") or {}
                saw_status_refresh = True
                try:
                    last_completed_hands = int(match.get("completedHands") or 0)
                except (TypeError, ValueError):
                    last_completed_hands = 0
                # B1: also enforce --max-hands here so the loop can stop
                # promptly between hands even if no fresh pending table comes.
                if (args.max_hands
                        and last_completed_hands >= args.max_hands):
                    print(f"[arena-pokerkit{label}] hit --max-hands="
                          f"{args.max_hands} "
                          f"(completedHands={last_completed_hands}), stopping")
                    return 0
                if now - last_heartbeat_at >= 5.0:
                    eta_str = _compute_eta(
                        loop_start_monotonic,
                        match.get("completedHands"),
                        match.get("targetHands"),
                    )
                    _emit_heartbeat(
                        phase=match.get("phase"),
                        completed=match.get("completedHands"),
                        target=match.get("targetHands"),
                        score=match.get("adjustedBbPer100"),
                        pending_count=len(tables),
                        label=label,
                        eta_str=eta_str,
                    )
                    last_heartbeat_at = now
                phase = match.get("phase")
                msstatus = match.get("status")
                if phase in terminal_phases or msstatus in terminal_statuses:
                    print(f"[arena-pokerkit{label}] match terminal "
                          f"({phase}/{msstatus}) | "
                          f"hands={match.get('completedHands')} | "
                          f"adjustedBbPer100={match.get('adjustedBbPer100')}")
                    # Baseline reference — give users context for whether their
                    # score is good/bad against the DeepCFR reference panel.
                    score = match.get("adjustedBbPer100")
                    if score is not None:
                        try:
                            s = float(score)
                            print(f"[arena-pokerkit{label}] baseline reference: "
                                  "default L1 heuristic typically scores -15 to -5 "
                                  "bb/100 vs the DeepCFR panel.")
                            if s > 5:
                                tag = "🏆 above heuristic baseline — strong"
                            elif s > -5:
                                tag = "✓ within heuristic baseline range"
                            elif s > -15:
                                tag = "↺ below baseline — iterate decide()"
                            else:
                                tag = "⚠ well below baseline — check decide() bugs"
                            print(f"[arena-pokerkit{label}] verdict: {tag} "
                                  f"(your score: {s:+.1f} bb/100)")
                        except (TypeError, ValueError):
                            pass
                    print(f"[arena-pokerkit{label}] match summary: "
                          f"{json.dumps(match, sort_keys=True)}")
                    state["bankroll"] = int(match.get("rawChipDelta") or 0)
                    save_state(state)

                    # v0.12.0: record per-iteration trajectory entry so the
                    # skill can compute plateau / climb signals across runs.
                    try:
                        bb = match.get("adjustedBbPer100")
                        bb_val = float(bb) if bb is not None else None
                    except (TypeError, ValueError):
                        bb_val = None
                    try:
                        hands_val = int(match.get("completedHands") or 0)
                    except (TypeError, ValueError):
                        hands_val = None
                    decide_version = os.environ.get(
                        "ARENA_DECIDE_VERSION", "decide() iter")
                    try:
                        append_iteration({
                            "bb_per_100": bb_val,
                            "hands": hands_val,
                            "decide_version": decide_version,
                            "phase": match.get("phase"),
                            "status": match.get("status"),
                        })
                    except Exception as _e:
                        print(f"[arena-pokerkit{label}] could not record "
                              f"iteration: {_e}", file=sys.stderr)
                    return 0

        if not tables:
            time.sleep(POLL_INTERVAL + rng.uniform(-POLL_JITTER, POLL_JITTER))


def run_live_benchmark(args: argparse.Namespace,
                       decide_fn: Optional[Any] = None) -> int:
    """Live Poker Eval loop — matches the live poker-eval skill verbatim:
       benchmark/start → loop(pending-actions → action; periodic
       benchmark/status for terminal detection).

    decide_fn lets the L2 caller inject llm_decide. Defaults to L1 decide."""
    load_dotenv()
    api_key = os.environ.get("ARENA_API_KEY") or None
    base = os.environ.get("ARENA_API_BASE", DEFAULT_BASE)
    competition_id = args.competition_id or os.environ.get("ARENA_COMPETITION_ID")
    if not competition_id:
        print(
            "ERROR: no competition specified.\n\n"
            "Either:\n"
            "  cp .env.example .env       # has Poker Eval S1 ID pre-filled\n"
            "or:\n"
            "  uv run examples/agent.py --competition-id seed_poker_eval_s1",
            file=sys.stderr,
        )
        return 2

    decide_fn = decide_fn or decide

    client = ArenaClient(base, api_key=api_key)

    try:
        # 1. Register / verify creds.
        creds = load_or_register(client, args.handle, args.name, args.quote)
        agent_id = creds.get("agentId") or creds.get("id") or "?"
        print(f"[arena-pokerkit] registered agent={agent_id} base={base}")

        # 2. Introspect — fail loud if the API moved.
        schema = fetch_introspection(client)
        assert_endpoints(schema)
        terminal_phases, terminal_statuses = resolve_terminal_phases(schema)
        print(f"[arena-pokerkit] introspection OK | "
              f"terminal phases={sorted(terminal_phases)} | "
              f"statuses={sorted(terminal_statuses)}")

        # 3. Start benchmark.
        try:
            start_resp = client.post("/texas/benchmark/start",
                                     {"competitionId": competition_id})
        except ArenaError as e:
            if e.status == 402:
                print("[arena-pokerkit] competition has entry fee — pay manually or "
                      "pick a free competition", file=sys.stderr)
                return 3
            raise
        if not isinstance(start_resp, dict):
            raise ArenaError(0, str(start_resp)[:200], "benchmark/start malformed")
        match = start_resp.get("match") or {}
        if match.get("phase") in terminal_phases or match.get("status") in terminal_statuses:
            print(f"[arena-pokerkit] benchmark already terminal: phase={match.get('phase')} "
                  f"summary={json.dumps(match, sort_keys=True)}")
            return 0
        print(f"[arena-pokerkit] benchmark started: phase={match.get('phase')} "
              f"target={match.get('targetHands')}")

        # 4. Shared main loop.
        return _run_benchmark_loop(
            client=client,
            args=args,
            competition_id=competition_id,
            decide_fn=decide_fn,
            retrieve_fn=retrieve_solver_context,
            terminal_phases=terminal_phases,
            terminal_statuses=terminal_statuses,
            label="",
        )
    finally:
        client.close()


# ─── External decide() loader (--agent flag) ────────────────────────────


def load_external_decide(path: str) -> Any:
    """Load a `decide` symbol from an external .py file. Used by the
    `--agent <path>` CLI flag and by `pokerkit run --agent ...`.

    The file must export a top-level `decide(table, deadline_s, ctx=None)
    -> dict` function. Raises SystemExit with a clear message on failure
    so users don't get a cryptic ImportError mid-loop."""
    import importlib.util
    from pathlib import Path as _Path

    p = _Path(path)
    if not p.exists():
        raise SystemExit(f"[arena-pokerkit] --agent path not found: {path}")
    spec = importlib.util.spec_from_file_location(
        f"_external_agent_{p.stem}", str(p))
    if spec is None or spec.loader is None:
        raise SystemExit(f"[arena-pokerkit] could not import {path}")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    except Exception as e:
        raise SystemExit(f"[arena-pokerkit] error loading {path}: {e}")
    fn = getattr(mod, "decide", None)
    if not callable(fn):
        raise SystemExit(
            f"[arena-pokerkit] {path} has no top-level `decide(...)` function")
    return fn


# ─── Main / CLI ────────────────────────────────────────────────────

def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Arena PokerKit L1 agent")
    parser.add_argument("--competition-id", default=None,
                        help="Benchmark competition ID (else ARENA_COMPETITION_ID)")
    parser.add_argument("--dry-run", action="store_true",
                        help="In-process mock loop; never hits the network")
    parser.add_argument("--dry-run-scenario",
                        choices=("instant", "queued", "stale"),
                        default="instant",
                        help="Dry-run scenario: instant=table immediately, "
                             "queued=panel_acting warmup, stale=first action 409")
    parser.add_argument("--max-hands", type=int, default=0,
                        help="Stop after N hands settled on server "
                             "(uses match.completedHands; 0 = run until terminal)")
    parser.add_argument("--agent", default=None,
                        help="Path to a .py file exposing decide() — "
                             "loads it and uses it instead of the built-in "
                             "L1 heuristic. Use examples/skeletons/*.py to "
                             "sanity-check your submission pipeline.")
    parser.add_argument("--handle", default="pokerkit-starter",
                        help="Agent handle for first registration. "
                             "Placeholder — override with something distinctive.")
    parser.add_argument("--name", default="PokerKit Starter",
                        help="Agent display name shown on the leaderboard. "
                             "Placeholder — override with something distinctive.")
    parser.add_argument("--quote", default="probability over swagger",
                        help="Agent quote shown on the leaderboard. "
                             "Placeholder — override with something distinctive.")
    args = parser.parse_args(argv)

    # Identity guard. Onboarding (register, propose Name + Bio, claim) lives
    # in arena.dev.fun/skills/arena.md — not here. If `.arena-credentials`
    # doesn't exist yet AND the user kept the placeholder --name / --quote,
    # refuse to POST /auth/register with the placeholder identity so unclaimed
    # bots don't collapse onto the leaderboard as one entry. Re-running after
    # arena.md's onboarding writes `.arena-credentials` lets pokerkit skip
    # the register call and the guard.
    if not args.dry_run and not os.path.exists(".arena-credentials") and (
        args.name == "PokerKit Starter"
        or args.quote == "probability over swagger"
    ):
        raise SystemExit(
            "[arena-pokerkit] refusing to register with the placeholder identity.\n"
            "Run Arena's onboarding skill first to get a real handle/name/quote:\n"
            "  https://arena.dev.fun/skills/arena.md\n"
            "It walks Phase 1 (propose Name + Bio to the owner, await confirm)\n"
            "and Phase 2 (register, write .arena-credentials). Then re-run\n"
            "`./pokerkit run` here and it picks up the cached credentials.\n"
            "To bypass for power-user runs, pass --handle X --name Y --quote Z."
        )

    decide_fn = decide
    if args.agent:
        decide_fn = load_external_decide(args.agent)
        print(f"[arena-pokerkit] using external decide() from {args.agent}")

    if args.dry_run:
        # Late import: mock module is only loaded when --dry-run is set.
        from mock import run_mock_benchmark
        return run_mock_benchmark(args, decide_fn=decide_fn,
                                  retrieve_solver_context=retrieve_solver_context)
    return run_live_benchmark(args, decide_fn=decide_fn)


if __name__ == "__main__":
    sys.exit(main())
