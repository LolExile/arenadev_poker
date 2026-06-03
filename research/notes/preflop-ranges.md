# 6-Max NLHE Preflop Ranges Reference (100bb, 1/2 blinds)

## Provenance

All three originally requested sources were unusable:
- **pokercode.com/blog/poker-ranges** — conceptual article only; specific ranges behind paid membership.
- **thinkingpoker.net/articles/range-thinking/** — range-theory concepts only; no position charts.
- **redchippoker.com/preflop-poker-charts/** — charts exist but are SVG/image files; directs to a paid app.

Additional web fetches (Upswing, GTO Wizard blog, PokerNews, 888poker) returned 404s or paywalled/image-only content.

**These ranges are compiled from the modern GTO consensus** (solver output as widely published in the poker training community, circa 2023-2025, 100bb 6-max NL). Mark any hand near a positional boundary as "±1 combo, verify in solver" before encoding.

---

## Seat Map (6-max = 6 seats)

| Seat | Label used here | ~VPIP/RFI% |
|------|----------------|-------------|
| 1    | UTG            | ~15-17%     |
| 2    | MP (= HJ)      | ~18-21%     |
| 3    | CO             | ~25-28%     |
| 4    | BTN            | ~42-50%     |
| 5    | SB             | ~35-45% RFI (raise-or-fold vs unopened) |
| 6    | BB             | defend wide |

> In true 6-max there is no separate HJ; MP **is** HJ. Treat MP/HJ as one row throughout.

---

## 1. RFI (Open-Raise First-In) Ranges

**Recommended open size:** 2.5bb from UTG/MP/CO; 2.5bb from BTN; 3bb from SB (heads-up vs BB). Modern solvers often use 2bb min-raise; many regs use 2.5-3bb for exploitative reasons. Note the disagreement: GTO solvers default to 2bb min-raise, while most human/bot implementations open 2.5bb to reduce BB calling frequency.

| Position | Open Range | ~Combos | Notes |
|----------|-----------|---------|-------|
| **UTG** | 22+, ATs+, KTs+, QTs+, JTs, T9s, 98s, 87s, 76s, AJo+, KQo | ~165 combos (~15%) | Tightest range; some solvers add A5s-A2s as bluffs |
| **MP/HJ** | 22+, ATs+, KTs+, QTs+, JTs, T9s, 98s, 87s, 76s, 65s, A9s+, A5s-A2s, AJo+, KQo, KJo | ~190 combos (~18%) | Add A5s-A2s (wheel aces), KJo, 65s vs UTG |
| **CO** | 22+, A2s+, K9s+, Q9s+, J9s+, T8s+, 97s+, 87s, 76s, 65s, 54s, ATo+, KJo+, QJo | ~270 combos (~26%) | Add all suited aces, most suited 1-gappers, QJo |
| **BTN** | 22+, A2s+, K2s+, Q5s+, J7s+, T7s+, 97s+, 86s+, 76s, 65s, 54s, 43s, ATo+, KTo+, QTo+, JTo, KJo, QJo | ~460 combos (~44%) | Very wide; add all suited Ks, most suited connectors/gappers |
| **SB** | Similar to BTN but slightly tighter; raise-or-fold vs unopened: 22+, A2s+, K5s+, Q7s+, J8s+, T8s+, 97s+, 87s, 76s, 65s, ATo+, KJo+, QJo, JTo | ~400 combos (~38%) | Some solvers prefer a mixed limp/raise from SB; pure raise-or-fold is simpler for bots |

> **Source disagreement:** Whether SB should limp some hands or play pure raise-or-fold is solver- and rake-dependent. At typical online rake (5% cap 3bb), some limp-calling is +EV from SB. For simplicity, the table above shows raise-or-fold only.

---

## 2. vs-RFI Response Ranges

### 2a. 3-Bet Ranges (Value + Bluff combined, IP or OOP)

**Modern GTO default:** In most positions, play **3-bet or fold** (no flatting except BB). Flatting from non-BB positions loses positional equity and is close to 0 EV at 100bb.

**3-bet sizing:** 3x the open (vs 2.5bb open → ~7.5-8bb; vs 3bb open → ~9bb). OOP: add 1bb (so ~9-10bb).

| Defender | vs UTG RFI | vs MP RFI | vs CO RFI | vs BTN RFI | vs SB RFI |
|----------|-----------|-----------|-----------|-----------|-----------|
| **MP** | AA-QQ, AKs, AKo; bluffs: A5s, KQs | — | — | — | — |
| **CO** | AA-QQ, AKs-AQs, AKo; bluffs: A5s-A4s, KQs | AA-QQ, AKs-AQs, AKo; bluffs: A5s, KQs | — | — | — |
| **BTN** | AA-QQ, AKs-AQs, AKo; bluffs: A5s-A2s, KQs, QJs | Same + KJs, QTs as bluffs | AA-QQ, AKs-AQs, AKo; bluffs: A5s-A2s, KQs, QJs, JTs | — | — |
| **SB** | AA-QQ, AKs-AKo; bluffs: A5s-A2s, KQs, QJs, JTs, T9s | Widen value to JJ+, AQs+; same bluffs | Widen value to TT+, AJs+; same bluffs | AA-TT, AKs-AQs, AKo-AQo; bluffs: A5s-A2s, any suited connector | — |
| **BB** | AA-QQ, AKs-AQs; bluffs: A5s-A2s, KQs, QJs, 76s, 65s | Widen by ~5% | Widen by ~10% | Very wide: TT+, AJs+, AKo; bluffs: any suited connector, wheel aces | AA-QQ, AKs-AQs; bluffs: A5s-A2s, KQs, QJs, JTs |

> **Value 3-bet threshold rule of thumb:** The tighter the opener's range, the tighter the value threshold (AA-QQ vs UTG; TT+ vs BTN).

### 2b. Flatting (Cold-Call) Ranges

In modern 6-max GTO, **flatting from non-BB positions is nearly eliminated** at 100bb. The exceptions:

| Position | Flat vs | Hands to consider flatting |
|----------|---------|---------------------------|
| **BTN** | UTG/MP | A few mixed hands: KQs, QQ (some), JJ (some) — solver-dependent; most implementations 3-bet these |
| **BB** | Any pos | Wide defending range — see Section 3 |

> For a bot, the simplest implementable rule: **3-bet or fold in all positions except BB**.

---

## 3. BB Defense vs Steal/Open

BB faces the cheapest price (only 1bb more) so defends widest. Target: defend ~1 - (1 / pot odds) = defend ~55-60% vs 2.5bb open (call + 3-bet combined).

**BB 3-bet range vs BTN steal (2.5bb open):** AA-TT, AKs-AJs, A5s-A2s, KQs-KJs, QJs, JTs, T9s, 98s, 87s; AKo-AQo (~13-15% of hands)

**BB flat-call range vs BTN steal:** Everything else that has >0 EV: 22-99, A2s-ATs, K2s-KJs, Q6s+, J7s+, T7s+, 97s+, 86s+, 76s, 65s, 54s, A9o-A2o, K9o-KTo, Q9o-QTo, J9o, T9o (~35-40% of hands)

**BB vs UTG open (tight range, 2.5bb):** Defend ~40-45% total. 3-bet: AA-QQ, AKs, A5s, AKo. Flat: 22-JJ (no QQ/KK usually flat vs UTG), suited connectors T8s+, one-gappers 97s+, suited broadways KJs, QJs, JTs, suited aces A2s-A9s, some offsuit broadways KQo, AQo-AJo.

| Villain open position | BB total defend% | 3-bet% | Flat% |
|----------------------|-----------------|--------|-------|
| UTG (2.5bb)          | ~40%            | ~5%    | ~35%  |
| MP (2.5bb)           | ~43%            | ~6%    | ~37%  |
| CO (2.5bb)           | ~48%            | ~8%    | ~40%  |
| BTN (2.5bb)          | ~55%            | ~13%   | ~42%  |
| SB (3bb)             | ~50%            | ~15%   | ~35%  |

---

## 4. 4-Bet Ranges (Value + Bluff)

**4-bet sizing:** ~2.2-2.5x the 3-bet (vs 9bb 3-bet → ~22-25bb). All-in shove can be used at 100bb if effective stacks warrant.

**Value 4-bets:** AA, KK, QQ (vs wide 3-bettors add JJ, AKs)

**Bluff 4-bets:** Hands with blockers + poor call/flat equity: A5s, A4s, A3s, A2s (block AA/AK, have equity when called). Some implementations add KQs (blocker to KK) or 56s-type suited connectors that don't play well IP vs a 3-bet call.

**Target 4-bet:bluff ratio:** ~1:1 to 1:2 value:bluff (depends on 3-bettor's range width). Against a wide 3-bet from BTN/BB, 4-bet bluff more aggressively.

| Position (4-bettor) | vs 3-bet from | Value | Bluff |
|--------------------|--------------|-------|-------|
| UTG | BB | AA, KK, QQ | A5s, A4s |
| CO | BTN/BB | AA, KK, QQ, AKs | A5s-A2s, KQs |
| BTN | SB/BB | AA-JJ, AKs, AKo | A5s-A2s, K5s (blocker), 56s |
| SB | BB | AA, KK, QQ, AKs | A5s-A3s, KQs |

---

## 5. 6-Max–Specific Adjustments vs Full-Ring

| Adjustment | Detail |
|-----------|--------|
| Wider RFI everywhere | UTG in 6-max ≈ HJ in 9-max; open 22+ (vs 88+ in 9-max UTG) |
| More 3-betting | Fewer players behind; 3-bet bluff frequency ~25-35% of 3-bet range |
| SB vs BB dynamics | SB RFI frequent (~38%); BB must defend wide; limping SB is suboptimal vs competent BB |
| No cold-calling from blinds | SB almost never cold-calls; folds or 3-bets |
| Rake impact | Online rake reduces flatting EV; 3-bet-or-fold reinforced; BTN may flat KQs-type hands at low-rake sites |

---

## Quick-Reference: RFI Range Summary (hand classes)

| Position | Pairs | Suited Aces | Suited Broadways | Suited Connectors | Offsuit Broadways |
|----------|-------|-------------|-----------------|------------------|------------------|
| UTG | 22+ | ATs+ | KTs+, QTs+, JTs | T9s, 98s, 87s, 76s | AJo+, KQo |
| MP/HJ | 22+ | A2s+ (A9s+, A5s-A2s) | KTs+, QTs+, JTs | T9s, 98s, 87s, 76s, 65s | AJo+, KQo, KJo |
| CO | 22+ | A2s+ | K9s+, Q9s+, J9s+ | T8s+, 97s+, 87s, 76s, 65s, 54s | ATo+, KJo+, QJo |
| BTN | 22+ | A2s+ | K2s+, Q5s+, J7s+ | T7s+, 97s+, 86s+, 76s, 65s, 54s, 43s | ATo+, KTo+, QTo+, JTo |
| SB | 22+ | A2s+ | K5s+, Q7s+, J8s+ | T8s+, 97s+, 87s, 76s, 65s | ATo+, KJo+, QJo, JTo |

---

## Open-Size Recommendations

| Source type | UTG | MP | CO | BTN | SB |
|------------|-----|----|----|-----|-----|
| Modern GTO solver | 2bb | 2bb | 2bb | 2bb | 2.5bb |
| Practical/human standard | 2.5bb | 2.5bb | 2.5bb | 2.5bb | 3bb |
| **Recommended for bot** | **2.5bb** | **2.5bb** | **2.5bb** | **2.5bb** | **3bb** |

> 2.5bb is the standard consensus for cash games; 2bb min-raise is solver-optimal but may be exploitable by very aggressive 3-bettors. 3bb from SB isolates BB and reduces multi-way pots.

---

*Last updated: 2026-06-02. Ranges are GTO consensus estimates; validate edge-case hands against a solver (GTO Wizard, PioSOLVER) before hardcoding.*
