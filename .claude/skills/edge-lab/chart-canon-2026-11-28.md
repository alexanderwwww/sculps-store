# The YouTube chart canon on Hyperliquid perps (28 Nov 2026)

Test: `tools/supercomputer/hlscalp/chartcanon.py` (raw numbers: `hlscalp/chartcanon-results.json`, 408 variants, 107 s run).
Data: cached Binance USDT-M 1m BTC/ETH/SOL, 2024-10-01 to 2026-11-23 (781 days). IS = before 2026-03-07, OOS = after. No network, no keys, no orders.

## How it was run (the hlscalp harness, unchanged rules)
- Fees: maker 0.015%, taker 0.045%, +0.02% slip on stops and time exits. TP = resting maker limit. Entry either post-only at the signal close
  (fills only when a later 1m bar trades THROUGH it, 2 min, cancelled if price runs 0.10% away: `rules.alo_fill`) or taker at the next 1m open.
  The numpy fill/walk code was asserted equal to `rules.alo_fill` / `rules.walk1m` on 3,000 random cases before the run.
- SL and TP on every trade. One position at a time across BTC > ETH > SOL. Trend check (reborn 1): 5m/15m need the 1h+4h, 1h/4h need the 4h+daily.
  Not-late check (reborn 3) on every breakout. `calc.plan` gates: net R at target >= 0.5, fees <= 20% of target. Stop min 0.25%, max 1.2/2/4/8% (5m/15m/1h/4h).
