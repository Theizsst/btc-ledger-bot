#!/usr/bin/env python3
"""BTC Ledger bot: slow drift rider for ETH / SOL / RAY quoted in BTC.

Reads one candle line per asset per 15-minute step from stdin and answers
each line with exactly one JSON decision on stdout before the next line.

Design (from offline research on the kit's practice window, Dec 1-4):
  * The 15-minute tape mean-reverts (lag-1 autocorrelation near zero or
    negative) while the multi-day drift dominates, so tight momentum exits
    just churn fees. This bot buys early, holds through noise, and only
    exits on a real regime break.
  * Entry: after a 48-bar (12h) warmup, buy 33% of total holdings in an
    asset whose close is not below its 48-bar average by more than 1%
    (i.e. the trend is flat or up, not down).
  * Exit: sell the whole position when the close falls 4% below the
    highest close seen since entry (trailing stop), or when total equity
    has drawn down 4% from its peak (drawdown brake, with a 48-bar
    cooldown before any new entry).
  * A prize needs at least one filled trade, so if nothing has traded by
    step 200 the bot takes one 20% position in the relatively strongest
    asset instead of finishing tradeless.
  * No new orders in the last steps: an order decided there never fills.

Ledger: exact integer pBTC math mirroring the published rules. Buys fill
at the asset's next open with a 0.3% fee; sells fill the same way. Pending
orders for an asset are applied when that asset's next line arrives, using
that line's open. The bot is fully deterministic: no randomness, no clock,
no network, no state beyond the lines it has seen.
"""

import json
import sys

ASSETS = ("ETH", "SOL", "RAY")
START_PBTC = 1_000_000_000_000
SCALE = 10 ** 12
FEE_KEEP = 9970  # pay 0.3%: keep 9970/10000 of the notional

WARMUP_BARS = 48          # 12 hours of closes before the first entry
SLOW_BARS = 48            # trend average length, in bars
BUY_PCT = 33              # percent of total holdings per asset entry
FALLBACK_PCT = 20         # one-shot position if nothing traded by step 200
TREND_TOLERANCE = 0.01    # entry allowed while close >= SMA * (1 - this)
TRAIL_PCT = 0.04          # sell when close is 4% under the entry high
BRAKE_DD = 0.04           # flatten + cooldown when equity DD exceeds this
COOLDOWN_BARS = 48        # bars with no new entries after the brake fires
FALLBACK_STEP = 200       # step at which the no-trade fallback fires
LAST_ORDER_STEP = 282     # orders decided later never fill


def value_pbtc(qty, price):
    """Value of qty (1e-12 units) at price (pBTC per whole unit)."""
    return (qty * price) // SCALE


