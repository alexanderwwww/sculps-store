---
name: reader
description: Alex's candle-reading project (Dec 2026) - the one simple indicator that reads Nasdaq like a human (where price goes next, when it touches the fair value gap, on every timeframe). His rules, the 1,440+ factor study, the FVG touch study and what each test proved. Load before touching tools/reader, the factor study, or any "read the candles / guess the next move" request.
---
# reader - Alex's rules and the plan (25 Dec 2026)

## Alex's market rules (his words, saved as he said them)
- **New York runs volume.**
- **Asia flips.**
- **London decides direction.**
- When the character changes (a move one way, then one strong opposite candle that swallows the last few), the next move is obvious (his 24 Dec 1m screenshots: 13:11 big green swallowing 3 reds after a drop -> up; 12:22 stall at the top then a big red closing below the little range -> down).
- Price will come back and touch the fair value gap: show WHEN and WHERE.
- They liquidate everything and chop, they break barriers: the read must update constantly as every candle prints and stay flexible (no fixed level is sacred).

## How he wants it built (order matters, do not skip ahead)
1. Gather all day-trading + Nasdaq knowledge (candles, sequences, market-maker moves, sessions, FVG/retests, structure, volume, VWAP, time) as at least 1,440 measured factors on all NQ data (2020 -> now).
2. Connect the dots: a network of questions and answers (which factor, in which session, after which move, leads where).
3. Learn the pattern recognition from that, save it here.
4. Only then make the complex simple: ONE indicator that shows the next moves and the FVG touch (time + place) on every timeframe.
- "Do what I say, not what you imagine." No extra features he did not ask for. Build only after the study.

## Results so far
- tools/reader/reader.pine (all-in-one, live odds): NQ 2026 reads direction 52-54%, trades lose. Not good enough.
- Swallow / character change as a fixed rule (choch_bt.py): 1m loses in every setting; 5m/15m flip between profit and loss by setting and half-year. Not proven alone.
- power.pine: power-volume candles 49% win on 15m/1h 2026, small edge; stop hunts alone lose (20-21%).

## Factor study (25 Dec 2026, tools/reader/study/factors.csv, NQ 5m 2020 -> Dec 2026, 1h and 4h outcome in ATR)
- 4,820 factors measured (1,191 base: 61 candle patterns x bull/bear x trend, 775 sequences, anatomy, momentum, EMAs,
  RSI, volatility, volume, 30-min time slots, prior day/week, Asia/London/NY levels + sweeps + breaks, power of 3,
  VWAP, FVG formed/retest/inside, BOS/CHoCH, swallow candles; then each asked again in Asia / London / NY /
  NY after London up / NY after London down).
- Only 166 pass a strict test (500+ cases, same direction in 6-7 of 7 years including 2026, t >= 4).
- What actually moves Nasdaq: strength continues in New York, especially after London went up (top-fifth momentum,
  far above EMA50/200, above the NY first-hour / opening-range high -> +0.2 to +0.3 ATR next hour, 56-58% up, 7/7 years).
  Above the Asia high during Asia -> +0.39 ATR. London sweeping the prior day high -> -0.29 ATR. Monday leans up.
  Single candle patterns and sequences alone are mostly noise.
- Alex's rules measured on 1,790 days: Asia moved opposite the previous NY session 52% of days; NY went London's
  way 51% (48-54% each year); NY = 52% of the day's volume (London 21%, Asia 11%). "NY runs volume" is true;
  "Asia flips" and "London decides" are a coin flip as day-level rules.
- FVG touch (fvgtouch.log, 2020-2026): 94% of gaps (>=0.2 ATR) get touched again, 66-68% within 5 candles,
  82% within 20, median wait 2 candles, same on 5m/15m/1h and in 2026. Gaps formed in NY are touched least
  (90-91%, 1h median 3 candles); gaps against the 50-EMA trend most (96-97%).
- Bug fixed: bars.hour is int8, hour*60 overflowed. Always .astype(int) before time maths.

## Alex's day cycle, tested (daycycle.py, 1,785 NQ days 2020 -> Dec 2026; Asia 18-02, London 02-08, NY 09:30-16 NY time)
His words: "Asia flips and burns, chops, then continues. Then London takes the wheel, burns. Then the big ones come."
- The SHAPE is true: Asia trades through its early (18-20) high or low 95%; London takes exactly one side of the Asia
  range 73% (both 15%); NY range bigger than Asia and London 89% (medians: Asia 86 pts, London 100, NY 226).
- The DIRECTION steps alone are a coin flip: early Asia against prior NY 51%; Asia ends in prior NY direction 48%;
  NY follows London's move 51%; London burned Asia high -> NY down 47%.
- The one lean: London burns the Asia LOW only and closes 08:00 back above it -> NY closes up 58% (248 days, 2026 59%).

## Traded (reader_trades.py, NQ 5m 2020 -> Dec 2026, 1 micro, 0.5 pt cost)
- A) London burned Asia low + closed back above -> buy 09:35 NY, stop under London low, 2R: 248 trades, 42% win,
  +$4,404/micro over 7 years (~$630/yr); 2025 +$3,034, 2026 -$204, 2022 -$221. Best of the three, small, 2026 flat.
- B) London up + above NY first-hour high at 10:35 -> buy, exit 16:00: 98 trades, +$120 to +$405 total. Noise.
- C) Trading back to the FVG edge: ~46,000 trades, -$110K/micro. The touch happens (57% with 2x stop) but losers are
  bigger. FVG touch is a map (where price goes), never a trade on its own.

