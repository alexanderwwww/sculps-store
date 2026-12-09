---
name: map
description: map, Alex's TradingView indicator (Pine v6, tools/map/map.pine) that draws liquidity lines, sweeps, BOS/CHOCH, order blocks, fair value gaps and an always-on panel, from the Smart Money Concepts reel DgscQVNOt1-. Load when he says map, the indicator, the SMC tool, or wants it changed.
---
# map (built 9 Dec 2026, Alex: "build me a tool that is going to be visible all the time")
- Chosen form: TradingView indicator, not a Chrome extension (he trades TradingView only; it runs on his real candles, every chart, phone too).
- File: `tools/map/map.pine`. He pastes it in TradingView: Pine Editor -> paste -> Add to chart. Updates = paste the new text over the old and Save.
- What it draws: dashed "stops above/below" lines at the last swing high/low (EQUAL HIGHS/LOWS when within 0.10 ATR); "sweep" labels (wick through, close back); BOS / CHOCH on a CLOSE through the swing; order block box at the origin candle of each break; gap boxes (3-candle FVG >= 0.15 ATR); zones deleted when a candle closes through them; big BUY / SELL label when a sweep happens inside a zone (the reel's "sweep + order block"); top-right panel: trend, last signal, stops above/below, plan. Six alerts.
- Every event uses barstate.isconfirmed: nothing prints before the candle closes.
- Checked: syntax parsed with pynescript (/usr/local/bin/python3.13). NOT compiled by TradingView from here (no compiler available); first paste on his chart is the real compile. If the editor shows a red error, he sends a screenshot.
- Untested as a strategy: it is a map, not a signal with a proven win rate (see trading-lab/reels/DgscQVNOt1-.md and sweep-fvg).
- 9 Dec 2026 14:28 Athens: v1 COMPILED and ran on his TradingView (MNQ 1m). Alex rejected the look: "it doesn't move with the chart… too much going on, and I don't understand." v1 kept as `tools/map/map-v1.pine` (way back).
- v2 (same day): SIMPLE by default. Swing 10; one buy zone + one sell zone (order blocks only, gaps removed); BOS/CHOCH text off by default; signals are plotshape marks on the candle (BUY / SELL labels, tiny sweep arrows); panel is solid, 3 lines, bottom right, position is a setting. Rule for this tool: fewer marks, plain words, nothing he has to decode. He has ~9 other indicators on the chart (most hidden); never add clutter.
- He reaches the Pine Editor with Cmd+K -> "pine". He cannot open sent files: put the code in the chat in a code block. Tell him Cmd+A, Delete, then paste (first paste got mixed with the template text).
- v3 (9 Dec 2026, after "make it your best work… we need to trade liquidity and it must move with the chart; if I make the chart bigger or smaller or change the time, this should change with it"): liquidity first. Up to 3 untaken swing highs + 3 lows as dashed lines that DISAPPEAR when taken; yesterday's high/low in yellow (request.security D, intraday only); sweep of any line = tiny arrow, sweep inside a zone or of yesterday's high/low = BUY / SELL mark; one buy zone + one sell zone; panel shows trend, last event, nearest untaken stops above and below. All marks are plotshape/lines/boxes in bar+price coordinates (no fixed-size text labels piling up on zoom). Syntax parsed; TradingView compile happens on his paste.
- If drawings ever sit off the candles: the indicator got pinned to another price scale (his chart has scales A, B and Z). Fix on his side: hover "map" on the chart -> ... -> Pin to scale -> same scale as the symbol.

## 9 Dec 2026, 14:34 Athens: v3 rejected ("you gotta be retarded… ultra code max go search how liquidity indicators are made for trading view")
What his screenshot showed: BUY/SELL marks, triangles, the sell zone and the yesterday-low plot all drawn AWAY from the candles (a plot worth 26,411.50 sat where the axis read ~26,403; the sell zone floated ~130 px above its candle). The code was right; the instance on his chart was NOT on the candles' price scale. That is what "it doesn't move with the chart" meant from the first minute.

Facts read from TradingView itself (not guesses):
- Help Center, "Indicator moves separately or is not attached to the price": cause = the indicator is on No Scale or pinned to another scale. Fix = right-click the indicator NAME in the legend -> Pin to Scale -> the scale the price is on (Scale A / Right). https://www.tradingview.com/support/solutions/43000775579-indicator-moves-separately-or-is-not-attached-to-the-price/
- Pine docs, visuals/overview: overlay scripts use the chart's scale by default; `scale = scale.right/left` creates a NEW separate scale (never add it); and the declaration's visual settings (overlay, scale) are evaluated ONCE, when the instance first loads on the chart. Updating the code does not re-pin an instance already on the chart: a new instance must be added.
- His first "Add to chart" happened with the default template still mixed into the paste (compile error; the legend showed an extra item with a red "!"). Most likely that first load fixed the wrong pane/scale state and every "Update on chart" kept it.
- So for every new version: REMOVE map from the chart (hover the name -> X), then add the new one fresh; if marks still float, Pin to Scale.

Tooling built the same day:
- `python3 tools/map/check.py <file.pine>` sends the source to TradingView's own compiler (pine-facade translate_light, user Guest, source only) and prints errors/warnings with line numbers. v1 and v3 both compile with 0 errors. RULE: no version of map reaches Alex without this check printing COMPILES.
- Open-source script sources can be read from `https://pine-facade.tradingview.com/pine-facade/get/PUB%3B<32hex>/last?no_4xx=true` (field "source"); the id is in the script page HTML. tradingview.com needs `curl --compressed`.
- Lesson (never again): a parser saying "syntax ok" was reported as checked while the thing he would see was never looked at. The compile is now real; the look still has to be previewed before sending (rule 4).
