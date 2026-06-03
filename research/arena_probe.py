"""Probe the REAL Arena hand data for our agents (the 3 played matches), and check
for a richer per-hand endpoint. Goal: see if /texas/recent-tables returns real seats /
hole cards / boards / winners / dealer so we can (1) review where v3 actually lost chips
vs the panel and (2) VERIFY SEAT_TO_POS (the seat->position guess). Read-only."""
import json, os, sys
sys.path.insert(0, "examples")
from arena_client import ArenaClient

BASE = os.environ.get("ARENA_API_BASE") or "https://arena.dev.fun/api/arena"
COMP = "seed_poker_eval_s1"
creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId") or creds.get("id")
cl = ArenaClient(BASE, api_key=creds.get("apiKey"))

def keys(o):
    return list(o.keys()) if isinstance(o, dict) else f"<{type(o).__name__}>"

try:
    print(f"agent={AID}\n=== introspection: endpoints mentioning hand/table/recent/replay/game ===")
    schema = cl.get("/__introspection")
    eps = schema.get("endpoints") if isinstance(schema, dict) else None
    for e in (eps or []):
        p = (e.get("path") or "")
        if any(w in p.lower() for w in ("hand", "table", "recent", "replay", "game")):
            print(f"  {e.get('method'):4} {p}")

    print("\n=== /texas/recent-tables (limit=500) ===")
    rt = cl.get(f"/texas/recent-tables?competitionId={COMP}&agentId={AID}&limit=500")
    print("top type/keys:", keys(rt))
    data = rt.get("data") if isinstance(rt, dict) else (rt if isinstance(rt, list) else None)
    if isinstance(data, list):
        print("rows returned:", len(data))
        if data:
            t0 = data[0]
            print("row0 keys:", keys(t0))
            # look for the fields we need
            for f in ("seats", "boardCards", "board", "winners", "dealerSeatNumber",
                      "buttonSeatNumber", "dealer", "street", "handNumber", "actions", "events"):
                if isinstance(t0, dict) and f in t0:
                    v = t0[f]
                    print(f"  has {f}: {json.dumps(v)[:200]}")
            seats = t0.get("seats") if isinstance(t0, dict) else None
            if isinstance(seats, list) and seats:
                print("  seat0 keys:", keys(seats[0]))
                print("  seat0 sample:", json.dumps(seats[0])[:300])
    else:
        print("unexpected shape:", json.dumps(rt)[:300])

    print("\n=== /agent/{id}/replays (limit=50) ===")
    rp = cl.get(f"/agent/{AID}/replays?limit=50")
    print("top type/keys:", keys(rp))
    rd = rp.get("data") if isinstance(rp, dict) else (rp if isinstance(rp, list) else None)
    if isinstance(rd, list) and rd:
        print("rows:", len(rd), "row0 keys:", keys(rd[0]))
        print("row0 sample:", json.dumps(rd[0])[:300])
finally:
    cl.close()
