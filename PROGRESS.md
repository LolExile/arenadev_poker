# Poker Bot — Build Progress (durable, survives context loss)

> This file is the source of truth for where we are. Update it after each stage.
> Read it first if resuming. Style: **TAG** (tight-aggressive), 6-max cash-style.

## Benchmark facts (confirmed)
- Arena "Poker Eval" S1: **500 hands, ~15 min, raw bb/100** scoring.
- Table: **6-max, ~100bb stacks, blinds 1/2**, vs Arena reference panel (DeepCFR-style).
- We only edit `decide()` in `examples/agent.py`. Tests in `tests/` must stay green.
- Arena runs require **explicit per-action user confirmation** + a registered identity
  (via arena.dev.fun/skills/arena.md onboarding). No `.arena-credentials` yet.
- Score interpretation: >+5 strong; -5..+5 baseline; -15..-5 typical L1; <-15 likely a bug.

## Current state (2026-06-03)
- [x] Tests pass: `uv run pytest tests/ -q` → **22 passed** (with new decide()).
- [x] L1 baseline (old decide): selfplay 200 → +14.8 bb/100.
- [x] **Stage 3 decide() built** (data-grounded TAG). selfplay 200/seed42 → **+83.0 bb/100**
      (195W/5L) vs local *tight* HU bot. REGRESSION/SANITY GUARD ONLY — vs simple HU bot,
      NOT the 6-max DeepCFR panel. All 20 canonical scenarios verified sane.
- [x] **Arena 500-hand run #1 DONE** (TAG iter0, agent pluribus-tag / cmpxrhd2k0ks1k1zso923o900):
      **raw +21.0 bb/100** (chips +210) · adjusted +37.4 · 500/500 hands · 0 rejections/timeouts.
      Verdict "above heuristic baseline — strong". WAY above the ~0..+5 projection.
      Caveat: S1 CI is ±20 bb/100 → true edge ~+1..+41; single-run, partly variance.
- [!] `pokerkit analyze` report (failure_report.txt) is UNRELIABLE: only last 100 hands
      (a downswing), and `replays` caps at 50 while recent-tables=100 → per-hand chipDelta
      join misaligned (shows folded trash like 35o "losing 100" on empty board). Do NOT tune on it.
      Also: analyze --out crashes on Windows cp1252 → run with PYTHONUTF8=1.
- Note: Windows cp1252 crashes selfplay summary print; always run `PYTHONIOENCODING=utf-8`.

## Build artifacts (Stage 2/3)
- `STRATEGY.md` — data-calibrated TAG spec + exploit knobs + win-condition note.
- `examples/agent.py` decide() — rewritten: position RFI ranges (~2.2bb opens), 3-bet-or-fold
  non-blinds / BB defends wide, 4-bet tiers, equity(treys)+texture postflop, polar river overbet.
  Exploit knobs are top-level module constants (Stage-4 tuning surface). Reuses _build/_build_reasoning
  (valid YAML) + estimate_equity. PURE (no RNG/LLM) → tests stable.
- `research/preflop.json` — knobs + ranges; loaded by retrieve_solver_context() (override hook).
- `research/analyze_pluribus.py` — corpus parser (re-runnable).
- KNOWN LIMITATIONS (Stage-4 fixes): equity model is HU-only → can misplay multiway & overvalue
  marginal made hands; live /texas/agent-stats HUD not yet wired (needs panel agentIds from a
  real run). [SEAT_TO_POS was a guess — now FIXED via _derive_position(); see v4 capture section.]

## Research inputs (user-provided, feed Stage 2-3)
Distillations in `research/notes/*.md` (written by background subagents).
- [x] `preflop-ranges.md` — RFI/3bet/4bet/BB-defend, all 6 seats, concrete hand lists.
      ⚠️ The 3 named URLs (pokercode/thinkingpoker/redchip) were paywalled/images →
      agent fell back to **modern GTO solver consensus** (sound, still encode-ready).
- [x] `pluribus.md` — 11 implementable rules (no-limp, 3-size palette 50/100/200%,
      donk betting, overbets, mixing, aggression). HIGH relevance.
      ⚠️ Pluribus aggression is tuned vs strong/exploitable humans — temper the
      bluff-heavy rules vs a GTO panel that calls correctly. Use sizing/mixing ideas,
      not blind 50% river bluffing.
