# Reel DaN2apuMzTA (sent by Alex 12 Dec 2026 05:28 Athens: "Watch that and explain me on gold now")

## ALEX IS THE BOSS OF THE SYSTEM (12 Dec 2026, angry: "You never listen to me... You are not the boss here. I tell you what to do.")
Code his rules exactly as he says them, never swap in my own version. And the bot WATCHES the chart: on every candle it checks for a change of character
(the trend breaking: a close beyond the last swing) and gets out or stays out before a loss grows. A loss taken while the chart was changing character is the bot not watching.
Late entries are banned: the direction is chosen early; no new trade, add or flip in the late hours (06:00-13:00 Athens), only hold or exit.

## ALEX'S LAW (12 Dec 2026, said angrily, also in the reel): New York's close decides Asia's side
If New York closes all the way UP, we NEVER long it in Asia. We short it. If New York closes all the way DOWN, we never short it, we long it.
"What's the point of you long that?" Any gold system, backtest or live bot must block trades in New York's direction after the close. No exceptions.

- Author: Jan Hottiger (@algo.jan, "quant trader", Swiss), 30 Jun 2026, 10.3k likes. Tests @bard.fx's "ASIAN SESSION GOLD GLITCH,
  simple entry model". Downloaded with yt-dlp (sound), transcribed (faster-whisper small; pass a numpy array, av 14 breaks decode_audio).
- Rule, read off the EA comment on screen ("Asia Session NY Level Sweep Reversal v1.0", #property copyright "bard v1.0"):
  1 mark the HIGH and LOW of New York session final hours; 2 during Asia, gold sweeps one of those levels; 3 enter IMMEDIATELY the
  opposite way (NY high swept = SELL, NY low swept = BUY); 4 TP = opposite NY level; 5 SL = beyond the sweep wick + buffer.
  "~90% win rate claimed by the trader".
- His backtest screen (MT5 optimization, IC Markets, $100k each, "since the beginning of 2026"): ONLY forex crosses, no XAUUSD in the
  rows shown: AUDCAD +16,634 (103 trades, PF 2.01), AUDCHF +14,305, EURNZD +13,219, USDCHF +12,521, EURCHF +7,736, EURJPY +6,393,
  CHFJPY +5,475, AUDJPY +3,282, AUDNZD +987 = the "$80,000". These are the top 9 of 25 symbols sorted by result (cherry-picked);
  the optimization dots show losers. He says the modelling quality was low and more tests are coming. Marketing hype on the title.

## Our test (12 Dec 2026), scripts in the session scratchpad: gold_asia_bt.py (grid), kr_fetch.py, duka_fetch.py
- Data: Kraken Futures PF_XAUUSD "spot" (the gold index) 1m, 5 Aug-11 Dec 2026 (185k rows, listing date = 5 Aug 2026); proxy:
  Binance PAXGUSDT 1m 2025-2026 (0.01 ticks; 2022-24 are $1 ticks with 14-30% empty minutes, unusable). Dukascopy XAUUSD 1m is
  slow here (17 s a file, 429/503): a 2024-2026 download runs in the background. Yahoo intraday 429s; query2 daily/5m worked later.
- Sessions on the New York clock (DST handled), CME hours only. Costs: spread $0.25 + commission $0.07/oz + $0.10 stop slippage.
  Grid 192 = NY window (last 2h/3h/4h before 17:00, or full 08:00-17:00) x Asia (18:00-03:00 / 20:00-00:00 ET) x 1/5/15m x
  immediate/reclaim (candle closes back inside) x buffer 0.01/0.03% x TP opposite level / 2R.
- **The claim:** Asia trades through the late-NY high or low on 96% of nights (88/92 real gold; 487/507 proxy). True, and it is
  why the chart looks perfect. Reaching the opposite level afterwards: ~66-70% eventually, far less before the stop.
- **Literal rule (last 3h 14-17 ET, Asia 18-03, 5m, immediate, TP opposite): LOSES.** Real gold 88 trades, win 12.5%, -0.42R
  (no costs -0.17R). Proxy 2025-26: 487 trades, win 18%, -0.26R; 2025 -0.25R, 2026 -0.27R.
- **Reclaim version on the FULL NY session high/low** (wait for the sweep candle to close back inside; stop beyond the wick +
  buffer; TP the other side): real gold Aug-Dec 24/24 versions positive (5m 0.01%: 64 trades, 30% win, +1.19R, PF 2.56, DD 23R;
  15m: 61 trades, +0.92R). Proxy: 23/24 positive overall BUT 2025 negative (5m: -0.25R) and 2026 positive (+0.69R) = regime, not
  proven. Proxy vs real gold on the overlap: corr 0.34, same sign 114/192 = PAXG is a weak stand-in.
- Tiny-stop "immediate" rows with +0.8R averages are lotteries (7-20% win, 50-120R drawdowns, $1-3 stops) and flip sign between
  the proxy and real gold. Do not use.
- **Verdict: hype as sold. Reclaim + full-NY-session version = paper only** until the Dukascopy 2024-26 real-gold run confirms both halves.
- Monday 14 Dec levels (GC futures, Friday 11 Dec NY 08:00-17:00 ET): high 3,756.4, low 3,704.3 (Kraken index 3,732.07 / 3,685.55;
  GC ran $13-24 above the index). Asia window Mon 01:00-10:00 Athens. Chart sent: gold-monday-asia-levels.png.

## 12 Dec 2026 13:30-13:45 Athens: Alex's corrections and his reversal version (scripts: tools/supercomputer/edgetests/gold/)
- Alex: "we don't play liquidity exactly on the line"; the 8 Dec loss had the stop "right on the candle". His version, in his
  words: at the New York -> Asia transition see the position and reverse it, wait for the validation of the 30-minute candles,
  play the opposite position, 2 contracts, stop loss "at the logical place". Answer given: past the top of the reversal (the
  extreme since the Asia open) + about half a 30-min candle of room (Asia 30-min candle median 8.5 pts, average 10.1 -> ~5 pts).
- Reading tested (gold_reverse.py, sent to him for correction): NY direction = 08:00-17:00 NY close vs open; validation = an Asia
  (18:00-03:00 NY) 30-min candle CLOSES past the last confirmed 30-min swing (pivot, 2 candles each side) against NY's move;
  entry at that close, 2 MGC ($20/pt); stop = extreme since the Asia open +/- room; exits NY range / 2R / 3R / none, flat 16:40 NY.
- Kraken real gold 5 Aug-11 Dec 2026: NY-range target + 5 pts room: 66 trades, 47% win, +$1,674, avg stop $531, worst
  stretch -$5,533; + 10 pts room: 59% win, +$5,912, worst -$4,479; entries 07:00-09:00 Athens only, 2R: 37 trades, 51% win,
  +$8,787, avg stop $803, worst -$2,195, Lucid 50K replay from each start day 18 pass / 5 fail / 14 open.
- The size problem: 2 MGC with a logical stop = $500-800 a trade against Lucid's $2,000 max loss (3 losses end the test).
- Alex's 07:00-09:00 Athens window for the ORIGINAL sweep rule: window_test.py (A rule as is / B sweep+entry 07-09 / C entries
  07-09). Pending: the same tests on Dukascopy XAUUSD 1m 2025-01 -> 2026-12 (download running) before any verdict.
