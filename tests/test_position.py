"""Golden tests for _derive_position — the fix for the SEAT_TO_POS bug.

A real-match capture (research/arena_decisions.jsonl, 30 live Arena decisions)
proved the kit's static SEAT_TO_POS map is wrong: the dealer button rotates
across fixed seat numbers, so the SB was seen at seats {1,4,5,6} and the static
map agreed with true position 0/15 times. _derive_position reads the live blind
posts instead. The six ANCHOR tables below are REAL captured preflop tables; each
expected label was hand-verified by the poker rule (button = seat just before the
SB; positions walk clockwise SB,BB,UTG,MP,CO,BTN). That hand-verification is what
makes this a genuine ground-truth check rather than a tautology.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples"))
import agent  # noqa: E402


def _t(self_sn, cbets):
    """Minimal 6-max preflop table: cbets maps seatNumber -> currentBetChips."""
    return {
        "selfSeatNumber": self_sn,
        "smallBlindChips": 1,
        "bigBlindChips": 2,
        "seats": [{"seatNumber": sn, "currentBetChips": cbets[sn]}
                  for sn in sorted(cbets)],
    }


# Real captured tables (seatNumber: currentBetChips), hand-verified expected pos.
ANCHORS = [
    # self=4, SB=seat5(=1), BB=seat6(=2), seat2 limped(=2) -> button is seat4.
    (_t(4, {1: 0, 2: 2, 3: 0, 4: 0, 5: 1, 6: 2}), "BTN"),
    # self=1 posts the SB itself.
    (_t(1, {1: 1, 2: 2, 3: 2, 4: 0, 5: 0, 6: 0}), "SB"),
    # self=2, SB=seat6, BB=seat1 -> seat2 is first to act = UTG.
    (_t(2, {1: 2, 2: 0, 3: 0, 4: 0, 5: 0, 6: 1}), "UTG"),
    (_t(3, {1: 2, 2: 0, 3: 0, 4: 0, 5: 0, 6: 1}), "MP"),
    # self=2, SB=seat4, BB=seat5 -> seat2 is the cutoff.
    (_t(2, {1: 0, 2: 0, 3: 0, 4: 1, 5: 2, 6: 0}), "CO"),
    # self=2 posts the BB.
    (_t(2, {1: 1, 2: 2, 3: 2, 4: 0, 5: 0, 6: 0}), "BB"),
]


def test_anchors_real_captured_tables():
    for table, expected in ANCHORS:
        got = agent._derive_position(table)
        assert got == expected, (
            f"seat {table['selfSeatNumber']} cbets="
            f"{[(s['seatNumber'], s['currentBetChips']) for s in table['seats']]}"
            f" -> expected {expected}, got {got}")


def test_static_map_would_have_been_wrong():
    """Regression guard: at least one anchor's TRUE position differs from the old
    static SEAT_TO_POS — proving the dynamic derivation actually changes behavior."""
    mismatches = sum(1 for table, expected in ANCHORS
                     if agent.SEAT_TO_POS.get(table["selfSeatNumber"]) != expected)
    assert mismatches >= 4, (
        "expected the static map to disagree on most anchors; "
        f"only {mismatches}/6 differed")


def test_bb_fallback_when_sb_already_folded():
    """BB facing a raise after the SB folded: no seat shows the small-blind post,
    so we must be the BB (only seat to act after the SB preflop)."""
    # self=3 posted BB(=2); SB(seat2) folded -> cbet 0; raiser(seat5) made it 6.
    table = _t(3, {1: 0, 2: 0, 3: 2, 4: 0, 5: 6, 6: 0})
    assert agent._derive_position(table) == "BB"


def test_unreadable_blinds_return_none():
    """No identifiable small blind and we didn't post the big blind -> None,
    so decide() falls back to the static map rather than mislabelling."""
    table = {
        "selfSeatNumber": 1,
        "smallBlindChips": 10,
        "bigBlindChips": 20,
        "seats": [{"seatNumber": 1, "currentBetChips": 0},
                  {"seatNumber": 2, "currentBetChips": 20}],
    }
    assert agent._derive_position(table) is None


def test_log_consistency_if_present():
    """If the capture log exists, every cleanly-resolvable preflop table must
    derive to the same position the blinds imply (full-sample regression guard)."""
    import json
    log = os.path.join(os.path.dirname(__file__), "..", "research",
                       "arena_decisions.jsonl")
    if not os.path.exists(log):
        return  # log is optional / may be cleared by future capture runs
    order = ["SB", "BB", "UTG", "MP", "CO", "BTN"]
    checked = 0
    with open(log, encoding="utf-8") as fh:
        for line in fh:
            t = json.loads(line)["t"]
            if (t.get("street") or "").lower() != "preflop":
                continue
            sb = t.get("smallBlindChips")
            seats = t.get("seats") or []
            self_sn = t.get("selfSeatNumber")
            sbs = [s["seatNumber"] for s in seats
                   if (s.get("currentBetChips") or 0) == sb]
            if len(sbs) != 1:
                continue
            ring = sorted(s["seatNumber"] for s in seats)
            truth = order[(ring.index(self_sn) - ring.index(sbs[0])) % len(ring)]
            assert agent._derive_position(t) == truth
            checked += 1
    assert checked > 0


# ── v6: postflop IP/OOP, position-aware sizing, bounded size mixing ──────────

def _seat(sn, folded=False, hole=None):
    return {"seatNumber": sn, "status": "Folded" if folded else "Active",
            "holeCards": hole or []}


def test_in_position_heads_up_button_is_ip():
    """HU: the button/SB acts last postflop → in position."""
    seats = [_seat(1), _seat(2)]  # button=seat1
    assert agent._in_position({"selfSeatNumber": 1, "seats": seats}, 1) is True
    assert agent._in_position({"selfSeatNumber": 2, "seats": seats}, 1) is False


def test_in_position_utg_vs_bb_utg_is_ip():
    """The advisor's case: folds to BB who defends; postflop the BB acts FIRST, so
    UTG is IN position. A naive 'UTG=early=OOP' proxy gets this backwards."""
    # 6-max, SB=1 BB=2 UTG=3 MP=4 CO=5 BTN=6 (button=6). Live: UTG(hero,3) + BB(2).
    seats = [_seat(1, folded=True), _seat(2), _seat(3), _seat(4, folded=True),
             _seat(5, folded=True), _seat(6, folded=True)]
    assert agent._in_position({"selfSeatNumber": 3, "seats": seats}, 6) is True
    assert agent._in_position({"selfSeatNumber": 2, "seats": seats}, 6) is False


def test_in_position_none_when_button_unknown():
    seats = [_seat(1), _seat(2)]
    assert agent._in_position({"selfSeatNumber": 1, "seats": seats}, None) is None


def _pf_table(tid="hand1"):
    """Minimal postflop table for sizing/mixing helpers."""
    return {"selfSeatNumber": 1, "boardCards": ["Ah", "Kd", "7c"], "tableId": tid,
            "seats": [{"seatNumber": 1, "holeCards": ["Ac", "As"]}]}


def test_size_mix_deterministic_and_bounded():
    t = _pf_table()
    a = agent._size_frac(0.66, None, t)
    b = agent._size_frac(0.66, None, t)
    assert a == b, "mixing must be deterministic for the same infoset (pure decide)"
    # within ±SIZE_MIX_DELTA of the base (no position adjustment when ip=None)
    assert 0.66 * (1 - agent.SIZE_MIX_DELTA) <= a <= 0.66 * (1 + agent.SIZE_MIX_DELTA)


def test_size_mix_varies_across_hands():
    """Different infosets (tableId) should not all collapse to one size."""
    vals = {agent._size_frac(0.66, None, _pf_table(tid=f"h{i}")) for i in range(20)}
    assert len(vals) >= 10, "size mix should vary hand-to-hand"


def test_ip_sizes_smaller_than_oop():
    t = _pf_table()
    assert agent._size_frac(0.66, True, t) < agent._size_frac(0.66, False, t)


def test_postflop_position_flows_through_decide():
    """Integration: a preflop decision caches the button by tableId; a postflop
    decision on the SAME tableId then labels IP/OOP (not '?') and sizes by it."""
    tid = "itable_xyz"
    # Preflop: hero=seat4, SB=seat5(=1), BB=seat6(=2) → button=seat4 (hero on BTN).
    preflop = {
        "tableId": tid, "selfSeatNumber": 4, "street": "Preflop",
        "smallBlindChips": 1, "bigBlindChips": 2, "potChips": 3, "boardCards": [],
        "seats": [{"seatNumber": sn, "currentBetChips": c,
                   "holeCards": (["As", "Ad"] if sn == 4 else [])}
                  for sn, c in {1: 0, 2: 0, 3: 0, 4: 0, 5: 1, 6: 2}.items()],
        "allowedActions": {"availableActions": ["fold", "call", "raise"],
                           "callChips": 2, "callToAmount": 2,
                           "raiseRange": {"min": 6, "max": 200}},
    }
    agent.decide(preflop, deadline_s=10.0)
    assert agent._BTN_CACHE.get(tid) == 4, "preflop must cache the button seat"

    # Postflop: same hand (tableId), hero checked to with a strong hand → bets,
    # and the message carries the IP/OOP label resolved from the cached button.
    postflop = {
        "tableId": tid, "selfSeatNumber": 4, "street": "Flop",
        "smallBlindChips": 1, "bigBlindChips": 2, "potChips": 12,
        "boardCards": ["Ah", "7d", "2c"],
        "seats": [{"seatNumber": 4, "status": "Active", "holeCards": ["As", "Ad"]},
                  {"seatNumber": 6, "status": "Active", "holeCards": []}],
        "allowedActions": {"availableActions": ["check", "bet"],
                           "callChips": 0, "callToAmount": 0,
                           "betRange": {"min": 2, "max": 200}},
    }
    out = agent.decide(postflop, deadline_s=10.0)
    assert out["action"] == "bet" and out.get("amount", 0) > 0
    assert (" IP" in out["message"]) or (" OOP" in out["message"])
    assert "?" not in out["message"]


# ── v7: value-weighted 3-bets + balanced (mixed) bluff frequency ─────────────

def _vs_open(hole, tid):
    """Hero=seat1 (button: SB=2,BB=3) facing a ~2.2bb open from seat6."""
    return {"tableId": tid, "selfSeatNumber": 1, "street": "Preflop",
            "smallBlindChips": 1, "bigBlindChips": 2, "potChips": 7, "boardCards": [],
            "seats": [{"seatNumber": sn, "currentBetChips": c,
                       "holeCards": (hole if sn == 1 else [])}
                      for sn, c in {1: 0, 2: 1, 3: 2, 4: 0, 5: 0, 6: 4}.items()],
            "allowedActions": {"availableActions": ["fold", "call", "raise"],
                               "callChips": 4, "callToAmount": 4,
                               "raiseRange": {"min": 12, "max": 200}}}


def test_value_3bets_always_fire():
    """Value aggression must be deterministic — AA/KK/AK always 3-bet."""
    for hole in (["Ah", "Ad"], ["Kh", "Kd"], ["Ah", "Kd"]):
        acts = {agent.decide(_vs_open(hole, f"v{i}"), 10.0)["action"] for i in range(30)}
        assert acts == {"raise"}, (hole, acts)


def test_bluff_3bets_are_mixed_and_deterministic():
    """Bluff 3-bets fire only a fraction of the time (balanced/unpredictable), but
    the same hand+table always reproduces (pure)."""
    raises = sum(agent.decide(_vs_open(["Kh", "Qh"], f"m{i}"), 10.0)["action"] == "raise"
                 for i in range(400))
    assert 80 <= raises <= 320, f"KQs bluff-3bet freq off: {raises}/400"
    a = agent.decide(_vs_open(["Kh", "Qh"], "fixed"), 10.0)["action"]
    b = agent.decide(_vs_open(["Kh", "Qh"], "fixed"), 10.0)["action"]
    assert a == b, "bluff mix must be deterministic for the same infoset"


def test_trash_peel_disabled_in_v7():
    assert agent.TRASH_PEEL_FREQ == 0.0
    assert agent.AGGR_LEAN is False
