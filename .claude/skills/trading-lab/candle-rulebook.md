# Candle rulebook (research 13 Dec 2026, sources: TA-Lib ta_global.c defaults, StockCharts ChartSchool, Bulkowski thepatternsite.com + S&C "Eight best-performing candles", Al Brooks glossary, LuxAlgo concept library)
Used by the pattern lab: /tmp/claude-0/s/243845055370/scratchpad/patterns (study.py = TA-Lib 61 patterns + custom SHRINK3/4, SWEEP, BOS, FVG_RETEST, SWEEP_BOS_FVG, DOUBLE, INSIDE_BREAK).

Thresholds (TA-Lib defaults, avg over prior 10 bars): long body B > avgB10; very long > 3x; short < avgB10; doji B <= 0.1 x avgR10; long shadow > B; very long shadow > 2B; very short shadow < 0.1 x avgR10; near <= 0.2 x avgR5; far >= 0.6 x avgR5; equal <= 0.05 x avgR5.
Trend context (ChartSchool): below/above EMA20 (10 for short-term), lower lows/higher highs. No minimum bar count is sourced. Confirmation: Bulkowski = close beyond the pattern's high/low; StockCharts = next 1-3 bars.

Bulkowski top-10 (daily US stocks, overall rank of 103): three black crows (78% bearish reversal, #3), evening star (72%, #4), inverted hammer (trade as BEARISH continuation 65%, #6), morning star (78%, #12), piercing line (64%, #13), three inside up (65%, #20), dark cloud cover (60%, #22), three white soldiers (82% reversal but stalls, #32), three outside up (75%, #34), three outside down (69%, #39). Also: bearish engulfing 79% reversal but weak follow-through; above the stomach 66%; three-line strike #1-2 but rare.
Near-random: hammer 60%, shooting star 59%, hanging man (59% bullish continuation), dojis ~50%, spinning tops ~50%, tweezers.

Alex's shrinking red candles: no source names or tests it. Nearest: Three Stars in the South (9 samples, rank 103/103). Shrinking-body patterns that ARE tested lean CONTINUATION: advance block 64% continuation, deliberation 77% continuation. Brooks: smaller bars with tails = momentum waning, but a long needs a bull signal bar and a buy stop above its high.
Intraday evidence: Duvinage, Mazza & Petitjean (2013), 83 candle rules on 5-min DJIA stocks: no edge after costs. Marshall, Young & Rose (2006): none on daily DJIA. -> every pattern must be proven on NQ/gold with costs.
Price action: sweep = wick through a swing/prior-day level and close back inside (context, not trigger); FVG bull L[0] > H[2], enter first return (CE = midpoint), invalid beyond the far edge; BOS/CHoCH on body close beyond a confirmed fractal swing; double top/bottom = close beyond the middle swing (Bulkowski: Adam&Eve DB 12% failure, Eve&Eve DT 20%).

## Pattern lab results (13 Dec 2026)
- study.py: 61 TA-Lib patterns + custom (SHRINK3/4, SWEEP, BOS, FVG_RETEST, SWEEP_BOS_FVG, DOUBLE, INSIDE_BREAK) x Nasdaq 15m..1d, gold 30m..1d x filters (none/trend/counter/htf daily/RTH) x with/fade x TP 0.25-1.5 ATR, SL 0.5-3 ATR, H 4/8/16 bars, 1-min path, costs. 105,456 cells.
- 85%+ win comes mostly from geometry: entering on EVERY bar with TP 0.5 ATR / SL 3 ATR already wins ~84% (and loses money). Only cells beating that baseline by 5+ win points in IS and OOS counted: 148. Re-checked on separate Yahoo futures data incl. the never-seen year Jul 2024-Jun 2025: 43 pass.
- Daily patterns over 25 years (Yahoo 2000-2025): the high-win daily cells FAIL (e.g. NQ belt hold 85% but -$8.8/trade).
- Best validated (win% Dukascopy IS / OOS / Yahoo never-seen year): NQ 2h ADVANCE BLOCK traded as continuation (buy; shrinking green candles keep going up), TP 0.25 ATR SL 3 ATR, H16: 96.6% / 100% / 97.6%. NQ 12h closing marubozu follow (TP 0.25 SL 2, H8): 93.4% / 92.3% / 88.9%. NQ 2h inside-bar break against the daily trend, fade (TP 0.25 SL 3): 97.3% / 97.5% / 91.9%. Gold 12h short line follow (TP 0.25 SL 1): 86.5% / 90% / 86.2%.
- machine.py v1 (Yahoo hourly Jul 2024-Dec 2026, one position at a time, size = $2,000 / full stop, max 15): NQ 334 trades, 95.5% win, +$23,880 ($193/wk), worst trade/day -$1,918, avg 2.4 micro. Never-seen year alone: 129 trades 93.0% +$4,571. Gold with the $500/day rule: 69 trades 82.6% -$129 (fails: the $500 limit allows only 1 micro and wide stops).
- Alex's shrinking-red-candles reversal: SHRINK3/4 not among the validated edges; shrinking candles in a move lean CONTINUATION (advance block, Bulkowski 64%).

## Machine v2 (13 Dec 2026) — only rules that pass ALL FOUR tests
Tests: tuning period (Jul 2025-Jun 2026), last 6 months, never-seen year Jul 2024-Jun 2025 (Yahoo), 2020 COVID crash (Dukascopy Jan-Jul 2020).
196 candidates -> 46 pass 2020 -> 13 pass all four (results/pass4.json).
- KEEP: Nasdaq 2h ADVANCEBLOCK fade = three shrinking green candles -> BUY, take 0.25 ATR, stop 3 ATR, max 16 bars.
  Machine v2 (Yahoo hourly Jul 2024-Dec 2026, size = what is left of the $2,000 day / full stop, cap 15):
  118 trades, 98.3% win, +$12,998 (~$105/wk), 2 losers (10 Feb 2025 -$418, 5 Nov 2025 -$1,552), worst day -$1,429, avg 2.9 micro.
  Per period: 2024-25 97.5% +$4,815 | IS 98.2% +$5,565 | last 6m 100% +$2,618. 2020 crash: 96.3% win, +$22/trade/micro.
- DROPPED: 12h closing marubozu (loses in 2020), 2h inside-bar break (sized it loses -$4,402), 4h rickshaw man (last 6m negative).
- Gold 12h spinning top passes all four (90-96% win) but its stop is 61+ pts = $608 on ONE micro, more than the $500 day (rule 41). Not tradeable under the rule.
- Profit is limited by the wide 3 ATR stop vs the $2,000 day, not by the cap.
- 13 Dec, Alex: "30 micros minimum". At 30 micro the $2,000 day allows a full stop of 33 pts at most.
  Advance-block rule with stops 15-31 pts (144 settings): best is 55% win (stop 31, take 30); the 98% exists ONLY with the 3 ATR (~339 pt) stop.
  Searched every 15m/30m/1h cell (median ATR 26/38/55 pts) for stop <=33 pts AND >=85% win in tuning, last 6m and 2020: ZERO found.
- 13 Dec, Alex: "hold longer, eat all the trend" + "full move per day should make at least 1k on 20 micros".
  ride.py (98% signal small, add to 30 micro at +ADD with stop at whole-position break-even, trail): +$650/day in 2020-22 (605 days) but NEGATIVE in tuning year and last 6m (-$100/day). Not consistent.
  daily1k.py (one trade/day, 20 micro, take 25 pts = +$1,000, stop 48 pts = -$2,000, 8 direction rules x 4 entry times 09:30-11:30 NY):
  wins 56-75% but break-even needs ~67%; every rule is within about +-$100/day. Only one positive in all three periods: 11:30 NY, daily EMA20 and overnight agree -> +$84 / +$67 / +$30 per day, 69-70% win, trades ~half the days.

## Candle-type machine (13 Dec 2026) — WITHDRAWN: LOOKAHEAD BUG
**The daily rules below read TODAY's unfinished session (index -1 instead of -2). Fixed and rerun: ZERO daily, 1h or 2h combos survive.
Live replay from Yahoo (yesterday's real candle) gave 52% win, -$5,060 in the last 6m. Do not use the table below.**
(old, invalid:)
combos.py: every candle -> 1 of 21 types (doji x wick | up/down x body small<0.3ATR / mid / large>0.8ATR x wick top/bottom/none).
All 1-3 candle combos on 1h, 2h, daily, learned on IS, checked on last 6m and 2020+ (Dukascopy). 9 combos >=80% in IS, 4 survive both checks, all DAILY:
- Yesterday a BIG GREEN day (body >0.8 ATR, no big wick), close above daily EMA20 -> LONG at 11:30 NY (18:30 Athens).
- Yesterday a MEDIUM RED day, above EMA20 -> SHORT at 10:00 NY (17:00 Athens).
- Yesterday a MEDIUM RED day, below EMA20 -> SHORT at 12:30 NY (19:30 Athens).
One trade a day, 20 micro, stop 48 pts (max loss -$1,980, rule 42 holds), flat 16:45 NY. Trades about 1 day in 5.
| take | tuning yr | last 6m | 2020+ (622 days) |
| 25 pts | 88% win, $+128/day | 93%, $+156/day | 79%, $+67/day |
| 40 pts | 81%, $+180/day | 82%, $+195/day | 75%, $+125/day |
| 60 pts | 75%, $+251/day | 71%, $+236/day | 72%, $+191/day |
| 100 pts| 62%, $+292/day | 64%, $+356/day | 69%, $+288/day |
Per trade (TP 40): about +$850-910 average.

## candle-reader (tools/candle-reader/reader.py, 13 Dec 2026)
Reads Yahoo NQ=F: yesterday's daily candle type, the last three FINISHED 2h candles (18:00 NY anchor), and the plan from the only
validated rule: 2h advance block (shrinking green) -> BUY next 2h open, take 0.25 ATR, stop 3 ATR, size $2,000 / stop, max 15.
Live signals match the backtest data: 6 of 7 since 15 Oct 2026 (15 Oct 14:00, 27 Oct 08:00, 9 Nov 10:00 + 12:00, 19 Nov 04:00, 8 Dec 00:00 NY).
Lesson: a daily-candle key at entry time must be the session BEFORE today (bars.htf_index / te <= entry), never searchsorted(start)-1.
- 13 Dec, full Dukascopy 2020-2026 test of the 2h shrinking-green (advance block) BUY rule, size $2,000/stop (max 15):
  2020 94.3% +$2,163 | 2021 100% +$6,963 | 2022 92.7% -$511 | 2023 88.4% -$1,517 | 2024 95.6% +$3,785 | 2025 92.9% +$435 | 2026 100% +$6,247
  ALL: 325 trades, 95.1% win, +$17,565 over 7 years (~$2,500/yr). Every loser is about -$1,700 to -$2,000 (one full 3 ATR stop) and wipes ~15 winners.
  Verdict: win rate real and stable (88-100% every year); profit small and two years slightly negative.
- 13 Dec, Alex asked for the SELL side too. Plain "3 shrinking candles" (each body smaller, same colour), 2h, 2020-2026, take 0.25 ATR stop 3 ATR:
  shrinking GREEN -> BUY 573 tr 93.5% +$13,941 (only profitable direction) | shrinking RED -> SELL 328 tr 90.9% -$9,745 |
  shrinking RED -> BUY (bounce) 299 tr 90.6% -$10,556 | shrinking GREEN -> SELL 529 tr 90.2% -$12,665. Daily-trend filter does not rescue the sells.
  Every version wins ~90%; only the BUY after shrinking green makes money (Nasdaq up-drift). No sell rule.

## Big moves, last 6 months, both instruments (13 Dec 2026, bigmoves.py) — learn 2020-11 Jun 2026, TEST 12 Jun-11 Dec 2026 only
Candle types of finished daily/4h candles (no lookahead). Nasdaq 20 micro, stop 48, targets 100/150/240/hold. Gold rule 41 (stop = 20% of take, $500).
- NASDAQ: 22 rules learned (n>=20, t>=2); only 5 fired 3+ times in the test, 1 of 5 stayed profitable. Machine (top 40): 17 trades, 24% win,
  -$7,980 (-$61/day), max drawdown -$3,960, burns: 6 on a $2k wallet, 3 on a $5k wallet. Top 5: 3 trades +$1,980, 1 burn on $2k. NOT WORKING.
- GOLD: 6 rules learned; 2 fired 3+ times, both profitable. Machine: 10 trades on 131 days, 40% win, +$3,452 (+$26/day), worst day -$482,
  max drawdown -$939, 0 burns on $2k and $5k. Best: 03:00 NY (10:00 Athens) after a BIG GREEN 4h candle above daily EMA20 -> LONG, stop 6 / take 30,
  1-micro-to-8 sizing for $500: 4 trades 50% +$3,161. Small sample; paper only.
- 13 Dec, Alex: "play different, don't trade the same rules" -> adaptive.py: every Monday re-rank all candle readings by the last
  LOOK weeks, trade the TOP positive ones next week. Test 12 Jun-11 Dec 2026 (24 settings each; choosing the best one here is itself a fit):
  NASDAQ 14/24 settings positive, very sensitive: best look 26w top 1: 10 trades 40% +$21,992 (+$168/day), 1 burn on $2k / 0 on $5k;
  wider picks (top 10) burn a $2k wallet 7-16 times. GOLD 18/24 positive, steadier: look 8w top 3: 22 trades 41% +$6,301 (+$48/day),
  max dd -$1,732, 0 burns; look 4w top 1: 12 trades 42% +$4,629, 0 burns. Win rates 30-45% (big-move style), worst day -$482 (rule 41 holds).
- Same two adaptive versions TOGETHER on an exact Lucid 150K model (100 micros, $5,000 EOD trail locking at start+$100, soft DLL $3,000),
  12 Jun-11 Dec 2026: 32 days with a trade, +$28,293 (end $178,293), never burned, closest to the floor $2,257, worst day -$1,980,
  best day +$16,052 (57% of the profit in ONE day: check Lucid's payout consistency rule). Versions were picked on this same window.
- 13 Dec, Alex: Nasdaq alone on Lucid 150K, 20-30 micro. 24 adaptive versions, 12 Jun-11 Dec 2026, exact Lucid 150K ($5k EOD trail, lock +$100, DLL $3k):
  20 micro: 7/24 profitable and never burned; 30 micro: 5/24. 17-19 versions BURN, mostly in the first weeks (3 stops in a row = -$5,940 > $5,000 room).
  Survivors are the 26-week look-backs: best (26w top 1 min 5) 20 micro +$21,992 / 30 micro +$32,988, 10 trades, 40% win, but ONE day (+$16,052 / +$24,078)
  is most of it; closest to the floor $3,020 (20) / $2,030 (30). 30 micro breaks rule 42 (one stop -$2,970).

## Trend-only, validated-candle system (13 Dec 2026, Alex: "only enter with validated candles, never reverse trades") — validated.py
Direction only with yesterday's daily close vs a rising/falling EMA20 (+ optional 4h agree); pullback of 2-3 candles; validation candle
(trend colour, body >= 0.5 ATR, closes beyond the previous candle); stop past the pullback; NQ 20-30 micro only (skip if smaller), gold rule 41.
No new trade once the day is red. Learn 2020-11 Jun 2026, test last 6 months, Lucid 150K model:
- NQ best (15m, pull 2, daily+4h, take 5R): learn 265 tr 24% win +$27,733 (~$4,300/yr); test 7 tr 29% +$8,658; BURNS Lucid 150K 22 Sep 2026.
  Every NQ version with 20+ micro burns the Lucid in Sep 2026 (3 stops in a row = -$6,000 > $5,000 room).
- GOLD best (1h, pull 2, daily+4h, take 5R): learn 198 tr 37% +$11,081; test 13 tr 38% +$1,022, never burned (closest $2,956).
- Win rates 18-38%: confirmed-trend entries are big-move trades, not high-win-rate trades.

## One big Nasdaq move a day, 10 micro, Lucid 50K Direct ($2,000 EOD trail) — bigday.py (13 Dec 2026, Alex: "2,000-3,000 per day")
Opening range 15/30/60 min from 09:30 NY, first close outside -> side (optional daily-trend filter), stop range/40/80 pts, exit hold/trail/take. 108 versions.
- Best LAST MONTH (11 Nov-11 Dec): OR 15m + trend filter, stop = range, hold to 16:40: 9 trades 44% +$27,632 = +$1,201/day, but one day +$20,624;
  same rule over 6 months: -$1,372, the $2k wallet burns 24 times. Not a system.
- Best over 6 MONTHS: OR 30m, stop 40, take 200: 126 trades 21% +$7,205 (+$55/day), 4 burns; last month +$4,910 (+$213/day), 0 burns.
- No version made $2,000-3,000/day; none ran 6 months on a $2,000 EOD wallet without burning.

## 1-2 day Nasdaq swings, 10 micro, $2,000 EOD wallet — swing12.py (13 Dec 2026, Alex: "MNQ moves in one-two day directions, catch them")
Flip on a 1h close beyond the last 4h swing high/low (2-bar pivots, NY hours 10:00-16:00 closes), hold overnight, stop / trail / max days.
- Last 6 months (12 Jun-11 Dec 2026), best: stop 100, trail 200, max 3d: 141 tr 36% +$74,065 = +$565/day, 0 burns (best trade +$22,758).
  Last month only +$85/day. 7 of 108 versions had 0 burns over the 6 months.
- Same rule year by year (burns on a $2,000 EOD wallet): 2020 +$62/day (5) | 2021 -$14 (6) | 2022 +$169 (1) | 2023 +$12 (7) |
  2024 +$318 (7) | 2025 -$170/day (25 burns) | 2026 +$556 (7). Stop 60 / trail 200 / max 1d: positive 6 of 7 years (2025 -$83/day), ~+$92/day
  over 7 years, but burns a $2,000 wallet 0-16 times a year. Big swings carry it; the $2,000 cushion is too thin for its losing streaks.

## Confluence system, Nasdaq 2026 (13 Dec, Alex: "validation candles, Fibonacci and FVG all together") — confluence.py
Direction = 15m close beyond the last 4h swing (leg = swing to running extreme); pullback into a fib zone; (optional) a 15m FVG of the leg
inside the zone reached; validation = 15m trend-colour candle, body >= 0.3 ATR, closes beyond the previous candle -> enter next open.
Stop under the pullback (cap 60/100 pts), target leg high (1.0) / 1.272 / 1.618 / trail 200. 10 micro, $2,000 EOD wallet. 2026 = 245 days:
- ALL 48 versions positive in 2026. Most profit: fib 0.382-0.618, no FVG, target 1.0: 214 tr 23% +$93,684 = +$382/day, 5 burns.
- Fewest burns: fib 0.5-0.786 + FVG, target 1.0: 84 tr 20% +$54,969 = +$224/day, 1 burn | fib 0.618-0.786 + FVG, trail 200: 40 tr 38% +$46,578 = +$190/day, 1 burn.
- Win rates 12-38%: profit comes from few big winners (best +$18k-$29k). Not yet tested on 2020-2025.
- Confluence on the REAL Lucid 50K Direct rules (fixed DLL $1,200 -> 60% of peak EOD profit above $52,100; MLL $2,000 EOD), 2026:
  fib 0.382-0.618 / target 1.0: +$104,776 = +$428/day, 4 burns (Jan-Mar), caught 21 of 54 big runs (>= 500 pts) with a winner.
  fib 0.618-0.786 + FVG / trail 200: +$47,939 = +$196/day, 1 burn, caught 8/54. Alex: "you don't catch the good runs" -> true, 33/54+ missed.

## Indicator-gated runner (13 Dec 2026, Alex's chart: EMA 9/21/50 + VWAP + MACD + RSI + FVG) — runner.py
Gate (2h): EMA9>21>50, MACD>signal, 50<RSI<75 (mirror for shorts) + 15m close beyond session VWAP; chop block |EMA9-EMA21| < x ATR;
entry = 15m validation candle after a pullback (EMA21 / fib 0.382-0.618 / FVG) or (option) the fresh gate; exit = 2h close back
beyond EMA21 or EMA9; real Lucid 50K Direct rules (DLL $1,200 -> 60% of peak, MLL $2,000 EOD), 10 micro.
- 2026 best (no chop block, no fresh catch, stop <= 100, exit EMA21): 201 tr 29% +$96,445 = +$394/day, 6 burns, best trade +$29,562.
  The chop block and the "mandatory fresh catch" both LOWERED 2026 profit and ADDED burns.
- Same version by year: 2020 -$57/day (17 burns) | 2021 -$3 (9) | 2022 +$80 (5) | 2023 -$74 (15) | 2024 +$173 (4) | 2025 +$184 (6) | 2026 +$394 (6).
  7 years ~ +$174,600 (~$25k/yr) but 4-17 burns of a $2,000 EOD account every year.
- Alex's screenshot 13 Dec: TradingView "Order rejected: cannot place order outside of market hours" = Sunday, CME closed until 18:00 NY (01:00 Athens).
- 13 Dec, Alex: "2026 only, double the size, stop loss 200, catch the momentum pop, ride it" -> ignite.py, read as 20 micro + $200 max loss
  (= 3.5 pts of price + 1.5 cost; 200 POINTS at 20 micro would be -$8,000). Pop candle on 1m/15m with the 2h EMA/MACD/RSI gate + VWAP side,
  body >= 0.8-1.2 ATR, close in the outer 25%, breaks the 10/20-candle high/low, volume >= 1.5-2.5x; break-even then trail.
  72/72 versions "profitable" in 2026 but 3-6% win: best 1m: 55 tr 4% +$22,972 (+$94/day) where ONE trade is +$22,301 (the rest ~ +$671).
  A 3.5-pt stop is inside the normal 1-minute noise: almost every entry is stopped. Not a system.
- 13 Dec 2026, pyramid (Alex: "on the halfway riding the day trend on a dip you add 30 micros"), 2026, 10 micro base + 30 micro add, real Lucid 50K Direct rules (pyramid30.py). Add after +ADD pts, on a counter-trend 15m candle then a validation candle, stop to break-even; no new trade after a paid leg until the trend flips. Base without add: $394/day, 6 burns. Add at +250 (stop<=100): $258/day, 3 burns. Add at +150: $349/day, 13-14 burns. Add at +80: about $0/day, 16-25 burns. Dip-extreme stop instead of break-even: -$41k to -$141k. Trades WITH an add make +$190k to +$234k, but the other trades get much worse than in the base run (still being traced). Verdict so far: the add does not beat the base system.
- 13 Dec 2026, GOLD with full 1m history 2020-2026 (gold Apr 2023-Dec 2024 downloaded today), rule 41 sizing ($500 day, max 15 micro, MGC $10/pt, 0.71 pt cost), Lucid 50K $2,000 EOD wallet. runner_gold.py (indicator gate): best 5 micro stop<=9 chop0.15 fresh EMA21: 2026 +$134/day 4 burns, but 2020 -46, 2023 -27 $/day, 6-9 burns; worst day -$971 (overnight hold breaks the $500 day). 10 and 15 micro need 3-4.5 pt stops and lose. swing12_gold.py: best swing4h NY 5 micro stop 10 trail 60 max 1d: 20 +43, 21 -36/10 burns, 22 -20, 23 +1, 24 +19, 25 +34, 26 +123/0 burns ($/day). Verdict: gold systems only pay in the 2025-26 uptrend; not robust across years.
- 13 Dec 2026, GOLD NY->Asia combo (Alex: fib + NY to Asia + VWAP + FVG + 9 EMA + candle watch, out at -$200 then enter again), gold_combo.py, 2026 only. Bias = opposite of NY 09:30-16:00 move (>= 0.25 ATR day), entries 18:00-03:00 NY on 15m: VWAP side + EMA9 side + pullback (fib 0.382-0.618 / FVG of the Asia leg) + validation candle; $200 price stop, re-enter, day stop $450, flat 09:15. Bug fixed (trades after the entry window were unmanaged). Best 15 micro FVG hold to 09:15: +$112/day, 57 trades 11% win, 6 of 40 days up, 2 burns, worst day -$613, one day +$15,930 carries it; last 3 months +$10,389. 5 micro fib: +$56/day, 0 burns. 69/144 versions positive. Verdict: a $200 stop on gold is inside the noise (1.3 pts at 15 micro); profit comes from a handful of big nights.
- 13 Dec 2026, GOLD 04:00 NY entry, TP 20 pts (the old 80%+ system), 2026, 10 micro (myway/daily.py). trend mode no stop: 75 tr 85% win +$129/day but worst trade -$23,007 (would burn any account; closed-trade burn count hides it). With $500/$1,000/$2,000 stops every version loses (-$9 to -$74/day, 8-18 burns). Worst move against per trade: median 24 pts, 90th 113, max 250; winners dipped up to 176 pts. Only no-burn sizing: 1 micro on a $2,000 drawdown (99% of trades clear, the 250-pt one touches it) or 2 micro on a $5,000 drawdown (150K, 100% clear) = about $26/day. The 80% win rate exists only because there is no stop.
- 13 Dec 2026, GOLD strategies learned from YouTube transcripts and backtested on 2026 (workflow wf_517b6723-8e5, scripts tools/supercomputer/edgetests/patterns/yt/bt_*.py), Alex caps ($500 day, 15 micro, $2,000 EOD):
  - Peachy Investor NY 30-min ORB (08:20-08:50), 50% retrace, target ORB edge (T8rBjP1SLko): literal loses (-$1.4k to -$3k, 61% win). Filtered (strict long-wick reaction at 50% + 1h EMA50 trend): 25 trades, 80% win, +$2,407 (3 mic) / +$2,813 (5 mic), 0 burns; uncapped 15 micro +$15,093, 0 burns, worst day -$2,187. Stop ~11 pts so caps allow ~4 micro.
  - Trade with Pat 09:30 15-min ORB, 5m close outside, limit at broken edge, daily trend filter (9J2fkhpyHdA): SMA50 filter target 0.5x range 74-76% win, capped +$4,811, 0 burns; uncapped 15 micro +$44,076 ($180/day) 3 burns worst day -$5,384. Avg win $175 vs avg loss $416.
  - QuantCrawler Asia 30-min ORB 18:00 (jHEXI0JQtn0): 31-38% win, best +$5,312 capped, last 3 months negative.
  - Trap To Trend Asia box sweep at London: 7-12% win, loses everywhere. Trading Tiger "Diamond Bullet" (ICT silver bullet): loses (53% win, 6-61 burns). Modern Scalping EMA9/21+VWAP 1m/5m pullback: no edge, cost 0.21R kills it, -$20k to -$370k.
  Verdict: only the two NY opening-range systems have 74-80% win rates; under the $500 cap they make $10-20/day because the gold stop (~11 pts) forces ~3-4 micro.
- 13 Dec 2026, VETERAN TRADERS (workflow wf_42a1fd1f-45a, scripts tools/supercomputer/edgetests/og/), tuned Jan-Jun 2026, TEST Jun-Dec 2026, Lucid accounts:
  Williams volatility breakout NQ: thin edge, TEST +$40/day 10 MNQ 50K Direct (4 burns). Williams Oops: best gold 150K risk $1k TEST +$401/day but full 2026 +$203/day 2 burns; NQ loses. Crabel ORB+stretch: best OG on NQ, 150K risk $1k TEST +$66/day, 2026 +$85/day 0 burns. Crabel NR4/NR7: loses. Smash Day: $0-40/day. Fisher ACD: breaks out of sample. ACD C-reversal Fridays: rare trades. Raschke Holy Grail: $11-32/day, loses 2025. None near $1,000/day.
  Their shared rules: risk 0.5-2% per trade (on prop = % of the DRAWDOWN, not the headline), size from the stop, small size + big moves, get out if it does not work immediately, partial early + trail, few trades make the year, their own edges decayed (Williams/Fisher/Crabel say so). YouTube transcripts blocked from this sandbox (bot check); rules taken from their books/articles.
- 13 Dec 2026, $1,000/DAY SEARCH (workflow wf_e6edc325-bff, scripts tools/supercomputer/edgetests/k1000/), tuned Jan-Jun 2026, TEST Jun 12-Dec 11 on fresh accounts, 4 Lucid models, ~17,500 NY-open rule sets + 48 swing sets + 1,128 gold sets + portfolios:
  - Only "hit": NQ overnight-range break 09:30-09:59 + 1 pyramid add, 15 pt stop, cushion sizing to 50/unit on 150K: TEST $2,419/day 0 burns, independently reproduced; BUT 12% win and 5 Nov 2026 (-1,490 pt crash) is $264k of $305k; without that day $321/day; 2025 -$78/day 4 burns; eval never passes (40% consistency). LOTTERY.
  - Robust bests: NQ power hour 54% win $106-183/day TEST; gold Asia range break stop at mid 61% win, 150K 5 micro $138 TEST / $266 2026, 0 burns all windows incl 2025 (most robust found); C3 trend-break portfolio $46-92/day 0-1 burns.
  - Why $1,000/day is out of reach: $/day <= (avg day / worst day) x day limit; and a fresh account needs max drawdown <= room; robust systems have drawdowns of 15-60 average days. Full-2026 numbers look better only because Jan-Jun built cushion.
