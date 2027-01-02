---
name: crt-945
description: The CRT 9:45 one-trade-a-day setup (previous 4H candle range, sweep, back inside, trade at 09:46 New York = 16:46 Athens) from the reel Alex sent 23 Nov 2026, tested, with the daily call script. Load for day trading, "one trade per day", CRT, 9:45, the daily BTC or gold call.
---
# CRT 9:45, one trade a day (Alex, 23 Nov 2026: "Learn how to do this. And you gonna do it everyday. Only one trade per day on
# daytrading. That's it. Also on Bitcoin one trade per day … the sure one, without slip, without guessing, without bugs.
# Cause you will either gonna win or you gonna stop loss.")

## The reel (Instagram, "CRT Overlay 2 by TheTimeless1", comment-for-access funnel = marketing)
Previous 4H candle's high and low. On the 2m chart: if price takes the low first, bias long; if it takes the high, bias short.
Enter only after 09:45 New York (the 09:46 candle), target the far side of the 4H candle, stop beyond the sweep. In and out in ~15 min.

## Test (backtest.py, Yahoo 2m, ~19 sessions per market, costs in)
| rule | NQ | ES | Gold | BTC |
|---|---|---|---|---|
| exactly as the reel | −0.14R | −0.41R | −0.09R | −0.34R |
| + 09:45 close back INSIDE the 4H range | −0.13R (6) | **+0.23R (7)** | **+0.23R (6)** | **+0.79R (7)** |
Verdict: the reel's version loses. The sweep **that closes back inside the range** (the real Candle Range Theory idea) is
positive on ES, gold and BTC, but on 6–7 trades only: not proven. So it runs every weekday, paper first, one trade, and every
result is logged below until 20+ trades decide it.

> Alex, 23 Nov: "After the 9:45 … when the candle closes, that's how we do it. We don't risk it. That's the point of the whole move." The close back inside is the rule, not an option.