## 3 trades a day, 15 micro (reader_3pd.py) and the live strategy (tools/reader/reader-live.pine)
- A+B+C first 3 per day: -$160,878 over 7 years (gap trades kill it). A+B only: +$55,483 but a single A trade lost
  $9,483 (stop under London low too wide), breaking rule 42.
- With "skip a trade whose stop costs > $2,000" (15 micro): A+B 136 trades, 35% win, +$21,391 over 7 years, worst day
  -$1,953, biggest drop -$12,221; 2025 -$8,650, 2026 -$1,507. Not proven for real money.
- reader-live.pine = TradingView paper strategy with exactly these rules (A, B, 15 qty, 3/day, $2,000 cap, -$2,000 day
  stop, flat 15:55 NY) plus the day stage, London state and NY size panel. Compiles on TradingView's compiler.

## Closed (25 Dec 2026)
Alex: "You give me an indicator that loses? ... Forget it. Go clean." power.pine, reader.pine and reader-live.pine were removed (in git history before this commit). The studies in tools/reader/study stay as the record of what was tested. Never hand Alex an indicator or strategy whose own backtest loses.

## Observe -> validate -> enter (ove.py, 25 Dec 2026) - Alex: "test it like a trader"
- 5m: only 1 of 34 in-sample winners also won both 2025 and 2026. 1m (his screenshots' timeframe): 17 of 59.
- Best on 1m: London burned the Asia HIGH only + closed back inside -> in NY wait (up to 60 x 1m) for a swallow candle
  down -> sell, stop beyond last 3 candles, target = next liquidity. 2020-24 194 trades 65% win +$82,133;
  unseen 2025 69% +$32,647; unseen 2026 65% +$18,037; positive every year; worst day -$1,908 (15 micro).
- Replay on 22-24 Dec (Hyperliquid XYZ100 1m, replay1m.py): 5 trades, 0 wins, -$5,362. In 3 of 5 the direction was
  right (23 Dec 17:05 sell, 24 Dec 19:53 sell, 22 Dec 20:41 buy) but the stop (last 3 candles) sat inside the burn noise.
  Next to test: stop beyond the burn's extreme (where the liquidity was taken), not the last 3 candles.

## Alex's plan (25 Dec 2026, alexplan.py): 16 micro, 2 setups/day, re-enter once if stopped
- 1) NY->Asia: after the NY close, NY high/low burned + 1m swallow -> enter, stop beyond the burn, ride to 02:00 NY.
  1,157 trades, 25% win, +$58,851 over 2020 -> 18 Dec 2026; years +18,090 / +13,120 / +674 / +3,086 / -7,624 /
  +24,748 / +6,758 (2026). The part that works.
- 2) London direction at 08:00 NY (15:00 Athens), hold to 15:00 NY: 1,551 trades, -$4,618; swings -$46,572 (2026)
  to +$55,930 (2025). Coin flip, as the day-cycle test said (NY follows London 51%).
- Both together: +$54,234 but a -$116,632 drop. Not tradeable as one plan.

## Same plan on gold (alexplan_any.py gold, 1m 2020 -> 18 Dec 2026, 0.2 pt cost)
- 16 micro, $2,000 caps (as Alex asked): +$117,731 but +$143,224 of it is 2026 alone (Asia burn +$125,839 in the gold
  rally); 2020-2025 together -$25,493 (2024 -$37,658); biggest drop -$92,302. One year carries it.
- Under rule 41 (15 micro, $500 per trade and per day): -$51,283, 2026 -$33,843. Stops beyond the burn don't fit $500.

## Alex 25 Dec 2026 (late): gold counts as working for him ("the loss would never be realistic"). "On Nasdaq only trade liquidity."
## Power candles -> next volume-profile level (powerlevels.py, NQ 1m/5m 2020 -> 18 Dec 2026)
- Price reaches the next high-volume level BELOW chance on both timeframes (1m sells 27.5% vs 30.4% chance; 5m 43.9%
  vs 46.8%). 1m total -$9,826, 5m -$43,424 at 16 micro. Power candles do not tell where the next drop goes. Do not
  build a "next drop" predictor on them.
- What works on Nasdaq = liquidity: NY->Asia burn (+$58,851, 6/7 years) and London burned Asia high -> 1m swallow ->
  sell in NY (positive every year, unseen 2025 +$32,647, 2026 +$18,037).

## flow profile (tools/flowprofile/flowprofile.pine, 25 Dec 2026) - Alex: "a very futuristic volume profile on candles, buy/sell %"
- Every candle's volume split into buyers/sellers from the 1m candles inside it (request.security_lower_tf), shown as
  buy/sell OUT OF 10 (7/3 = 7 bought, 3 sold; Alex: "1 to 10, what is so difficult") ON TOP OF EVERY CANDLE (Alex: "on top of every candle a number"), candles tinted cyan (buyers) to magenta (sellers); right-side profile with buy/sell per
  row, % of volume, POC line, 70% value area. Display only, makes no prediction (power candles -> levels tested below
  chance). Compiles on TradingView's compiler; preview.py renders it on real candles.
