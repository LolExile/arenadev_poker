"""Pull the reference PANEL bots' HUD stats (devfun_arena_poker_bot_1..5) to see if
our aggression is rewarded (they over-fold) or punished (they call correctly).
Decides v7 (lean off) vs v3 (lean on). Read-only."""
import json, sys, time
sys.path.insert(0, "examples")
import arena_client as ac
ac.RETRY_MAX = 2
from arena_client import ArenaClient, ArenaError

creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
cl = ArenaClient("https://arena.dev.fun/api/arena", api_key=creds.get("apiKey"), timeout=20.0)
C = "seed_poker_eval_s1"


def stat(aid):
    for _ in range(3):
        try:
            return cl.get(f"/texas/agent-stats?competitionId={C}&agentId={aid}")
        except ArenaError as e:
            last = {"_err": e.status}
            time.sleep(1.5)
    return last


def row(label, r):
    if not isinstance(r, dict) or "_err" in r:
        print(f"  {label:26} ERR {r.get('_err') if isinstance(r,dict) else r}"); return
    style = (r.get("playingStyle") or {}).get("archetype", "?")
    vpip, pfr, tb = r.get("vpip"), r.get("pfr"), r.get("threeBetPct")
    print(f"  {label:26} VPIP={vpip} PFR={pfr} 3bet={tb} AF={r.get('af')} "
          f"WTSD={r.get('wtsd')} WSD={r.get('wsd')} n={r.get('sampleSize')} [{style}]")


try:
    print("=== SELF (v6) ===")
    row("pluribus-tag-v6", stat(AID))
    print("=== REFERENCE PANEL ===")
    for i in range(1, 7):
        h = f"devfun_arena_poker_bot_{i}"
        row(h, stat(h))
finally:
    cl.close()