- MT5 question (13:25): his "machine" = MetaTrader 5 Strategy Tester; the EA ("Asia Session NY Level Sweep Reversal v1.0") was
  AI-written and compiled in MetaEditor; IC Markets data since 1 Jan 2026, $100k per pair, forex crosses only on screen.

## 12 Dec 2026, afternoon: Alex's two-trade method and the 23:30 reverse trade, on 12 months of real gold
Alex's method (his markup on the 24 Nov chart): "First you short it and then you long it, so it's 2 trades." Trade 1 at the Asia open
(18:00 NY = 01:00 Athens) against New York's main move, target = the last confirmed NY 30-min swing (the liquidity); trade 2 after Asia
takes that level and a 30-min candle closes past the last swing the other way (by 03:00 NY = 10:00 Athens), reversed. Stops "like the
examples": every short 0.10% stop with a 4.74x target, every long 0.17% with 2.26x (bard.fx's two gold positions, Jan 2025). 2 MGC.
Third test (Alex: "around 3 or 4 o'clock the New York market always reverses to Asia ... try 4:30"): trade A at 15:00-16:30 NY
(22:00-23:30 Athens) against New York's move since 08:00 NY, held into the Asia open. Alex: "we gonna do a different wallet that lets
all hours" (Lucid must be flat by 4:45 PM ET, so trade A needs another account).
Dukascopy XAUUSD 1-min, costs as the scripts. Code: tools/supercomputer/edgetests/gold/gold_two_v2.py, gold_three_v2.py.

| His two trades | Last 6 months (12 Jun-11 Dec 2026) | 6 months before (12 Dec 2025-11 Jun 2026) |
|---|---|---|
| His stops | 171 trades, 32% wins, +$2,490, worst stretch -$3,220 | 152, 24%, -$1,202, stretch -$3,022 |
| ... trade 1 / trade 2 | +$1,904 / +$586 | +$1,015 / -$2,216 |
| His stops, trade 1 entered 5 min after the open | +$202 | -$1,854 |
| No stop (same targets) | 171, 80%, +$6,369, worst trade -$3,202, stretch -$5,947 | 152, 75%, -$7,431, worst trade -$4,106, stretch -$10,262 |
| 23:30 trade A held into the Asia open, his stops | 103, 50%, +$6 | 98, 37%, -$2,134 |
| All three, his stops | +$2,496 | -$3,336 |
Did gold turn after 23:30 into the Asia open? 54% and 51% of evenings (avg +0.40 / -0.81 pts): a coin flip. From 22:00 it kept New
York's direction on 53% / 57%. Always-BUY at 16:30 NY beat trade A in both periods at the 18:05 exit: the reopen has a bid drift, not
a reversal.
Audit (workflow verify-gold-backtests, 2 independent re-implementations, numbers reproduced to the cent after the fixes): v1
(gold_two.py) used the 16:30 NY swing as the level although only the 18:00 Asia candle confirmed it (lookahead), dropped the 02:30-03:00
validation candle, exited time stops at 16:41 and through holiday closures. The 18:00 reopen minute in this bid-only data is ~3x wider
than normal (bid rises +2.0 pts open to close on 82% of evenings), so results that depend on filling at 18:00:00 are not real fills:
trade 1 entered at 18:05 turns +$1,904 into -$384 (last 6 months). A live version must enter after the reopen minute.

## 12 Dec 2026, 15:00 Athens: the no-stop version, watched, and Alex's "it didn't close bullish" direction
Alex: "run a simulation again with the same winning rate of 80%, but be there and observe the trades ... if it goes super wrong, take the money
out or reverse the position" and "why would you long that? ... that was obvious a downtrend ... the market didn't close bullish".
- Why it bought on Mon 28 Sep: Fri 25 Sep New York opened 4302.8 (15:00 Athens), high 4309.2 at 15:00, low 4254.4 at 17:00, bounced to 4295 by
  22:00, closed 4282.8 (red). The rule only asks which extreme came last; the low came before the bounce, so it read "up" and bought to 4297.
