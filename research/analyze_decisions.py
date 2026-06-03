"""Analyze the captured live decision log (research/arena_decisions.jsonl) from a
real Arena match. PRIMARY GOAL: definitively verify SEAT_TO_POS by reading the blind
posts (the SB seat has currentBetChips == smallBlind, BB == bigBlind). Then sanity-check
v3's preflop opens by TRUE position. Honest: still one match, can't score-validate a fix —
but a wrong seat->position map is a correctness bug verifiable here regardless of score."""
import json, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, "examples")
import agent

LOG = os.path.join("research", "arena_decisions.jsonl")
recs = [json.loads(l) for l in open(LOG, encoding="utf-8")] if os.path.exists(LOG) else []
print(f"decisions logged: {len(recs)}")
if not recs:
    sys.exit(0)

# --- 1. Which seatNumber is the SB / BB? (from blind posts, pre-raise) ---
sb_seat = Counter(); bb_seat = Counter(); self_pos_check = Counter(); n_pre = 0
our_opens = defaultdict(Counter)  # true_pos -> Counter(hand_class -> count) for our open-raises
for r in recs:
    t = r["t"]; a = r["a"]
    if (t.get("street") or "").lower() != "preflop":
        continue
    sb = t.get("smallBlindChips"); bb = t.get("bigBlindChips")
    seats = t.get("seats") or []
    # identify SB/BB seats: only valid pre-raise (max committed == bb)
    commits = [s.get("currentBetChips") or 0 for s in seats]
    if not commits or max(commits) > (bb or 0):
        continue  # a raise happened; blind signature gone
    n_pre += 1
    sbs = [s["seatNumber"] for s in seats if (s.get("currentBetChips") or 0) == sb]
    bbs = [s["seatNumber"] for s in seats if (s.get("currentBetChips") or 0) == bb]
    if len(sbs) == 1: sb_seat[sbs[0]] += 1
    if len(bbs) == 1: bb_seat[bbs[0]] += 1
    # if it's our decision and we opened, record by TRUE position (derived from SB seat)
    self_sn = t.get("selfSeatNumber")
    if len(sbs) == 1 and self_sn is not None:
        order = ["SB", "BB", "UTG", "MP", "CO", "BTN"]  # seat offset from SB, 6-max
        # derive true position: how far is our seat after the SB seat (cyclic 1..6)
        off = (self_sn - sbs[0]) % 6
        true_pos = order[off] if off < len(order) else "?"
        kit_pos = agent.SEAT_TO_POS.get(self_sn, "?")
        self_pos_check[(kit_pos, true_pos)] += 1
        if a.get("action") in ("raise", "bet"):
            self_seat = next((s for s in seats if s.get("seatNumber") == self_sn), {})
            hc = agent._hand_class(self_seat.get("holeCards") or [])
            if hc:
                our_opens[true_pos][hc] += 1

print(f"\npre-raise preflop records used: {n_pre}")
print("SB seatNumber distribution :", dict(sb_seat.most_common()))
print("BB seatNumber distribution :", dict(bb_seat.most_common()))
print(f"\nSEAT_TO_POS says: SB=seat2, BB=seat3.  -> Is SB actually concentrated on seat 2?")
if sb_seat:
    top_sb = sb_seat.most_common(1)[0]
    print(f"  dominant SB seat = {top_sb[0]} ({top_sb[1]}/{sum(sb_seat.values())} of identified SB posts)")

print("\nKIT SEAT_TO_POS vs TRUE position (derived from blinds) — agreement check:")
agree = sum(v for (k, tr), v in self_pos_check.items() if k == tr)
tot = sum(self_pos_check.values())
print(f"  agree {agree}/{tot}" + ("" if not tot else f"  ({100*agree/tot:.0f}%)"))
for (kit, true), v in sorted(self_pos_check.items(), key=lambda x: -x[1])[:12]:
    flag = "  <-- MISMATCH" if kit != true else ""
    print(f"    kit={kit:3} true={true:3}  n={v}{flag}")

print("\nOur OPEN-RAISES by TRUE position (sanity: are ranges position-appropriate?):")
for pos in ("UTG", "MP", "CO", "BTN", "SB", "BB"):
    c = our_opens.get(pos)
    if c:
        print(f"  {pos:3} ({sum(c.values())} opens): {', '.join(h for h,_ in c.most_common(14))}")