class LedgerBot:
    def __init__(self):
        self.btc = START_PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.latest_close = {}
        self.closes = {a: [] for a in ASSETS}
        self.pending_buy = []    # (asset, spend_pbtc), in decision order
        self.pending_sell = []   # (asset, qty), in decision order
        self.entry_high = {a: 0 for a in ASSETS}
        self.peak = START_PBTC
        self.cooldown_until = -1
        self.step = -1
        self.last_t = None
        self.trades = 0
        self.fallback_done = False

    def equity(self):
        total = self.btc
        for asset, qty in self.pos.items():
            if qty:
                total += value_pbtc(qty, self.latest_close[asset])
        return total

    def apply_fills(self, asset, open_price):
        """Apply this asset's pending orders at its new open."""
        for a, spend in self.pending_buy:
            if a != asset:
                continue
            qty = ((spend * FEE_KEEP // 10000) * SCALE) // open_price
            if qty > 0:
                self.btc -= spend
                self.pos[asset] += qty
                self.trades += 1
                if self.entry_high[asset] == 0:
                    self.entry_high[asset] = open_price
        self.pending_buy = [(a, s) for a, s in self.pending_buy if a != asset]
        for a, qty in self.pending_sell:
            if a != asset:
                continue
            qty = min(qty, self.pos[asset])
            if qty > 0:
                self.pos[asset] -= qty
                self.btc += value_pbtc(qty, open_price) * FEE_KEEP // 10000
                self.trades += 1
                if self.pos[asset] == 0:
                    self.entry_high[asset] = 0
        self.pending_sell = [(a, q) for a, q in self.pending_sell if a != asset]

    def slow_average(self, asset):
        hist = self.closes[asset]
        if len(hist) < SLOW_BARS:
            return None
        return sum(hist[-SLOW_BARS:]) / SLOW_BARS

    def strongest_asset(self):
        """Asset with the highest close relative to its slow average."""
        best, best_ratio = None, -1.0
        for asset in ASSETS:
            avg = self.slow_average(asset)
            if avg is None or asset not in self.latest_close:
                continue
            ratio = self.latest_close[asset] / avg
            if ratio > best_ratio:
                best, best_ratio = asset, ratio
        return best

    def queue_buy(self, asset, pct):
        equity = self.equity()
        spend = (equity * pct) // 100
        reserved = sum(s for _, s in self.pending_buy)
        if spend > 0 and spend <= self.btc - reserved:
            self.pending_buy.append((asset, spend))
            return True
        return False

    def queue_sell_all(self, asset):
        if self.pos[asset] <= 0:
            return False
        equity = self.equity()
        qty = (((equity * 100) // 100) * SCALE) // self.latest_close[asset]
        if qty <= 0:
            return False
        self.pending_sell.append((asset, min(qty, self.pos[asset])))
        return True

    def decide(self, asset, line):
        close = line["close"]
        self.latest_close[asset] = close
        self.closes[asset].append(close)
        if self.pos[asset] and close > self.entry_high[asset]:
            self.entry_high[asset] = close

        equity = self.equity()
        if equity > self.peak:
            self.peak = equity
        drawdown = 1 - equity / self.peak if self.peak else 0.0

        if self.step > LAST_ORDER_STEP:
            return {"action": "hold"}

        # Drawdown brake: flatten this asset, then cool down entries.
        if drawdown > BRAKE_DD:
            if self.pos[asset]:
                self.queue_sell_all(asset)
                return {"action": "sell", "pct": 100}
            self.cooldown_until = self.step + COOLDOWN_BARS
            return {"action": "hold"}
        if self.step < self.cooldown_until:
            return {"action": "hold"}

        if self.pos[asset]:
            # Trailing stop: 4% under the best close since entry.
            if close < self.entry_high[asset] * (1 - TRAIL_PCT):
                self.queue_sell_all(asset)
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}

        # No position: enter when the trend is flat or up.
        if len(self.closes[asset]) >= WARMUP_BARS:
            avg = self.slow_average(asset)
            if avg is not None and close >= avg * (1 - TREND_TOLERANCE):
                if self.queue_buy(asset, BUY_PCT):
                    return {"action": "buy", "pct": BUY_PCT}

        # Prize-eligibility fallback: never finish without a trade.
        if (not self.fallback_done and self.trades == 0
                and self.step >= FALLBACK_STEP
                and self.strongest_asset() == asset):
            self.fallback_done = True
            if self.queue_buy(asset, FALLBACK_PCT):
                return {"action": "buy", "pct": FALLBACK_PCT}

        return {"action": "hold"}


def parse_line(raw):
    try:
        msg = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(msg, dict):
        return None
    asset = msg.get("asset")
    if asset not in ASSETS:
        return None
    try:
        close = int(msg["close"])
        open_price = int(msg["open"])
        t = msg["t"]
    except (KeyError, TypeError, ValueError):
        return None
    if close <= 0 or open_price <= 0 or not isinstance(t, int):
        return None
    return asset, t, open_price, close


def main():
    bot = LedgerBot()
    out = sys.stdout
    for raw in sys.stdin:
        parsed = parse_line(raw)
        if parsed is None:
            out.write('{"action": "hold"}\n')
            out.flush()
            continue
        asset, t, open_price, close = parsed
        if t != bot.last_t:
            bot.last_t = t
            bot.step += 1
        bot.apply_fills(asset, open_price)
        decision = bot.decide(asset, {"close": close})
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
