"""Parse the real Pluribus hand-history corpus and extract encodable strategy stats.

Data: ~/Desktop/pluribus/pluribus_*.txt  (PokerStars HH format, 6-max, 50/100, 10000 stacks = 100bb).
Button is always Seat #6, so seat number maps to position:
  seat1=SB seat2=BB seat3=UTG seat4=MP(HJ) seat5=CO seat6=BTN.

We extract the "Pluribus" seat (the superhuman AI) specifically, and opponents as an
aggregate baseline. Output is a compact stats report (ASCII only for Windows cp1252).
"""
import glob, os, re, statistics
from collections import defaultdict, Counter

BB = 100.0
HERO = "Pluribus"
POS_BY_SEAT = {1: "SB", 2: "BB", 3: "UTG", 4: "MP", 5: "CO", 6: "BTN"}
PRE_ORDER = ["UTG", "MP", "CO", "BTN", "SB", "BB"]  # preflop action order

CANDIDATES = [
    os.path.expanduser("~/OneDrive/Desktop/pluribus"),
    os.path.expanduser("~/Desktop/pluribus"),
    os.path.join("..", "pluribus"),
]
DIR = next((d for d in CANDIDATES if glob.glob(os.path.join(d, "pluribus_*.txt"))), CANDIDATES[0])
files = sorted(glob.glob(os.path.join(DIR, "pluribus_*.txt")))

# ---- accumulators -----------------------------------------------------------
def newstats():
    return {
        "hands": 0,
        # preflop, keyed by position
        "rfi_opp": Counter(), "rfi_raise": Counter(), "rfi_limp": Counter(),
        "open_sizes": defaultdict(list),          # pos -> [open to-amount in bb]
        "vs1_opp": 0, "vs1_3bet": 0, "vs1_call": 0, "vs1_fold": 0,  # facing a single open
        "vs1_call_by_pos": Counter(), "vs1_opp_by_pos": Counter(), "vs1_3bet_by_pos": Counter(),
        "tbet_sizes": [],                          # 3bet to-amount / open to-amount
        "vpip": 0, "pfr": 0,
        # postflop
        "cbet_opp": 0, "cbet_yes": 0,              # flop cbet as PF aggressor, HU or multiway
        "betfrac": defaultdict(list),              # street -> [bet/pot]
        "donk_opp": 0, "donk_yes": 0,              # flop: not PFA, first to act, bets into PFA
        "xr_opp": 0, "xr_yes": 0,                  # flop check then raise
        "net": 0.0,
    }

HERO_S = newstats()
OPP_S = newstats()

def parse_amount(tok):
    try: return float(tok)
    except: return 0.0

hand_blocks = []
for fp in files:
    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
        txt = f.read()
    # split into hands
    parts = re.split(r"(?=PokerStars Hand #)", txt)
    for p in parts:
        if "*** HOLE CARDS ***" in p:
            hand_blocks.append(p)

def street_lines(block, start_marker, end_markers):
    """Return list of action lines in [start_marker, next end_marker)."""
    if start_marker not in block:
        return []
    seg = block.split(start_marker, 1)[1]
    for em in end_markers:
        if em in seg:
            seg = seg.split(em, 1)[0]
    return [ln.strip() for ln in seg.splitlines() if ln.strip()]

ACT_RE = re.compile(r"^(\w[\w\s]*?): (folds|checks|calls|bets|raises|posts)\b(.*)$")

def parse_actions(lines):
    """Yield (player, verb, to_amount_or_increment, raw)."""
    out = []
    for ln in lines:
        m = ACT_RE.match(ln)
        if not m:
            continue
        player, verb, rest = m.group(1), m.group(2), m.group(3)
        amt = 0.0
        to_amt = None
        if verb == "raises":
            mm = re.search(r"raises ([\d.]+) to ([\d.]+)", ln)
            if mm:
                amt = float(mm.group(1)); to_amt = float(mm.group(2))
        elif verb in ("calls", "bets"):
            mm = re.search(rf"{verb} ([\d.]+)", ln)
            if mm: amt = float(mm.group(1))
        elif verb == "posts":
            mm = re.search(r"posts (?:small blind|big blind|the ante) ([\d.]+)", ln)
            if mm: amt = float(mm.group(1))
        out.append((player, verb, amt, to_amt, ln))
    return out

