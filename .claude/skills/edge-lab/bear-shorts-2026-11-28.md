# Alex's bear-market short scalps, tested exactly (28 Nov 2026)

Alex: "BTC is in a bearish market; it will drop before it goes to 70K. Scalp WITH that: short only, while the market is bearish."
The one line tested: **SHORT ONLY, only while a BTC bear regime is on, on BTC/ETH/SOL perps, 1m/5m/15m/1h setups, Hyperliquid fees.**
Earlier tests (chartcanon, prorules, backtest, dipscalp) traded both ways with only a 1h+4h filter; they did not test this.

Code: `tools/supercomputer/hlscalp/bearshorts.py` (raw: `bearshorts-results.json`, 37,128 rows, 87 s; `python3 bearshorts.py sizing` ->
`bearshorts-sizing.json`). Live read: `hlscalp/bearnow.py` -> `bearnow.json`. Read-only, no keys, no orders.

## How it was run
- Data: cached Binance USDT-M 1m BTC/ETH/SOL, 2024-10-01 to 2026-11-23 (the hlscalp cache). Regimes from day 50 (SMA50 needs 50 closes): 734 days.
- Fill model = chartcanon/rules.py: post-only entry at the signal close fills only when a later 1m bar trades THROUGH it (2 min, cancelled
  if price runs 0.10% away); taker entry at the next 1m open. TP = resting maker. Stop / trail / time exit = taker + 0.02% slip.
  Maker 0.015%, taker 0.045%. Numpy fills asserted equal to rules.alo_fill / rules.walk1m on 3,000 random cases; the trail walker
  asserted equal to a plain loop on 3,000 cases, every run.
- Gates (calc.plan): net R at target >= 0.5 and fees <= 20% of target (trail/time use 1R for the gate); stop min 0.25%, max
  0.8/1.2/2/4% (1m/5m/15m/1h); not-late check where there is an edge. One position at a time per coin, and a joint book
  (BTC > ETH > SOL, one at a time) = "ALL".
- Exits: 0.75/1/1.5/2/3R, 1R chandelier trail, time (stop only, out after 30/120/360/1440 min for 1m/5m/15m/1h). Same max hold on R exits.
- Sessions: 24/7, and Alex's windows (schedule.py: Mon-Fri 22:00-01:00 full, 15:00-19:00 half size, Athens).
- **IS / OOS per regime: that regime's bear days in time order, first 2/3 = IS, last 1/3 = OOS.** Variant chosen on IS only, three
  ways (best IS avg R with IS n >= 40; same with IS n >= 80; best IS t-stat). **Survives = IS > 0 and OOS > 0 with OOS n >= 40.**
- Regime source = BTC for all three coins (his idea is about BTC); each coin's own regime also run as a check.

## 1. The bear regimes (BTC, closed bars only)
| regime | definition | days on | share of hours | OOS starts | BTC drift inside | ETH | SOL |
|---|---|---|---|---|---|---|---|
| none | every day | 734 | 100% | 2026-03-24 | -0.06%/day (-34% total) | -0.08 | -0.16 |
| a | daily close < SMA20 | 385 | 52% | 2026-03-23 | -0.11%/day (-35%) | -0.23 | -0.18 |
| b | daily close < SMA50 and SMA20 < SMA50 | 273 | 37% | 2026-02-26 | **-0.25%/day (-50%)** | -0.39 | -0.37 |
| c | daily lower high + lower low (2/2 fractals), close under the last swing high | 220 | 30% | 2026-06-07 | **-0.29%/day (-48%)** | -0.49 | -0.39 |
| d | 4h close < 4h EMA50 and (a) | 356 days touched | 43% | 2026-03-29 | -0.03%/day (-10%) | -0.17 | -0.05 |
| e | BTC < this week's Monday-00:00-UTC open and (a) | 325 days touched | 36% | 2026-05-16 | -0.00%/day (-0.5%) | -0.16 | +0.04 |
Drift = mean forward 1h return over the hours the regime is on, x 24. Down hours are ~50% in every regime: the drop comes from bigger
red hours, not more of them, which is why fast scalps fight noise even in a bear. (d) and (e) are "already down today" filters:
price mean-reverts inside them, the drift is gone.

