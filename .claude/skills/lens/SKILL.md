---
name: lens
description: lens — Alex's liquid-glass square that sits over any chart, resizes freely, recognises the pattern underneath and draws the predicted next candles on the spot with the trend. Successor to chartread. Load when he says lens, the glass square, or the chart lens.
---

# lens (Alex, 30 Nov 2026)

Status: BUILT and published 30 Nov 2026 (build 1, engine 1). Alex said build ("get a team to create it perfectly").

Settled so far (his words):
- Name: **lens**.
- A **liquid glass square**, resizable as big or small as he wants.
- Reads the pattern **underneath** it.
- **Predicts the prices and draws them as candles** right on the spot.
- Reads the **trend** instantly.
- Same type of tool as chartread ("your failed chart reader"), so reuse chartread's candle reading and pattern match (`.claude/skills/chartread/SKILL.md`), not its look.

Open (from the drawing): placement/resize handles, what is drawn on top, which charts (TradingView, NinjaTrader, Kraken).

## Alex's drawing, 30 Nov 2026 07:12 (gold chart, TradingView)
- Image 1 "without": plain chart, price ends at the right edge.
- Image 2 "with": a rounded glass square placed over the LAST candles and the empty space to the right of them. Inside it, starting from the last candle, a drawn path of what comes next (his sketch: dip, then strong rise to a level above). The square can be dragged wider/longer.
- It is a **Chrome extension**: reads everything on the page.
- Inside the square it names what is happening: **manipulation, liquidation, breakout, etc.** and the trend.
- It **recommends LONG or SHORT** ("because I cannot read all the moves yet").
- It knows all the known chart patterns and day-trading reading.

## Build 1 (30 Nov 2026, ~09:44 Athens) — what shipped
- **Download:** https://kerberos.gardenbuddystore.workers.dev/media/lens-1-5918339d3ff9c43c.zip (16 MB, sha256 5918339d…). Install: unzip,
  chrome://extensions, Developer mode on, "Load unpacked", pick the `lens` folder. Then press the lens icon (or Alt+Shift+L) on a chart.
- **Updates itself** (rule 35): https://lens.gardenbuddystore.workers.dev/version.json {shell, engine, engineUrl, zip, cmd}. Any engine build
  DIFFERENT from the installed one is fetched (either direction) and runs from the next open; build + engine on screen (ⓘ details foot).
  Agent command: put `"cmd": {"id": "<new id>", "do": "reload-engine" | "clear-candles"}` in version.json; runs once per id.
  Engine-only update: bump `LENS_BUILD` in ext/lens.js, `tools/lens/pack.sh --engine`. New zip: bump SHELL_BUILD + manifest version_name, `pack.sh --publish`.
- **Code:** `tools/lens/ext`: background.js (shell: chartread's proven readers probe/tvProbe + lite mode, makeRoom, whales), content.js (the
  glass), panel.html/panel.js (sandbox), core.js (= chartread engine 9, unchanged), path.js (predicted path), setups.js (R1/R2), lens.js (UI +
  read + names + call). Memory = chartread's mem.bin (git keeps one copy; pack.sh copies it in). Tests: test/unit.test.mjs, test/e2e.mjs,
  test/setups.parity.mjs + setups_dump.py, test/patheval.mjs. memory/patheval-{30,60,100}.json + inject.py.
- **The glass:** rounded square (radius 28), CLEAR middle (his candles stay sharp), 16 px frosted rim (live backdrop blur 7 + saturate 1.9),
  lit specular border, one light sweep on arrival. Drag by any rim band, resize from any corner, ✕ / Esc closes, ⓘ on the bottom rim shows the
  details on hover (click pins). The middle passes clicks to the chart. Bottom bar: market, timeframe, call pill, 5m-1D trend chips, the main name.
- **Placement:** half over the last candles, half over the empty space; if the chart has less empty space on the right than that, lens widens
  TradingView's right margin (setRightOffset, a view setting only). Geometry re-read every 2.5 s (scroll/zoom: drawing stays on the candles),
  full re-read when a candle closes or every 60 s, and after every drag/resize.