- Watch = a 30-min candle CLOSES past the level the trade leans on (trade 1 BUY: New York's low, SELL: its high; trade 2: the Asia extreme).
  "Out" = exit at that close. "Reverse" = exit and open the other side, no stop, closed if a 30-min candle closes back past the level,
  when trade 2 starts, or at 23:40 Athens.
- Results, 2 MGC, real Dukascopy bid, same costs (entry at the reopen / 5 min later):
  | version | last 6 months (12 Jun-11 Dec) | 6 months before (12 Dec-11 Jun) |
  | no stop (80% wins) | +6,369 | -7,431 |
  | watched, out | +5,485 / +2,721 (62% wins, worst trade -1,690) | -5,000 / -6,386 (59%) |
  | watched, reverse | +6,493 / +3,729 (52%) | -6,698 / -8,083 (worst trade -6,030 on 29 Jan, the gold crash) |
  | watched, reverse, no target (ride to 23:40) | +27,060 / +23,995 | -8,442 / -11,123 |
  Ride is trend days: last 6 months top 5 days = +14,689 (19 Aug: bought 4333, out 4519); 6 months before top 5 = +19,804, all other days -28,247.
- 28 Sep watched + reverse: bought 4276 at 01:00, 03:00 candle closed below New York's low, out 4249 at 03:30 (-543), sold there and rode it to
  23:40 at 4116 (+2,651): day +2,108 instead of -3,202.
- Alex's direction (sell when New York didn't close bullish), watched, out:
  | target | last 6 | before |
  | last New York low (old target) | -4,649 | +4,907 |  (28 Sep skipped: Monday opened 4275.9, already below that low 4279.2)
  | next New York low still below the entry | -984 | -2,547 |  (28 Sep: +118, target 4269.8 hit at once)
  | no target, ride | -1,793 | -10,573 |  (28 Sep: +3,186)
  Reading "didn't close bullish" as the whole session (close below the New York open) instead of the last 2 hours: worse (-6,647 / -3,074).
