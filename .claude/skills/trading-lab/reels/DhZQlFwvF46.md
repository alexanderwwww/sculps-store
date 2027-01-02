# DhZQlFwvF46 (paulmarcusfx, 11K followers), sent by Alex 26 Dec 2026: "automate this with indicators ... on the current zone on the current move"
Method (NQ, IG chart): 15m trend by BOS -> wait for price to return to the 15m supply (bearish) / demand (bullish) zone -> 1m CHoCH inside the zone
-> mark the 5m order block -> sell/buy the retest of that order block, stop just beyond it, target 5R. "Entering a zone alone isn't a reason, wait for confirmation."
Backtest (tools/reader/study/sdzone.py, NQ 1m 2020 -> 18 Dec 2026, 0.5 pt cost, 15 micro): 2,957 trades, LOSES every year at every target:
2R win 29-32% -$285K total; 3R -$321K; 5R win 14-19% -$291K (2026: 352 trades, -$16.8K at 5R, worst run -$55K). Median risk 15 pts.
Same lesson as BTC: fading zones/liquidity loses, price runs through. Verdict: do not automate as a trading signal.
