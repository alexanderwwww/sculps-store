# noise area: the live system (31 Dec 2026)
Indicator: tools/noisearea/noise-area.pine (compiles 0/0). MNQ1!, 1-30m chart. 2 MNQ. Checks 10:00-15:30 NY (17:00-22:30 Athens), flat 16:00 NY.
Alerts: BUY / SELL (entries, flip included) / EXIT (flat only, never on the same bar as an entry) -> safe for a reversing bridge.
AUTO-TRADING route (Alex: "I want you to trade automatic"): TradingView alert -> PickMyTrade ($50/mo, 7-day free trial, no card; supports
Tradovate prop firms MFFU, Tradeify, Lucid; Apex = manual-order rules; Topstep NOT possible, TopstepX bans remote routing). Needs paid
TradingView (Essential+) with 2FA. PickMyTrade generates the alert code per account: paste as-is, reverse_order_close = true.
Test on a Tradovate DEMO first, then the prop account. MFFU allows automated trading unless it exploits sim fills (Fair Play article).
TradersPost alternative: $49/mo, JSON {"ticker":"MNQ1!","action":"buy","sentiment":"bullish","quantity":2}, flatten = {"action":"flatten"}; prop support unconfirmed.
