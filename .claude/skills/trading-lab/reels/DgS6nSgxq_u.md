# DgS6nSgxq_u — FiFi Trades (tqe_fifi_trades): 9 EMA x VWAP (28 Nov 2026)
- Claim: "EMAs don't work" -> shows a green November P&L calendar. 3m timeframe.
- Rules: enter when a candle closes through VWAP in the direction the 9 EMA is crossing (up = calls/long, down = puts/short);
  exit when a candle closes through the 9 EMA; EMA weaving around VWAP = chop zone, don't trade. Indicator marks entry triangle + exit.
- Funnel: "comment EMA" / link in bio for free guide + indicator = marketing.
- Tested 28 Nov (exact rules, chop = 3+ EMA/VWAP crosses in 20 bars):
  - BTC 3m, 5 days (Hyperliquid): 106 trades, 26% win, -6.9 pts/trade before fees, -61 after taker fees.
  - Nasdaq xyz:XYZ100 3m, NY session only, 11 days: 84 trades, 26% win, -7.5 pts/trade after ~1 pt cost = -$1,258 on 1 MNQ. Chop filter off: -$1,046.
- Verdict: loses as shown (small sample, 11 days). Built for Alex anyway: tools/tradingview/ema9-vwap.pine (Pine v6, alerts).
