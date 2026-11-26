---
name: chartread
description: chartread — Alex's Chrome extension that works like a screenshot tool on any chart (TradingView, Hyperliquid, Kraken Pro, Binance, GMGN, NinjaTrader web): drag a rectangle, it reads the real candles, scores bearish→bullish 0-100 with each factor's points, gives LONG / SHORT / NO TRADE with entry, stop, TP1, TP2, shows the closest past charts from a 1M-chart pattern memory and draws the projected path. Load when the work touches chartread, "the chart extension", "the screenshot that reads the chart", the pattern memory, or an update to it.
---
# chartread (built 26 Nov 2026, shell build 1, engine 1)

Alex: *"build me an extension, Apple style, it works like a screenshot: I press it, it takes a screenshot of the chart, and it
gives me the stats of how bearish or how bullish it is ... A super crazy one."* Then: a pattern memory of 1M charts, a clear
call, drag-to-select, liquid glass, the predicted chart, and the matched past charts shown while it searches.

## Where things are
- Code: `tools/chartread/ext` (the unpacked extension), `tools/chartread/memory` (fetch.py, build.py), `tools/chartread/test`.
- Publish: `tools/chartread/pack.sh --publish` (zip to R2 → `https://kerberos.gardenbuddystore.workers.dev/media/chartread-<build>-<hash>.zip`;
  version.json, engine.js and the matched-chart history to `https://chartread.gardenbuddystore.workers.dev`, its own static worker).
- Engine-only update: bump `ENGINE_BUILD` in `ext/engine.js`, run `pack.sh --engine`. Every installed copy uses it at the next read.

## How it works
1. Toolbar button or **Alt+Shift+S** → `captureVisibleTab` (clean, before anything is drawn) → the frozen frame is shown dimmed
   with a crosshair; he drags a rectangle (click / Enter = whole screen, Esc = cancel). Crop uses image px ÷ CSS px (DPR, zoom).
2. Detection: on tradingview.com the page's own `TradingViewApi.activeChart()` (MAIN world) gives symbol, resolution, visible
   time range and price range; the pane element gives its pixels, so the rectangle maps to an exact time range (and the price
   lines are drawn on his crop). Elsewhere: URL path (Hyperliquid /trade/X, GMGN /token/mint, Binance /trade/X_Y, Kraken
   /trade/x-usd), toolbar selectors (data, updatable via version.json `probes`), title scan (NinjaTrader). If the rectangle cannot
   be mapped: last N bars, N ∝ its width. If the rectangle ends in the past, the read is "as of" that moment, the call is a
   back-test graded against what really happened, and it is never logged as one of his calls.
3. Data (all free, no key, read through the extension background): Binance `data-api.binance.vision` klines (api.binance.com is
   451 from US containers; both are tried), Yahoo v8 chart (NQ=F, GC=F, ES=F… 4h is built from 1h), Hyperliquid candleSnapshot
   (venue's own data on Hyperliquid pages, incl. xyz:XYZ100 / xyz:GOLD), GMGN mints via DexScreener pair (most 1h volume) +
   GeckoTerminal OHLCV.
4. Score = 50 + points, each factor capped: trend 10, structure 8, RSI 4, MACD 4, volume 3, support/resistance 5, candles 4,
   higher timeframes 9, pattern memory 3 × reliability (reliability = holdout edge / 3 pts, 0 when there is no edge). Caps sum to 50.
5. Call: LONG only at 65+ with the higher timeframes up, SHORT only at 35- with them down, else NO TRADE with the reason.
   Entry = market, or the 20 EMA when price is more than 1 ATR stretched. Stop beyond the nearest swing (if 0.5–3 ATR away, +0.15 ATR
   buffer) else 1 ATR. TP1 = 1R, TP2 = next swing level (≤4R) else 2R. $ risk per 1 MNQ ($2/pt) and 1 MGC ($10 per $1).
6. Stale feed = NO TRADE. Yahoo's intraday candles can stop while its quote moves (26 Nov 2026, Thanksgiving: NQ=F and GC=F
   candles ended 06:45 Athens, quote live at 15:19). The panel says so in orange and refuses a call.
7. Call record: every live LONG/SHORT goes to `chrome.storage.local` (`data.calls`), graded at each later read with the candles
   after it (same bar touching TP and SL = SL). Shown as "Your calls: X of Y hit TP".

## Pattern memory
- `memory/fetch.py` (Binance 16 pairs × 15m/1h/4h/1d since 2017, Hyperliquid 5000-candle snapshots, Yahoo daily max + 1h 730d + 15m 60d)
  → `memory/build.py` → `ext/memory/mem.bin` + `mem.json`, and `memory/out/hist/*.bin` (non-Binance history for match charts).