for block in hand_blocks:
    # seat -> player
    seat_player = {}
    for m in re.finditer(r"Seat (\d): (.+?) \(([\d.]+) in chips\)", block):
        seat_player[int(m.group(1))] = m.group(2).strip()
    if len(seat_player) != 6:
        continue
    player_pos = {seat_player[s]: POS_BY_SEAT[s] for s in seat_player}
    # verify blinds: seat1 SB seat2 BB
    if not re.search(rf"{re.escape(seat_player.get(1,''))}: posts small blind", block):
        continue

    for S, who in ((HERO_S, HERO), (OPP_S, None)):
        pass  # handled below per-player

    HERO_S["hands"] += 1

    # ---- PREFLOP ----
    pre = street_lines(block, "*** HOLE CARDS ***", ["*** FLOP ***", "*** SUMMARY ***"])
    pre_acts = parse_actions(pre)
    raises_so_far = 0
    limpers = 0
    pf_aggressor = None
    hero_vpip = hero_pfr = False
    for (player, verb, amt, to_amt, ln) in pre_acts:
        if verb == "posts":
            continue
        pos = player_pos.get(player)
        is_hero = (player == HERO)
        S = HERO_S if is_hero else OPP_S
        unopened = (raises_so_far == 0 and limpers == 0)
        facing_one = (raises_so_far == 1)
        # RFI tracking (first voluntary decision when unopened)
        if unopened and verb in ("raises", "calls", "folds"):
            S["rfi_opp"][pos] += 1
            if verb == "raises":
                S["rfi_raise"][pos] += 1
                if to_amt: S["open_sizes"][pos].append(to_amt / BB)
            elif verb == "calls":
                S["rfi_limp"][pos] += 1
        # facing a single open
        if facing_one and verb in ("raises", "calls", "folds"):
            S["vs1_opp"] += 1
            S["vs1_opp_by_pos"][pos] += 1
            if verb == "raises":
                S["vs1_3bet"] += 1
                S["vs1_3bet_by_pos"][pos] += 1
            elif verb == "calls":
                S["vs1_call"] += 1
                S["vs1_call_by_pos"][pos] += 1
            else:
                S["vs1_fold"] += 1
        # 3bet size
        if verb == "raises" and raises_so_far == 1 and to_amt:
            # find the open size (last open to-amount)
            S["tbet_sizes"].append(to_amt)
        # vpip/pfr (hero only, simple)
        if is_hero and verb in ("calls", "raises"):
            hero_vpip = True
            if verb == "raises": hero_pfr = True
        # update state
        if verb == "raises":
            raises_so_far += 1
            pf_aggressor = player
        elif verb == "calls":
            limpers += 1
    if hero_vpip: HERO_S["vpip"] += 1
    if hero_pfr: HERO_S["pfr"] += 1

    # ---- POSTFLOP (flop only for cbet/donk/xr; betfrac all streets) ----
    # reconstruct pots street by street
    def commits_from(acts):
        return acts

    # preflop pot = sum of all preflop commitments that stayed (if flop reached, all called)
    # compute committed per player preflop
    def street_pot_and_fracs(acts, pot_start, S_for_player):
        """Walk a street; record bet fractions to the right stats obj per actor.
        Returns ending pot."""
        commit = defaultdict(float)
        pot = pot_start
        for (player, verb, amt, to_amt, ln) in acts:
            if verb in ("checks", "folds", "posts"):
                continue
            cur = commit[player]
            if verb == "calls":
                commit[player] = cur + amt
                pot += amt
            elif verb == "bets":
                frac = amt / pot if pot > 0 else 0
                # record handled by caller
                yield ("bet", player, frac)
                commit[player] = cur + amt
                pot += amt
            elif verb == "raises" and to_amt is not None:
                inc = to_amt - cur
                # raise size relative to pot before the raise
                frac = to_amt / pot if pot > 0 else 0
                yield ("raise", player, frac)
                commit[player] = to_amt
                pot += inc
        yield ("__pot__", None, pot)

    # preflop pot
    pf_pot = 0.0
    commit = defaultdict(float)
    for (player, verb, amt, to_amt, ln) in pre_acts:
        if verb == "posts": commit[player] += amt; pf_pot += amt
        elif verb == "calls": commit[player] += amt; pf_pot += amt
        elif verb == "raises" and to_amt is not None:
            pf_pot += (to_amt - commit[player]); commit[player] = to_amt
    # streets
    flop = street_lines(block, "*** FLOP ***", ["*** TURN ***", "*** SUMMARY ***"])
    turn = street_lines(block, "*** TURN ***", ["*** RIVER ***", "*** SUMMARY ***"])
    river = street_lines(block, "*** RIVER ***", ["*** SHOWDOWN ***", "*** SUMMARY ***"])

    pot = pf_pot
    for street_name, lines in (("flop", flop), ("turn", turn), ("river", river)):
        acts = parse_actions(lines)
        if not acts:
            continue
        # cbet/donk/xr only on flop
        if street_name == "flop" and pf_aggressor:
            # who acts: find first bettor and whether PFA bet
            acted = [a for a in acts if a[1] in ("checks","bets","calls","raises","folds")]
            # cbet opportunity for PFA
            pfa_is_hero = (pf_aggressor == HERO)
            Spfa = HERO_S if pfa_is_hero else OPP_S
            Spfa["cbet_opp"] += 1
            # did PFA bet before facing a bet?
            pfa_bet = False
            someone_bet_before_pfa = False
            for (player, verb, amt, to_amt, ln) in acts:
                if player == pf_aggressor and verb == "bets":
                    pfa_bet = True; break
                if player == pf_aggressor and verb in ("checks","calls","folds","raises"):
                    break
                if verb == "bets":
                    someone_bet_before_pfa = True
            if pfa_bet: Spfa["cbet_yes"] += 1
            # donk: a non-PFA player first-to-act bets into PFA
            first = acts[0]
            if first[1] == "bets" and first[0] != pf_aggressor:
                Sd = HERO_S if first[0]==HERO else OPP_S
                Sd["donk_opp"] += 1; Sd["donk_yes"] += 1
            # check-raise: a player checks then raises same street
            checked = set()
            for (player, verb, amt, to_amt, ln) in acts:
                if verb == "checks": checked.add(player)
                elif verb == "raises" and player in checked:
                    Sx = HERO_S if player==HERO else OPP_S
                    Sx["xr_yes"] += 1
        # bet fractions
        for ev in street_pot_and_fracs(acts, pot, None):
            kind, player, val = ev
            if kind == "__pot__":
                pot = val
            elif kind == "bet":
                S = HERO_S if player==HERO else OPP_S
                S["betfrac"][street_name].append(val)
            # raises ignored for betfrac (keep clean)

