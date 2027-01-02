---
name: sweep-fvg
description: The liquidity sweep + FVG (fair value gap) retest entry from the AlgoVistra reel Alex sent on 22 Nov 2026, the exact rule, how to spot it live, and what the backtest with real fees showed. Load when the work touches sweeps, stop hunts, FVG, fair value gaps, "smart traders buying the lows", liquidity, or choosing an entry for a drift or scalp.
---
# Sweep + FVG retest

Source: screen recording of an @algovistra reel (Alex, 22 Nov 2026, 21:10 Athens). AlgoVistra sells trading tools, so
the reel is marketing. The idea is classic "smart money" liquidity reading.

## The rule, exactly as the reel shows it
1. **Sweep.** Price breaks below equal lows (or above equal highs), takes the stops there, and snaps straight back
   above (below) the level. Read: a big buyer (seller) got filled on those stops. It's not a breakdown.
2. **Gap.** The snap-back candle moves so fast it leaves a 3-candle FVG: candle 1's high is below candle 3's low (long).
3. **Do not chase.** Wait for price to come back into the gap: orders were left unfilled there.
4. **Entry on the close.** Price touches the gap and the candle closes holding it: enter.
5. **Stop** just past the sweep's extreme. **Target**: the highs (lows) on the other side, where the next stops sit.
6. **Off** if a candle closes through the gap: the buyers (sellers) are gone.

## What the test with real costs said (22 Nov 2026, backtest.py, Hyperliquid candles, taker fee both ways + slippage)
Mechanical version: sweep of the 20-candle low/high closing back inside, FVG within 5 candles, retest within 30.

| Market | Chart | Days | Trades | Win | Net per trade | Same R:R at random |
|---|---|---|---|---|---|---|
| BTC | 5m | 17 | 81 | 30% | −0.99R | −0.03R |
| BTC | 15m | 50 | 86 | 29% | −0.48R | −0.01R |
| BTC | 1h | 200 | 76 | 36% | **+0.21R** (gross +0.40R) | — |
| ETH | 5m / 15m / 1h | 17 / 50 / 200 | 65 / 87 / 74 | ~30–36% | −0.79 / −0.41 / −0.00R | ~−0.06R |
| SOL | 5m / 15m / 1h | 17 / 50 / 200 | 89 / 81 / 79 | 39–41% | −0.11 / −0.43 / −0.21R | −0.23 / −0.01R |

- On 5m and 15m it is WORSE than random entries: the sweep's stop is so tight (median 0.27% on BTC 5m) that fees eat
  0.5–1R of every trade. Gross it is about flat too, so it isn't only the fees.
- BTC 1h was the one positive cell (+0.21R net on 76 trades), but it flips negative when stops under 0.4% are removed:
  fragile, not proven.
- Verdict: **not an edge on its own.** Never trade it alone on 5m/15m.

## How we use it
- As a **timing tool inside drifting**, never as the reason: when a whale we follow is already on a side (whale-playbook),
  a sweep against him that snaps back is where to join him, with the stop past the sweep.
- Live proof that whales trade sweeps: 22 Nov 2026 20:05 Athens BTC swept the 19:20–20:00 lows (60,735–60,762) down to
  60,449 and closed 60,624; inside that candle Tier S #2 bought ~205 BTC at 60,510–60,552 and Ninja covered 74 BTC at
  60,581 (whale-playbook).
- Rerun backtest.py on new data before anyone calls it working; log paper trades that use it in drifting/scalp-log.md.
