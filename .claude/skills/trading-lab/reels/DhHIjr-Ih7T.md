# Reel DhHIjr-Ih7T (dr1bex, 5K followers, sells absorbed.gg order-flow tool; sent by Alex 19 Dec 2026)

Claim: "Why is there a QQQ price on my NQ chart?" QQQ and NDX hold the same 100 companies as NQ. The big options trade at ROUND prices on QQQ and NDX, so he converts those prices onto the NQ chart and treats them as walls.
Shown: QQQ 655 = NQ 26,930; NDX 27,000 = NQ 27,026. 10 Dec 09:56 ET: a "157" bubble (157 contracts bought, absorbed.gg order flow) at NDX 27,000, price stopped; short 1 NQ, stop -$500, target the next line QQQ 655: +$1,950 in two minutes.
Marketing: comment-for-more funnel, paid indicator ("link in bio"). Alex: "I don't need a paid indicator, you can do that"; "the indicator constantly does the conversion".

Built (free): tools/qqqlevels/qqq-levels.pine. Re-measures NQ/QQQ and NQ/NDX on every bar where QQQ/NDX printed, draws QQQ $1 strikes ($5 bold), NDX 100s (500 bold), optional key strikes highlighted. Compiles on TradingView's compiler (tools/map/check.py). Not yet seen on a live chart. The "157 bought" order-flow bubble is NOT in it (needs tick/order-flow data).
Verdict: untested as an edge. Worth a backtest: does NQ react at converted QQQ $5 strikes / NDX 500s more than at random levels?

## Test (20 Dec 2026, tools/supercomputer/edgetests/nasdaq/qqq_levels.py, Yahoo NQ=F / QQQ / ^NDX)
Touch of a converted level in the New York session; "reject" = NQ moves R points back before R points through, within 1 hour; one touch per level per side per day. Control = levels halfway between.
5-minute, 50 days (Oct-Dec 2026):
- QQQ $5 strikes: R=20 -> 57.1% reject (177 touches) vs control 48.4%; R=40 -> 54.2% (216) vs 48.4%. THE ONLY ONE WITH AN EDGE.
- QQQ $1 strikes: 49.6% vs 51.9% control. No edge (noise).
- NDX 500s: 47.5% vs 44.3% (59 touches). NDX 100s: 50.1% vs 48.9%. No edge.
1-minute, 6 days only (too few): QQQ $5 63% vs 42%, NDX 500 69% vs 46% (13 touches).
Money: fade a QQQ $5 strike, stop 20 / target 20 NQ points = ~57% win, ~+2.3 points per trade after costs, ~3.5 touches a day. Small edge, not a system alone; use it as the WHERE, with a candle confirmation as the WHEN.
Indicator advice: turn OFF "Show small strikes too" (the $1 strikes are noise).
