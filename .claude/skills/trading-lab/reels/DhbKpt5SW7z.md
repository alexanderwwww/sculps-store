# DhbKpt5SW7z (asndtrading, 3K followers), sent by Alex 26 Dec 2026: "how to do that automatically, can an indicator do it"
GEX (gamma exposure) from SPX options: 1) gamma balance (negative = dealers short gamma = moves run), 2) biggest put/call GEX strikes = levels
(put wall 7,300 $1.8B as magnet/support), 3) entry on the break of a key level (opening low) toward the big GEX level. "Comment GEX for the PDF" funnel. Untested.
TradingView/Pine has no options data. Plan if Alex says build: Chrome extension fetches QQQ/NDX chain in HIS browser (CBOE delayed feed 307 -> cdn-api.cboe.com
answered 403 from this sandbox), computes GEX per strike + gamma balance + flip, converts to MNQ, draws with TradingView's own line tool (exact on price) + panel.
Backup feed: Polygon/ORATS (paid). Mockup: tools/reader/study/gexmock.py (example levels, 18 Dec chart).
