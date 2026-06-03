"""Convert the scraped Triton GraphQL hands -> PokerStars-style hand-history text +
a per-player tendency summary. Source: triton_hands_raw.json (2026 Triton Montenegro
$100K NLH Main Event final table, 9-max tournament). NOTE: tournament/ICM data — see
the value caveat in the project notes; this is secondary-tier vs the cash benchmark.
"""
import json, os
from collections import defaultdict

HERE = os.path.dirname(__file__)
raw = json.load(open(os.path.join(HERE, "triton_hands_raw.json"), encoding="utf-8"))
hands = raw["hands"]

def card(c):
    c = (c or "").replace("CARD_", "")
    return (c[0] + c[1].lower()) if len(c) == 2 else c

def cards(lst):
    return " ".join(card(c) for c in (lst or []))

VERB = {"small_blind": "posts SB", "big_blind": "posts BB", "ante": "posts ante",
        "straddle": "straddles", "raise": "raises to", "call": "calls", "bet": "bets",
        "all_in": "all-in", "check": "checks", "fold": "folds"}

def name_of(u, uid):
    if not u:
        return uid[:8]
    n = u.get("nickname") or " ".join(x for x in (u.get("firstName"), u.get("lastName")) if x)
    return (n or uid[:8]).strip()

lines = []
stats = defaultdict(lambda: {"hands": 0, "vpip": 0, "pfr": 0, "net": 0, "sd": 0, "won": 0})

for h in hands:
    pl = {p["userId"]: p for p in h["players"]}
    nm = {uid: name_of(p.get("user"), uid) for uid, p in pl.items()}
    seat = {p["userId"]: p["seatNo"] for p in h["players"]}
    bl = h["blindLevel"]
    sb, bb, ante = bl.get("smallBlind"), bl.get("bigBlind"), bl.get("ante")
    lines.append(f"Triton Hand #{h['orderNo']}: NLHE ({sb}/{bb}) ante {ante} "
                 f"- {h['noOfSeats']}-max - dealer seat {h['dealerSeatNo']}")
    for p in sorted(h["players"], key=lambda x: x["seatNo"]):
        lines.append(f"  Seat {p['seatNo']}: {nm[p['userId']]:<16} "
                     f"({p['startChips']} chips) [{cards(p['pocketCards'])}]")
    # per-hand stat seeding
    for uid in pl:
        stats[nm[uid]]["hands"] += 1
        stats[nm[uid]]["net"] += pl[uid]["endChips"] - pl[uid]["startChips"]

    board = []
    pf_voluntary, pf_raised = set(), set()
    for rnd in h["rounds"]:
        t = rnd["__typename"]
        if t == "Flop":
            board = list(rnd.get("communityCards") or [])
            lines.append(f"  *** FLOP *** [{cards(board)}]")
        elif t == "Turn":
            board = board + [rnd.get("communityCard")]
            lines.append(f"  *** TURN *** [{cards(board)}]")
        elif t == "River":
            board = board + [rnd.get("communityCard")]
            lines.append(f"  *** RIVER *** [{cards(board)}]")
        else:
            lines.append("  *** PREFLOP ***")
        for a in rnd.get("actions") or []:
            uid = a.get("userId"); who = nm.get(uid, (uid or "?")[:8])
            v = VERB.get(a.get("type"), a.get("type"))
            amt = f" {a['amount']}" if a.get("amount") is not None else ""
            lines.append(f"    {who}: {v}{amt}")
            if t == "PreFlop" and a.get("type") in ("raise", "call", "bet", "all_in"):
                pf_voluntary.add(uid)
                if a.get("type") in ("raise", "all_in"):
                    pf_raised.add(uid)
    for uid in pf_voluntary:
        stats[nm[uid]]["vpip"] += 1
    for uid in pf_raised:
        stats[nm[uid]]["pfr"] += 1
    # winners
    went_sd = any(r["__typename"] == "River" for r in h["rounds"])
    for pot in h.get("pots") or []:
        hi = pot.get("hi") or {}
        for sp in hi.get("sidePlayers") or []:
            if sp.get("isWinner"):
                w = nm.get(sp["userId"], "?")
                lines.append(f"  *** WIN *** {w} wins {sp.get('winAmount')}")
                stats[w]["won"] += 1
                if went_sd:
                    stats[w]["sd"] += 1
    lines.append("")

txt_path = os.path.join(HERE, "triton_handhistory.txt")
open(txt_path, "w", encoding="utf-8").write("\n".join(lines))

# tendency table
def pct(a, b): return f"{100*a/b:4.1f}%" if b else "  n/a"
rows = sorted(stats.items(), key=lambda kv: -kv[1]["net"])
report = ["# Triton $100K FT — tendency summary (109 hands, 9-max TOURNAMENT)",
          "Caveat: tournament/ICM, tiny sample, antes, varying stacks -> SECONDARY tier;",
          "does NOT transfer cleanly to the 100bb 6-max cash GTO benchmark. Logged per user request.",
          "",
          f"{'player':<16} {'hands':>5} {'VPIP':>6} {'PFR':>6} {'net_chips':>11} {'pots_won':>8}"]
for name, s in rows:
    report.append(f"{name:<16} {s['hands']:>5} {pct(s['vpip'],s['hands']):>6} "
                  f"{pct(s['pfr'],s['hands']):>6} {s['net']:>+11} {s['won']:>8}")
rep = "\n".join(report)
open(os.path.join(HERE, "triton_stats.md"), "w", encoding="utf-8").write(rep + "\n")
print(rep)
print(f"\nwrote {txt_path} ({len(lines)} lines) and triton_stats.md")