Bear legs (runs of regime a, gaps <= 5 days merged, >= 20 days): 2025-02-02..03-23 (-14.5%), 2025-05-30..06-23 (-0.2%),
2025-08-19..09-08 (-3.6%), 2025-10-11..12-07 (-19.8%), 2025-12-13..2026-01-01 (-1.6%), 2026-01-21..03-02 (-22.2%),
2026-05-16..07-03 (-20.9%), 2026-07-25..08-17 (+0.6%), 2026-10-08..11-23 (-26.5%).

## 2. The setups (short only; signal on the bar close)
- **bounce**: below EMA20 (or the UTC-day VWAP), a bar's high tags the line, it closes back below as a red candle; stop above the last 3 highs. 1m/5m/15m/1h.
- **reject**: wick above the prior hour's high (ph, 1/5/15m) or prior UTC day's high (pdh, 5/15m/1h), close back below, red; first per period; stop above the wick.
- **breakdown**: 15m: range = last 16 bars (4h; 5m: 48 bars, 1h: 24), height 0.4-3%; a close below the low; within 6 bars a red bar tags
  the low (within 0.15%) and closes back below it -> short. Stop tight = above the retest bar; wide = low + half the range height.
- **lowerhigh**: a 3/2 pivot high under the previous pivot high with a swing low between (the bounce), red confirming bar; lh_break also needs the close under the pivot bar's low. 1/5/15m.
- **session** (Mon-Fri, 16:30 and 10:00 Athens): open_mkt = short the open, stop above the last hour's high; first_red = first 5m/15m candle red -> short its close;
  first_low = after the first 5m/15m candle, the first 1m close under its low within 60 min, stop above that candle's high.
- **failvwap**: below VWAP, a bar closes above it (reclaim), within 3 bars a red bar closes back below; stop above the high since the reclaim. 1/5/15m.
39 signal sets x 2 entries x 7 exits x 6 regimes x 2 sessions x 4 scopes (+ own-coin regimes).

## 3. Results
### How many variants pass both halves (IS > 0, OOS > 0, OOS n >= 40), out of all with IS n >= 40
| book | session | no filter | a | b | c | d | e |
|---|---|---|---|---|---|---|---|
| ALL (BTC+ETH+SOL) | 24/7 | 0 / 544 | 14 / 538 | 33 / 520 | 4 / 512 | 6 / 536 | 3 / 529 |
| ALL | Alex windows | 10 / 448 | 41 / 433 | **52 / 405** | 28 / 398 | 24 / 402 | 25 / 401 |
| BTC alone | 24/7 | 1 / 526 | 3 / 512 | 8 / 472 | 2 / 456 | 3 / 489 | 0 / 456 |
| BTC alone | Alex windows | 6 / 422 | 11 / 387 | 13 / 373 | 6 / 326 | 7 / 384 | 9 / 374 |
**His filter is real: short-only with no regime almost never passes; inside a bear regime, in his windows, 5-13% of variants pass.**

### By timeframe: 1m and 5m shorts lose in every regime (fees + noise)
1m (bounce EMA20, lower high, prior-hour rejection, failed VWAP): -0.17 to -0.45R IS and OOS in every regime, 3R or time exit, maker or taker.
5m: -0.07 to -0.34R almost everywhere; the few OOS positives (e.g. prior-hour rejection time-exit, regime e, OOS +0.17) were negative IS.
10:00 Athens session shorts lose in every regime (-0.19 to -0.50R). Everything that survives is 15m, the 16:30 New York open, or 1h.

