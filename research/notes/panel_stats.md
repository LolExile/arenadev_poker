# Panel HUD measurement — DEAD END (panel stats not exposed)

Goal: measure whether the reference panel folds to aggression (soft → our v3
aggression lean is +EV) or calls correctly (→ v7 value-weighting is right).

## Finding: `/texas/agent-stats` works for OUR agents but **500s for the reference panel**
- `/texas/agent-stats?competitionId=seed_poker_eval_s1&agentId=<id>` returns real HUD
  stats (vpip, pfr, threeBetPct, af, bluffPct, wtsd, wsd, sampleSize, playingStyle) —
  but ONLY for registered user agents (ours).
- The panel seats' agentId IS the handle-form `devfun_arena_poker_bot_1..5`; querying
  agent-stats for those returns **HTTP 500** (with retries on, they hang ~31s each).
- recent-tables doesn't surface cuid IDs for the panel either. Three angles tried
  (handle-IDs, recent-tables, live benchmark/status table seats) — all confirm the
  reference bots are NOT queryable. So panel softness is **unmeasurable via this API**.
- CONSEQUENCE: v7 (lean off) vs aggressive (lean on) stays a JUDGMENT CALL. The honest
  read of our own scores (+13..+64 adjusted = exploitation-level) weakly suggests a soft
  panel, but it can't be confirmed.

## Useful byproduct — we CAN self-profile any of our agents
| agent | VPIP | PFR | 3bet | AF | WSD | n | style |
|---|---|---|---|---|---|---|---|
| pluribus-tag-v6 (lean ON)  | 0.158 | 0.130 | 0.076 | 8.2 | 0.581 | 488 | tag |
| pluribus-tag-v7 (lean OFF) | 0.109 | 0.075 | 0.049 | 6.0 | 0.615 | 171* | tag |
*v7 sampled mid-run. CONFIRMS the v7 changes are live: tighter VPIP/PFR and ~35% lower
3-bet% than v6 — exactly the value-weighted, lower-variance profile we built.
