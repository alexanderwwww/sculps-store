# Dhbp_Bdq7TE (mgd.trades, 7K followers), sent 27 Dec 2026: "It's called silver bullet" - reel title "The Indicator That's Getting Me BANNED", CTA "check the pinned comment" (funnel). Video would not download (embed only shows the cover).
ICT SILVER BULLET tested (tools/reader/study/silverbullet.py, NQ 1m 2020 -> 18 Dec 2026, 15 micro, cost 0.5 pt):
rules: window 03-04 / 10-11 / 14-15 NY; liquidity = range just before the window; inside the window price sweeps that high/low, then an FVG forms the other way;
limit at the FVG near edge, stop 1 pt past the sweep, target 1/2/3R, flat 60 min after the window, one trade per window per day.
- 10-11 NY (17:00 Athens, the main one), 1m FVG: 1,347 trades, 2R -$69K, 3R -$53K. 5m FVG: 397 trades, 1R +$3.7K, 2R -$2.4K, 3R -$4.8K (2022 +$30K, 2024-26 negative).
- 03-04 NY: -$11K to -$33K. 14-15 NY: -$20K to -$113K.
Verdict: no edge on Nasdaq; only 2022 (trend year) paid. Not built unless Alex asks for it as a drawing tool.
(bug fixed on the way: bars hour/minute are uint8, hour*60 overflowed -> cast to int32.)
- 27 Dec 2026: built tools/silverbullet/silver-bullet.pine (drawing tool, same rules as the backtest; compiles 0/0; 1m-5m charts only).