- 25 Dec 2026: Alex showed a footprint chart (bid x ask per price, yellow imbalance boxes) and said "I just want to simplify that". Simple version agreed to show: ONE candle, every price row = out of 10 bought/sold, yellow box when 8+ on one side (tools/flowprofile/onecandle.py).
- 25 Dec 2026 thermal candles (tools/thermalcandles/thermal-candles.pine): candles glow by size low->high (volume ranked vs last 100); BUYING = gold heat, SELLING = ice heat (Alex corrected: "you did the opposite"); dot on the top 10% hottest. Display only.
- thermal candles v2 (Alex: "it has to have a smooth flow"): one continuous scale, heat = direction x size rank, EMA 3 so colour flows; gold = buying heat, ice = selling heat, dark = calm. v1 kept as thermal-candles-v1.pine.
- 25 Dec 2026 "when it gets hot I see it before and buy?" TESTED on all NQ 5m 2020-2026 (~43k signals each side): buying when heat turns gold = 51-52% up, avg +0.3 pts over 6 candles = same as any random candle (+0.24); selling when ice builds = 47-48% right, LOSES. The heat shows the push AFTER it happens, it does not warn before. Do not sell it as an entry signal.
- Alex: "do what I want not what u imagine" -> added HEATING (gold) / COOLING (ice) markers: heat rising 2 candles in a row while warm but not hot yet, plus alerts.
- 25 Dec 2026 burn & swallow indicator (tools/burnswallow/burn-swallow.pine): live liquidity map (prior day/Asia/London highs+lows, LIQUIDITY vs taken), London-burned-Asia-high flag at NY open, NY burns of a key high marked "next: down", swallow-down SELL with stop above last 3 candles and target = next liquidity below (no first-hour low: that was look-ahead in ove.py), max 3/day. Low burns marked only (no tested direction). Preview on 23+24 Dec HL 1m: every sell got stopped (both days went up) - shown to Alex as-is.

## CORRECTION 25 Dec 2026 - the "65% burn & swallow" was look-ahead. DO NOT TRADE IT.
- ove.py's "next level" target included the NY first-hour low (fL) computed over the WHOLE 09:30-10:30 hour, but most
  entries happen inside that hour -> the target used future prices. Re-run with real-time info only (tools/burnswallow/
  realtime_test.py, same rules as burn-swallow.pine): London-burn only: 286 trades 2020-2026, 49% win, 2026 -453 pts;
  with NY burns (the indicator as shipped): 3,246 trades, 37% win, 2026 -1,958 pts. Last 140 days: 23 trades 43%, -297 pts.
- burn-swallow.pine stays as a liquidity MAP only (where the highs/lows sit, which are taken); its SELL signal loses.
- Lesson: any level used as a target must be fully known at the entry bar.

## Alex's London-burn plan, no stop (26 Dec 2026, londonburn.py / londonburn2.py), NQ 1m 2020 -> 18 Dec 2026
- Entry: first London candle that takes the Asia high/low. Best version = FADE after a 1m close back inside Asia.
- 1 micro, exit 16:00 NY: 1,459 days, 51% win, +$12,325 total (~$8/day); 2023 -$5,313; 2026 +$77; worst day -$4,270.
- 2 micros, sell 1 at 16:00 NY, hold 1 to next day's 16:00 NY: +$23,873 total; 2023 -$6,685, 2024 -$4,386, 2026 -$1,033;
  worst trade -$6,834, worst open loss -$8,781 (no stop). GO with the burn loses (-$14,409).
- Verdict: roughly a coin flip (49-51%), edge only in some years, no-stop tail risk breaks any prop account.

