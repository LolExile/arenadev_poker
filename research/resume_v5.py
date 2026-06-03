"""Resume v5's in-progress S1 match after the Python process crashed on a server
500 (the server-side match is still status=Running/waiting_user). The kit's normal
entrypoint calls benchmark/start, which 409s for an existing match — so we replicate
its setup (creds + introspection + terminal phases) but SKIP start and drive
_run_benchmark_loop directly against the live match. Hardened retry (RETRY_MAX=8) now
absorbs transient 500 bursts. decide_fn = the recording wrapper over the fixed decide()."""
import argparse
import json
import os
import sys

sys.path.insert(0, "examples")
sys.path.insert(0, "research")
import agent as A
from arena_client import (ArenaClient, fetch_introspection, assert_endpoints,
                          resolve_terminal_phases, DEFAULT_BASE)
import record_decide  # logs every decision + delegates to the position-fixed decide()

BASE = os.environ.get("ARENA_API_BASE", DEFAULT_BASE)
COMP = "seed_poker_eval_s1"
creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
client = ArenaClient(BASE, api_key=creds.get("apiKey"))
try:
    schema = fetch_introspection(client)
    assert_endpoints(schema)
    tp, ts = resolve_terminal_phases(schema)
    st = client.get(f"/texas/benchmark/status?competitionId={COMP}&agentId={AID}")
    m = (st or {}).get("match") or {}
    print(f"[resume] agent={AID} status={m.get('status')} phase={m.get('phase')} "
          f"completed={m.get('completedHands')}/{m.get('targetHands')} "
          f"adj={m.get('adjustedBbPer100')}")
    if m.get("phase") in tp or m.get("status") in ts:
        print("[resume] match already terminal — nothing to resume; final above.")
        sys.exit(0)
    args = argparse.Namespace(max_hands=None)
    rc = A._run_benchmark_loop(
        client=client, args=args, competition_id=COMP,
        decide_fn=record_decide.decide, retrieve_fn=A.retrieve_solver_context,
        terminal_phases=tp, terminal_statuses=ts, label="-resume")
    sys.exit(rc)
finally:
    client.close()
