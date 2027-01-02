# DgI6OW-S4oR · bennnytrades · "TradeX ORB Sniper v3.6" on NQ1! 15m (watched + HEARD 24 Nov 2026)

Source: instagram.com/reel/DgI6OW-S4oR, 103 s, frames + full audio transcript (tools/reel-reader/transcribe.py, faster-whisper base).
Caption: "This was only a month of data. Want to view the long term history? Comment "orb" and I'll send it to you" = comment-for-DM
funnel, marketing. The indicator is invite-only, closed source, sold by TradeX Labs (tradexlabs.com); the TradingView listings
(script ids 261Qlwpy, d0hT8wRZ) were up in search on 24 Nov but answer 404 now.

## What he says (transcript)
- "This strategy had a 95% win rate with one losing trade this month." "V2 and V3 are scalping variations, V1 and V4 are intraday."
- "The system defines the range for you. When price closes above or below that range, it shoots a signal to enter and shows
  exactly where to place your stop loss and take profit."
- V4 "has a positive reward:risk", was "relatively flat" this month. "The whole idea is to offset all the variations with one
  another ... if you run all the strategies together, you would be in profit."

## On screen (TradingView Strategy Report, NQ1! 15m, $100k account)
| version | period | net P&L | max DD | trades | win |
|---|---|---|---|---|---|
| (opening frame, V2) | ~Apr 2026 | n/a | $1,443 (1.44%) | 24 | 95.83% (23/24), PF 8.43 |
| V4 | entire history (~2023-Apr 2026) | +$497,980 (+498%) | $99,280 (41.08%) | 988 | ~46% |
| V4 | last 30 days | +$11,925 (+11.9%) | $23,410 (17.30%) | 28 | 46.43% (13/28) |
| V2 | last 30 days (to 28 Apr 2026) | +$28,080 (+28.1%) | $4,855 (4.79%) | 25 | 96.00% (24/25) |
Example V2 trade (14 Apr 2026): long 3 lots, entry 25,775.00, TP 25,794.00 (+19 pts). Another: TP 25,812, 5 lots.
Inputs: ORB Mode V1/V2/V3/V4, Risk Per Trade ($) 5,000, Max Contracts 100, ORB Wick Rejection Filter, Risk/Reward/Get Ready colours.
Listing: ranges = pre-market session, 5-min opening range, 15-min opening range, volume-adaptive (which V is which: not published).

Reading: a 96%-win scalp with a 19-pt target means the stop is many times the target. A 41% drawdown on V4 is not a prop-firm
strategy whatever the hashtags say. The 30-day screens are hand-picked months (V2 good, V4 flat).

## Our test (orb-sniper/orb.py, Yahoo NQ=F 5m, 50 sessions 16 Sep - 24 Nov 2026, 1 pt cost per trade, one trade a day)
Grid of every plausible reading (3 ranges x 5m/15m close x stop at range / mid / signal candle x target 0.25-3x risk x wick filter).
Chosen on the first 25 days, confirmed once on the last 25.
| rule | 1st half | 2nd half (unseen) |
|---|---|---|
| **Best: pre-market range (04:00-09:30 NY), 5m close outside, stop = signal candle's far end, target 1:1** | 23 tr, 70% win, +0.37R | **25 tr, 56% win, +0.11R (+268 pts)** |
| Best scalp version (15m ORB, 15m close, stop mid-range, target 0.75x) | 22 tr, 68%, +0.23R | 22 tr, 55%, **-0.03R** |
| Highest-win-rate version (5m ORB, 15m close, stop other side, target 0.25x) | 88% win, +0.13R | 75% win, **-0.04R** |
| CRT 16:45 (crt-945, Alex's close-inside rule), same days | 6 tr, 33%, -0.24R | 8 tr, 50%, +0.04R (all 14: -0.08R) |
164 of 252 versions were positive on the second half: Nasdaq trended hard in this window, so breakouts in general paid. That is
the market, not this indicator. The 96% scalp does NOT survive costs out of sample here.
Chart of the last 10 real trades of the chosen rule: orb-sniper/orb10-nq-24nov.png.

## Verdict
Worth a paper run, not money. The pre-market-range 1:1 breakout beat CRT 16:45 on the same 50 days (+0.11R vs -0.08R, 25 vs 14
trades), but 25 unseen trades in one trending regime prove nothing. Next: rerun on a longer NQ 5m archive (2+ years) before any
funded-account use. The scalp "95% win" version: hype once costs and out-of-sample are applied.
