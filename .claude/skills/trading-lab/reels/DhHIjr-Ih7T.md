# Reel DhHIjr-Ih7T (dr1bex, 5K followers, sells absorbed.gg order-flow tool; sent by Alex 19 Dec 2026)

Claim: "Why is there a QQQ price on my NQ chart?" QQQ and NDX hold the same 100 companies as NQ. The big options trade at ROUND prices on QQQ and NDX, so he converts those prices onto the NQ chart and treats them as walls.
Shown: QQQ 655 = NQ 26,930; NDX 27,000 = NQ 27,026. 10 Dec 09:56 ET: a "157" bubble (157 contracts bought, absorbed.gg order flow) at NDX 27,000, price stopped; short 1 NQ, stop -$500, target the next line QQQ 655: +$1,950 in two minutes.
Marketing: comment-for-more funnel, paid indicator ("link in bio"). Alex: "I don't need a paid indicator, you can do that"; "the indicator constantly does the conversion".

Built (free): tools/qqqlevels/qqq-levels.pine. Re-measures NQ/QQQ and NQ/NDX on every bar where QQQ/NDX printed, draws QQQ $1 strikes ($5 bold), NDX 100s (500 bold), optional key strikes highlighted. Compiles on TradingView's compiler (tools/map/check.py). Not yet seen on a live chart. The "157 bought" order-flow bubble is NOT in it (needs tick/order-flow data).
Verdict: untested as an edge. Worth a backtest: does NQ react at converted QQQ $5 strikes / NDX 500s more than at random levels?
