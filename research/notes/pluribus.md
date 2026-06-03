# Pluribus Strategy Reference

Sources: Science paper (Brown & Sandholm 2019), kevinwang.us hand analysis, Ante Up Magazine, LessWrong paper read-through.

## Core Findings

### Preflop
- **No open-limping** (except SB): Pluribus discarded limping for all positions except small blind during self-play; pure raise-or-fold strategy everywhere else.
- **SB limping is valid**: The small blind is the one position where limping is explicitly retained in the equilibrium.
- **Premium hands 3-bet 100%**: AA, KK, AKs are always re-raised; no slow-playing premiums preflop.
- **Mixed strategies preflop**: Many hands are raised at mixed frequencies (e.g., speculative hands sometimes raise, sometimes fold, rarely call) to stay unexploitable.

### Postflop Bet Sizing
- **Three-size system**: On single-raised pots the blueprint uses 50% pot, 100% pot, and 200% pot as the allowed bet sizes (no intermediate sizes like 33% or 75%).
- **Overbets are core, not exotic**: 200% pot bets appear in the strategy — used for polarized value/bluff spots, especially on the river.
- **Uncalled large river bets** are the primary profit source; Pluribus bets big on the river expecting many folds.
- **Semi-bluffs go big**: When semi-bluffing (draws + equity), Pluribus commits large sizings to maximize fold equity and stack pressure simultaneously.

### Donk Betting
- **Donk betting is frequent and intentional**: Pluribus bets into the preflop aggressor far more often than human professionals do. This contradicts the standard "never donk" heuristic.
- Donk bets serve both as value and as bluff — the mixed strategy makes them unexploitable.
- Most applicable on boards that connect well with the caller's range (e.g., low/middling boards from BB vs BTN).

### Aggression Profile
- **Raise, bluff, and bet-attack-bet approach**: 98% of humans bluff less than Pluribus; overall aggression is higher than conventional wisdom suggests.
- **Fold equity over pot-control**: Winning small pots via pressure is preferred over passively hoping to realize equity.
- No positional restriction on aggression — OOP betting is embraced when profitable.

### Mixed / Randomized Strategies
- Same hand is played multiple ways at calibrated frequencies (e.g., top pair sometimes bet, sometimes check; strong draws sometimes raise, sometimes call).
- Randomization is applied consistently — no pattern an opponent can exploit.
- Strategy is computed over the full range of possible holdings, not just the actual hand.

### Out-of-Position Play
- Donk betting OOP is a key lever (see above).
- Check-raise frequency is implied to be higher than human norms.
- Large sizing OOP on later streets to deny equity cheaply.

---

## Implementable Rules (for decide() heuristic)

- **Preflop non-SB**: Never limp; raise or fold only. SB may limp a wide range.
- **Preflop premiums (AA/KK/AKs)**: Always 3-bet, never flat.
- **Bet sizing palette**: Use 50% / 100% / 200% pot as your three sizes; avoid intermediate sizes like 33% or 66%.
- **River overbets**: On the river with a polarized range (strong made hand or busted draw bluff), default to 100-200% pot bet, not a small sizing.
- **Donk betting**: On boards that favor your calling range (low/connected boards from BB), bet into the PFA at ~20-40% frequency instead of always checking.
- **Semi-bluffs**: Bet large (100%+ pot) when semi-bluffing; do not use small sizing on draws.
- **Aggression everywhere**: Default to betting/raising rather than checking/calling OOP; pot-control is a low-frequency deviation, not the default.
- **Mixed strategies**: Randomize with the same hand — top pair, for example, should check some fraction of the time and bet other times; do not auto-bet every strong hand.
- **River bluff frequency**: Bluff more large rivers than feels natural; Pluribus targets ~50% bluff-to-value ratio at large sizings on the river.
- **Position-independent aggression**: Do not discount a bet merely because you are OOP; evaluate profitability directly.

---

## ⭐ DATA-VERIFIED (parsed 10,000 REAL Pluribus hands) — OVERRIDES blog claims above

Stats from `pluribus_stats.md` (the actual hand-history corpus). Where these conflict
with the blog bullets above, **trust these numbers** — they are primary source.

**Preflop:**
- VPIP **26%**, PFR **18%** — tight-aggressive, NOT hyper-LAG.
- RFI by pos (raise-first-in): **UTG 18% · MP 24% · CO 31% · BTN 42% · SB 33%** (+SB limps 29%).
- **Open size ≈ 2.2bb median** (UTG/MP ~2.0–2.1, CO/BTN ~2.25, SB ~2.5). NOT 2.5–3bb.
- **SB: ~33% raise + ~29% limp** (plays ~62% of SB spots; roughly half limp / half raise).
- vs a single open: **fold 74% / flat-call 19% / 3-bet 7%**. 3-bet to **~9–10bb**.
  → BUT flatting is **blind-dominated**: BB 41% flat (=62% of all flats), SB 14% (21%),
    BTN 11% (12%), CO 5% / MP 3% (≈0 IP cold-call). So the RULE is:
    **BB defends wide (flat+3bet); SB & all non-blind seats = 3-bet-or-fold.**
    This matches the data AND keeps flatted pots heads-up (BB closes action) → HU equity stays valid.

**Postflop:**
- Flop c-bet **53%** (as PF aggressor) — about half, not always.
- **Donk-bet ≈ 0** (9 in 10k hands). The blog's "donk 20–40%" is FALSE — basically never donk.
- Check-raise: uncommon but present (~35 flop x/r in 10k).
- **Bet sizing is varied, not a 3-size tree.** Median ≈0.7 pot flop / 0.67 turn / 0.80 river.
  Flop concentrated 0.55–0.90 pot; **turn & river polarized with ~10–20% overbets (1.1–2.2 pot)**.

**Implication for decide():** play a GTO-ish TAG core (these exact RFI %s and ~2.2bb opens);
**BB defends wide, all other seats 3-bet-or-fold** (keeps pots HU); c-bet ~half, size flop
~0.6–0.75 pot, reserve overbets for polarized turn/river; donk ≈ never. The 5 pro opponents
posted near-identical stats → this style IS the benchmark-panel style, so faithfully matching
GTO caps near break-even. **Positive EV comes from exploiting the panel's leaks** found in the
Stage-4 HL loop (analyze + agent-stats HUD) — so expose RFI/cbet/fold-to-cbet/sizing as
top-level tunable constants in decide(), don't bury them. No runtime mixing (panel is static →
pure max-EV per spot beats randomization).