- **Path:** the per-step median of the look-alikes' next candles (chartread's search: Pearson >= 0.9, causal, 8+ needed), each in its own
  ATR from its last close, put in today's ATR from the last closed close; middle-half band in blue; drawn on his chart's own grid (time axis
  and price scale asked of the chart object; e2e checks x = the chart's own time of the last closed candle, y within 1.5 px, spacing equal).
  No chart object (NinjaTrader web, Binance Original): drawn to its own scale, labelled "own scale". Under 8 look-alikes: no path, said.
- **Names (descriptions, never calls):** liquidation cascade (a 3x+ ATR candle on 3x+ median volume in the last 6), liquidity sweep / manipulation
  (CRT swept and back inside), failed breakout, breakout (broke and holding), change of character, break of structure, quiet range, trend count.
- **Whales (live, rule 36):** Hyperliquid leaderboard re-read every 30 min; wallets with $1M+ account, profit all-time AND month AND week, best
  all-time first, 25 of them; wallets turning their account over 30x+ a month left out as market makers (30 Nov: 75 of 471). Positions read
  live (clearinghouseState; xyz dex for XYZ100/GOLD). Shown with long/short $ and counts; NOT in the call (no tested record).
- **Call:** SHORT only from the two BTC setups that survived (R1 15m breakdown+retest regime e in Alex's windows; R2 16:30 first-5m-low regime b),
  coded as tested: `test/setups.parity.mjs` = bearshorts.py on 25 months of BTC 1m, 2,555 R1 and 421 R2 signals, every time/entry/stop/edge and
  regime/window flag equal. Live on Hyperliquid's candles, levels shown in the chart's prices (ratio to HL). Else chartread's tested-rule gate:
  0 rules pass, so NO TRADE with the cell's measured reason. No long setup passed anything, so lens never shows LONG.
- **Path measured on unseen charts (test/patheval.mjs, newest 20% of each series, direction vs the test set's majority, Holm):**
  N 60: NQ 5m 47%/43% vs 54%/51% · 15m 61%/42% vs 50%/53% · 1h 60%/48% vs 59%/55% · 4h 50%/46% vs 57%/61%;
  GOLD 5m 47%/53% vs 51%/54% · 15m 58%/55% vs 56%/52% · 1h 56%/59% vs 59%/62% · 4h 47%/57% vs 51%/53%;
  BTC (only 15-20 windows) 5m 65%/45% vs 56%/65% · 15m 41%/53% vs 53%/56% · 1h 40%/80% vs 53%/53% · 4h 45%/50% vs 53%/56% (h10/h20).
  N 30 and 100 the same picture. **0 of 72 cells beat chance after Holm.** The path is a picture of what look-alikes did, not a forecast that
  beats chance, and the ⓘ says so with the numbers for the cell he is on.
- **Tests at publish (30 Nov, real Chromium, live pages):** unit 6/6; R1/R2 parity 2/2; e2e 110 checks ALL OK on TradingView NQ1! 15m, GC1! 5m,
  BTCUSDT 15m, Hyperliquid BTC 15m (open, read, names, call, path on the grid, ⓘ details, whales, BTC regimes = bearnow.py, real-mouse drag by
  the rim and corner resize with re-read and path still on the last closed candle, Esc); the unzipped release with real permissions opened by
  the toolbar press (CDP triggerAction): 31 checks OK; zip downloaded back byte-identical; live engine.js byte-identical.
- **Not proven:** Kraken Pro/Prop and NinjaTrader web pages (readers are chartread's, but lens's drawing there is untested); his signed-in
  TradingView with real-time data (tests ran logged out, 10 min delayed CME); a live R1/R2 SHORT (none fired during the tests: regimes
  were checked equal to bearnow.py, the plan math by unit test); the whale side as a signal (no history to test it on).
- **Way back:** chartread is untouched (build 6, engine 9). lens build 1 is the first build; to roll an engine back, publish the previous
  engine.js under a NEW engine number with pack.sh --engine.