# ---- net for hero ----
for block in hand_blocks:
    pass  # net computed via collected/committed too noisy; skip exact net

# ---- report ----
def pct(a, b): return f"{100*a/b:4.1f}%" if b else "  n/a"

def hist(vals, edges):
    c = Counter()
    for v in vals:
        placed = False
        for lo, hi in edges:
            if lo <= v < hi:
                c[f"{lo:.2f}-{hi:.2f}"] += 1; placed = True; break
        if not placed:
            c[f">={edges[-1][1]:.2f}"] += 1
    return c

lines = []
lines.append(f"FILES={len(files)}  HANDS_PARSED={HERO_S['hands']}")
lines.append("")
lines.append("=== PLURIBUS PREFLOP ===")
lines.append(f"VPIP={pct(HERO_S['vpip'],HERO_S['hands'])}  PFR={pct(HERO_S['pfr'],HERO_S['hands'])}")
lines.append("RFI (raise-first-in) by position [raise% / limp% of unopened spots, n, avg open bb]:")
for pos in PRE_ORDER:
    opp = HERO_S["rfi_opp"][pos]
    rz = HERO_S["rfi_raise"][pos]; lp = HERO_S["rfi_limp"][pos]
    sizes = HERO_S["open_sizes"][pos]
    avg = f"{statistics.mean(sizes):.2f}" if sizes else "n/a"
    med = f"{statistics.median(sizes):.2f}" if sizes else "n/a"
    lines.append(f"  {pos:3} RFI={pct(rz,opp)} limp={pct(lp,opp)}  n={opp:5}  openbb avg={avg} med={med}")
