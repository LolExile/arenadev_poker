"""Combine all scraped Triton episodes (research/triton/episodes/*.json) into one
PokerStars-style hand-history text + an aggregate per-player tendency table.
ALL TOURNAMENT data (secondary tier vs the cash benchmark) — logged per user request.
Player identity (userId) is consistent across episodes, so per-pro VPIP/PFR aggregate
over a larger sample than any single final table."""
import glob, json, os
from collections import defaultdict

HERE = os.path.dirname(__file__)
files = sorted(glob.glob(os.path.join(HERE, "episodes", "*.json")))

def card(c):
    c = (c or "").replace("CARD_", "")
    return (c[0] + c[1].lower()) if len(c) == 2 else c
def cards(lst): return " ".join(card(c) for c in (lst or []))

VERB = {"small_blind": "posts SB", "big_blind": "posts BB", "ante": "posts ante",
        "straddle": "straddles", "raise": "raises to", "call": "calls", "bet": "bets",
        "all_in": "all-in", "check": "checks", "fold": "folds"}
def name_of(u, uid):
    if not u: return uid[:8]
    n = u.get("nickname") or " ".join(x for x in (u.get("firstName"), u.get("lastName")) if x)
    return (n or uid[:8]).strip()

lines = []
stats = defaultdict(lambda: {"hands": 0, "vpip": 0, "pfr": 0, "net": 0, "won": 0})
n_hands = n_eps = 0

for fp in files:
    ep = json.load(open(fp, encoding="utf-8"))
    hands = ep.get("hands") or []
    if not hands:
        continue
    n_eps += 1
    lines.append(f"\n########## EPISODE: {ep.get('title')!r} | {(ep.get('description') or '')[:90]} ##########\n")
    for h in hands:
        n_hands += 1
        pl = {p["userId"]: p for p in h["players"]}
        nm = {uid: name_of(p.get("user"), uid) for uid, p in pl.items()}
        bl = h["blindLevel"]
        lines.append(f"Triton Hand #{h['orderNo']}: NLHE ({bl.get('smallBlind')}/{bl.get('bigBlind')}) "
                     f"ante {bl.get('ante')} - {h['noOfSeats']}-max - dealer seat {h['dealerSeatNo']}")
        for p in sorted(h["players"], key=lambda x: x["seatNo"]):
            lines.append(f"  Seat {p['seatNo']}: {nm[p['userId']]:<18} ({p['startChips']}) [{cards(p['pocketCards'])}]")
            stats[nm[p['userId']]]["hands"] += 1
            stats[nm[p['userId']]]["net"] += p["endChips"] - p["startChips"]
        board = []
        pf_v, pf_r = set(), set()
        for rnd in h["rounds"]:
            t = rnd["__typename"]
            if t == "Flop":
                board = list(rnd.get("communityCards") or []); lines.append(f"  *** FLOP *** [{cards(board)}]")
            elif t == "Turn":
                board += [rnd.get("communityCard")]; lines.append(f"  *** TURN *** [{cards(board)}]")
            elif t == "River":
                board += [rnd.get("communityCard")]; lines.append(f"  *** RIVER *** [{cards(board)}]")
            else:
                lines.append("  *** PREFLOP ***")
            for a in rnd.get("actions") or []:
                uid = a.get("userId"); who = nm.get(uid, (uid or "?")[:8])
                amt = f" {a['amount']}" if a.get("amount") is not None else ""
                lines.append(f"    {who}: {VERB.get(a.get('type'), a.get('type'))}{amt}")
                if t == "PreFlop" and a.get("type") in ("raise", "call", "bet", "all_in"):
                    pf_v.add(uid)
                    if a.get("type") in ("raise", "all_in"): pf_r.add(uid)
        for uid in pf_v: stats[nm[uid]]["vpip"] += 1
        for uid in pf_r: stats[nm[uid]]["pfr"] += 1
        for pot in h.get("pots") or []:
            for sp in (pot.get("hi") or {}).get("sidePlayers") or []:
                if sp.get("isWinner"):
                    stats[nm.get(sp["userId"], "?")]["won"] += 1
                    lines.append(f"  *** WIN *** {nm.get(sp['userId'],'?')} wins {sp.get('winAmount')}")
        lines.append("")

open(os.path.join(HERE, "triton_all_handhistory.txt"), "w", encoding="utf-8").write("\n".join(lines))

def pct(a, b): return f"{100*a/b:4.1f}%" if b else "  n/a"
rows = sorted(stats.items(), key=lambda kv: -kv[1]["hands"])
rep = [f"# Triton multi-event corpus — {n_hands} hands across {n_eps} final tables (TOURNAMENT)",
       "Caveat: tournament/ICM, varying stacks, antes -> SECONDARY tier; does NOT transfer",
       "cleanly to the 100bb 6-max cash GTO benchmark. Per-pro VPIP/PFR over a larger sample.",
       "",
       f"{'player':<20} {'hands':>5} {'VPIP':>6} {'PFR':>6} {'net_chips':>13} {'pots':>5}"]
for name, s in rows:
    if s["hands"] < 15:
        continue
    rep.append(f"{name:<20} {s['hands']:>5} {pct(s['vpip'],s['hands']):>6} {pct(s['pfr'],s['hands']):>6} "
               f"{s['net']:>+13} {s['won']:>5}")
report = "\n".join(rep)
open(os.path.join(HERE, "triton_all_stats.md"), "w", encoding="utf-8").write(report + "\n")
print(report)
print(f"\nwrote triton_all_handhistory.txt ({len(lines)} lines) + triton_all_stats.md "
      f"({n_hands} hands, {n_eps} episodes)")
