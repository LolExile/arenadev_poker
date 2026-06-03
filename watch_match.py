"""Live match watcher. Polls /texas/benchmark/status and prints progress + bb/100
until the match is terminal. Read-only — safe to run alongside a live `pokerkit run`.

Usage (from repo root):
    uv run watch_match.py
    uv run watch_match.py --interval 8 --competition seed_poker_eval_s1
"""
import argparse, json, os, pathlib, sys, time

sys.path.insert(0, "examples")
from arena_client import ArenaClient  # noqa: E402

BASE = os.environ.get("ARENA_API_BASE") or "https://arena.dev.fun/api/arena"
TERMINAL = {"completed", "cancelled", "failed"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--competition", default="seed_poker_eval_s1")
    ap.add_argument("--interval", type=float, default=10.0)
    args = ap.parse_args()

    creds_path = pathlib.Path(".arena-credentials")
    if not creds_path.exists():
        print("no .arena-credentials found — start a match first (pokerkit run).")
        return 1
    api_key = json.loads(creds_path.read_text()).get("apiKey")
    cl = ArenaClient(BASE, api_key=api_key)
    print(f"watching {args.competition} on {BASE}  (Ctrl-C to stop)\n")
    try:
        while True:
            try:
                s = cl.get(f"/texas/benchmark/status?competitionId={args.competition}")
            except Exception as e:  # noqa: BLE001
                print(f"status error: {e}"); time.sleep(args.interval); continue
            m = (s or {}).get("match") or {}
            phase = m.get("phase"); status = m.get("status")
            done, tgt = m.get("completedHands"), m.get("targetHands")
            raw = m.get("rawBbPer100"); adj = m.get("adjustedBbPer100")
            raw_s = f"{raw:+.1f}" if isinstance(raw, (int, float)) else "n/a"
            adj_s = f"{adj:+.1f}" if isinstance(adj, (int, float)) else "n/a"
            ts = time.strftime("%H:%M:%S")
            print(f"[{ts}] {phase}/{status}  hands {done}/{tgt}  "
                  f"raw {raw_s} bb/100  adj {adj_s}  chips {m.get('rawChipDelta')}")
            if phase in TERMINAL or status in {"Completed", "Cancelled", "Failed"}:
                print(f"\nMATCH TERMINAL — final raw {raw_s} bb/100 "
                      f"(chips {m.get('rawChipDelta')}, {done} hands)")
                return 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nstopped watching (match keeps running).")
        return 0
    finally:
        cl.close()


if __name__ == "__main__":
    sys.exit(main())