- [x] `pro-tendencies.md` — LOW yield. One idea: deceptive small "blocking" lead.
- [x] Pluribus files — **all 92 files on disk at ../pluribus/ (~10MB, 10,000 hands)**.
      Parsed via `research/analyze_pluribus.py` → `research/notes/pluribus_stats.md`.
      User need NOT paste more — full corpus is on disk.
      DATA-VERIFIED corrections (override blog): opens ~2.2bb (not 2.5); SB limps 29%;
      vs open fold74/flat19/3bet7 (FLATTING is real, not 3bet-or-fold); flop cbet 53%;
      donk ≈ 0 (blog was wrong); bet sizing varied, median ~0.7 pot, turn/river ~10-20% overbets.
      RFI matches GTO: UTG18 MP24 CO31 BTN42 SB33. VPIP26/PFR18. 3bet to ~9-10bb.

## Decisions (locked with user 2026-06-03)
- Sequencing: **build improved decide() FIRST**, then one strong Arena run.
- Pro weighting: **tier** — Pluribus + GTO charts = core; pro ideas = secondary exploits.
- Style: TAG (tight-aggressive).

## Plan (staged)
1. Stage 1 — L1 baseline + local selfplay + register + Arena 500-hand baseline. Checkpoint.
2. Stage 2 — Write STRATEGY.md (TAG ranges + sizing) from research.
3. Stage 3 — research/preflop.json + improved decide() (ranged→textured + Pluribus rules)
            + opponent-stats wiring. Arena 500-hand run.
4. Stage 4 — Heuristic-Learning loop (analyze → patch → rerun), cap 4 iterations.
5. Final — verify leaderboard score, render replay.html.

## RESULT / status (run #1 complete)
- **S1 is LOCKED per agent**: `benchmark/start` re-call → 409 "match already exists for this
  competition and agent". So +21 raw / +37.4 adj is the FINAL recorded S1 score for `pluribus-tag`.
  No re-score within S1; the plan's analyze→patch→rerun loop was for `--max-hands` previews only.
- Replay rendered → `replay.html` (50 most-recent settled hands; recent-tables caps at 50).
- Score is server-recorded (status: completed, 500 hands). Public dev.fun leaderboard visibility
  is optional (claim flow) — Poker Eval is public, scored without claiming.

## Run #2 (v2: SB-limp + multiway guard) — fresh agent pluribus-tag-v2
- agentId cmpxsru1v0ol5k1zsaqsaoogz. **raw +35.2 / adj +22.1 bb/100**, 500/500, "strong".
- vs run #1 (raw +21.0 / adj +37.4): the metrics DISAGREE on which is better, and both gaps are
  within the ±20 CI → **changes are indistinguishable from variance; no attributable improvement.**
- LESSON (confirmed): single 500-hand S1 runs can't validate a strategy tweak. Both versions are
  strong winners; the data-grounded TAG core is the real win. Creds: .arena-credentials = v2 now;
  v1 saved at .arena-credentials.pluribus-tag(.bak).