- Grid per family: TF 5m/15m/1h/4h x target 1.5/2/3R x maker/taker entry x window (24/7, or Alex's 15:00-19:00 + 22:00-01:00 Athens Mon-Fri).
  Variant chosen on IS only (IS n >= 20). **Survives = IS > 0 AND OOS > 0 with OOS n >= 40.**

## Already tested before (not redone)
| family | where | result |
|---|---|---|
| Opening range breakout (retest, 5m/1m) | hlscalp backtest.py `orb_retest` | +0.052R, OOS -0.002, no |
| Opening range direction 16:30 5m | hlscalp `orb5_dir` | +0.223R, OOS +0.085, n 264, survives (thin) |
| EMA 9/21 trend pullback (+VWAP) | hlscalp `vwap_ema` 5m/15m; dipscalp `dip-ema` 1m/5m | -0.156R; -0.26 to -0.46R, no |
| Liquidity sweep + reclaim (N-bar) | hlscalp `sweep` 5m/15m; edge-lab 1h | -0.148R; -0.11R, no |
| Break + retest | hlscalp `bnr` 5m/15m; council 15m 2y | -0.056R; -0.165R, no |
| Multi-timeframe trend alignment | edge-lab mtf_trend.py (filter) | +0.32R on 52 days vs -0.21R against; applied as a filter here |
| CRT 9:45 on crypto | crt-945 | -0.22R, no |

## The 8 new families, IS-chosen variant per family and window
| family | window | TF | target / entry | n | win | net R | IS | OOS (n) | trades/day | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| **VWAP reclaim / rejection** | 24/7 | 4h | 3R maker | 289 | 37% | +0.147 | +0.216 | **+0.013 (98)** | 0.37 | **SURVIVES (break-even OOS)** |
| **VWAP reclaim / rejection** | Alex | 4h | 3R taker | 224 | 35% | +0.069 | +0.096 | **+0.022 (81)** | 0.29 | **SURVIVES (break-even OOS)** |
| Fair value gap retest | 24/7 | 4h | 3R maker | 166 | 33% | +0.083 | +0.141 | -0.041 (53) | 0.21 | no |
| Fair value gap retest | Alex | 1h | 2R maker | 81 | 54% | +0.501 | +0.433 | +0.639 (27) | 0.10 | no (OOS n 27 < 40) |
| BOS / CHoCH | 24/7 | 4h | CHoCH 2R taker | 95 | 46% | +0.071 | +0.248 | -0.233 (35) | 0.12 | no |
| BOS / CHoCH | Alex | 4h | CHoCH 1.5R maker | 27 | 44% | +0.067 | +0.251 | -0.576 (6) | 0.03 | no |
| Previous day high/low sweep | 24/7 | 4h | 1.5R maker | 98 | 42% | -0.026 | +0.061 | -0.206 (32) | 0.13 | no |
| Previous day high/low sweep | Alex | 4h | 3R taker | 34 | 27% | -0.152 | -0.304 | +0.213 (10) | 0.04 | no |
| Asian range breakout (London/NY) | 24/7 | 4h | 3R maker | 268 | 31% | +0.052 | +0.141 | -0.114 (93) | 0.34 | no |
| Asian range breakout (London/NY) | Alex | 5m | 1.5R maker | 62 | 50% | +0.151 | +0.242 | +0.017 (25) | 0.08 | no (thin) |
| RSI divergence | 24/7 | 5m | 1.5R maker | 1270 | 39% | -0.219 | -0.223 | -0.211 (368) | 1.62 | no |
| RSI divergence | Alex | 5m | 3R maker | 289 | 32% | -0.106 | -0.080 | -0.169 (86) | 0.37 | no |
| Bollinger squeeze breakout | 24/7 | 1h | 3R maker | 272 | 35% | +0.084 | +0.162 | -0.061 (95) | 0.35 | no |
| Bollinger squeeze breakout | Alex | 4h | 3R maker | 45 | 33% | +0.090 | +0.265 | -0.261 (15) | 0.06 | no |
| Volume-spike continuation | 24/7 | 4h | 3R taker | 56 | 45% | +0.228 | +0.290 | +0.109 (19) | 0.07 | no (thin) |
| Volume-spike continuation | Alex | 1h | 3R taker | 89 | 46% | +0.185 | +0.127 | +0.335 (25) | 0.11 | no (thin) |

Definitions (closed bars only): VWAP = UTC-day VWAP; reclaim = previous close on the other side, this close on ours, candle with us; rejection = wick touches VWAP, close back on our side; stop beyond the last 3 bars. FVG = 3-bar gap after a displacement candle (body >= ATR14), resting limit at the gap middle for 10 bars, stop beyond the displacement candle. BOS/CHoCH = 3/3 fractal swings; close through the last swing high/low, with (BOS) or against (CHoCH) the prior break; stop at the opposite swing. PDH/PDL sweep = wick beyond yesterday's UTC high/low, close back inside, first per day. Asian range = 00:00-07:00 UTC high/low, first close beyond it 07:00-20:00 UTC, stop at the range middle, height 0.3-4%. RSI divergence = RSI14 lower low (higher high) at a 3/2 pivot 5-40 bars after a pivot with RSI < 35 (> 65). Bollinger squeeze = BB(20,2) width in the lowest 20% of 120 bars, close outside the band, stop at the middle. Volume spike = volume >= 3x the 20-bar mean, body >= 60% of range, close in the top/bottom 25%, stop beyond the bar.

### Best per family and timeframe (IS-chosen, either window): every 5m and 15m version loses
| family | 5m net R (OOS) | 15m | 1h | 4h |
|---|---|---|---|---|
| VWAP reclaim | -0.125 (-0.184) | -0.097 (-0.148) | +0.030 (-0.000) | +0.147 (+0.013) |
| FVG retest | -0.145 (-0.144) | -0.183 (-0.336) | +0.501 (+0.639, n 27) | +0.083 (-0.041) |
| BOS / CHoCH | -0.141 (-0.177), 4.4/day | -0.084 (-0.180) | +0.220 (+0.230, n 36) | +0.067 (-0.576) |
| PDH/PDL sweep | n < 20 | n < 20 | -0.088 (-0.116) | -0.026 (-0.206) |
| Asian range breakout | +0.151 (+0.017, n 25) | -0.058 (-0.175) | -0.005 (+0.068) | +0.052 (-0.114) |
| RSI divergence | -0.106 (-0.169) | n < 20 | n < 20 | n < 20 |
| Bollinger squeeze | -0.161 (-0.206) | -0.172 (-0.311) | +0.209 (+0.304, n 21) | +0.090 (-0.261) |
| Volume spike | -0.161 (-0.209), 3.1/day | -0.063 (-0.109) | +0.185 (+0.335, n 25) | +0.228 (+0.109, n 19) |
RSI divergence and PDH/PDL sweeps barely fire WITH the 1h+4h / 4h+daily trend (n < 20): they are counter-trend signals, and reborn check 1 blocks them.

## The pro scalper's three rules (hlscalp/pro-scalper-2026-11-28.md section 4), exactly as specified (`hlscalp/prorules.py`)
His sizing and session rules: 1.5% risk, max 3x notional, 30 min off after a stop, 2 stops end the session, -3R ends the day, no weekends,
entries only 15:00-19:00 + 22:00-01:00 Athens, fee gate stop >= 0.30% / target >= 0.60%, maker fill only through by >= 1 tick, 1h+4h trend.
Pass = both halves positive with >= 40 trades each, on BTC alone and on all three. Nothing is chosen: one spec per rule, no grid.
| rule | scope | TF | n | win | net R | IS (n) | OOS (n) | trades/day | exits target/stop/time | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 orb-maker (16:30 + 22:00 candle, ALO at midpoint, 3R) | BTC | 5m | 264 | 27% | -0.377 | -0.389 (179) | -0.351 (85) | 0.34 | 36/178/50 | no |
| S1 orb-maker | BTC+ETH+SOL | 5m | 463 | 29% | -0.243 | -0.240 (308) | -0.249 (155) | 0.59 | 87/313/63 | no |
| S2 EMA20 pullback maker (+ daily trend) | BTC | 5m | 554 | 34% | -0.249 | -0.286 (391) | -0.160 (163) | 0.71 | 107/297/150 | no |
| S2 EMA20 pullback maker | BTC+ETH+SOL | 5m | 1084 | 37% | -0.124 | -0.137 (741) | -0.094 (343) | 1.39 | 247/578/259 | no |
| S3 03:00-15:00 range break-retest at the open | BTC | 5m | 86 | 33% | -0.168 | -0.086 (55) | -0.313 (31) | 0.11 | 18/41/27 | no |
| S3 range break-retest | BTC+ETH+SOL | 5m | 135 | 33% | -0.151 | -0.131 (83) | -0.184 (52) | 0.17 | 32/65/38 | no |
S1 by session: 16:30 candle BTC -0.237R (n 137), all three -0.099R (n 229); 22:00 candle BTC -0.528R (n 127), all three -0.384R (n 234).
orb5_dir as published (market-style close entry at 16:35, 10R, out 18:30) is +0.223R (n 264): moving the entry to the candle's midpoint
and the target to 3R costs -0.46R on the 16:30 session. The midpoint limit fills on the candles that reverse (adverse selection).

## Cooldown after a stop (net R all / IS / OOS, same chosen variant)
| family | none | 1h | 4h | rest of session |
|---|---|---|---|---|
| VWAP reclaim 24/7 4h | +0.147 / +0.216 / +0.013 | same | +0.153 / +0.219 / +0.023 | +0.096 / +0.198 / -0.106 |
| VWAP reclaim Alex 4h | +0.069 / +0.096 / +0.022 | same | +0.051 / +0.059 / +0.035 | same as none |
| RSI div 24/7 5m | -0.219 / -0.223 / -0.211 | -0.197 / -0.206 / -0.175 | -0.210 | -0.195 / -0.183 / -0.220 |
| FVG 24/7 4h | +0.083 / +0.141 / -0.041 | same | +0.090 / -0.022 OOS | +0.140 / +0.197 / +0.014 |
| BB squeeze 24/7 1h | +0.084 / -0.061 OOS | +0.083 / -0.094 OOS | -0.130 OOS | -0.104 OOS |
Verdict: a cooldown changes net R by -0.12 to +0.05R. It turns no loser into a winner. 4h cooldown on the survivor: +0.010R OOS (noise). Rest-of-session hurts the 24/7 survivor (-0.12R OOS).

## Compounding the survivors: 1.5% risk per stop, max 3x notional, -6% Athens-day floor (from $1 = 1.0)
| survivor | full span (26 months) | max DD | monthly min / median / max | OOS only (8.5 months) | OOS max DD | OOS monthly min / median / max |
|---|---|---|---|---|---|---|
| VWAP reclaim 24/7 4h | 1.747 (+74.7%) | 22.0% | -11.1% / +1.0% / +23.4% | 0.986 (-1.4%) | 21.4% | -11.1% / -2.1% / +12.6% |
| VWAP reclaim Alex 4h | 1.184 (+18.4%) | 24.2% | -11.6% / +1.5% / +17.1% | 1.004 (+0.4%) | 23.4% | -11.0% / +1.8% / +15.9% |
Monthly equity, 24/7 version: 2024-10 -4.5, 11 +5.9, 12 -5.3, 2025-01 -2.6, 02 +14.7, 03 -10.3, 04 +2.3, 05 +5.9, 06 +1.7, 07 +14.1, 08 -4.6, 09 +0.3,
10 +3.9, 11 +8.4, 12 -0.1, 2026-01 +23.4, 02 +11.4, 03 -0.8, 04 -11.1, 05 +12.6, 06 -9.4, 07 -2.1, 08 -2.2, 09 -3.9, 10 +4.7, 11 (to 23rd) +12.6 (%).
Alex-window version: 2024-10 -0.4, 11 +5.5, 12 -8.2, 2025-01 -0.9, 02 +4.6, 03 -11.6, 04 +0.5, 05 +3.2, 06 +4.6, 07 -2.1, 08 -5.2, 09 +7.9, 10 -2.0,
11 +8.6, 12 -4.2, 2026-01 +3.8, 02 +17.1, 03 -8.9, 04 -11.0, 05 +4.7, 06 +2.1, 07 -6.0, 08 +1.1, 09 +2.3, 10 +1.8, 11 +15.9 (%).

## Alex's $1 / 5 min scalp ("at least $1 profit every 5 minutes, full leverage, easy scalps, liquidation far away")
Model: 24/7, BTC/ETH/SOL each alone, 1m and 5m. Entry = the best-scoring simple trend/pullback signal already built (`strats.dip` dip-pull,
best IS in dipscalp.py), 1h+4h trend, post-only at the signal close with fill-through. Notional = leverage x equity. TP = the move that nets
+$1 after maker in + maker out. Stop = 1x or 2x the TP distance (taker + 0.02% slip), or no stop (cross margin, held to TP or liquidation;
HL maintenance margin = 1 / (2 x max leverage); liquidation = the account is gone). Each "life" starts at the account size and ends at 2x
(doubled), at liquidation, or at -50% (bust); then it restarts.

Distance to liquidation (cross, whole account as margin) and the price move a +$1 net TP needs:
| coin | leverage | liquidation distance | TP move at $100 | TP move at $1,000 |
|---|---|---|---|---|
| BTC | 40x (max) | 1.25% | 0.055% | 0.033% |
| BTC | 10x | 8.75% | 0.130% | 0.040% |
| ETH | 25x (max) | 2.00% | 0.070% | 0.034% |
| ETH | 10x | 8.00% | 0.130% | 0.040% |
| SOL | 20x (max) | 2.50% | 0.080% | 0.035% |
| SOL | 10x | 7.50% | 0.130% | 0.040% |
At $1,000 the round-trip maker fee alone is $6-12 a trade; +$1 net needs only 0.003-0.010% beyond it, so the stop pays $8-30 each time.

5m signal, 24/7 (1m is the same shape with 2-3x more trades; all 72 variants in the JSON):
| coin | acct | lev | stop | trades/day | win | avg $/trade | lives doubled | lives liquidated/bust | median days to double | median days to liq/bust |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | $100 | 40x | 1R | 18.8 | 40% | -2.16 | 0 | 615 | - | 1.1 |
| BTC | $100 | 40x | 2R | 18.0 | 58% | -2.05 | 0 | 555 | - | 1.2 |
| BTC | $100 | 40x | none | 12.6 | 94% | -5.86 | 2 | 580 | 3.9 | 0.8 |
| BTC | $100 | 10x | 1R | 14.1 | 47% | -0.49 | 0 | 105 | - | 7.1 |
| BTC | $100 | 10x | 2R | 11.8 | 64% | -0.45 | 0 | 80 | - | 8.4 |
| BTC | $100 | 10x | none | 3.6 | 99% | -0.95 | 15 | 42 | 15.7 | 9.8 |
| BTC | $1,000 | 40x | 1R / 2R / none | 19.7 / 19.5 / 13.9 | 31% / 49% / 95% | -22.47 / -21.86 / -47.70 | 0 | 669 / 652 / 518 | - | 1.0 / 1.1 / 0.9 |
| BTC | $1,000 | 10x | 1R / 2R / none | 19.5 / 19.1 / 5.9 | 35% / 53% / 99% | -5.51 / -5.22 / -7.85 | 0 | 166 / 154 / 36 | - | 4.6 / 4.9 / 14.9 |
| ETH | $100 | 25x | 1R / 2R / none | 18.0 / 17.4 / 12.6 | 39% / 57% / 95% | -1.46 / -1.40 / -4.55 | 0 / 0 / 10 | 402 / 367 / 457 | 6.6 (none) | 1.8 / 2.0 / 0.9 |
| ETH | $100 | 10x | 1R / 2R / none | 15.8 / 14.1 / 6.0 | 45% / 63% / 98% | -0.54 / -0.49 / -1.36 | 0 / 0 / 20 | 130 / 104 / 83 | 9.4 (none) | 5.8 / 6.6 / 5.1 |
| ETH | $1,000 | 25x / 10x | all three | 8.0-18.6 | 25-99% | -6.0 to -35.1 | 0 | 71-446 | - | 1.1-6.9 |
| SOL | $100 | 20x | 1R / 2R / none | 17.3 / 16.9 / 12.4 | 39% / 58% / 96% | -1.21 / -1.12 / -3.89 | 0 / 0 / 8 | 321 / 287 / 384 | 6.1 (none) | 2.3 / 2.4 / 1.2 |
| SOL | $100 | 10x | 1R / 2R / none | 16.0 / 14.9 / 7.2 | 45% / 63% / 98% | -0.55 / -0.49 / -1.34 | 0 / 0 / 23 | 136 / 111 / 98 | 9.3 (none) | 5.1 / 6.3 / 4.0 |
| SOL | $1,000 | 20x / 10x | all three | 9.4-17.8 | 22-99% | -6.4 to -29.0 | 0 | 75-361 | - | 1.7-6.8 |
Verdict: all 72 variants lose money on every trade on average. No stop gives 94-99% winners and is the worst version: one liquidation wipes
100-1,000 wins. With a stop, the stop costs 2-30x the $1 win. Across all 72 variants, no stopped variant ever doubled; the no-stop $100 lives
doubled 1-31 times and were liquidated 42-1,025 times. Liquidation is 1.25-2.5% away at max leverage and 7.5-8.75% at 10x: BTC/ETH/SOL move that
far in a day many times a year.

## What this means for the bot
- Every 5m and 15m chart-canon technique loses after Hyperliquid fees (-0.06 to -0.34R OOS). The scalping canon has no edge here.
- The only by-the-letter survivor, VWAP reclaim/rejection on 4h with the 4h+daily trend, is +0.013R / +0.022R OOS: break-even, 0.3-0.4 trades a day.
  Expected month at 1.5% risk compounded: -11% to +16%, median -2.1% (24/7) / +1.8% (Alex windows) on the last third; max drawdown 21-24%.
- 1h volume spike, 1h FVG, 1h BOS, 1h Bollinger squeeze in Alex's windows are positive in both halves but have 21-36 OOS trades: paper only,
  re-test when the OOS count reaches 40.
- Cooldown after a stop: no reliable gain. Do not build it as an edge.
- The pro scalper's S1/S2/S3: all three lose in both halves, BTC alone and all three (-0.09 to -0.39R). Keep orb5_dir as published.
- The $1 / 5 min full-leverage scalp: median ruin 0.3-15 days in every variant.