## Every FVG, 5 micros, close 1 per hour (26 Dec 2026, fvgburn5.py), NQ 2020 -> 18 Dec 2026, no stop
- 5m BOUNCE (limit at the gap edge on first touch, trade the gap's way): 7,325 trades, 51% win, +$97,719 total
  (~$55 per trading day); 2024 -$2,545; 2026 +$18,939; worst trade -$5,570. Fill at the exact edge is optimistic.
- 5m BREAK (trade through the burned gap): -$125,103. 1m BOUNCE: +$9,029 but 2022 -$52,609, worst -$10,097. 1m BREAK: -$69,588.
- Alex's goal is $1,000/day: best version makes ~$55/day at 5 micros. Not close.
- Same plan with Alex's eyes-stop (out of both micros when a 15m candle closes past the entry): entry at 1m close back
  inside: 1,408 trades, 5% win (94% stopped the same day, small losses), +$4,073 total (~$3/day), 2026 -$3,677, worst
  -$1,175. Limit AT the burned Asia level: -$13,233. The burn is not "the absolute limit": price closes back past the
  entry on a 15m candle in ~95% of days.
- HINDSIGHT ceiling Alex asked for ("100% version, I know it's fake"): entry at the exact London extreme that burned Asia,
  hold to 16:00 NY: 1,546 days, 65% win, avg 72 pts; 1 micro $144/day, 15 micro $2,158/day. Only the 999 days the turn
  came: 181 pts/day, 1 micro $362/day, 15 micro $5,433/day. Gap to the live version (~$3-17/day) = the cost of not
  knowing which wick is the final one.

## HOW TO SPOT THE FINAL BURN LIVE (26 Dec 2026, finalburn.py, 432 versions chosen on 2020-24, 2025+2026 untouched)
- WINNER: London burns the Asia high/low AND also takes the prior-day high/low, the burn candle has >= 2x the 60-min
  average volume, then a 15-minute candle CLOSES back inside the Asia range -> enter at that close, stop 10 pts past the
  burn extreme, hold to 16:00 NY (23:00 Athens); if stopped, take the next confirmation once more (2 tries); only until
  10:30 NY (17:30 Athens). 316 trades: 2020-24 +3,738 pts, 2025 +1,226 pts (47 trades), 2026 +1,887 pts (31 trades),
  40% win, worst day -297 pts. Positive every year 2020-2026. 125 of 432 versions positive in all three periods.
- $: 1 micro 2026 +$3,774; 15 micros 2026 +$56,610 (~$1,800 per trade, ~31 trade days a year); worst day at 15 micros
  about -$8,900 (breaks a -$2,000 day rule: size so worst day fits).
- Collage of all 97 entries 2025-2026 (fbcollage.py): 33 wins, +3,113 pts. Wins are the afternoon rides (+100 to +1,132 pts); losses mostly -30 to -150. One day (19 Nov 2026, +1,132 pts) is 60% of 2026: without it 2026 is +755 pts.

## Alex's session flip rule (26 Dec 2026, flipsess.py / fliptrade.py, Nasdaq 1m 2020-2026)
"Each session burns the previous session's high AND low, and it always flips." Asia 18-02, London 02-08, NY 08-16 NY time.
- Burns BOTH sides of the previous session: New York 46% (2025-26 44%), London 15% (11%), Asia 1-2%. Not always.
- When a session does burn both, it ends toward the SECOND burn 77-79% of the time: the flip is real once both are burned.
- The next session keeps that direction only ~50%: no carry-over edge.
- Full chain (London both, NY both, next Asia both): 0 of 506 days in 2025-26.
- Live trade (enter at the second burn, hold to session close): New York 821 trades, 53% win, +5,698 pts 2020-26,
  2025-26 +4,388 pts (222 trades, $8,777 on 1 micro), worst -1,329 pts (no stop). London loses (-431 pts).
- Big weekly moves 2026 (weekbig.py): NOT Wednesday. Wednesday is the quietest day (avg 236 pts vs Thu 373, Fri 344,
  Mon 316). Biggest day of the week: Thu 28%, Fri 24%, Mon 22%, Tue 14%, Wed 12%. In the 16 biggest weeks Wednesday makes
  the week's HIGH 44% (the turn), the big leg comes Thu/Fri, the week's low is Mon 31% / Fri 38%. Big down weeks:
  high Mon or Wed, low Friday (16 Nov -2,828, 12 Oct -1,736, 1 Jun -1,559, 2 Nov -1,497).

## WEDNESDAY TURN TRADE (26 Dec 2026, weektrade.py) - Alex: "Wednesday the turn happens"
- Turn of the week (top of down week / bottom of up week): Mon 40%, Tue 24%, Wed 28%, Thu 8%, Fri 0% (2026).
- Rule: at Wednesday's close (16:00 NY = 23:00 Athens) go AGAINST the week so far (Monday open -> Wednesday close).
  Exit next Monday close, next Wednesday close, or Friday close. No stop. First week of 2026 watched only.
- 2026 (49 trades): exit next Mon 63% win, 1 micro +$23,540, 15 micro +$353,099, worst trade -$29,444 (15),
  worst drawdown -$62,307 (15). Exit next Wed +$18,598 (1). Exit Fri +$31,223 (1) but drawdown -$171k at 15.
- Checked on other years (exit next Wed, 1 micro): 2025 +$6,543, 2024 +$11,941, 2023 +$4,613. Positive every year,
  smaller than 2026. Going WITH the week at Wednesday loses (-$18,696 to -$23,638 in 2026).
- 15 micros breaks the -$2,000/day rule many times over (no stop, worst trade -$29k-$40k).
- WITH A HARD STOP (wedstop.py, 1m-checked, exit next Monday): stop 200 pts -> 2026 +$20,813 (1 micro) / +$312,189 (15),
  worst trade -$6,015 at 15; 2025 +$6,500, 2024 +$3,023, 2023 +$1,210 (1 micro). Stop 300 pts best in 2026 (+$25,040).
  Positive every year with every stop. Max drawdown at 15 micros still -$27k to -$58k.
  To respect the -$2,000/day rule at 15 micros the stop must be ~66 pts; at 200 pts the size is 5 micros.
- Last 3 weeks of 2026 (wed3w.py, stop 200, exit next Monday): #1 Wed 9 Dec LONG 26,853 stopped -200; #2 Wed 16 Dec LONG 26,250 -> Mon 21 Dec 27,884 +1,633; #3 Wed 23 Dec SHORT 27,850 stopped -200 (24 Dec, Hyperliquid data). Total +1,232 pts = $2,464 (1 micro) / $36,960 (15).
- Alex (26 Dec): "on the chart you knew, why did you place a loss trade?" Answer: a backtest trades only what was knowable
  at Wednesday's close; picking only winners with hindsight is a fake result. Before showing trades on a chart, ALWAYS test
  a live filter for the losers and say the result in the same message. wedfilter.py: filters on the Mon->Wed move size
  (100-600 pts) or "Wednesday candle already turned" all made LESS money in 2023-25 and in 2026. Taking every Wednesday
  with the 200-pt stop is the best version; the -$401 stops are its cost.

## Alex's 1h wick + swallow candles (26 Dec 2026, wickengulf.py, his two screenshots)
Bull: red 1h candle with a long LOWER wick, then a green candle closing above its open. Bear: mirror (long upper wick, red swallows).
- Direction alone is a coin flip: next 1/4/8/24h go that way 47-55% (any candle: 50%). Not "always".
- As a trade (enter at the swallow close, stop 2 pts past the wick, target 2x the risk, max 8h): wick >= 2x body ->
  2026: 480 trades, 42% win, +$7,051 (1 micro); 2025: 513 trades, 41%, +$5,183. ~2 a day, ~$10-15 per trade.
  Wick >= 1x body: +$1,131 / +$2,731 (weak). The edge is the tight stop at the wick, not the direction.

## ALL 2-3 candle patterns, all timeframes (26 Dec 2026, allpatterns.py/.log, Nasdaq 2020 -> 18 Dec 2026)
11 patterns x bull/bear x 5m/15m/30m/1h/4h/1D = 132 tests. Trade: enter at pattern close, stop past the pattern extreme,
target 2R, max 8 bars. 23 of 132 positive in all three periods (2020-24, 2025, 2026); with 132 tries some are luck.
Strongest (2026, 1 micro): 1h sweep-low + close back BULL 487 trades +$11,924 (12 pts/trade); 4h outside bar closing
above range BULL 64 trades +$7,086; 30m Alex wick+swallow BULL +$5,603; 30m three outside DOWN +$5,410;
30m bear engulfing +$4,959; 1h three soldiers +$4,391; 1h Alex wick+swallow BULL +$4,223; 1h morning star +$3,916.
5m: nothing works. 1D: too few signals, random. Bullish patterns dominate (Nasdaq rose 2020-26).

## TIER LIST + VALIDATION LADDER (26 Dec 2026; tierpatterns/tier/ladder/cascade.py)
11 patterns x bull/bear x 12 timeframes (1,3,5,10,15,30,45m,1,2,4,8,12h) = 264. Tier S = positive 2020-24, 2025 and 2026
with >=3 pts/trade; A = positive all three. Result: S 9, A 24, B 49, C 182. 1m/3m/5m/8h/12h: nothing in S/A.
S: 4h outside bar close above range BULL; 1h three soldiers BULL; 1h Alex wick+swallow BULL; 1h morning star BULL;
2h tweezer bottom; 30m three crows BEAR; 2h three soldiers; 4h dark cloud BEAR; 2h three outside up.
Best A by 2026 $: 1h sweep-low+close-back BULL (+$11,924), 45m three soldiers (+$7,832), 45m sweep-low (+$6,576).
Ladder alone (all 12 timeframes broke the same way, structure state) = coin flip 50-53%, no edge.
Ladder ON TOP of a 4h pattern = strong (pts/trade 2020-24 / 2025 / 2026):
 4h outside bar BULL: all +11/+3/+55; 4-6 of the small TFs (1-30m) agree +19/+28/+71; 0-2 agree -28/-31/+23.
 4h Alex wick+swallow BULL: all +2/+9/+14; 6/6 agree +15/+58/+58; 0-2 agree -27/-42/-41.
 4h dark cloud BEAR: 6/6 agree +41/+88/+90 (small n).
1h patterns: validation does not help consistently.
- 12 GATES rating (Alex: "12 doors, 1 min to 12 hours"), gates12.py, 91,941 S/A pattern signals 2020-26:
  win rate rises with gates: 0-3 gates 37%, 6 gates 41%, 9 gates 43%, 11 gates 46%, 12 gates 47%.
  pts/trade 2020-24: 11-12 gates +4.8/+4.9, 10 +2.8, 9 +1.4, 8 +0.1, 6 +0.4, 0-3 +0.8. 2025-26 noisier (11 gates
  2026 +9.7 pts, +$27,349 on 1 micro, the best bucket). Gates matter most for 4h patterns: 9-12 gates +14.4 pts vs
  0-6 gates -1.4; 45m +4.6 vs +1.4. Rating: 11-12 gates = S, 9-10 = A, 7-8 = B, 6 or fewer = C (skip).

## 12-GATE INDICATOR SPEC (Alex, 26 Dec 2026 - NOT built yet, waiting for "build")
- Session boxes 2 weeks back: Asia high/low box, London box, New York box, each stops at its session end.
- MAIN gates (where the turn/pattern counts): 15m, 30m, 45m, 1h, 2h, 4h.
- VALIDATION gates (confirm the main ones): 1m, 3m, 5m, 10m. (8h, 12h = background trend.)
- Gate = that timeframe's last finished candle closed past the previous high (bull) / low (bear).
- Mark only turning moves: tier S/A pattern on a main gate + small gates validating + gate count; stop at the wick;
  mark burned Asia high/low; FVG zone shown. Live 12-gate panel. Alerts. No prediction before the candle closes.
- Not about win rate: it is about how many gates the move passes.

## BUILT 26 Dec 2026: tools/gates12/
- gates12.pine (indicator): Asia/London/NY boxes 2 weeks, 12 gates (update on the candle where each timeframe closes),
  small plain panel (check 1-10m / main 15m-4h / trend 8h-12h, no coloured boxes - Alex hates green/red boxes),
  validation-candle marks (gate flips) as small text, turns only (tier S/A pattern on a main gate, >=11/12 gates, >=3/4
  check gates, only when side flips): 6 marks in 7-18 Dec preview. Alerts.
- london-hunt-strategy.pine (Alex: "we hunt Asia and take position in London"): final-burn rule + 1/3/5/10m gates agree.
  Tested (londonhunt.py): 276 days 2020-26, 41% win, 2026 +2,027 pts = +$4,053 on 1 micro; 2025 +$4,158; 2024 -197 pts.
- gates12-strategy.pine: the indicator's turns traded (stop at wick, 2R, 8 candles). Not backtested in Python as a whole.

## 26 Dec 2026 builds (Alex): colours gold = buy / up, ice #00e5ff = sell / down, never green/red boxes
- tools/orderzones/order-zones.pine: zones say BUY HERE / SELL HERE (fresh / touches / power), follow price, die on a close through;
  BUY NOW / SELL NOW = tested 2h rule (only on 2h by default). Replaces tools/zones (Alex: "fuck the zones", wanted order zones).
- tools/livefvg/live-fvg.pine: live gaps shrink as filled, "% open", 50% line, dashed "forming" on the live candle, broken = faint ghost.
- tools/thermaltube: heat colours OFF by default (Alex: tube + Fibonacci work, colours don't). Old version thermal-tube-heat.pine.
- tools/gates12: dark HUD panel (CHECK/MAIN/TREND+DAY, ▰▱ meter, ENTER / READY / WAIT line).

## universe (26 Dec 2026, tools/universe/universe.pine): one small square, everything calculated hidden
Fib tube touch + close back + main gates + live FVG + order zones. Test universe_bt.py (Nasdaq 5m 2020-26, 90 versions):
only 1 positive in all 3 periods: main>=5/6, deep<=0.382, on a live FVG, 1-10m gates turning, 2R target:
2020-24 +187 pts, 2025 +32, 2026 +1,200 (2021 -369, 2022 +397). 1,762 trades, 37% win. Thin edge, told Alex.
Most versions lose: touching a tube Fib level alone does not predict the bounce.
- 26 Dec 2026 zone hunter (tools/zonehunter/zone-hunter.pine): draws the paulmarcusfx method live: current 15m supply/demand zone, CHoCH on the chart TF, 5m order block, limit/stop/5R lines, status box, 3 alerts. Compiles 0/0. Gold buy / ice sell, purple zone. Backtest of the rules loses (sdzone.py): drawing tool only.

## EVAL TEAM, 31 Dec 2026 (Alex: "find a system that passes the eval, hire the team")
Sim (tools/reader/study/evalteam/evalsim.py): 50K eval, +$3,000 target, $2,000 EOD trailing (intraday touch fails), best day <= 50%, flat 16:00 NY, new eval started every day 2020-Dec 2026. 4 agents, params on 2020-24 only.
- Final burn: best 22% pass (2020-22, 5 MNQ); 2026 4-10%; 0% of last-3-month starts. Worst day -297 pts kills it.
- 5m opening range 2R: 17-31% pass; 10R version +points every year but passes less.
- NOISE AREA + VWAP trail (edge-lab E, no tuning): PROFITABLE EVERY YEAR 2020-26 (+573..+2,928 pts/yr, 1 contract). Eval at 3 MNQ / 250 days: 2020-22 55%, 2023-24 50%, 2025 0%, 2026 35%, last-3-months 35% (33% still open, data ends 18 Dec). 2 MNQ: 76/49/0/34%. Hard stops 25/40/60 pts did not help.
- Thermal tube + fib + gates (24 versions): 2025 -620 pts, 0% pass 2025, <=13% 2026. Fails.
- Break+retest: 12-35%, noise. CRT 9:30: 2020-24 strong, 2026 -1,191 pts, 9% last 3 months.
VERDICT: nothing passes reliably. Best = noise area at 3 MNQ (~1 in 2 in good years, 1 in 3 in 2026, 0 in 2025), takes 1-2 months.
- Noise optimisation 31 Dec (noise_opt.py, 48 versions: check 15/30/60 min x band 0.75/1/1.25/1.5 x VWAP on/off x start 10:00/10:30, picked on 2020-24):
  best by 2020-24 points AND by return/drawdown = 15 min, band x0.75 -> 2025 -1,317 pts, 2026 +893: OVERFIT, worse than the untuned original.
  The untuned original (30 min, x1.0, VWAP, from 10:00 NY) stays the pick: +573/+1,725/+2,514/+1,958/+1,893/+1,424/+2,928 pts 2020-26, worst day -352 pts, max drawdown -1,989 pts.
  Money: $2/pt per MNQ -> 2 MNQ = ~$2.9K-$11.7K a year (worst day -$1,408, fits the -$2,000 Nasdaq day rule; 3 MNQ worst day -$2,112 breaks it).
  Its ~2,000 pt losing streak is bigger than any 50K eval's $2,000 trailing at any size (1 MNQ = -$3,978): that is why it fails evals.
- TRAINING 31 Dec (3 agents x 48 = 144 versions, walk-forward 2022-26: pick on past years only, trade the next year blind). Base walk-forward total +10,716 pts.
  Filters (trend SMA, vol regime, skip Mon/Fri, max entries): +7,194. Sizing (vol targeting, equity filter, DD throttle): +8,999. Exits (hard stop, BE lock, day cap, times): +6,176.
  NOTHING BEATS THE BASE in honest training. Daily caps and earlier exits hurt everywhere.
  Worth watching (hindsight only): hard stop 0.5 x band width, base timing: full +13,831 pts, max DD -1,019 (base -1,989), worst day -474;
  per year +457/+1,629/+3,519/+2,548/+839/+2,315/+2,523. Eval sim 2 MNQ: 2020-22 75%, 2023-24 54%, 2025 0%, 2026 44%.
  DECISION: trade the base (30 min, band x1.0, VWAP, 10:00-15:30 NY entries, flat 16:00 NY) at 2 MNQ; optional 0.5-band hard stop.
- 31 Dec 2026 PLAN 3 passes (noise area, 3 MNQ, MFFU Rapid 50K sim, 60-day window): pass/eval 2026 35% (27-42 trading days), 2023-24 42%, 2025 0%. Need ~9 evals for 3 passes: ~$675 evals (CLUB) + PickMyTrade ~$150 + TradingView ~$45 = ~$870, 3-4 months, 3 staggered evals a week apart. 2025-type year = all lost.
- 31 Dec 2026 FAST PASS test (Alex wants 3-5 days): noise area at 5/8/12 MNQ passes 0-0.5% within 5 days, 2-6% within 10, fails 60-87% at 12. Not possible with any tested system.
- 31 Dec 2026 LIQUIDITY-ONLY eval test (liqonly.py; A = NY->Asia burn + 1m swallow, stop beyond burn, to 02:00 NY; B = London burns Asia, 15m-close stop, exit 16:00 NY). 50K sim 60 days: A alone 2026 pass 0-6.5%; A+B 2026 0-2%; NOISE + A best: 2 MNQ 2026 33% (26 days), last 3 months 36% (31 days); 3 MNQ last 3 months 26% (18 days). 2025 ~0-2%. Volume profile power levels: no edge (powerlevels.py). Nothing passes in 3-5 days.
- 31 Dec 2026 $500-600/day test (daycap.py, noise+liqA, day stop +600/-500, 15-day window): 4 MNQ pass 7-8%, 6 MNQ 5-13% (8-12 days), 8 MNQ 0-15%, fails 46-98%. Options given: fast/lottery 6 MNQ ~10% pass in 8-12 days (~$600-750 per pass) vs patient 2 MNQ ~33% in 5-6 weeks (~$225 per pass).
## FAST-PASS TEAM (31 Dec 2026, 4 agents, picked on 2020-24, blind 2025/2026, 50K MFFU rules)
- WINNER (fast, variance not edge): at 10:30 NY (17:30 Athens) enter 10 MNQ in the direction of the 09:30->10:30 move, only if the
  09:30->10:00 move >= 0.14 x 20-day avg RTH range. Stop 0.4 x 20-day avg RTH range. Day target +$1,550 then stop (2 wins = pass,
  each day exactly 50%). Else exit 15:59. Pass in 10 days: 38% / 33.7% (2025) / 33.2% (2026), median 3 days; fails ~66% in 2-3 days.
  Coin-flip direction does ~32%: the pass comes from size + the 2-wins target, not prediction. ~3 evals per pass.
- Momentum/ORB/VWAP (92 versions): ~15% in 10 days, = coin flip. Money management (97,020 settings): 3-6% blind.
  Key finding: the 50% best-day rule kills fast passes; a fixed day profit target fixes it.
- Gold London->NY continuation ($2,000 risk sizing): 18-30% in 10 days, ~coin flip. Gold+MNQ noise uncorrelated (-0.02), helps slow passes only.
- NY->Asia ride may break MFFU flat-by-16:10 NY: dropped from eval plans.

## Alex's London 4h plan (2 Jan 2027), tested (alexplan2c.py, NQ 1m 2020-2026, MNQ, real costs)
07:00 NY enter 10 MNQ in the London 4h candle direction (03:00-07:00); 07:50 close half; if London's opposite side burns -> close and flip 5;
13:30 NY add 5 MNQ in the 09:30-13:30 direction; out 16:14 NY; -$2,000 day stop.
Result: 46% green days, +$35,535 over 1,715 days (+$21/day), 2026 +$27,508, 2020 -$38,810, 2023 -$20,183; 404 days hit the -$2,000 stop.
Evals (50K, 30 days): with 50% rule pass 6-8%; no consistency rule pass 28-30% (median 1-2 days). Dec 2026: 11 of 14 days at the day stop.

## Hold-the-4h-candle plans (Alex 2 Jan 2027), tested (hold4h.py, 1m 2020-2026, 10 micros, no position changes, out 16:14 NY)
- NQ London 4h (enter 07:00 NY): +$257k no stop (2025 -17k, 2026 -5k, worst day -34.6k); with -$2k day stop +$155k, 39% green, 2026 +36k.
- NQ Asia 4h (enter 22:00 NY): +$441k no stop (2026 +345k, 2023 -94k, 2022 -37k, worst -21k); with -$2k stop +$166k, 36% green, 2026 +121k.
- Gold London 4h: flat (+$2.7k); with -$500 stop -$51k. Gold Asia 4h: +$315k no stop (2026 +227k, 2022/23 negative, worst -26.8k); -$500 stop +$77k, 21% green.
- Evals 50K: 50% best-day rule pass 0-7%; no consistency rule pass 20-35%, median 1-4 days. Big regime dependence (2026 very trendy).

## Asia 4h "burns first then turns" (Alex 2 Jan 2027), tested (asiaburn.py)
- Burn-first (extreme against the close made before the extreme with it) happens in 88-89% of ALL Asia 4h candles, NQ and gold,
  so it is almost always true and does not filter: burn-first trades = same results as all trades. Not "win every time".
- Day cap +$1,500 (Alex: take 50% and come back tomorrow) lifts 50%-rule eval passes from ~1% to 33-39% (median 2 days NQ, 6 days gold),
  but NQ A1 with the cap loses money overall (-$64k 7y). Best combo: GOLD A2 (22:00-02:00 NY candle, enter 02:00 NY = 09:00 Athens),
  burn-first, cap +1,500, stop -500: +$56k 7y, 2025 +28k, 2026 +12k, eval pass 37%.

## ASIA + NY ORB quant winner (2 Jan 2027, asiaquant.py, 108 combos, picked on 2020-23, blind 2024-26)
NASDAQ: both Asia 4h candles (18-22 and 22-02 NY) close the same direction -> NY ORB 09:30-09:45 break in that direction by 11:00 NY
-> enter at the ORB level, stop 0.25 x 20-day avg RTH range, size up to 10 MNQ so the stop is <= $2,000; if stopped, reverse once
(same distance); take profit at +$1,500 for the day; out 16:14 NY.
Train pass 38% / +$65k; BLIND 2024-26 pass 39% / +$70k; every year positive (20 +30k, 21 +8k, 22 +13k, 23 +14k, 24 +35k, 25 +9k, 26 +26k);
576 trades (about 1 day in 3), 67% green.
GOLD best: A2 (22-02) dir + NY ORB break, 0.25 ATR stop, reverse, cap 1500, <= $500 risk: blind pass 31%, +$22k; 2022 and 2024 slightly negative.
69/108 NQ and 61/108 gold combos positive in both halves: the Asia direction edge is broad, not one lucky setting.

## Asia direction EVERY day to NY close, 20 micros (Alex 2 Jan 2027, asia20.py)
- GOLD A2 (candle 22-02 NY = 05:00-09:00 Athens, enter 09:00 Athens) no stop: +$583k 7y, 52% green, only 2022 red (-24k), worst day -$36.8k. Most consistent.
- NQ A1 (18-22 NY = 01:00-05:00 Athens, enter 05:00) no stop: +$815k but 2022 -59k, 2023 -190k, worst day -$42k. NQ A2 loses (-$719k).
- Gold A1 no stop +$632k (2021-23 red). With day stops (NQ -2k, gold -500) at 20 micros the stop is too tight: NQ A1 +$218k 22% green; gold A2 +$143k 13% green.
- At 20 micros single days lose $30-55k with no stop: impossible inside any eval ($2k drawdown). Personal account only.

## Asia ride + London half-out/add-back + bigger chart (Alex 2 Jan 2027, asialondon.py, 20 micros, out 23:14 Athens)
NQ (enter 05:00 Athens): plain +$815k; London burns Asia's other side -> half out, half back at entry (R1): +$845k, 2022 -1k (was -59k),
2023 -175k (was -190k), worst day -$42k. Gold (enter 09:00 Athens): plain +$583k; R1 +$606k; R2 (0.25 ATR against) +$615k, 2022 -26k.
Bigger-chart filter (daily close vs 20-day avg agrees): halves trades, totals drop (NQ +$342k, gold +$266-281k), fixes NQ 2023 but 2025 worse.
Day stops (-$2k NQ / -$500 gold) at 20 micros make both lose or barely win: this style needs room (personal account).
- 2026 only (asialondon26.py, 20 micros): NQ plain +$684k (59% green, max DD -$104k); NQ R2 half-out +$691k, 57% green, worst day -$33k,
  max DD -$87k, 10/12 months green (Feb -21k, Mar -37k). Gold plain +$247k (DD -$173k); gold R2 +$276k, 52% green, DD -$169k, 9/12 months green.
  Bigger-chart filter in 2026 cut totals by more than half on both.

## ALEX'S REAL ENTRY: Asia liquidity sweep (2 Jan 2027, asiasweep.py). "My system always enters here": inside Asia candle 1.
Rule tested: early range 01:00-02:30 Athens; sweep of its low/high between 02:30-04:30 Athens; confirm = 1m close back inside within 30 min (C1);
enter 20 micros the reversal way, stop 2 pts past the sweep extreme, reverse once if stopped, half out at London open 10:00 Athens, rest out 23:14 Athens.
NASDAQ C1 + half at London + reverse: 1,436 trades, 22% win (small losses, big winners), train +$84k, BLIND 2024-26 +$37.6k,
years: 2020 -59k, 2021 +18k, 2022 +119k, 2023 +6k, 2024 +10k, 2025 +12k, 2026 +16k; worst day -$7.3k.
Without the reverse, blind loses (-$39k). Without the half-out: +$137k train / +$72k blind but 2020 -96k, 2025 -5k.
Stricter confirm (C2, close past the sweep candle) loses blind. GOLD: loses 2020-23 and 2025, wins 2024/2026 only -> not stable.
- "Way more money, 300 pts every day?" (sweepmfe.py): NQ daily range 18:00-16:14 NY median 285 pts (2026 median 501; 25% of days < 200).
  After the sweep entry the best move our way before 23:14 Athens: median 120 pts; 58% reach 100, 28% reach 200, 14% reach 300.
  ~80% of sweep entries get stopped first (tight stop). Exits tested: target 100 +$84k (20 MNQ, 7y), target 150 +$81k, trail 100 no half +$107k;
  no exit gets close to 300 pts a day: the range includes the move before entry and both directions.
- "Asia always reverses NY, buy its top/bottom, hold to NY close" (nyasia.py, 20 MNQ, exit 23:10 Athens): Asia candle 1 opposite to the
  previous NY day only 51% of days (coin flip). Ride Asia, enter 05:00 Athens: +$889k 7y (2022 -84k, 2023 -196k). Same with the EXACT Asia
  extreme as entry (hindsight ceiling): +$5.74M, 64% green: the money Alex sees is entry precision. Going back to NY's direction at 05:00 loses (-$402k).

## Nasdaq PHASES (Alex 2 Jan 2027: up/down phases of 1 day to a week+, "not small"), phases.py / phases4h.py
Phase = daily zigzag swing that ends when price reverses K x ATR(20d) from the extreme. K=2: 226 phases 2020-26, median 5 days (up 7, down 4;
25-75% 3-11 days, longest 44), median 1,029 pts. K=3: median 14 days, 1,579 pts. K=4: median 35 days, 2,388 pts.
LIVE: a phase is only confirmed after the reversal: K=2 median 2 days late, K=3 5 days, K=4 8 days. Trading the confirmed flips (10 MNQ):
K=2 -$105k, K=3 +$95k (2021/22/24/26 red), K=4 +$172k (only 2022 -1k, 2024 -22k red). On 4h candles (confirm 20-138 h late) every K loses.
=> the 1-5 day phases are real but a live detector sees them too late to trade alone; use as direction filter, or big K=4 phases for swing.
Chart 2026: nasdaq-phases-2026.png (scratchpad).
