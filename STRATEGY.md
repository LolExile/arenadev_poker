# My Poker Strategy — data-grounded TAG (6-max, 100bb, vs GTO panel)

> Built from: real Pluribus 10k-hand corpus (`research/notes/pluribus_stats.md`),
> GTO preflop consensus (`research/notes/preflop-ranges.md`), and cash-transferable
> pro ideas (`research/notes/pro-tendencies.md`). Style: **tight-aggressive, GTO core**.

## Win condition (read this first)
The Arena panel is GTO-style (DeepCFR). Faithful GTO play is **unexploitable but caps
near break-even** — it doesn't punish the panel's mistakes. So:
1. **Core = solid GTO-grounded TAG** (this doc) → target the upper baseline (~0 to +5 bb/100).
2. **Edge = exploits** found in the Stage-4 HL loop (analyze failures + `/texas/agent-stats`
   HUD on the panel). All exploitable parameters live as **top-level constants in `decide()`**
   (RFI width, c-bet freq, fold-to-bet threshold, sizing fractions) so HL can tune them.
3. **No runtime mixing** — the panel is a fixed policy over 500 hands, so pure max-EV per spot
   beats randomization.

Data anchors (real Pluribus): VPIP 26 / PFR 18; opens **~2.2bb**; RFI UTG18 MP24 CO31 BTN42
SB33; vs open fold74/flat19/3bet7 (flats are **blind-dominated**); flop c-bet 53%; donk ≈ 0;
flop bet ~0.7 pot median; turn/river polarized w/ ~10-20% overbets.

---

## Starting Hand Ranges (RFI = raise-first-in; open to ~2.2bb, SB 2.5bb)

**UTG (~18%):** 22+, ATs+, KTs+, QTs+, JTs, T9s, 98s, 87s, 76s, AJo+, KQo

**MP/HJ (~22%):** 22+, A9s+, A5s-A2s, KTs+, QTs+, J9s+, T9s, 98s, 87s, 76s, 65s, AJo+, KQo, KJo

**CO (~30%):** 22+, A2s+, K9s+, Q9s+, J9s+, T8s+, 97s+, 86s+, 76s, 65s, 54s, ATo+, KJo+, QJo

**BTN (~44%):** 22+, A2s+, K2s+, Q5s+, J7s+, T7s+, 96s+, 86s+, 75s+, 65s, 54s, 43s,
A2o+, K9o+, Q9o+, J9o+, T9o, 98o

**SB (~36%, raise-or-fold v1):** 22+, A2s+, K6s+, Q8s+, J8s+, T8s+, 97s+, 87s, 76s, 65s,
ATo+, KTo+, QJo. *(Pluribus also limps ~29% from SB — deferred to Stage-4 knob `SB_LIMP`.)*

**BB:** defend wide vs steals (closes action, gets a price). 3-bet a polarized range; flat the rest.

### vs a single open (NON-BB seats = **3-bet-or-fold**, keeps pots heads-up)
- **3-bet value:** QQ+, AKs, AKo (add JJ/TT, AQs vs CO/BTN/SB opens).
- **3-bet bluff:** A5s–A2s (wheel blockers); add KQs/QJs/A4o-A5o vs late opens.
- **Size:** ~3.3× open in position, ~4× out of position (≈9–10bb over a 2.2bb open).
- Everything else **folds** (no IP cold-calling — protects the heads-up equity model).

### BB defending vs a single open
- **3-bet (polarized):** QQ+/AKs/AKo for value; A5s-A3s + suited-connector bluffs.
- **Flat (wide):** pairs 22-JJ, suited aces, suited broadways, suited connectors, K/Q/J-Tx,
  better offsuit broadways vs late opens. Defend ~40% vs UTG up to ~55% vs BTN.

### vs a 3-bet (we opened)
- **4-bet:** KK+, AKs (value) + A5s as occasional bluff.
- **Call:** QQ-TT, AQs, AKo when in position; fold offsuit/marginal OOP.
- Else fold.

---

## Postflop Philosophy (equity = treys Monte Carlo; texture-aware)
**Top pair+ / overpair:** value bet ~0.6-0.75 pot; thinner on dry boards.
**Dry boards (K72r):** c-bet wide & small (~0.4-0.5 pot) — range advantage.
**Wet boards (JT9ss):** bet made hands + strong draws ~0.66-0.75 pot; check marginal, protect range.
**As preflop aggressor:** c-bet ~50-55% (knob `CBET_FREQ`); favor betting IP, check back marginal OOP.
**Not the aggressor & first to act:** **check** (donk ≈ never).
**Facing a bet:** continue when equity ≥ pot-odds + buffer; fold air; raise strong made hands/combo draws.
**Turn/river:** polarize — value-bet strong, give up air; reserve **overbets (1.2-1.6 pot)** for
the nutted/clear-air river spots only (knob `OVERBET`), low frequency.
**Pot control:** medium-strength hands (2nd pair, weak top pair) check/call rather than bloat.

---

## Aggression Style
- Bluff frequency: **medium** (balanced, not Pluribus-blog "bluff everything").
- 3-bet range: **balanced** (value + wheel-ace bluffs), ~7% overall.
- C-bet: **selective, texture-driven**, ~50-55%.

## Bet Sizing Rules
| Situation            | Sizing              |
|----------------------|---------------------|
| Preflop open         | 2.2× BB (SB 2.5×)   |
| Preflop 3-bet        | 3.3× open IP / 4× OOP |
| Dry flop c-bet       | 40-50% pot          |
| Wet flop c-bet       | 66-75% pot          |
| Turn barrel          | 60-75% pot          |
| River value          | 66-80% pot          |
| River polar (rare)   | 120-160% pot (overbet) |

## Adaptation to Opponents (Stage-4 HL loop)
Pull `/texas/agent-stats?agentId=...` for each panel bot; tune knobs:
- Folds to c-bet > ~55% → raise `CBET_FREQ`, bet more dry boards.
- Calls too wide (low fold) → bet thinner value, drop bluffs, size up value.
- Very tight (VPIP < ~20) → fold more to their raises, steal wider vs them.

## What I Want to Fix (seed for Stage-4 analyze)
- Confirm live `SEAT_TO_POS` actually matches Arena's button (kit mapping is a guess).
- Validate c-bet/fold thresholds against real panel fold-to-cbet.
- Decide whether to enable `SB_LIMP` and BTN-flat-vs-early-open once HU integrity is verified.
