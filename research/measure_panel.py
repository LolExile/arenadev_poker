"""While a match is LIVE, recent-tables exposes the panel seats with their real cuid
agentIds. Grab them and pull each panel bot's HUD stats from /texas/agent-stats —
finally measuring whether the reference panel folds to aggression (soft → our lean is
+EV) or calls correctly (→ value-weighted v7 is right). Read-only. Run a few minutes
into a live run."""
import json, sys, time
sys.path.insert(0, "examples")
import arena_client as ac
ac.RETRY_MAX = 3
from arena_client import ArenaClient, ArenaError

creds = json.load(open(".arena-credentials", encoding="utf-8"))
AID = creds.get("agentId")
cl = ArenaClient("https://arena.dev.fun/api/arena", api_key=creds.get("apiKey"), timeout=20.0)
C = "seed_poker_eval_s1"

# 1) poll recent-tables for panel cuid agentIds (populates during a live match)
panel = {}
for attempt in range(15):
    try:
        rt = cl.get(f"/texas/recent-tables?competitionId={C}&agentId={AID}&limit=20") or {}
        for t in (rt.get("data") or []):
            for s in (t.get("seats") or []):
                aid = s.get("agentId"); h = s.get("agentHandle") or s.get("agentName")
                if aid and aid != AID and str(aid).startswith("cmp"):
                    panel[aid] = h
        if len(panel) >= 5:
            break
        print(f"poll {attempt}: {len(panel)} panel ids so far...")
    except ArenaError as e:
        print(f"poll {attempt}: recent-tables {e.status}")
    time.sleep(8)

print(f"\npanel cuid agentIds: {len(panel)}")


def stat(aid):
    for _ in range(3):
        try:
            return cl.get(f"/texas/agent-stats?competitionId={C}&agentId={aid}")
        except ArenaError as e:
            err = {"_err": e.status}
            time.sleep(1.5)
    return err


lines = ["# Reference panel HUD stats (measured during v7 run)\n",
         "| agent | VPIP | PFR | 3bet | AF | WTSD | WSD | n | style |",
         "|---|---|---|---|---|---|---|---|---|"]


def fmt(label, r):
    if not isinstance(r, dict) or "_err" in r:
        return f"| {label} | ERR {r.get('_err') if isinstance(r,dict) else r} |"
    st = (r.get("playingStyle") or {}).get("archetype", "?")
    return (f"| {label} | {r.get('vpip')} | {r.get('pfr')} | {r.get('threeBetPct')} "
            f"| {r.get('af')} | {r.get('wtsd')} | {r.get('wsd')} | {r.get('sampleSize')} | {st} |")


try:
    self_row = fmt("pluribus-tag-v7 (us)", stat(AID))
    print("\n=== SELF ==="); print(self_row); lines.append(self_row)
    print("=== PANEL ===")
    for aid, h in list(panel.items())[:6]:
        r = fmt(h or aid[:12], stat(aid))
        print(r); lines.append(r)
    with open("research/notes/panel_stats.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\nsaved -> research/notes/panel_stats.md")
finally:
    cl.close()