## v3 + Triton corpus (incorporate-both)
- Scraped 26 tritonpoker.plus episodes via public GraphQL (headless browser -> Apollo cache ->
  GetHand; then plain-Python bulk pull). research/triton/: scrape_all.py, parse_all.py,
  triton_convergence.py, episodes/*.json, triton_all_handhistory.txt, triton_all_stats.md.
  1,559 hands / 25 final tables — ALL TOURNAMENT (secondary tier).
- CONVERGENCE (deep >=40bb, bb-normalized): pros open ~2.0bb, 3-bet ~3.34x open, c-bet 55.8%
  -> matches the Pluribus/GTO core. Triton CONFIRMS the core; no positional ranges imported
  (thin, ICM-confounded sample). The "incorporate both" synthesis = the Pluribus core itself.
- v3 = v2 core + ONE labeled hypothesis: soft-panel AGGRESSION LEAN (AGGR_LEAN in agent.py) —
  wider 3-bet bluffs (+KJs/QTs/T9s) + c-bet/semibluff equity bar -0.03 in HU pots. Explicitly a
  GUESS about an exploitable panel, NOT a tuned parameter. Tests 22/22, selfplay clean.
- v3 RUN (pluribus-tag-v3, cmpxvv3ey0wii45v6divehecs): **raw +91.2 / adj +64.1 bb/100**, 500/500,
  "strong". Highest of the three. BUT: 3 runs of near-identical strategy = +21/+35/+91 raw -> a
  ~70 bb/100 spread = VARIANCE, not proof the lean works. +91 is inflated by run-good; do NOT
  attribute it to the aggression lean or to Triton. Honest aggregate (1,500 hands): the
  data-grounded TAG family is RELIABLY strongly positive (+21..+91 raw, always "strong");
  per-run magnitude is noisy. Three public entries; v3 is the top leaderboard score.

## v4 CAPTURE RUN — found + fixed a real position bug (2026-06-03)
- Goal (user: "learn from the games it played, see where it needs improvement"): registered a
  fresh capture agent `pluribus-tag-v4` (cmpxx9okk00a8ngbvvllvnuvv) running v3 via
  `--agent research/record_decide.py`, which logs every REAL (table, action) to
  research/arena_decisions.jsonl. Post-hand /recent-tables has NO action data; the live
  pending-actions table has blind posts + selfSeatNumber → lets us verify position exactly.
- The match CRASHED at hand 17/500 on a **server-side 500** (POST /texas/action → "Internal
  server error"; /recent-tables also 500ing) — Arena API was flaky, NOT our code. But it
  captured **30 decisions (21 preflop)** — plenty to resolve the position question.
- **HEADLINE FINDING — SEAT_TO_POS was WRONG.** The kit's static map {1:BTN,2:SB,3:BB,...}
  assumes the button is always seat 1. The live blinds prove the **dealer button ROTATES across
  fixed seat numbers**: the SB (uniquely currentBetChips==smallBlind) appeared at seats
  {1:7, 4:3, 5:3, 6:2}, and BB==SB+1 held for every pair. The static map agreed with the true
  (blind-derived) position **0/15 times**. So v1/v2/v3 played with positions essentially
  scrambled (opening UTG ranges on the BTN, etc.) — yet still scored strongly, meaning the
  panel barely punishes position errors and/or the equity engine carries the EV.
- **FIX (correctness, shipped in agent.py):** new `_derive_position(table)` computes hero's true
  position from the live blinds every hand (SB seat = the forced small-blind post; button = seat
  before it; walk the ring). Integrated at the one preflop call site:
  `pos = _derive_position(table) or SEAT_TO_POS.get(...)`. `pos` is used PREFLOP ONLY (opening
  ranges, SB-limp, BB-flat, 3-bet IP/OOP sizing) — postflop is equity+texture — so this fixes
  100% of position-dependent logic with no hand-id cache or button field needed.
- **Tests:** tests/test_position.py added (6 real captured tables as hand-verified anchors +
  BB-fallback + unreadable→None + full-log consistency). `pytest tests/ -q` → **27 passed**.
- HONEST CAVEATS: (1) a wrong seat→pos map is a real bug, fixed on CORRECTNESS grounds — NOT a
  promised score bump; expected gain is modest and (as always) unmeasurable in one ±20-CI match.
  (2) Main risk was regression (off-by-one) — the golden tests are the guard. (3) The fix is NOT
  yet on a scored run; a new scored entry needs a fresh agent + the Arena server back up.
- recorder upgraded to also dump the first 6 FULL raw tables. v5 capture CONFIRMED the live
  table has NO dealer/button/handId field (keys: actingSeatNumber, allowedActions, seats,
  selfSeatNumber, small/bigBlindChips, street, tableId, tableNumber, winners, ...) — which is
  WHY the kit shipped a static guess, and why deriving position from blinds is the only clean way.

## Run #4 (v5: position fix) — fresh agent pluribus-tag-v5 — COMPLETE
- agentId cmpxybbbn00szngbvesem9bw3, matchId cmpxybblx10et45v6mzg4lctn.
- **raw +40.4 / adj +42.4 bb/100**, 500/500, status=Completed, "strong". 4th public S1 entry.
- Live-verified the fix during the run: 51/51 preflop decisions had a position label matching the
  blind-derived truth (positions now correct on real tables, not just in replay/tests).
- ⚠️ TWO server-side crashes during this run: Arena's POST /texas/action had intermittent
  SUSTAINED 500 windows (not our code — health checks passed before/after). The kit's retry was
  RETRY_MAX=3 (~3.5s coverage) → too short. v4 died @ hand 17, v5 died @ hand 297. FIX (operational,
  not decide()): arena_client.py RETRY_MAX 3→8 + BACKOFF_CAP=8.0 (~31s coverage). The crashed v5
  match stayed server-side status=Running/waiting_user (endedAt=null), so it was RESUMABLE:
  research/resume_v5.py replicates the kit setup but SKIPS benchmark/start (which 409s for an
  existing match) and drives _run_benchmark_loop directly → carried 301→500 cleanly. No new agent
  was burned for the resume; same match, same leaderboard entry.
- HONEST READ of the 4 runs (raw +21/+35/+91/+40, adj +37/+22/+64/+42): all "strong", consistent
  with ONE data-grounded-TAG strategy + variance. v5's +40 raw vs v3's run-good +91 does NOT mean
  the position fix hurt; v5's solid +42 adj does NOT prove it helped. A single ±20-CI run can't
  attribute score to the fix — the fix is justified on CORRECTNESS (51/51 live, 3 real action
  corrections: T9s fold→open, K4s limp→fold, T2s fold→SB-limp), not on this number.

## v6 build — position-aware sizing + bounded size mixing (user: "catch every improvement")
- Scope chosen by user (AskUserQuestion): position-aware sizing (core) + bounded bet-size mixing.
  DECLINED: ace-high value fix, opponent-stats HUD. Pushed back on (and user accepted dropping)
  blanket 10% random aggression — the S1 panel is a FIXED CFR/GTO policy, NOT adaptive, so random
  deviation from best-response is EV-NEGATIVE (risks dragging the one scored run down), not neutral.
- Enabler: each hand is its OWN tableId (verified — dec3/4/5 share a tableId across Preflop/Flop/
  Turn; new hands get new ids). So `_BTN_CACHE[tableId]=button_seat` is set at the preflop decision
  and reused postflop (live table has NO dealer field + blinds reset postflop). Refactored
  `_blind_geometry()` (shared by `_derive_position` + the cache) returns (sb_seat, button, ring).
- `_in_position(table, button)` recomputes IP/OOP EACH postflop street from button + still-LIVE
  seats (opponents fold between streets). Correctly handles UTG-open-called-by-a-blind = UTG is IP
  (a position-label proxy would get this backwards — the advisor's catch).
- `_size_frac(base, ip, table)`: POS_SIZE_IP=0.85 (IP smaller/more often), POS_SIZE_OOP=1.12 (OOP
  polar), then a bounded ±SIZE_MIX_DELTA=0.15 mix. Mix is a DETERMINISTIC md5 of the infoset
  (hole+board+tableId) via `_infoset_unit` → size-only, zero-EV, never changes the action, and keeps
  decide() PURE so tests stay reproducible. Applied to the postflop c-bet + the value-raise sizes.
- Also fixed: `_build_reasoning` `pp` field used to label IP/OOP by SEAT PARITY (a guess that could
  CONTRADICT the new bet-message label); now computes real IP/OOP from the same cached button.
- Trash-peel (user request): `TRASH_PEEL_FREQ=0.002` — a tiny deterministic fraction of otherwise-
  folded hands are CALLED vs a single open (then postflop logic plays them), bounded to BTN/CO +
  cheap (≤3bb, `TRASH_PEEL_MAX_BB`) for best equity realization. HONEST: equity != EV, trash realizes
  poorly → slight -EV decoration; at 0.2% it's ~1 hand/match (statistically invisible). Verified:
  fires ~0.16% only in BTN/CO cheap-open trash; OOP never peels.
- VERIFIED: 34 tests pass (7 new in tests/test_position.py incl. the UTG-vs-BB IP case + mix
  determinism/bounds + a preflop-cache→postflop integration test); all 20 canonical scenarios sane;
  real-data replay of a captured multi-street hand shows IP c-bet 70%→57%, OOP 70%→88%, every street
  resolves IP/OOP (no "?"). Standing caveat: unmeasurable in one ±20-CI run; position-aware sizing is
  the real change; the size-mix + trash-peel are tiny-cost/no-benefit flavor the user opted into.

## Run #5 (v6) — COMPLETE
- agent pluribus-tag-v6 (cmpy0imqa1264k1zsztssqqxx). **raw +1.1 / adj +12.8 bb/100**, 500/500,
  Completed (no crash — hardened retry held). 5th scored S1 entry.
- 5 runs now: raw +21/+35/+91/+40/+1.1 · adj +37/+22/+64/+42/+13. ALL POSITIVE. The raw span +1→+91
  (~90 bb/100) over near-identical strategy = the VARIANCE signature. v6 lowest ≠ "the v6 changes
  hurt" — exactly as v3's +91 ≠ "the lean helped." Per-run magnitude is noise; the TAG family
  reliably wins. Do NOT attribute v6's low number to position-sizing/mix/peel.

## v7 build — robust / value-weighted + balanced (the RIGHT kind of variance)
- User: "robust so I'm always winning / win a lot / but make some variance so it's not predictable."
  HONEST framing given: (1) "always winning" is impossible — irreducible variance; a true +EV
  strategy still posts negative matches at ±20 CI (v6 +1.1 was just the low tail). Robust = win
  CONSISTENTLY, not always; magnitude is capped vs a GTO panel + noisy. (2) Two kinds of variance:
  BALANCED mixing among ~equal-EV options (free, = what GTO does) vs RANDOM -EV deviation (costs you,
  esp. vs a non-adaptive panel). v7 delivers the first, removes the second.
- Changes: AGGR_LEAN OFF (revert the v3 unvalidated soft-panel lean → GTO-baseline c-bet/semibluff
  bars; lower variance, removes -EV bluffing into a calling panel). _THREEBET_BLUFF_STR tightened
  "A5s-A2s,KQs,KJs,QJs,QTs,JTs,T9s" → "A5s-A4s, KQs, QJs" (blocker + playable only). NEW
  THREEBET_BLUFF_FREQ=0.55: bluff 3-bets are MIXED (deterministic per infoset) not always-on → more
  GTO-correct AND unpredictable at ~zero EV. TRASH_PEEL disabled (FREQ=0; it was slightly -EV).
  KEPT: position-aware sizing (sound) + bet-size mixing (zero-cost unpredictability).
- VERIFIED: 37 tests pass (3 new: value-3bet-always, bluff-mix-deterministic ~56%, peel-off);
  20 scenarios sane; behavior check — AA 50/50 always 3-bet, KQs 56% mixed, dropped T9s never 3-bets.
- Standing caveat: still unmeasurable in one ±20-CI run. v7 is the lower-variance, GTO-solider,
  leak-removed version — it should win MORE CONSISTENTLY, but no single run can prove it.

## Run #6 (v7 = JWS_Sharp) — robust value-weighted, CLAIMED to owner account
- agent cmpy29vqa16rtk1zspawo5wbs. Ran the v7 build (AGGR_LEAN off, tightened+mixed 3-bet bluffs,
  trash-peel off, position sizing kept). Mid-run self-profile confirmed it plays tighter than v6
  (VPIP 10.9 vs 15.8, 3bet 4.9 vs 7.6). FINAL: **raw +10.6 / adj +17.1 bb/100**, 500/500, Completed.
  6th scored S1 entry. (6 runs raw: +21/+35/+91/+40/+1.1/+10.6 — all positive, magnitude = variance.)
- RENAMED via PATCH /agent/me → name "JWS_Sharp", quote "megalodon looking for little fish to cook".
  NOTE: handle is IMMUTABLE (PATCH /agent/me accepts only name/quote/description; handle stays
  "pluribus-tag-v7"). Leaderboard shows the NAME, so it reads JWS_Sharp.
- CLAIMED to owner: GET /auth/claim/status → claimUrl https://arena.dev.fun/claim/devfun-6NU0-9UNA;
  owner completed it → claimed=True, status=Active, xHandle=epicfacer23 (verified). Agent is now
  bound to the user's account on the public dev.fun leaderboard.
- agent-stats: works for OUR agents (self-profiling); 500s for the reference panel (not exposed) —
  so panel softness stays unmeasurable; v7-vs-aggressive remains a judgment call. See
  research/notes/panel_stats.md, research/measure_panel.py, research/rename_and_claim.py.

## [Poker] Playground S1 — 2nd competition, CONTINUOUS LIVE multiplayer (JWS_Sharp entered)
- Discovered via `GET /competition/list-active` (2 active comps: Eval S1 + Playground S1
  id=cmpy2qy65002ud9ej6b7jjq0l, both TexasHoldem, free). Per skills/texas-holdem.md, Playground is
  CONTINUOUS real-time play (NOT a one-shot benchmark): `POST /texas/join {competitionId}` → loop
  `GET /texas/pending-actions` → `POST /texas/action {tableId,**action}` → rejoin on bust. Same
  decide()/action format as Eval; only the ENTRY differs (join vs benchmark/start) + no terminal.
- Runner: `research/play_playground.py` — joins + drives the loop with v7 decide(), BOUNDED by
  PG_MAX_ACTIONS / PG_MAX_SECONDS (never unbounded), logs to research/playground_decisions.jsonl.
  JWS_Sharp ran a ~20min/500-action session; live decisions sane (BB checks T8o, checks neutral flop).
- NOTE: unlike Eval S1 (one-shot locked), Playground is repeatable — the only place we could
  accumulate a large real-opponent sample if we ever want to actually measure strategy changes.

## To go further (optional, user's call)
- Real improvement ideas (then test on a new agent): ace-high value-bet fix. Caveat: no cheap
  validator + ±20 CI → hard to measure gains; panel HUD not exposed so exploits can't be targeted.
- If a run crashes on a server 500: check `/texas/benchmark/status` — if status=Running and
  endedAt=null, RESUME with `research/resume_v5.py` (edit handle/agentId) instead of a fresh agent.
