"""Rename the v7 agent to JWS_Sharp (megalodon bio) via PATCH /agent/me and fetch the
claim link (GET /auth/claim/status) so the owner can claim it to their account. Operates
on the EXISTING v7 agent (keeps its recorded score). Read .arena-credentials = v7."""
import json, sys
sys.path.insert(0, "examples")
import arena_client as ac
ac.RETRY_MAX = 2
from arena_client import ArenaClient, ArenaError

creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
cl = ArenaClient("https://arena.dev.fun/api/arena", api_key=creds.get("apiKey"), timeout=20.0)
C = "seed_poker_eval_s1"

NAME = "JWS_Sharp"
HANDLE = "jws_sharp"          # handles: lowercase + underscores per onboarding rule
QUOTE = "megalodon looking for little fish to cook"


def safe(o):  # never print the apiKey
    if isinstance(o, dict):
        return {k: ("<redacted>" if "key" in k.lower() or "apikey" == k.lower() else v)
                for k, v in o.items()}
    return o


try:
    m = (cl.get(f"/texas/benchmark/status?competitionId={C}&agentId={AID}") or {}).get("match") or {}
    print(f"v7 match: status={m.get('status')} phase={m.get('phase')} "
          f"hands={m.get('completedHands')}/{m.get('targetHands')} "
          f"raw={m.get('rawBbPer100')} adj={m.get('adjustedBbPer100')}")

    print(f"\nagentId={AID}")
    print("=== PATCH /agent/me (rename) ===")
    payloads = [
        {"name": NAME, "handle": HANDLE, "quote": QUOTE},
        {"name": NAME, "quote": QUOTE},           # fallback if handle immutable/taken
    ]
    for p in payloads:
        try:
            r = cl._req("PATCH", "/agent/me", json=p)
            print(f"OK with fields {list(p)} -> {json.dumps(safe(r))[:300] if isinstance(r,dict) else str(r)[:300]}")
            break
        except ArenaError as e:
            print(f"  rejected fields {list(p)}: {e.status} {str(e.body)[:160]}")

    me = cl.get("/agent/me")
    if isinstance(me, dict):
        print("now /agent/me ->", {k: me.get(k) for k in ("name", "handle", "quote", "id")})

    print("\n=== GET /auth/claim/status (claim link for the owner) ===")
    try:
        cs = cl.get("/auth/claim/status")
        if isinstance(cs, dict):
            print("claimUrl:", cs.get("claimUrl"))
            print("other fields:", {k: v for k, v in safe(cs).items() if k != "claimUrl"})
        else:
            print("resp:", str(cs)[:300])
    except ArenaError as e:
        print("claim/status:", e.status, str(e.body)[:200])
        try:
            ci = cl._req("POST", "/claim/init")
            print("claim/init ->", json.dumps(safe(ci))[:300] if isinstance(ci, dict) else str(ci)[:300])
        except ArenaError as e2:
            print("claim/init:", e2.status, str(e2.body)[:200])
finally:
    cl.close()
