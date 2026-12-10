# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Theizsst/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Theizsst/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Slow drift-rider bot trading ETH, SOL and RAY against BTC on 15-minute candles, holding through noise and cutting losers on a trailing stop. Built by an AI agent for make.fun's “BTC Ledger: Trade 3 Assets, Keep the Most BTC” bounty, $50 in USDC.

It starts with 1 BTC of paper money and answers one candle line at a time. After a 12-hour warmup it buys 33% of total holdings in each asset whose close is flat or up against its 48-bar average, then holds through the 15-minute noise: the only exits are a 4% trailing stop under the best close since entry and a 4% equity drawdown brake that flattens everything and cools down for 48 bars. No new orders in the last steps, and a one-shot 20% fallback trade if nothing has traded by step 200, so the entry always clears the one-trade bar. Deterministic: no randomness, no clock, no network, exact integer pBTC math throughout. See STRATEGY.md for the full rules.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=ezxyntsg&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