### The two rules that survive and hold up (chosen on IS, OOS shown, ALL = BTC+ETH+SOL joint book)
| rule | regime | n | win | net R | IS (n) | OOS (n) | same rule, no regime | trades/day (OOS) |
|---|---|---|---|---|---|---|---|---|
| **R1 15m breakdown + retest, wide stop, maker, 3R, Alex windows** | **e** | 190 | 46% | **+0.280** | +0.273 (119) | **+0.290 (71)** | +0.112 (518) | 0.37 |
| R1 same | b | 186 | 45% | +0.230 | +0.200 (119) | +0.284 (67) | | 0.25 |
| R1 same | a / c / d | 245 / 154 / 207 | | +0.194 / +0.244 / +0.155 | +0.16 / +0.22 / +0.12 | +0.26 / +0.29 / +0.22 | | |
| **R2 16:30 open, first 5m candle low broken, short, out after 2h** | **b** | 155 | 43% | **+0.383** | +0.362 (109) | **+0.433 (46)** | **+0.003 (438)** | 0.17 |
| R2 maker entry instead | b | 161 | 40% | +0.387 | +0.296 (109) | +0.578 (52) | | 0.19 |
R1 was the IS pick (both by avg R and by t-stat) for ALL / regime e / Alex windows; R2 the IS t-stat pick for ALL / regime b.

Robustness, R1 (15m wide, maker, Alex windows):
- Positive in both halves in all five regimes, and every target from 1R to 3R and the time exit is positive in every regime
  (1R +0.03..+0.08, 2R +0.11..+0.20, 3R +0.16..+0.28; monotone). Taker entry: still positive at 2-3R (+0.07..+0.22).