## Daily routine (scheduled weekdays 16:46 Athens)
0. `python3 .claude/skills/crt-945/hours.py` (today's busiest hours) and look at the TradingView chart of BTC, ETH, SOL, gold.
1. `python3 .claude/skills/crt-945/today.py PF_XBTUSD PF_ETHUSD PF_SOLUSD PF_XAUUSD` (Kraken's own candles). `call` null = no trade today, say why.
2. A call: paper trade it on TradingView at once (same entry/stop/target), and send Alex the Kraken call in chat:
   side, entry, stop, target, R, size = his risk room ÷ stop distance. Kraken is Alex's (he places it himself).
3. Win or stop, nothing in between, no moving the stop. One trade per day, then done.
4. Log the result in the table below.

## X trades it on Hyperliquid (Alex, 24 Nov 2026 17:00 Athens: "trade it, bro"; then "trade the move as long as it goes")
From Wed 25 Nov, rule `crt_hl` in Supercomputer X (`tools/supercomputer/x/crthl.py`, settings `strategies.crt_hl`, live via
`live_override`, the ONLY Hyperliquid rule: the account stays on hold for everything else via `hold_except`).
- Market xyz:XYZ100 (HIP-3, Unified Account: the spot USDC is the margin, no transfer; real page: "Cross 20x Unified, Available to
  Trade 43.43 USDC"). Range = Hyperliquid 4h candle 10:00-14:00 Athens; ONE side swept 14:00-16:45; the 16:30-16:45 15m candle
  closes back inside -> long (low swept) / short (high swept). Market order at 16:46, stop 15 pts beyond the sweep on the ticket.
- TP1: half at the range midpoint (reduce-only limit). After TP1: stop to entry, then the rest trails 0.5% (~130 pts) from the best
  price, moved on the exchange every 0.1% gained (new stop first, read back, then the old one cancelled). Out at 22:55 Athens.
  Before TP1 only: out at market at 18:30.
- Size: max leverage (30x, read from meta), capped so the stop + fees lose at most 25% of the account (24 Nov numbers: 0.0353
  XYZ100 = $930, margin $31, loss at the stop $10.84). The page needs 30x set: 0.04 at 20x asked $52.57 margin of $43.43.
- No trade: both sides or no side swept, the candle not back inside, price past the midpoint or through the stop at 16:46, weekends,
  US holidays and half days (`skip_days`: 26 Nov Thanksgiving, 27 Nov half day, 24/25 Dec, 1 Jan...). Late after 16:50 = no trade.
- The tab: ONE background tab at 16:40 on /trade/xyz:XYZ100, drawn only while acting, closed when the day is done.
- Simulation (x/test/sim.mjs, section CRT) on the REAL 23/24 Nov candles: 24 Nov = LONG 26343, stop 26070, TP1 26507 (Alex's own
  trade); 23 Nov = swept both sides, no trade.

## Results log
| date | market | side | R |
|---|---|---|---|

## When everybody trades (hours.py, last 30 days, average 1h range by Athens hour; rerun daily, it is live data)
Measured 23 Nov 2026:
- **BTC, ETH, SOL: 16:00–18:00 Athens is the big window** (US stock open, 09:30 New York = 16:30 Athens). 17:00 moves 2.5–3× the
  quiet hours. Next: 04:00–05:00 (Asia). Quietest: 12:00.
- **Gold: 15:00–17:00 Athens** (US data at 08:30 New York = 15:30 Athens, then the open), and 03:00 (Asia). Dead at 00:00.
- So the one daily trade sits at 16:46 Athens, inside the window. Outside it, moves are small and fees eat them.
Kraken (Alex, 23 Nov): "you have to know when to enter. You're gonna observe the chart from TradingView." Read the TradingView
chart (BTC, SOL, ETH, gold) before the window and give the call; Alex places it.

## The 1,000+ test (big.py, 23 Nov 2026): REAL candles, BTC/ETH/SOL 5m, Jan 2022 – Oct 2026, 1,766 days each
| version | trades | win | avg per trade |
|---|---|---|---|
| reel, no close-inside rule | 2,778 | 34% | heavily negative (tiny stops) |
| **Alex's: 9:45 close back inside** | **1,267** | 45% | **−0.22R** after Kraken fees, **−0.02R with zero fees** |
| + wider stop (10% of range) | 1,267 | 47% | −0.19R |
| target capped 1R / 1.5R / 2R | 1,267 | 54/49/47% | −0.21R each |
Every year negative except 2022 (+0.02R). The short 19-day test that looked good (+0.79R on BTC) was luck of a small sample.
Verdict: on crypto this setup has no edge even before fees. It stays PAPER ONLY on TradingView (the daily 16:46 run logs it);
no real money on it unless the live log proves otherwise. Gold is not in the long test yet (no free 5m gold archive here).
Why real history and not "1,000 hypothetical charts": a made-up random chart has no market behaviour in it, so every rule
scores zero minus fees there. Only real candles can show whether the 9:45 move exists.

## Day-trading training plan (Alex, 23 Nov 2026 06:40 Athens: "I want you to day trade today on TradingView and train, test
## the strategies, and if you have bugs repair them. Then we get funded, and play with the money I'm gonna have in the funded")
- Daily 16:57 Athens task: CRT 9:45 on **NQ and ES** (`today_index.py`, Yahoo 2m; CME data on Yahoo can lag ~10 min, so it runs
  at 09:57 New York and only enters if price is still on the right side of the stop) + crypto CRT + break-retest, all on
  TradingView paper (OANDA:NAS100USD / OANDA:SPX500USD for the indices). Results go in the table above.
- Goal: a paper record good enough to trade a funded futures account (Alex will buy one; e.g. "Funded Hero Futures" from
  Pansit's live, whose 65% code is an affiliate code). Funded rules (daily loss, max drawdown) get read from the firm's own
  page before the first funded trade, never assumed.
- **Stocks too (Alex, 23 Nov 06:58: "people day trade stocks, whatever that is, do it").** US stocks trade 16:30–23:00 Athens
  (paper on TradingView, e.g. NASDAQ:TSLA, NASDAQ:AAPL, NASDAQ:NVDA). Method: the opening range (first 15 minutes after 16:30)
  of the day's biggest movers (gaps, news); a 5m close out of that range, a retest that holds, enter; stop on the other side of
  the retest; target 2R. Same rule as everything else: break, retest, enter. Nasdaq index (OANDA:NAS100USD) all day.

## The daily show on TradingView (Alex, 23 Nov: "when it's time you will open TradingView and do exactly what you must and show me how you do that, because we're gonna do it every single day")
- **16:24 Athens (weekdays), scheduled task "9:45 prep on TradingView":** the TV holds on TradingView. It opens OANDA:SPX500USD on 5m and draws the previous 4H high and low with labels (**the 4H candle is the VENUE's own candle, read from that venue, never computed from clock hours**: Kraken/Hyperliquid 4h = 10:00-14:00 Athens; the 09:00-13:00 window in backtest.py/today.py/examples.py is the NQ-futures day split of the backtest, not the candle Alex trades — 24 Nov this mismatch put the call on the wrong range), plus a line at the 16:45 candle. Alex gets two lines saying what would trigger the trade.
- **16:57 Athens, "CRT 9:45 daily call":** decides. On a call it draws the long/short position box and places it on paper, then watches it to target or stop. With no call, it says why with the levels.
- The screen stays on TradingView from 16:24 until the trade is done (/tmp/screen-hold stops the tab rotation).

| 2026-11-23 | NQ/ES/BTC/ETH/SOL/gold | no call | 9:45 closed far above the 4H high (NQ 26,599 vs 26,102; ES 7,212 vs 7,142). Crypto swept both sides in the rally, so there was no CRT setup on the trend day |

| 2026-11-24 | NQ 5m, 60 days (examples.py) | 13 setups in 50 sessions | 6 wins, 7 losses, avg -0.01R after costs: breakeven. Chart: charts/crt10-nq-24nov.png |
| 2026-11-24 | XYZ100 (Kraken, Alex by hand) | LONG 0.6029 @ 26,342 after the 16:45 candle closed back above the 10:00-14:00 4H low (26,202) after the 26,085 sweep | closed early, about +$30. First live CRT trade. Lesson: the 4H range is the 10:00-14:00 Athens candle (Kraken/Hyperliquid 4h), not 09-13 |
- 9 Dec 2026: the daily 16:45 call script now lives in the repo (`python3 .claude/skills/crt-945/nq1645.py <out.png> --wait`; Hyperliquid xyz:XYZ100 5m, range = the 10:00-14:00 Athens 4h candle on the UTC grid, read-only). The copy in the session scratchpad was lost when the container was replaced. Call of 9 Dec, 16:45 Athens: range 26,485 / 26,377, price 26,784 (high side taken at 14:35, never back inside) = no setup.
- Call of 10 Dec, 16:45 Athens: range 26,736 / 26,450; high side taken (15:30 wick to ~26,800, again 16:40), low side taken 16:15 (26,443); price 26,925 above the range = no setup (both sides swept).
