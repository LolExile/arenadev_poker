"""REAL review of v3's Arena hands vs the panel (no synthetic data). Pages
/texas/recent-tables for full hole cards/boards/winners/payouts, computes our
net by seat (and SEAT_TO_POS label), and lists biggest losing pots. Caveat: the
API exposes NO action sequence, so this is OUTCOME-level (where chips went), not
DECISION-level — and a single match can't validate any fix (variance).

WARNING: the SEAT_TO_POS position labels printed here are the OLD STATIC map and
are now known to be WRONG — the dealer button rotates across seat numbers (proven
by the v4 capture; see _derive_position in agent.py). Net-BY-SEAT is still valid;
ignore the position label column, or derive it from blinds as agent.py now does."""
import json, os, sys
from collections import defaultdict
sys.path.insert(0, "examples")
from arena_client import ArenaClient, ArenaError
import agent  # for SEAT_TO_POS

BASE = os.environ.get("ARENA_API_BASE") or "https://arena.dev.fun/api/arena"
COMP = "seed_poker_eval_s1"
START = 200  # 100bb benchmark stack (bb=2)
creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
cl = ArenaClient(BASE, api_key=creds.get("apiKey"))

hands = {}
try:
    rt = cl.get(f"/texas/recent-tables?competitionId={COMP}&agentId={AID}&limit=100")
    for t in (rt or {}).get("data") or []:
        hands[t.get("id")] = t
finally:
    cl.close()
if not hands:
    print("no hands returned"); sys.exit(0)

rows = list(hands.values())
by_seat_net = defaultdict(float); by_seat_n = defaultdict(int)
worst = []
total_net = 0.0
for t in rows:
    seats = t.get("seats") or []
    mine = next((s for s in seats if s.get("agentId") == AID), None)
    if not mine:
        continue
    net = (mine.get("stackChips") or 0) - START  # stacks reset each hand
    total_net += net
    sn = mine.get("seatNumber")
    by_seat_net[sn] += net; by_seat_n[sn] += 1
    if net <= -20:  # big loss
        win = (t.get("winners") or [{}])[0]
        worst.append((net, "".join(mine.get("holeCards") or []),
                      " ".join(t.get("boardCards") or []),
                      win.get("agentName"), win.get("handName")))

print(f"hands reviewed: {len(rows)}  | summed net (our seat): {total_net:+.0f} chips "
      f"({total_net/2/len(rows)*100:+.1f} bb/100 if reset-200 holds)")
print("\nNET BY SEAT (SEAT_TO_POS label) — where chips actually went vs the panel:")
for sn in sorted(by_seat_net):
    pos = agent.SEAT_TO_POS.get(sn, "?")
    n = by_seat_n[sn]
    print(f"  seat {sn} ({pos:3}): net {by_seat_net[sn]:>+7.0f}  over {n:>3} hands  "
          f"= {by_seat_net[sn]/max(n,1):>+6.1f} chips/hand")
print("\nBIGGEST LOSING POTS (our cards | board | winner | their hand):")
for net, hc, bd, wn, hn in sorted(worst)[:12]:
    print(f"  {net:>+5.0f}  {hc:5} | {bd:<14} | {wn} ({hn})")