- **24/7 it is ~0R (-0.05 to +0.00) and 5m/1h versions are ~0 or thin: the busy windows are half the edge, the regime the other half.**
- Per coin (alone, BTC regime e): BTC +0.128 (138), ETH +0.367 (96), SOL +0.422 (81). With each coin's own regime: ETH +0.277, SOL +0.422. BTC is the weakest.
- Bear legs (regime e): -0.03 (22), +0.46 (11), +0.07 (11), +0.42 (24), -0.16 (9), +0.44 (17), +0.16 (32), -0.42 (5), **+0.49 (29, Oct-Nov 2026)**. 6 of 9 legs up; the losing ones are the small sideways legs.
- Exits: 35 targets, 81 stops, 74 time-outs (6h). Median stop 0.98% (p90 1.7%).
Robustness, R2 (regime b):
- **Without the regime it is +0.003R and OOS -0.14R. The regime IS the edge** (this is orb5_dir's short side, only in a bear).
- Every bear leg with trades is positive: +0.98 (19), +1.17 (8), +0.60 (28), +0.11 (11), +0.29 (14), +0.81 (15), **+0.92 (15, Oct-Nov 2026)**.
- Per coin alone: BTC +0.169 (112), ETH +0.310 (113), SOL +0.570 (101). Positive in regimes a/b/c, negative IS in d/e (they flag days already sold off).
- No target: 78 stops, 77 time exits. Median stop 0.61%. Taker entry needs a stop >= 0.40% (fee gate); thinner candles are skipped.

Other IS picks that passed OOS but are thinner or break in a leg (paper only): 15m tight-stop breakdown regime a (+0.18R, n 304, OOS +0.16, ETH negative);
1h bounce into EMA20 / VWAP (regime a/d, time exit, +0.33/+0.37R but 24/7 version negative OOS); 15m prior-hour-high rejection (+0.06/+0.10R, losing legs);
15m failed VWAP reclaim regime e (+0.11R); 15m lower-high regime c (+0.15R, Oct-Dec 2025 leg -0.52R).

## 4. Money (compounded, -6% Athens-day floor; OOS = R1 from 2026-05-16, R2 from 2026-02-26)
| rule | sizing | full: final x, max DD | OOS: final x, max DD | $/day on $40 | $/day on $1,000 |
|---|---|---|---|---|---|
| R1 (e) | 1.5% risk, max 3x (5x/10x cap: identical, the cap never binds at ~1% stops) | 1.54x, 6.9% | 1.23x, 4.9% | $0.04 | $1.06 |
| R1 (e) | fixed 3x notional (risk 1-5.8% a trade) | 1.83x, 17.9% | 1.35x, 10.6% | $0.06 | $1.57 |
| R1 (e) | fixed 5x notional (up to 9.6%) | 2.53x, 28.6% | 1.61x, 17.3% | $0.10 | $2.49 |
| R1 (e) | fixed 10x notional (up to 19%) | 6.63x, 42.0% | 2.33x, 32.8% | $0.18 | $4.41 |
| R2 (b) | 1.5% risk, max 3x | 2.34x, 16.4% | 1.34x, 16.4% | $0.04 | $1.08 |
| R2 (b) | fixed 5x notional (up to 5.9%) | 6.57x, 28.6% | 2.16x, 28.6% | $0.11 | $2.85 |
| R2 (b) | fixed 10x notional (up to 11.8%) | 20.1x, 45.8% | 4.21x, 45.8% | $0.21 | $5.32 |
$/day = OOS geometric daily growth x account, per calendar day. Per bear-regime day it is ~1.8-3x that (R1 e: $1.87/day on $1,000 at 1.5%).
R1 + R2 together at 1.5% risk: about $2/day on $1,000, $0.09/day on $40. These are small edges with ~0.2-0.4 trades a day, not a daily income.

## 5. Now (live Hyperliquid, Sat 28 Nov 2026 15:16 Athens; `bearnow.py`)
BTC 59,183. Regimes: **a ON, b ON, c OFF** (lower high 81,177 -> 64,575, but the last swing low 57,257 is above 55,170), **d ON, e ON**.
Levels: prior UTC day high 62,207 / low 58,755 / close 59,897; today 60,243-59,000; weekly open 61,249; SMA20 65,208 (falling, 66,005 yesterday);
SMA50 74,316; 4h EMA50 61,039; today's VWAP 59,598; 120-day range 55,170-87,471. 15m 4h range now 59,000-59,631 (1.07%, valid):
R1's trigger is a 15m close under 59,000, then a red retest candle that tags 58,912-59,000 and closes back under 59,000.
Whales (tiers.json 12:22, positions re-read live): top-20 proven wallets on BTC **SHORT $24.9M vs LONG $11.7M** (biggest: Tier S 0x7fdafde5
short 380 BTC from 60,963; Tier S 0xecb63caa long 134 BTC from 59,237, a market maker per btc-whales).
Today is Saturday: Alex's windows and the 16:30 open are Mon-Fri, so the first live chance is Monday 30 Nov from 15:00 Athens.

## 6. The exact rules
**R1, bear breakdown short (15m)** - only while BTC's last daily close < its 20-day SMA AND BTC < this week's open (Monday 02:00 Athens).
On BTC, ETH, SOL 15m candles, one position at a time (BTC first): range = the last 16 closed 15m candles (4h), height 0.4-3%.
A 15m close below the range low = break. Within the next 6 candles, the first red candle whose high comes back to within 0.15% of the low
and that closes below the low = signal (abort if any close is above the range high). Only if that candle closes Mon-Fri 15:00-19:00 (half size)
or 22:00-01:00 Athens. Post-only short at its close, 2 minutes, cancel if price runs 0.10% lower first. Stop = range low + half the range height
(min 0.25%, skip if > 2%). Target = 3R resting maker. Skip if the entry is already more than half way from the low to the target.
Flat at market after 6 hours. 1.5% risk, max 3x.
**R2, bear New York open short** - only while BTC's daily close < SMA50 AND SMA20 < SMA50. Mon-Fri, the 16:30-16:35 Athens 5m candle:
after it closes, the first 1m close below its low within 60 minutes -> short at the next 1m open, stop 0.05% above the 5m candle's high
(skip if the stop is under 0.40% or over 1.2%), no target, flat at market 2 hours after entry. BTC, ETH, SOL, one at a time, BTC first.
Both run paper until Alex says otherwise: the Hyperliquid account is on hold (x/settings.json hyperliquid.hold = true). R1 is a
break + retest (reborn check 2); R2 is not, so it needs Alex's explicit OK as its own rule.
