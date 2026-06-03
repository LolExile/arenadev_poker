# Pro Tendencies — Live Blog Research
*Sources scanned: 2026-06-02*

## Sources
1. WSOP 2023 Event #72 – $10K Super Turbo Bounty (pokernews.com)
2. Triton 2023 London – $250K Luxon Invitational (pokernews.com)
3. Triton 2025 Jeju II – NLHE Main Event (pokernews.com)

---

## Cash-Transferable Observations

### 1. Deceptive Min-Lead on Wet Flop (Hellmuth, WSOP Event #72)
- **Hand:** Heads-up, flop 8♠K♣4♠. Hellmuth (8♣4♥, flopped two pair) min-led 1M "to look as weak as possible," inducing Zaki (6♠7♠, OESD + flush draw) to jam over.
- **Cash relevance (moderate, with caveats):** Min-lead / blocking-bet with a strong made hand on a draw-heavy board to induce overbets is a real cash-game concept — it merges with "donk-lead to protect / polarize." However, this was heads-up and likely influenced by stack depth + ICM. At 100bb 6-max, a solver will often recommend check-raise or check-call on paired-board textures rather than a min-lead, so treat as a directional pointer, not a direct copy.
- **Takeaway for bot:** On wet boards where you hold disguised two pair/sets, consider a small lead (20–25% pot) as an alternative to check to induce aggressive players to bluff-raise. Validate with solver before adding.

### 2. Thin Value Shove — 4-Bet Jam with AQo (James Chen vs. Bryn Kenney, Triton London)
- **Hand:** Chen 4-bet jammed AQo, ran into Kenney's AKo. Both flopped aces-up; Kenney's king kicker played.
- **Cash relevance (low):** 4-bet jamming AQo is mainly a short/medium-stack tournament play. At 100bb cash the play is a significant mistake; AQo typically calls or folds to 4-bets at this depth.
- **No cash takeaway.**

---

## Honest Assessment of These Live-Blog Pages

**Yield: LOW.** All three pages are results-oriented tournament coverage, not hand-history blogs. They record eliminations and chip counts but rarely describe bet sizing, board texture decisions, or multi-street reasoning. The single cash-relevant insight (Hellmuth's min-lead) was incidental. The two Triton pages (high-roller fields with deep-stacked play that is *closest* to cash) were the most barren — essentially zero hand detail published.

**Recommendation:** For cash-game applicable pro tendencies, better sources are:
- GTO Wizard / Solver run logs on specific board textures
- Upswing/Run It Once video breakdowns with 100bb cash settings
- Poker-specific databases (PokerCraft, HH Smob) with hand tagging
- Live-blog deep-dive pages for events with dedicated hand-reporter commentary (e.g., WSOP $50K Poker Players Championship day blogs)

Live tourney pages from pokernews.com provide negligible signal for a 100bb cash bot.
