---
name: meme-scalp
description: GMGN memecoin scalping, tested — which entry and exit rules survive the ~5% round-trip cost (GMGN fee, token tax, priority, slippage), the one rule allowed live, sizing, and the scanner. Load before any GMGN/meme trade, when Alex says memes, GMGN, scalp a coin, or "small profit every time".
---
# Meme scalping (Alex 2026-11-22: "find strategy and rules so you can win small profit every time")

## The test (backtest.py here: 25 hot Solana pools from GeckoTerminal, 5m candles ~3 days, 5% round-trip cost)
| Rule | Best exit | Trades | Win | Net per trade |
|---|---|---|---|---|
| Random entry (the bar) | TP 40% / SL 15% | 346 | 21% | −3.4% |
| Dip-and-hold (1h −20%, 5m green, volume up) | TP 40 / SL 15 | 15 | 27% | −3.1% |
| **Deep dip (−35% from the 2h high) then 2 green 5m candles** | **TP 15 / SL 10** | **19** | **58%** | **+0.2%** (median +10%) |
| Momentum breakout (5m +8%, 3x volume) | TP 15 / SL 10 | 124 | 45% | −2.6% |
| Pullback in uptrend (6h +30%, 5m −6%) | TP 40 / SL 15 | 93 | 33% | −2.0% |
Nothing clearly beats the cost. Every rule loses ~2-4% per trade once the ~5% round trip is paid. "Small profit every time"
does not exist in this data; the cost is the enemy, not the entry.

## Rules that follow from it
1. Only the deep-dip rule, and only on coins with 0% buy/sell tax (GMGN shows "Total Tax"): the tax alone is 2% of the 5%.
   Exit TP +15% / SL −10%, max hold 2 hours. Smallest size (0.05 SOL) until 30+ live trades show net > 0.
2. Never chase a bounce, never a coin < 2h old, liquidity ≥ $80K, market cap $300K-$30M, no copied tickers.
3. One click each way, prepared before the entry (the MCAT exit cost ~10% because the sell took minutes).
4. Log every trade (drifting/scalp-log.md GMGN section); rerun backtest.py weekly with more pools before sizing up.
5. G1 (MCAT, 22 Nov): chased a +15% bounce in a dumping coin with 1%/1% tax: −40% net. That is what rule 1-2 forbid.
