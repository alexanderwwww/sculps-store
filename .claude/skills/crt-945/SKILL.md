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
- **16:24 Athens (weekdays), scheduled task "9:45 prep on TradingView":** the TV holds on TradingView. It opens OANDA:SPX500USD on 5m and draws the previous 4H high and low (09:00-13:00 Athens) with labels, plus a line at the 16:45 candle. Alex gets two lines saying what would trigger the trade.
- **16:57 Athens, "CRT 9:45 daily call":** decides. On a call it draws the long/short position box and places it on paper, then watches it to target or stop. With no call, it says why with the levels.
- The screen stays on TradingView from 16:24 until the trade is done (/tmp/screen-hold stops the tab rotation).

| 2026-11-23 | NQ/ES/BTC/ETH/SOL/gold | no call | 9:45 closed far above the 4H high (NQ 26,599 vs 26,102; ES 7,212 vs 7,142). Crypto swept both sides in the rally, so there was no CRT setup on the trend day |

| 2026-11-24 | NQ 5m, 60 days (examples.py) | 13 setups in 50 sessions | 6 wins, 7 losses, avg -0.01R after costs: breakeven. Chart: charts/crt10-nq-24nov.png |
| 2026-11-24 | XYZ100 (Kraken, Alex by hand) | LONG 0.6029 @ 26,342 after the 16:45 candle closed back above the 10:00-14:00 4H low (26,202) after the 26,085 sweep | closed early, about +$30. First live CRT trade. Lesson: the 4H range is the 10:00-14:00 Athens candle (Kraken/Hyperliquid 4h), not 09-13 |
