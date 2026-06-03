"""LIGHT convergence check (per advisor): a few bb-normalized, DEEP-STACK-only aggregates
from the Triton corpus, purely to confirm elite-pro play is in the same neighborhood as our
Pluribus-derived core. NOT a tuner — tournament/ICM sample is too thin/confounded to set
positional ranges. We only report: open size (bb), 3-bet size (bb), flop c-bet %.
Compare to Pluribus core: opens ~2.2bb, 3-bet ~9.5bb, flop c-bet ~53%."""
import glob, json, os, statistics

HERE = os.path.dirname(__file__)
DEEP = 40  # only count spots where the actor is >= 40bb effective (reduce ICM/push-fold noise)

opens, tbets, tbet_x = [], [], []
cbet_opp = cbet_yes = 0
hands = 0

for fp in sorted(glob.glob(os.path.join(HERE, "episodes", "*.json"))):
    for h in json.load(open(fp, encoding="utf-8")).get("hands") or []:
        bb = (h.get("blindLevel") or {}).get("bigBlind")
        if not bb:
            continue
        hands += 1
        stack = {p["userId"]: (p.get("startChips") or 0) / bb for p in h["players"]}
        pre = next((r for r in h["rounds"] if r["__typename"] == "PreFlop"), None)
        if not pre:
            continue
        raises = 0
        open_amt = None
        pfa = None
        for a in pre.get("actions") or []:
            if a.get("type") == "raise":
                amt, uid = a.get("amount"), a.get("userId")
                if raises == 0:
                    if stack.get(uid, 0) >= DEEP and amt:
                        opens.append(amt / bb); open_amt = amt
                elif raises == 1:
                    if stack.get(uid, 0) >= DEEP and amt:
                        tbets.append(amt / bb)
                        if open_amt:
                            tbet_x.append(amt / open_amt)
                raises += 1
                pfa = uid
        # flop c-bet (deep PFA only)
        flop = next((r for r in h["rounds"] if r["__typename"] == "Flop"), None)
        if flop and pfa and stack.get(pfa, 0) >= DEEP:
            cbet_opp += 1
            for a in flop.get("actions") or []:
                if a.get("userId") == pfa:
                    if a.get("type") == "bet":
                        cbet_yes += 1
                    break

def ms(v): return (f"mean {statistics.mean(v):.2f}  median {statistics.median(v):.2f}  n={len(v)}") if v else "n=0 (too thin)"
print(f"Triton corpus: {hands} hands parsed | deep-stack filter >= {DEEP}bb")
print(f"  open size (bb)   : {ms(opens)}")
print(f"  3-bet size (bb)  : {ms(tbets)}")
print(f"  3-bet x open     : {ms(tbet_x)}")
print(f"  flop c-bet %     : {(100*cbet_yes/cbet_opp):.1f}%  (n={cbet_opp})" if cbet_opp else "  flop c-bet %     : n=0")
print("\nPluribus core for comparison: open ~2.2bb | 3-bet ~9.5bb (~4.3x) | flop c-bet ~53%")
