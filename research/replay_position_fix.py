"""Replay the REAL captured preflop tables through decide() to verify the position
fix actually flows through the integration (not just the helper in isolation) and to
quantify its behavioral effect. For each captured preflop decision we run decide()
twice on the SAME table: once with _derive_position forced off (reproduces v3's OLD
static-map behavior) and once with the fix live. The diff = decisions the bug changed.

Sanity: the OLD replay should reproduce v3's logged action (validates the slim->table
reconstruction). Note: raiseRange/betRange weren't logged, so OLD-replay raise *sizes*
may differ slightly from the live log — we compare ACTION TYPE + the position label the
message reports, which is what the fix changes."""
import json, os, sys
sys.path.insert(0, "examples")
import agent

LOG = os.path.join("research", "arena_decisions.jsonl")
recs = [json.loads(l) for l in open(LOG, encoding="utf-8")]


def rebuild(slim):
    """slim capture -> a table dict decide() can consume."""
    return {
        "street": slim.get("street"),
        "selfSeatNumber": slim.get("selfSeatNumber"),
        "smallBlindChips": slim.get("smallBlindChips"),
        "bigBlindChips": slim.get("bigBlindChips"),
        "potChips": slim.get("potChips"),
        "boardCards": slim.get("boardCards") or [],
        "seats": slim.get("seats") or [],
        "allowedActions": {
            "availableActions": slim.get("available") or [],
            "callChips": slim.get("callChips"),
            "callToAmount": slim.get("callToAmount"),
        },
    }


def pos_in(msg):
    """Extract the position label decide() embedded in its message, if any."""
    for p in ("UTG", "MP", "CO", "BTN", "SB", "BB"):
        if msg and (f" {p}" in msg or f"{p} " in msg):
            return p
    return "?"


_orig = agent._derive_position
preflop = [r for r in recs if (r["t"].get("street") or "").lower() == "preflop"]
changed = []
sanity_ok = sanity_tot = 0
for r in preflop:
    table = rebuild(r["t"])
    hole = "".join(next((s.get("holeCards") or [] for s in table["seats"]
                         if s.get("seatNumber") == table["selfSeatNumber"]), []))
    agent._derive_position = lambda t: None          # OLD: static SEAT_TO_POS
    old = agent.decide(table, deadline_s=10.0)
    agent._derive_position = _orig                   # NEW: derived position
    new = agent.decide(table, deadline_s=10.0)
    # sanity: OLD replay should match v3's logged action type
    sanity_tot += 1
    if old.get("action") == r["a"].get("action"):
        sanity_ok += 1
    old_pos, new_pos = pos_in(old.get("message")), pos_in(new.get("message"))
    if old.get("action") != new.get("action") or old_pos != new_pos:
        changed.append((hole, old.get("action"), old_pos, new.get("action"), new_pos,
                        new.get("message")))
agent._derive_position = _orig

print(f"preflop decisions replayed: {len(preflop)}")
print(f"slim->table reconstruction sanity (OLD action == logged v3 action): "
      f"{sanity_ok}/{sanity_tot}")
print(f"decisions the position fix CHANGES: {len(changed)}/{len(preflop)}\n")
for hole, oa, op, na, np_, msg in changed:
    print(f"  {hole:4}  OLD: {oa:5} (pos {op:3})  ->  NEW: {na:5} (pos {np_:3})   | {msg}")
