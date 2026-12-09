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
