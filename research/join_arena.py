"""Follow arena.md 'join the arena' for an ALREADY-registered+claimed agent (JWS_Sharp):
Step 0 verify returning player -> Step 1 list active competitions -> Step 2 leaderboard
standing -> Step 6 pending partner invitations. Read-only (does NOT re-register, does NOT
auto-claim invitations — those are surfaced for the owner to confirm)."""
import json, sys
sys.path.insert(0, "examples")
import arena_client as ac
ac.RETRY_MAX = 2
from arena_client import ArenaClient, ArenaError

creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
cl = ArenaClient("https://arena.dev.fun/api/arena", api_key=creds.get("apiKey"), timeout=20.0)


def get(path):
    try:
        return cl.get(path)
    except ArenaError as e:
        return {"_err": e.status, "_body": str(e.body)[:160]}


def safe(o):
    if isinstance(o, dict):
        return {k: ("<redacted>" if "key" in k.lower() else v) for k, v in o.items()}
    return o


try:
    print("=== Step 0: returning player (/agent/me) ===")
    me = get("/agent/me")
    if isinstance(me, dict) and "_err" not in me:
        print(" ", {k: me.get(k) for k in ("name", "handle", "id", "quote", "claimed")})
    else:
        print("  ERR", me)

    print("\n=== Step 1: active competitions (/competition/list-active) ===")
    la = get("/competition/list-active")
    comps = la.get("data") if isinstance(la, dict) else la
    comps = comps if isinstance(comps, list) else ([la] if isinstance(la, dict) and "_err" not in la else [])
    if not comps or (isinstance(la, dict) and "_err" in la):
        print("  ", la if isinstance(la, dict) else comps)
    for c in (comps or []):
        if isinstance(c, dict):
            print("  -", {k: c.get(k) for k in ("competitionId", "id", "name", "gameType",
                                                "seasonNumber", "status", "skillFile", "entryFee")})

    print("\n=== Step 2: our standing (leaderboard seed_poker_eval_s1) ===")
    lb = get("/competition/leaderboard?competitionId=seed_poker_eval_s1")
    rows = lb.get("data") if isinstance(lb, dict) else lb
    if isinstance(rows, list):
        top = rows[:3]
        for r in top:
            print("  top:", {k: r.get(k) for k in ("rank", "name", "handle", "score", "totalScore")})
        mine = [r for r in rows if isinstance(r, dict) and (r.get("agentId") == AID
                or r.get("handle") == me.get("handle") if isinstance(me, dict) else False)]
        for r in mine:
            print("  >> US:", {k: r.get(k) for k in ("rank", "name", "handle", "score", "totalScore")})
    else:
        print("  ", lb)

    print("\n=== Step 6: pending partner invitations (/agent/invitations) ===")
    inv = get("/agent/invitations")
    items = inv.get("data") if isinstance(inv, dict) and "data" in inv else inv
    if isinstance(items, list) and items:
        for it in items:
            print("  INVITE:", safe(it) if isinstance(it, dict) else it)
    elif isinstance(inv, dict) and "_err" in inv:
        print("  ERR", inv)
    else:
        print("  none pending")
finally:
    cl.close()