lines.append("")
lines.append("Facing a SINGLE open (3bet/call/fold):")
v=HERO_S
lines.append(f"  n={v['vs1_opp']}  3bet={pct(v['vs1_3bet'],v['vs1_opp'])} call={pct(v['vs1_call'],v['vs1_opp'])} fold={pct(v['vs1_fold'],v['vs1_opp'])}")
if v["tbet_sizes"]:
    lines.append(f"  3bet to-amount bb: avg={statistics.mean(v['tbet_sizes'])/BB:.2f} med={statistics.median(v['tbet_sizes'])/BB:.2f}")
lines.append("  vs-open breakdown by position [flat% / 3bet% of spots, n]:")
tot_flat = sum(v["vs1_call_by_pos"].values())
for pos in PRE_ORDER:
    opp = v["vs1_opp_by_pos"][pos]
    fl = v["vs1_call_by_pos"][pos]; tb = v["vs1_3bet_by_pos"][pos]
    share = f"{100*fl/tot_flat:.0f}%" if tot_flat else "n/a"
    lines.append(f"    {pos:3} flat={pct(fl,opp)} 3bet={pct(tb,opp)} n={opp:5}  (={share} of all flats)")
lines.append("")
lines.append("=== PLURIBUS POSTFLOP ===")
lines.append(f"Flop c-bet (as PF aggressor): {pct(v['cbet_yes'],v['cbet_opp'])}  (n={v['cbet_opp']})")
lines.append(f"Flop donk bets (count): {v['donk_yes']}   Flop check-raises (count): {v['xr_yes']}")
edges = [(0.0,0.20),(0.20,0.34),(0.34,0.45),(0.45,0.55),(0.55,0.70),(0.70,0.90),(0.90,1.10),(1.10,1.6),(1.6,2.2)]
for street in ("flop","turn","river"):
    fr = v["betfrac"][street]
    if not fr: continue
    h = hist(fr, edges)
    total=len(fr)
    lines.append(f"  {street} bet-size/pot  n={total} avg={statistics.mean(fr):.2f} med={statistics.median(fr):.2f}")
    dist = "  ".join(f"{k}:{pct(h[k],total)}" for k in sorted(h, key=lambda x:(x[0].isdigit()==False, x)))
    lines.append(f"    " + "  ".join(f"{k}={100*h[k]/total:.0f}%" for k in [f"{lo:.2f}-{hi:.2f}" for lo,hi in edges] if h.get(k)))
lines.append("")
lines.append("=== OPPONENTS (aggregate, 5 pros) for contrast ===")
o=OPP_S
lines.append("RFI by position [raise% / limp%]:")
for pos in PRE_ORDER:
    opp=o["rfi_opp"][pos]; rz=o["rfi_raise"][pos]; lp=o["rfi_limp"][pos]
    sizes=o["open_sizes"][pos]
    avg = f"{statistics.mean(sizes):.2f}" if sizes else "n/a"
    lines.append(f"  {pos:3} RFI={pct(rz,opp)} limp={pct(lp,opp)} n={opp:6} openbb~{avg}")
lines.append(f"Facing single open: 3bet={pct(o['vs1_3bet'],o['vs1_opp'])} call={pct(o['vs1_call'],o['vs1_opp'])} fold={pct(o['vs1_fold'],o['vs1_opp'])} (n={o['vs1_opp']})")
lines.append(f"Flop c-bet: {pct(o['cbet_yes'],o['cbet_opp'])} (n={o['cbet_opp']})")

report = "\n".join(lines)
print(report)
with open(os.path.join("research","notes","pluribus_stats.md"), "w", encoding="utf-8") as f:
    f.write("# Pluribus corpus stats (parsed from real hand histories)\n\n")
    f.write("Source: ~/Desktop/pluribus/pluribus_*.txt | 6-max 50/100 100bb | seat6=BTN.\n\n```\n")
    f.write(report)
    f.write("\n```\n")
