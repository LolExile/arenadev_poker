"""Enter [Poker] Playground S1 (continuous live multiplayer) with JWS_Sharp and play a
BOUNDED session with the v7 decide(). Flow per skills/texas-holdem.md: POST /texas/join
{competitionId} -> loop GET /texas/pending-actions -> POST /texas/action {tableId,**action}
-> rejoin on bust. Bounded by PG_MAX_ACTIONS + PG_MAX_SECONDS so it never runs unbounded.
Logs every decision to research/playground_decisions.jsonl."""
import json, os, sys, time
sys.path.insert(0, "examples")
import agent as A
import arena_client as ac
ac.RETRY_MAX = 4
from arena_client import ArenaClient, ArenaError

creds = json.load(open(".arena-credentials", encoding="utf-8"))
cl = ArenaClient("https://arena.dev.fun/api/arena", api_key=creds.get("apiKey"), timeout=30.0)
COMP = os.environ.get("PG_COMP", "cmpy2qy65002ud9ej6b7jjq0l")  # [Poker] Playground S1
MAX_ACTIONS = int(os.environ.get("PG_MAX_ACTIONS", "200"))
MAX_SECONDS = int(os.environ.get("PG_MAX_SECONDS", "600"))
LOG = "research/playground_decisions.jsonl"


def join():
    try:
        r = cl.post("/texas/join", {"competitionId": COMP})
        print(f"[pg] join -> {json.dumps(r)[:200] if isinstance(r,(dict,list)) else str(r)[:200]}")
        return True
    except ArenaError as e:
        print(f"[pg] join failed: {e.status} {str(e.body)[:160]}")
        return False


def play():
    if not join():
        return
    t0 = time.time()
    acted = idle = 0
    while acted < MAX_ACTIONS and (time.time() - t0) < MAX_SECONDS:
        try:
            pending = cl.get(f"/texas/pending-actions?competitionId={COMP}")
        except ArenaError as e:
            print(f"[pg] pending err {e.status}"); time.sleep(2); continue
        tables = (pending or {}).get("tables") or []
        if not tables:
            idle += 1
            if idle % 12 == 0:        # ~12s idle → maybe busted, try a rejoin
                join()
            time.sleep(1)
            continue
        idle = 0
        for t in tables:
            tid = t.get("tableId")
            if not tid:
                continue
            dms = t.get("actionDeadlineAt") or 0
            ds = max(0.0, (dms / 1000.0) - time.time()) if dms else 10.0
            try:
                ctx = A.retrieve_solver_context(t)
                action = A.decide(t, deadline_s=ds, research_context=ctx)
            except Exception as ex:  # never crash the session on one decision
                action = {"action": "fold", "message": f"decide err {ex}",
                          "reasoning": A._FALLBACK_REASONING}
            action = A._normalize_action_name(action)
            payload = {"tableId": tid, **action}
            try:
                cl.post("/texas/action", payload)
                acted += 1
                try:
                    with open(LOG, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"street": t.get("street"), "a": action}) + "\n")
                except Exception:
                    pass
                if acted % 10 == 0 or acted <= 5:
                    print(f"[pg] act {acted}/{MAX_ACTIONS}: {action.get('action')} "
                          f"{action.get('amount','')} | {str(action.get('message',''))[:48]}")
            except ArenaError as e:
                print(f"[pg] action err {e.status} {str(e.body)[:100]}")
                time.sleep(0.5)
    print(f"[pg] session done: {acted} actions in {int(time.time()-t0)}s")


try:
    play()
finally:
    cl.close()