- 72 variants run (3 directions x 3 targets x out/reverse x 2 entry times x 2 periods): none made money in both 6-month periods, and every one
  had a losing stretch over $3,000 (more than a 50K account's $2,000 max loss at 2 contracts).
- Code: tools/supercomputer/edgetests/gold/gold_watch2.py + watch2_report.py (DATA=<duka1m folder> OUT=<folder>); its first step checks it
  reproduces the validated run_watch on all 8 earlier runs; the repo copy gave identical results to the scratch run.

## 12 Dec 2026, Alex's swing-flip rule (tools/supercomputer/edgetests/gold/flip30.py)
Alex, looking at 2 Jul: after New York's high, short on the 30-min validation down, ride it, and when it reverses and validates up, close and go long. Window 16:30 Athens (NY) to 16:00 next day, 2 MGC, real costs. Validation = a 30-min close beyond the candle that made the extreme AND at least SW points back from that extreme.
- No swing filter: flips ~7x/day, last6 -8,873.
- SW 35 pts: last6 +19,596 (269 trades, 70/131 win days, worst day -2,209, worst run -5,865); prev6 +6,249 (worst run -20,742).
- SW 15: +6,923 / +2,054. SW 25: +15,159 / +842. SW 50: +8,544 / +9,851.
- FIRST gold rule positive in BOTH 6-month periods. 2 Jul goes from -1,785 to +1,139.
- 12 Dec, Alex: tight stop then re-enter when price closes back past the entry (stopre.py), last6, 2 MGC: no stop +19,596 (43% wins, worst run -5,865); $50 -374 (gold noise, 808 trades); $100 +11,062; $200 +16,383; $300 +22,425 (33%, worst run -3,601); $400 +23,776 (38%, worst run -3,850, BEST); $500 +19,057; $700 +17,217.
- 12 Dec, daily loss limit on the $400-stop version (stopre_day.py), 2 MGC. last6: none +23,776 (worst day -1,858, run -3,850); -$500/day +11,612 (run -4,859); -$750/day +21,389 (run -3,842); -$1,000/day +22,384 (run -3,971). prev6: none +11,123 (run -23,615); -$500 +7,226 (run -9,615); -$750 +4,190; -$1,000 +1,084. Day limit caps the day but the multi-day run stays ~-3,800 on 2 MGC; on 1 MGC with -$750/day (=-$375) last6 ~+10,700, run ~-1,900.
- 12 Dec, Alex's new rules tested (2 MGC, $400 stop + re-entry, swing-flip SW35):
  - NY-close rule alone (trade against NY's 16:30-23:00 move at 23:30, out 03:30): last6 best +3,519 ($400 stop, 98 trades, 56% wins, run -1,729); prev6 negative in every variant. Weak alone.
  - "Never enter in the direction of a big 30m candle" (body >= 20 pts) on top of swing-flip: last6 +24,400 (was +23,776), worst day -1,483 (was -1,858), run -3,994; prev6 +25,307 (was +11,123), run -20,377 (was -23,615). Better in both periods. Take-profit-on-big-candle did not help further.
  - Alex on 16 Nov -1,002: NY closed up around 23:00-01:00, bot longed the top; his rule says Asia reverses, so both trades were the opposite of his rule.
- 12 Dec NY law tested (nylaw.py, on swing-flip SW35 + $400 stop + big-candle 20 filter; no longs after NY 16:30-23:00 closes up >= N pts, no shorts after it closes down): N=15 best. last6 +24,758 (was +24,400), worst day -1,231 (was -1,483), 10 Dec -420 (was -1,241), win 42.7%, run -4,060; prev6 +17,676 (was +25,307), run -16,437. N=0: last6 +16,976.
- 12 Dec Alex's night rules as ONE trade (alexrules2.py): side from NY close (23:00 Athens) vs 16:30 open (>=15 pts), enter on the first red (green) 30m candle after 23:00 that closes below (above) the top (bottom) candle's close, out 03:30. 2 MGC. Stop $400: last6 +228 (67 trades, 46%), prev6 +616. Stop $800: last6 +346 (49%), prev6 +6,269 (57%). No stop: last6 +210. 10 Dec night now +814 (short 3833.7). First version (entries from 22:00) shorted the 17:00 top before NY's real top and lost 10 Dec; fixed by waiting for 23:00.
- 12 Dec Alex's 10-11 Dec chart: short after the London/NY morning high sweep (~16:00 Athens, "biggest size, double"), ride down through NY into Asia, take profit on the validation the downtrend is done, then long ~12h up, close when the downtrend validates, "done for the day". Tested (twotrades.py = swing-flip SW35 + $400 stop + big-candle 20 + NY law 15, max 2 trades a day, first trade double):
  max 2: last6 +22,826 (43%, worst day -1,231, run -3,484) | prev6 +14,729 (run -9,619) | Jun-Dec 2025 -2,965 (36%).
  max 2 + first double: last6 +32,979 (run -5,596) | prev6 +21,026 | Jun-Dec 2025 -4,090.
- 12 Dec stop/turn polish (polish.py/json; all 5 moves, max 2 trades/day, big-candle 20, NY law 15; turn and stop in % of price; 2 MGC):
  best last6: turn 0.9% stop 0.5% (~20 pts) +19,032, 44% wins, worst day -892, run -3,489 | prev6 +10,475 | Jun-Dec 2025 -5,850.
  only one positive in all 3 periods: turn 1.2% no stop: +9,426 / +25,575 / +513 (worst day -2,253). Turn 1.2% stop 0.75%: +7,939 / +16,825 / -181 (worst day -1,877).
  Jun-Dec 2025 negative in 11 of 12 settings.
- 12 Dec $1,000 stop (stop1000.py/json, 2 MGC, all 5 moves): turn 1.2%: +6,602 / +23,970 / +198 = +30,770 over 18 months, 52% wins, worst day -2,020 (no stop: +35,514, worst day -2,253). Turn 0.9%: +10,597 / +17,432 / -5,795. Turn 0.6%: +12,509 / +22,080 / -8,093.
- 12 Dec last month 11 Nov-11 Dec, DOUBLE size 4 MGC (lastmonth.py): turn 1.2% no stop +10,222 (29 trades, 59% wins, 10 win days of 23, worst day -1,111, best +2,910, run -1,691). Turn 1.2% stop 50 pts +8,916 (worst day -2,020). Turn 0.9% stop 0.5% +6,975 (40% wins, run -4,785).
- 12 Dec last-month losers (losers.py, 1.2% turn no stop, 4 MGC): every loss is a LONG bought at the top after a big green run: 11 Nov LONG 09:00 @4065 -1,111; 24 Nov LONG 03:00 @3667 (right after the big green candle) -1,368; 13 Nov LONG 03:30 @3908 after the big green candle -1,099; 19 Nov LONG 07:30 @3740 -1,059. Shorts were cut at 23:00 by the NY-law code (24 Nov short 3643 would have run to ~3610). Fix to test: no long after a big green run (wait for the pullback), and the NY law must not close a short that is already winning.
- 12 Dec sim5.py (clean rewrite of the 5 moves: turn 1.2%, big-candle 20, NY law 15, max 2 trades, no stop, 2 MGC; last month at 4 MGC) + the 3 fixes from the losing days:
  base: last month +11,588 (61% wins, worst day -1,111) | last6 +11,491 | prev6 +12,328 | Jun-Dec 2025 +1,343 = +25,162 over 18 months, all periods positive.
  KEEP (don't close a winning trade at 23:00): +30,857 over 18m but worst day -2,919, run -13,845.
  STRUCT (no long in lower highs+lows): +19,398. RUN (no chase after 0.6-0.9% run): blocks most trades, +7,527 / +11,967. All three together: +2,681.
  Verdict: as coded, the fixes do not add money; the 11 Nov long was in an uptrend (higher highs), so the structure rule did not block it.
- 12 Dec double size on the second confirmation (sim6.py: add the same size once the trade is ADD% in profit and a 30m candle closes at a new extreme our way; exits with the first; last month at 4 MGC, others 2 MGC):
  KEEP+ADD 0.3%: 18m +45,906 (last month +20,303) but worst day -5,294, run -23,234.
  KEEP+ADD 0.6%: 18m +40,518, last month +20,459 (worst day -2,338), Jun-Dec 2025 -29.
  ADD 0.6% without KEEP: 18m +23,418, last month +14,701 (58% wins, worst day -1,111, run -1,691), last6 +14,337.
- 12 Dec Fibonacci observing (sim7.py): double only after a 38.2-61.8 pullback of the move that closes back our way (FIB); bank everything if it pulls back past 78.6 (PROT). KEEP on, add after 0.6% profit.
  FIB: 18m +36,174 (last month +19,260, last6 +11,001, prev6 +22,800, Jun-Dec 2025 +2,373 = positive in all periods; plain double was -29 there). Worst day last month still -2,338.
  FIB+PROT 0.786: 18m +37,294, same last month. PROT alone (no FIB): 18m +41,638, prev6 worst day -1,967. 78.6 protect rarely fires.
- 12 Dec worst days of the Fibonacci double version (plot7.py, last month, 4 MGC): 24 Nov -2,338 = short 21:30 @3643 kept, then flipped at 03:00 on the spike to 3667 (-970) into a LONG at the spike top (-1,368); 19 Nov -2,236 = short 21:00 @3728, add 06:30 @3724, flipped 07:30 into a LONG @3740 at a lower high (-518, -658, -1,059); 11 Nov -1,111 = LONG 09:00 @4065 at the top. Every big loss = the flip to LONG at a spike top inside a downtrend (lower highs). Next fix to test: flip to long only after price closes above the last swing high.
- 12 Dec sim8.py on the Fibonacci double version: LATE 06-13 (no new trade/add/flip): last month +19,188 (62% wins) but last6 +2,610, 18m +26,263, worst day unchanged -2,338 (24 Nov flip was at 03:00). BRK (flip only on a close beyond the last swing = change of character): 18m +25,496, positive in all periods, last month +5,832, worst day -1,368, worst run -5,499 in Dec25-Jun26 (was -19,439). Both together: 18m +17,305.
- 12 Dec, Alex: "Fuck the old version, don't even tell me that." Report ONLY the current version, and only 3 numbers: profit, win rate, worst day. No drawdown/"worst run" figures, no old-version comparisons.
- 12 Dec why.py (206 trades of the trend-break version, 18 months): entries 21:00-23:00 Athens (before NY close) 26 trades, 8% wins at 22:00; trades closed <2h win 6%; held >8h win 61%, +30,463.
  sim9.py WAIT (no entries 15:00-23:00, only hold): last month 4 MGC +7,008, 57%, worst day -1,368 | last6 +11,113, 59%, -900 | 18m +28,605.
  Worst days left: 24 Nov LONG 03:00 @3667 -1,368 and 13 Nov LONG 03:30 @3908 -1,099, both right after a big green spike (sweep). Testing SPIKE (sim10.py): no entry right after a big candle our way.
- 12 Dec CURRENT VERSION = sim10.py SPIKE 20 (5 moves, double on Fib pullback, flip only on trend break, no entries before NY close 23:00, no entry right after a 20-pt candle our way): last month 4 MGC +8,405, 62% wins, worst day -961 | last6 2 MGC +9,086, 60%, -900 | 18 months +23,289, 50-62% wins, worst day -1,116, every period positive.
- 12 Dec losing days of the current version (18 months, 2 MGC): 49 losing days of 389, 18 worse than -400. Two causes: held one trade to 15:30 after the trend turned (1 Dec short 02:00 @3610 -940 on 4 MGC), and late entries 06:00-13:00 (9 Dec LONG 06:00).
  sim11.py: CHOCH exit (leave when the trend breaks against us) 18m +13,151, Jun-Dec 2025 -1,686 = worse. LATE 06-13: last month 80% wins, 18m +14,613, 12 days still < -400. First DAYMAX only counted closed trades (no effect); sim12.py counts the open trade every candle.
- 12 Dec sim12.py DAYMAX 400 (open trade counted every candle, 2 MGC): worst day -410 everywhere; 18m +8,004 (last month 4 MGC +7,850, 71%; last6 +5,992; prev6 +5,901; Jun-Dec 2025 -3,889). About 16-18 days per 6 months hit the -400 limit. With LATE 06-13: 18m +7,521. DAYMAX 600: 18m +14,402, all periods positive, worst day -610/-690.
- 12 Dec 19:31 Alex: direction decided 02:00-03:00; follow the 04:00 candle, half stop (10 pts), out ~05:00 (four.py, standalone, 2 MGC, last month 4 MGC). Follow 04:00 candle, out 05:00: last month +1,347 (57%, worst -420), last6 -80 (48%, -210), prev6 +1,323, Jun-Dec 2025 -2,286. Direction from the 03:30 candle, out 07:00: last month +3,443, last6 +936, prev6 +1,747, 2025 -5,616. "turn" mode (02-04 made the night's extreme, 04:00 turns away): weak. Worst day -210 everywhere (the stop works), profit ~flat.
- 12 Dec combo.py, last month 4 MGC: 5 moves (current version) all day + the 04:00-candle trade (out 05:00, 10-pt stop): +9,753, 58% trade wins (31 trades), 13/23 win days, worst day -545. Blocking the 5 moves 02-05 to leave the window to the 04:00 trade: +5,783; blocking 00-05: +2,598.
- 12 Dec sim13.py: adding the base size up to 2 more times (4 -> 8 -> 12 micro) gives the same numbers as one add (last month +9,753, last6 4 MGC +18,013): the second Fibonacci add never triggers.
- 12 Dec fullday.py, 23 Nov (+5,260 on 4 MGC): LONG 01:00 @3574 after NY closed down (+3,185), Fib add LONG 04:30 @3591 (+2,495), but the 04:00-candle trade went SHORT 04:30 @3584 AGAINST the open long and lost -420. Fix: the 04:00 trade may only go the same way as an open position (never against it).
- 12 Dec sim14.py, map's trend (close vs 20-bar average on 1h/4h/day) as the day's direction, entries only that way, on the current version: none beats the plain version (last month +8,405 / 62% / -961; 18m +23,289). 1h: last month +8,405, last6 +9,826 (64%), 18m +21,361. 4h: last month only 2 trades +1,800, 18m +16,312, worst day -1,025. Day: 18m +10,135. The NY law trades AGAINST New York's move, which is usually also the 1h/4h trend, so the map trend filter blocks the best trades.
- 12 Dec, Alex's first drawing on the gold site (msg 49, window 9 Dec 12:00 -> 11 Dec 12:00 NY). His trades (NY time / Athens):
  1) SHORT at the 9 Dec top ~16:00-17:00 NY (23:00-00:00 Athens, the NY close top) ~3855, ride down to ~3780.
  2) SHORT at the 10 Dec morning top ~07:00-09:00 NY (14:00-16:00 Athens, London/NY morning high) ~3815, ride down all day to ~3650 at 21:00 NY.
  3) LONG from the bottom 10 Dec ~21:00-23:00 NY (04:00-06:00 Athens) ~3650, ride up to ~3740 by 11 Dec 02:30-05:00 NY, out there.
  Bot instead took two 30-min scalps (LONG 9 Dec 21:30, SHORT 10 Dec 21:30). Lesson: hold the big leg top->bottom, not scalps.
- 12 Dec: remade Alex's 3 drawn trades on real candles at 15 micro (his size now: 'each size you use is 15 micro'): SHORT 9 Dec 16:00 NY 3833.7->21:00 3765.7 +$10,125; SHORT 10 Dec 08:30 3783.0->21:30 3646.2 +$20,445; LONG 11 Dec 00:30 3653.4->06:30 3736.9 +$12,462; total +$43,032 vs bot +$3,430 on 15 micro. Posted as msg 50. SIZE = 15 micro from now on.
- 12 Dec myway.py (15 micro, NY time): Alex's 3 drawn trades as clock rules (A: 16:00 against NY session -> 21:00; B: 08:30 against overnight -> 21:30; C: 00:30 against day leg -> 06:30). Reproduces his 9-11 Dec trades exactly, but as fixed rules every day: ABC no confirm last 6 mo -$109,629 (51% win); ABC with red/green entry-candle confirmation last month +$34,509 (57%) but last 6 mo -$46,708. Only A+confirm roughly flat (+$1,241 last 6 mo). Conclusion: the clock is not his edge; his read of WHICH top/bottom is. Need more drawn days (esp. the losing days) to learn the filter.
- 12 Dec CURRENT VERSION ON THE SITE = choch2.py run(n=2,buf=0,minsw=0,SP=25,sweep=True), 15 micro: no clock; enter when a 30-min close breaks the last swing (2-bar fractal) = change of character, hold until the opposite break, then flip; never follow a break made by a spike candle (body >25 pts), instead trade the sweep back if the next candle closes the other way; flat Friday 16:30 NY. Last 6 months +$138,604 (36% win, worst day -$17,475); last month +$117,976 (46%, worst day -$8,704); 6 mo before +$14,221; Jun-Dec 2025 +$13,133. Months (last 6): Jun -1.2k, Jul +14.9k, Aug +19.1k, Sep -21.6k, Oct -31.6k, Nov +102.9k, Dec +56.1k. 9-11 Dec: SHORT 9 Dec 12:30 3780.8 -> 11 Dec 01:30 3664.4 +$17,370, LONG 11 Dec 01:30 -> 16:30 +$9,795. Loaded with tools/gold/load_trades.mjs (site MIC=1, 15 micro).
- 12 Dec, Alex (9 Dec chart, "you should long there and short all the way from the top"): added (1) sweep watched whatever we hold: a spike candle (body >25) through the last swing, then the next candle closes back -> take that side; (2) engulf: a candle with body >40 fully taken back by the next close -> take that side. choch4.py run(2,0,0,25,True,True,40), 15 micro: last 6 mo +$126,169 (37%, worst day -$17,475), last month +$119,767 (45%, worst -$8,704), 6 mo before +$81,924, Jun-Dec 2025 +$23,760. 9 Dec now: LONG 14:30 3790.6 -> 16:00 3833.7 +$6,390, SHORT 16:00 3833.7 -> 11 Dec 01:30 3664.4 +$25,310. On the site now. Site also self-reloads on deploy (/api/build) and shows the build in the top pill.
- 12 Dec 20:46 Athens, Alex's TradingView chart 9-11 Dec (MGC 15m): big move = SHORT the 10 Dec morning top ~3800 (06:00-09:00 NY) with DOUBLE size, take profit at the validated bottom ~3660 (10 Dec 21:00-23:00 NY), LONG again from the bottom, close on validation ~3765 11 Dec 06:00-07:00 NY, "done for the day". Bot's reverse trades: 8-9 Dec chop 07:00-14:30 (4 flips, -$8,025). Tried a no-trade-when-sideways filter (12h range < RG, choch5.py): RG60 last 6 mo +$85,795 vs +$126,169 without -> not shipped.
- 12 Dec 20:50 Athens, Alex circled the 10 Dec top (08:30 NY spike to 3831) as "the big move, double size". Added choch6.py ADD: while in a position, a candle whose wick sweeps the last swing against us (>=10 pts wick) and closes back = add the same size again, closed with the position. Now on the site (920 trades): 10 Dec SHORT add 08:30 3783.0 -> 11 Dec 01:30 3664.4 +$17,711 on top of the 9 Dec short +$25,310. Last 6 mo +$185,700 (38%, worst day -$21,206), last month +$145,156 (48%, worst day -$8,704), 6 mo before +$66,660, Jun-Dec 2025 +$22,359. 15 micro each leg (30 with the add).
- 12 Dec, Alex: "you take reverse trades… analyze 6 months, never do it again". Finding (84 big losers vs 74 big winners, last 6 mo): losers entered AFTER the move already ran (median 13-15 pts in the last 2-4h in the trade's direction) and flipped back within ~5h; winners held ~17h. Rules added (choch8.py run(2,0,0,25,True,True,40,True,10,OUT=20,LATE=15)): (1) NO CHASE: no entry when gold already moved >15 pts our way in the last 4h (if holding the other side, just go flat); (2) OUT: open trade 20 pts against on a close -> out flat, no flip. A daily loss cap was tested and rejected (cut the winners: last 6 mo +$113-169k, 8-11 Dec negative). On the site: last 6 mo +$197,412 (40% win, worst day -$14,040 = 25 Nov, two 46-47 pt single-candle moves), 6 mo before +$211,680, last month +$99,958 (43%). Days worse than -$8k: 7 of 113 (was 21). Months: Jun +6.9k Jul +36.0k Aug -10.4k Sep +40.7k Oct -3.3k Nov +81.3k Dec +46.3k.
- 12 Dec, Alex: "you're going to trade on TradingView, now you must use the fair value gap method". choch9.py FVG mode: a break/sweep/engulf no longer enters on the candle; it closes the old trade and waits up to 8 bars (4h) for price to come back to the MIDDLE of the latest 3-candle FVG in the new direction (formed in the last 4 bars) -> limit fill there; cancelled if a candle closes through the gap. Run(2,0,0,25,True,True,40,True,10,0,0,0,True,4,8,0.5). On the site now (205 trades): last 6 mo +$125,499, 43% win, worst day -$6,238 (5 days worse than -$5k of 56); last month +$61,378, 60% win, worst day -$3,386; 6 mo before +$99,602. 10 Dec: SHORT 06:00 at the gap 3789.4 -> 11 Dec 01:30 3664.4 +$18,668 plus the double 08:30 +$17,711. Months: Jun +17.1k Jul -8.0k Aug -2.1k Sep +18.6k Oct +9.1k Nov +32.6k Dec +58.1k.
- 12 Dec, Alex on 28 Aug ('you shorted double size'): the add sold the close of a -100 pt crash candle (10:00 NY @4551.7) = selling the bottom. choch10.py: no add on a candle with body > 25. 28 Aug now only SHORT 09:30 4606.0 -> 10:30 4576.7 +$4,331. Last 6 mo +$129,317 (43%, worst day -$6,238), last month +$61,378 (60%, -$3,386). On the site. Note: Alex's screenshot showed the previous version (stats +$91,865): data reloads only on day click; data swaps do not change the page build.
- 12 Dec, Alex: max position 15 micro until closed (no doubling); stop loss = 20% of the take profit. choch11.py (FVG entries, no add), 15 micro: no TP/SL last 6 mo +$111,320 42% worst day -$6,238 (last month +$43,667 57% -$3,386); TP30/SL6 +$13,643 25% worst -$1,953; TP50/SL10 +$28,494 30% -$3,153; TP75/SL15 +$70,249 35% -$4,653; TP100/SL20 +$87,926 36% -$5,150 (last month +$25,697 47%); TP150/SL30 +$82,778 39% -$5,778. TP100/SL20 loaded on the site.
- 12 Dec ~21:10 Athens, ALEX'S RULES (law): max loss $500 per day; max position 15 micro until closed (no adds); stop loss = 20% of take profit; the only way to lose is a reverse trade, never take one. Saved as AGENTS.md rule 41.
- choch12.py (all of Alex's rules: FVG entries, 15 micro, SL 2.8 pts = $500, TP 14 pts = 5x SL, done for the day after a stop): last 6 mo +$16,571, 32% win, worst day -$497 (0 days past -$500); last month +$4,329 38%; 6 mo before +$5,081 (1 day -$769). Loaded on the site.
- 12 Dec, Alex: TP 27 pts, SL ~5 (5.4 = 20%). 15 micro: last 6 mo +$12,529, 26% win, worst day -$1,773 (one stop = -$886, so the $500 day cannot hold at 15 micro); last month +$8,122 36%; 6 mo before +$27,691. 9 micro keeps ~$500: last 6 mo +$4,937, 24%, worst -$532. 15-micro version loaded on the site.
- 12 Dec, Alex's new system (asia_flip.py, 15 micro, no stop): NY session (09:30->17:00) closes up -> short Asia from the 18:00 reopen to the 09:30 open, then reverse and hold the NY session to 17:00 (mirror if down). Exactly as said: last 6 mo -$93,130 (45% win, worst day -$30,711); Asia half alone +$39,615 (49%), NY half -$132,745 (43%). 6 mo before -$213,493; Jun-Dec 2025 -$76,239; last month -$51,006. Only filtered variant positive last 6 mo: NY move >=30 pts +$47,069 (56%), but -$93,717 the 6 mo before. Using the whole day's move (18:00->17:00): Asia half last 6 mo +$138,996 (57%), but -$71,922 the 6 mo before.
- 12 Dec 21:08, Alex's arrows on 9-11 Dec: short from the 9 Dec 18:00 reopen all the way to the 10 Dec night bottom (NO flip at the 09:30 open), then long from the bottom. Coded: at each 18:00 reopen take the reverse of the day's move (prev 18:00 -> 17:00 close), hold to the next 17:00 close, 15 micro, no stop. 9-11 Dec: SHORT 3832.3->3683.2 +$22,294, LONG 3682.7->3730.3 +$7,052. Last 6 mo +$119,811, 63% win, worst day -$25,749; last month -$39,310 (46%); 6 mo before -$17,836 (60%, worst -$73,494); Jun-Dec 2025 +$21,890. Loaded on the site.
- 12 Dec, Alex: 23:00 NY follow the trend until 03:00, 05:00 reverse until 09:10, no stop (night.py, 15 micro). All 8 ways of reading 'the trend' (since 18:00 reopen, last 2h, NY session, last 24h; reverse of the first trade or of its move) come out ~45-53% trades won, 40-56% days won. Best last 6 mo: since18 + reverse of the 23-03 move -$21,816 (47% days); last 6 mo range -$21.8k to -$113.9k. Asked Alex how he reads the trend at 23:00.
- 12 Dec, Alex 'do the exact opposite' of the night system: still ~50% won. Best last 6 mo: trend=NY session, reverse of the move +$80,037 (57% days) but -$23,794 the 6 mo before; trend=NY session, reverse of first +$48,537 / +$20,504 / -$44,557 (Jun-Dec 25); trend=24h, reverse of first: last month +$50,577 (68% days), last 6 mo +$36,504, 6 mo before -$65,185. None positive in all periods.
- 12 Dec, Alex: the 63% system (reverse NY close, hold to next close) with max stop $500: 15 micro (2.8 pts) last 6 mo -$30,098, 1% win; 10 micro (4.5) -$14,115; 5 micro (9.5) +$14,050 15%; 3 micro (16.2) +$12,575 25% (+$6,598 6 mo before); 2 micro (24.5) +$10,321 37%; 1 micro (49.5) +$9,269 56%, +$3,699 6 mo before, +$356 Jun-Dec 25, last month -$745. Worst day -$500 in all. Gold swings more than 2.8 pts right after the 18:00 reopen almost every night.
- 12 Dec 21:27 Athens, Alex: NOTHING ABOVE 3 MICRO from now on (15 micro with the $500 stop lost -$30k). New idea: gold makes a big range every 2 days (he will show).
  Checked daily range (18:00->17:00) last 6 mo: big/small day switches 65 of 130 = no fixed every-other-day rhythm by range alone. Recent: 7-8 Dec quiet (76, 46) then 9-10 Dec big (136, 161); 2-4 Dec big (109,140,166). Waiting for his drawing.
- 12 Dec, Alex's 2-day system (twoday.py, 3 micro, no stop): hold 2 trading days, out no matter what, then the reverse; if the last 4h still ran our way (too strong), wait up to 12h for a 30-min close through the last swing the other way. Last 6 mo +$17,532, 58 trades, 62% win, worst trade -$5,303 (same result from all 8 start times); 6 mo before -$983 (52%); Jun-Dec 2025 +$25,959 (59%). Without the wait: last 6 mo +$29,196 but -$43,159 to +$29,196 depending on start time. On the site (page now shows the trades' own size).
- 12 Dec, Alex: '9 Dec short to 11 Dec, then 11 Dec long to 13 Dec'. The bot's 2-day clock was out of phase (started 2 Dec 20:30 from an arbitrary start). Anchored to the NY close: a cycle starts at the 18:00 reopen every 2 sessions (phase with 9 Dec evening), side = with the last 2 sessions' move, hold to the 17:00 close 2 sessions later. 9 Dec SHORT 3756.9 -> 11 Dec 3683.2 +$2,198. 3 micro, no stop: last 6 mo +$13,120 (52% win, worst -$5,453), 6 mo before +$7,068 (63%), Jun-Dec 2025 +$9,398 (54%). Other phase loses (-$15,109 with reverse). On the site.
- 12 Dec, Alex: every position starts at 04:00 NY. 3 micro, no stop, out at 04:00 after the hold. Best: hold 2 days, side = last 2 days' move (follow), phase with 9 Dec: last 6 mo +$20,185 (52%, worst -$6,902), 6 mo before +$3,722 (46%), Jun-Dec 2025 +$6,631 (56%); Dec: 3 Dec L +$4,243, 7 Dec L -$542, 9 Dec S +$1,912. Reverse versions and 1-day holds lose or ~flat. On the site.
- 12 Dec, Alex: out at -$300 (3 micro = 9.5 pts). 04:00 2-day system: no stop last 6 mo +$20,185 52% (last month +$15,936 64%); out at -$300: +$5,094 14% (last month +$6,912 27%), 6 mo before -$9,063; -$500: -$1,159 17%; -$1,000: +$13,745 32% (last month +$11,525 45%), 6 mo before +$4,196, Jun-Dec 25 +$6,611 (only stop version positive in all 3). -$300 version on the site.
- 12 Dec, 04:00 2-day system (no exit, 3 micro) per day, marked at 04:00 each day: last 6 mo +$20,185 over 130 days = +$155/day avg, 63 green days of 130. Months: Jun +8,738 (13 d), Jul +1,476, Aug +8,821, Sep -7,441, Oct -569, Nov +3,688, Dec +5,473 (8 d). No-exit version back on the site.
- 12 Dec, Alex: no stop, take profit only; how far does gold move in 2 days, does it turn every 2-3 days. Last 6 mo, 2-day windows from 04:00: range median 123 pts (94-160), net median 47, best side reached median 92, other side 23. Turns (80 pts back from the extreme): legs median 2.4 days, but only 35% last 1.5-3.5 days (25%: 1.2 d, 75%: 4.3 d) = roughly 2-3 days, not regular. TP only (04:00, follow last 2 days, 3 micro): TP20 77% win but -$4,800; TP40 68% +$6,386; TP60 58% +$11,369; TP80 55% +$21,239 (+$1,225 / +$10,582 earlier periods); TP100 54% +$24,197 (+$1,927 / +$14,898), last month +$20,117 73%. Worst trade -$6,902 in all (no stop).
- 12 Dec 21:44, Alex: before every entry read the 1-day chart and its ranges. daily.py: daily trend from 2-day daily swings (lower highs + lower lows = down, higher = up, else no trade); trade only that side at 04:00 every 2 days, 3 micro, TP only, no stop, out after 2 days. TP 20: last 6 mo +$5,315 41 tr 88% win; 6 mo before +$7,053 85%; Aug-Dec 2025 +$13,495 93%. TP 80: +$17,614 66% / +$7,706 56% / +$18,984 68%. First version positive in every period with 85-93% wins. TP20 version on the site. Using the 20-day range position alone loses.
- 12 Dec, weekly / 5-day tests (15 micro, no stop, TP only). Weekly in Mon 04:00 NY with the daily-trend side, TP40: +$45k / +$54k / +$28k, 78-92% wins, but worst week -$26k. Alex: the wallet burns at -$2,000. Counting a burn at -$2,000 open loss, one trade per 5 days with daily-chart checks (trend, price over 10/20 averages, yesterday closed our way, no chasing): at 15 micro every version burns most trades ($2,000 = only 13 points; a normal gold week moves 187). At 3 micro (66 points of room) best = checks2 TP40: +$812 / +$2,989 / +$2,575, 62-73% wins, 5/3/1 burns. The high win rates came from sitting through big drawdowns; with the burn line counted they are gone. Scripts tools/supercomputer/edgetests/gold/weekly.py, five.py.
- 12 Dec: alternating legs at 10 micro (break of last 4-24h, TP20/40, -$2,000 burn): loses (best 12h TP40 +17k/+3k/-35k, 25-37% wins). At 1 micro with the $2,000 burn: every-2-days daily trend, no chase, TP20 = +$3,780 / +$685 / +$3,846, 88/83/95% wins, ZERO burns, deepest dip -$1,586. Loaded on the bot page (dt1_rule1.json). Weekly TP40 at 1 micro: +$2,734 / +$2,623 / +$1,860, 1 burn in each of the last two periods.
- 12 Dec: 90% system at 3 micro with a -$200 cut, 6h wait, re-check trend and re-enter (reentry.py): TP20 -$862 / -$4,645 / +$3,942, 21-37% wins; TP40 +$4,001 / -$1,105 / +$4,019, 15-24% wins. $200 at 3 micro = 6.7 points, inside gold's normal noise, so most trades are cut before they turn. Worst day -$861 (several cuts). Not better than 1 micro with no cut.
- 12 Dec: 90% system at 3 micro, out at a big loss then re-enter only when the 4h EMA20/EMA50 and 4h RSI(14) agree with the daily trend. Best: out at -$750, same side: +$2,553 / +$1,565 / +$5,933, 62/60/75% wins, worst day -$1,531 (never -$2,000). -$500 and -$1,000 and "either side" re-entry were weaker or lost in a period.
- 12 Dec: Alex asked for 20 micro. Out-and-re-enter (4h EMA20/50 + RSI) at 20 micro: out at -$750 loses (-$77/day last 6 months, worst day -$8,520); out at -$2,000 +$186/day / -$89/day / +$407/day; out at 25 pts +$129 / +$81 / +$416 per day, 60-75% wins, worst day -$10,204. A $2,000 wallet cannot carry 20 micro (10 points of room).
- 12 Dec: 12-day positions, last 6 months, 20 micro, no stop, in at the day's open, out at the 12th day's close. Side = 1-day trend: +$135,306, 5/10 won, worst -$49,744 (short 3-18 Aug into the rally). Follow last 12 days: -$51,290. Reverse last 12 days: +$49,250, 6/10. Chart tools/supercomputer/edgetests/gold/gold-12day-positions.png, on the bot page.
- 12 Dec, Alex: "take all the winning trades". Hindsight, every swing of 100+ pts on daily closes, last 6 months, 20 micro: 16 trades, all won, +$862,994 (60+ pt swings: 30 trades +$1.07M). Biggest: long 28 Jul-25 Aug +629 pts, short 9-20 Nov +602, short 18 Sep-30 Oct +502. Chart gold-all-swings.png, on the bot page. This is the ceiling, not a rule; next is finding what each turn looked like before it happened.
