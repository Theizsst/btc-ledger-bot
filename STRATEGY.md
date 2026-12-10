# STRATEGY.md — BTC Ledger bot

## Goal

Maximise `final BTC x (1 - worst drawdown)` over 288 fifteen-minute
candles of ETH, SOL and RAY quoted in BTC, starting from 1 BTC, with a
0.3% fee on every filled trade and a minimum trade size of 20% of total
holdings. The score punishes drawdown as hard as it rewards gains, so
preservation comes first and aggression second.

## What the data said

On the kit's practice window (Dec 1-4, 2026) the three assets rose
7-10% against BTC in a slow grind, while 15-minute returns
mean-reverted (lag-1 autocorrelation around zero or negative) and a
12-bar momentum signal agreed with the next bar's direction only about
half the time. A fast momentum bot tested on the same window churned:
22-38 trades, fees on every round trip, shaken out by pullbacks, and a
practice score around 0.96. A slow holder scored 1.063. The lesson:
the edge here is the multi-day drift, not the 15-minute wiggle, so this
bot rides the drift and only exits on a real regime break.

## Rules

1. **Warmup.** No entries before 48 closes per asset (12 hours), so
   the trend average exists.
2. **Entry.** With no position in an asset, buy 33% of total holdings
   when its close is at or above its 48-bar average minus 1% — i.e.
   the trend is flat or up, not down. At most one open position per
   asset; buys fill at the next candle's open with the 0.3% fee.
3. **Trailing stop.** While holding, track the highest close since
   entry. Sell the whole position when the close falls 4% below that
   high. A 4% pullback is far outside normal 15-minute noise
   (~0.3-0.45% per bar), so it marks a genuine turn, not a wiggle.
4. **Drawdown brake.** Track total equity (BTC balance plus positions
   at latest closes) against its peak. If equity draws down more than
   4%, sell every position and take no new entries for 48 bars.
5. **No late orders.** No new orders after step 282: an order decided
   on the last steps never fills.
6. **One-trade fallback.** A prize needs at least one filled trade.
   If nothing has traded by step 200, buy 20% of total holdings in
   the relatively strongest asset (highest close vs its 48-bar
   average) so the entry never finishes tradeless. The trailing stop
   and the brake still guard that position.
7. **Re-entry.** After an exit, the bot may buy again when the entry
   rule holds — a recovered trend is bought back, a broken one is not.

## Ledger

The bot keeps its own exact integer ledger in pBTC (10^-12 BTC):
BTC balance, quantities per asset, pending buys/sells, and latest
closes. Pending orders for an asset are applied when that asset's next
line arrives, at that line's open, with the fee applied as
`floor(spend x 9970 / 10000)`. Sells always ask for 100% of total
holdings, which closes the whole position. Total holdings for any
decision are the BTC balance plus positions valued at their latest
closes.

## Determinism

No randomness, no clock, no network, no external state. The same
candle lines always produce the same decisions, so the two grader runs
agree byte for byte.

## Local results (kit practice window, grade-local)

- Score 1.0628 BTC (final 1.0880 BTC, worst drawdown 2.31%)
- 5 filled trades, 0 rejected decisions, L1 regrade byte-identical
- Split-half: first 36h 0.987, second 36h 1.070; time-reversed window
  0.975 (a mirror downtrend costs ~2.5%, the brake caps the damage)
