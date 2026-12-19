# Reel DfzvCycviZ_: "Prop firms don't want you to know: VWAP + 9 EMA" (RoboQuant promo), sent by Alex on 23 Nov 2026
Rules: (1) the 9 EMA crosses above VWAP, (2) enter when a candle closes above the EMA, (3) exit when a candle closes back below the EMA. Shorts are the mirror.
Our test (tools/supercomputer/edgetests/vwap_ema9.py), real candles with real costs. Crypto is Hyperliquid at 0.11% round trip; index is Yahoo 60d, NQ/ES at about 1.2bp:
| market | trades | win | avg per trade |
|---|---|---|---|
| BTC/ETH/SOL/HYPE/XRP 5m and 15m | 262-633 each | 11-25% | -7 to -17bp (every one negative, both halves) |
| NQ 5m | 1,517 | 27% | -1.5bp |
| ES 5m | 1,534 | 24% | -1.2bp |
Verdict: loses everywhere, before and after fees, in both halves of the data. The "exit on the first close below the EMA" whipsaws: about 1 trade in 4 wins. It's hype. The reel is an ad for RoboQuant's backtester.