- Window = 25 scale-free features (closes at Fibonacci lags in ATR, range position, EMA distances and slope, RSI, MACD, volume z,
  last 3 bodies and wicks) → standardised → PCA 16 → int8. Outcomes: forward move at 1,2,3,5,8,10,13,20 bars (0.1 ATR units), +1 ATR
  before −1 ATR. Window source kept (series id + end time) so matches are drawn from real history.
- The JS feature code mirrors build.py; `test/unit.test.mjs` proves they agree on real candles.
- Honest test: newest 20% of time held out (train windows purged if their outcome crosses the cut). If the edge is under
  1 point, the panel says "weak signal" and the factor counts for ~nothing.
- **Build of 26 Nov 2026:** 1,020,000 windows from 133 series (6,047,637 candidates thinned evenly; small series kept whole),
  cut 26 Mar 2026, 20,000 held-out charts scored with k=500: **right 50.8%** vs coin 50% and "always down" 50.5%
  (crypto 51.5%, futures/stocks 50.1%; confident calls, 1.3% of charts, 55%). Edge 0.3 points = **weak signal**. Said in the
  panel, counted at ~0 in the score. Shape similarity alone does not predict direction; the memory is a learning view
  (what similar charts did next), not an edge. Do not tell Alex otherwise.
- Sizes: mem.bin 30.6 MB (16 B shape + 8 B outcomes + 1 B hit + 1 B series + 4 B time per window), zip 21 MB,
  match history on the worker 7.3 MB (69 Yahoo/Hyperliquid series; Binance matches are re-fetched from Binance by time).
- Yahoo answers python urllib with 429 but curl with 200, and `range=max` daily silently returns 3-month bars: fetch.py uses
  curl and an explicit period1/period2.

## Updating it (rule 35)
- MV3 forbids remote code in extension pages, but a **sandboxed** extension page may eval. The panel is `panel.html` (sandbox);
  the background downloads `engine.js` named by `version.json` and hands it over; the sandbox evals it if its build is newer than the
  bundled one, else keeps the bundled engine. The engine is the whole read and the whole panel. Proven in Chromium (engine 99 test).
- What still needs a new zip: manifest, background.js, content.js (capture, selection overlay, glass frame). The panel then shows
  "New chartread build N: download" from version.json `shell`.
- Not Chrome Web Store material (remote code), and it does not need to be.

## Install (Alex, 3 clicks after the download)
1. Unzip `chartread.zip` (double-click). 2. Chrome → `chrome://extensions` → Developer mode on → **Load unpacked** → the
   `chartread` folder. 3. Pin it (puzzle icon → pin). Then press it on a chart, or Alt+Shift+S.

## Look (liquid glass, numbers from flip-ui)
Frame: blur 24, saturate 1.7, tint 6% white, top rim 1.6px at 35% white, inner shadow 12px 16% black bottom-weighted, outer 24px
12% black 4px down, edge light .52 top / .30 bottom, one 13% specular sweep on arrival (2.6 s, never looping), spring
cubic-bezier(.22,1,.36,1). Everything readable sits on frosted cards (white 80→68%) so it works on dark pages (Hyperliquid)
and light ones (TradingView). No SVG refraction/displacement: the "refractive" part is light, not a lens.

## Testing (what was run, 26 Nov 2026)
`pack.sh` = unit tests (indicator math vs known values: EMA lag, StockCharts RSI table, ATR, MACD; call rules; grading; detection;
slot mapping; JS↔Python feature parity) + `test/e2e.mjs` in Playwright Chromium with the unpacked extension on the real
pages: TradingView NQ1! 15m and BTCUSDT 1h (real mouse drag-select, mapped through TradingView's API), XAUUSD, Hyperliquid
BTC and xyz:XYZ100, Kraken Pro btc-usd, Binance SOL_USDT, GMGN JUP mint, typed GOLD 4h, engine-99 update without re-install,
then the same from the unzipped release in a path with spaces. The test copy adds `<all_urls>` only because Playwright cannot
press the toolbar button (the press is what grants activeTab).

## Limits (say them, do not hide them)
- Read, not advice. The score is a transparent mix of standard indicators; nothing proves it wins.
- Hyperliquid / Kraken / Binance / GMGN: timeframe only from the toolbar if their chart exposes it; otherwise the panel says the
  timeframe was not read and the chips switch it. Rectangle→time mapping is exact only on tradingview.com.
- Kraken Prop gold uses Yahoo GC=F (not Kraken's own feed). NinjaTrader web detection is a title scan, not tested live.
- Logged-in TradingView layouts were not tested (the agent has no account): the API used is the same object.

## v1 feedback (Alex, 26 Nov ~16:30 Athens)
- "Does not really work good." Remove the projected-path drawing. Kraken Prop XYZ100 not read (bug). Not accurate. "Charts are always the same: it has to ALIGN PERFECTLY": matches must visually overlay the selected chart.
- Process he set: progressive learning = builder, then independent inspector grades, repeat until inspectors say satisfying AND it works in real life. Do not ship a version the inspector has not passed.
