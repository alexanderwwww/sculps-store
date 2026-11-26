---
name: chartread
description: chartread — Alex's Chrome extension that works like a screenshot tool on any chart (TradingView, Hyperliquid, Kraken Pro and Kraken Prop, Binance, GMGN, NinjaTrader web): drag a rectangle, it reads the real candles, scores bearish→bullish 0-100, lays the past charts that ALIGN with his selection (90%+ correlation) over it, and gives LONG / SHORT / NO TRADE with entry, stop, TP1, TP2 — calling only what beat chance on held-out history. Load when the work touches chartread, "the chart extension", "the screenshot that reads the chart", the pattern memory, the call accuracy, or an update to it.
---
# chartread (v2 built 26 Nov 2026: shell build 2, engine 3)
Live: `https://chartread.gardenbuddystore.workers.dev/version.json` → shell 2, engine 3, mem `/mem2/2fb0ec226ac2/`.
Zip (build 2): `https://kerberos.gardenbuddystore.workers.dev/media/chartread-2-09296045da1ca6e1.zip` (12 MB, sha256 09296045…).
Installed build-1 copies: proven in Chromium to switch to engine 3 + the v2 memory by themselves ("build 1 · engine 2" on screen,
40 aligned matches); they also show "New chartread build 2: download". The build-2 zip is only needed for the bundled memory
(no 17 MB download per site).

## What Alex said and what changed (v1 → v2, 26 Nov 2026)
- *"I don't want it to draw the chart movement."* → the projected path (fan, band, median line) is GONE. Do not bring any future path back
  (also not as the faded "what happened next" of a match: matches are drawn only over his selection).
- *"It cannot read Nasdaq XYZ on Kraken."* → Kraken Prop detection + routing (below).
- *"It has to ALIGN PERFECTLY."* → v1 matched 25 coarse PCA features; v2 slides his exact candles over raw history and keeps only
  matches whose close path correlates ≥ 0.9, drawn on top of his candles on the same scale.
- *"Only pattern recognition is not enough, you need calculations."* → the call is a model over real analysis + matches, judged on
  held-out data. Result: nothing beat a coin flip, so v2 says NO TRADE and shows the measured numbers (see Accuracy). Do not tell
  Alex it has an edge. It does not, yet.

## Where things are
- Code: `tools/chartread/ext` (the unpacked extension), `tools/chartread/memory` (fetch.py, build2.py, evalprep.py, fit.py,
  inject_model.py, eval-report.json, eval-table.txt), `tools/chartread/test` (unit.test.mjs, e2e.mjs, evaluate.mjs, features.cjs).
- Publish: `tools/chartread/pack.sh --publish` (needs CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID in the env; this session had them
  set, there is no .dev.vars). Zip to R2 → `https://kerberos.gardenbuddystore.workers.dev/media/chartread-<build>-<hash>.zip`;
  version.json, engine.js, `mem2/<hash>/mem.bin|mem.json` to `https://chartread.gardenbuddystore.workers.dev` (its own static worker).
  The publish puts the memory online first, then proves the release in Chromium, and only then switches version.json to the new
  engine and zip.
- Engine-only update: bump `ENGINE_BUILD` in `ext/engine.js`, run `pack.sh --engine`.

## Kraken Prop (the XYZ100 bug)
- His tab: title `26,018 | XYZ100 Kraken Prop`, URL `pro.kraken.com/prop/account/<id>/trade/<market>`. Kraken Prop's own app code
  (the route `trade/:marketId`, market id = `<base>-<quote>` or `margin-<base>-<quote>`) gives `xyz100-usd`, `gold-usd`.
- Kraken support ("Trading the Nasdaq 100 (XYZ100)"): XYZ100 and S&P500 on Kraken Prop are priced from an external market,
  **Hyperliquid**. Kraken's commodities page names GOLD, SILVER, CL, BRENTOIL, COPPER, NATGAS ("external oracle"). Every one of those
  names exists on Hyperliquid's `xyz` dex (`{"type":"meta","dex":"xyz"}`).
- Routing: venue `kraken-prop` → first `hl xyz:<BASE>` (XYZ100 → `xyz:XYZ100`, GOLD → `xyz:GOLD`, S&P500 → `xyz:SP500`), then the
  crypto candidates (btc-usd → xyz:BTC is refused by Hyperliquid, Binance answers). No hard-coded list: if Kraken adds a market that
  Hyperliquid lists, it works. Title alone also works (`| XYZ100 Kraken Prop`). Risk shown per 1 unit ($1/point), not per MNQ.
- Signed out, Kraken Prop's scripts redirect to id.kraken.com; the test blocks those scripts so the tab keeps the real Prop address
  and Kraken's real HTML, then sets his real title. The signed-in Prop page itself was not opened (no login here).

## How it works
1. Toolbar button or **Alt+Shift+S** → `captureVisibleTab` → frozen frame, he drags a rectangle (click / Enter = whole screen).
2. Detection: TradingView's own `TradingViewApi.activeChart()` maps the rectangle to exact candles; elsewhere URL/title/toolbar,
   and the rectangle = the last N visible bars, N ∝ its width. Whole screen = last 100 candles.
3. Data (free, no key): Binance klines, Yahoo v8 (4h built from 1h), Hyperliquid candleSnapshot (incl. xyz markets), GeckoTerminal.
4. Score 0-100 = 50 + 8 capped indicator factors (trend 10, structure 8, RSI 4, MACD 4, volume 3, S/R 5, candles 4, higher TFs 9).
   It is a description of the chart, not the call.
5. Analysis (`context()`): prior-day high/low position, day open, daily VWAP, swing S/R, CRT range sweep (previous 4h range on
   5m/15m/1h, previous day on 4h, swept and closed back inside), failed breakout of the last swing, BOS and CHoCH, ATR percentile
   (last 500 bars), session (Asia/London/NY by UTC hour).
6. Aligned matches (below) → votes: for each match, did a long / a short with the call's stop distance (in ATR) hit TP1 first.
7. Call (`decide()`): a logistic model over the side-aligned factors (`modelFeatures`), fitted by `memory/fit.py`, written into
   engine.js by `inject_model.py`. If the fit found no edge (`MODEL.edge === false`) every chart is NO TRADE with the measured reason,
   plus the lean of the aligned matches. Levels when it does call: v1 rules (`levelsFor`): entry market or 20 EMA if >1 ATR stretched,
   stop beyond the nearest swing (0.5-3 ATR, +0.15 ATR) else 1 ATR, TP1 1R, TP2 next swing ≤4R else 2R.
8. Stale feed = NO TRADE. Call record in `chrome.storage.local`.

## Pattern memory v2 (raw candles, `memory/build2.py`)
- 1,226,410 candles from 150 series (Binance 16 pairs 5m(BTC/ETH/SOL)/15m/1h/4h/1d, Hyperliquid incl. xyz:XYZ100/xyz:GOLD 5m-4h,
  Yahoo futures/stocks 5m/15m/1h/1d), contiguous 2,000-candle blocks spread over each series (small series whole). 17.2 MB:
  t uint32, ln close float32, open/high/low int16 offsets (1e-4 log). Raw so every match is re-ranked exactly and drawn.
- Search (`alignMatches`): his N candles (20-200) z-normalised ln close; every position of every block (~1.16M) scored by a
  16-segment PAA distance from prefix sums (~150 ms in JS); top 2,000 re-ranked exactly on close path + 0.5 × high/low envelope;
  kept only if Pearson(close) ≥ 0.9; one per moment (same block within N/2, same timeframe within N/2 bars = one vote); up to 40.
- Causal: a match counts only if it AND its 50 bars after ended before his selection's last candle (also in back-test reads).
- Drawn: `overlaySVG` maps the match's ln prices onto his by mean and spread; his candles underneath, the match's close in blue
  with its high-low band. Nothing after the selection is drawn.
- Installs that still carry the v1 memory (shell build 1) download `mem2/<hash>/` from the worker once (cached a week).
- Held-out: 60% of charts got ≥ 8 aligned matches, median 40, mean correlation 0.934 (N = 60).

## Accuracy: the honest test (`test/evaluate.mjs` → `test/features.cjs` → `memory/fit.py`)
- 26,788 charts read by the FULL engine (`evaluateChart`, the same function the panel runs) at a candle close: BTC, ETH, SOL (Binance),
  gold (Yahoo GC=F + Hyperliquid xyz:GOLD), NQ (Yahoo NQ=F + xyz:XYZ100), stocks (AAPL, NVDA, TSLA); 5m/15m/1h/4h; higher
  timeframes built as the extension sees them (finished bars + the forming one). Per market: test = newest 20% of its time
  (8,788 charts), old = 40-80% (17,000+). Every factor choice, weight and gate is picked on old (fit on its first 60%, chosen on its
  last 40%); test is read once.
- Graded: TP1 (1R) before the stop within 100 candles; same candle = stop; an unfilled limit = no trade.
- **Bug found and fixed in the grader (also in his live call record):** a limit entry's fill candle could count TP1 although the high
  came before the fill. That alone made v1-style calls look like 58% / +0.17R. With it fixed, everything sits at chance.
- Held-out (newest 20%), TP1 before stop: coin flip 48.8%, always long 46.8% (-0.06R), v1 calls 48.3% (-0.03R, 35.7% of charts),
  aligned-match majority 49.3% (-0.01R). Best asset gold (v1 56.0% on 613 calls, +0.12R, not confirmed on old data), worst stocks
  (v1 43.7%, -0.13R). No factor moves the hit rate by more than ~3 points either way (table in `memory/eval-table.txt`, per-factor
  "with vs against" in `eval-report.json` → shown in the panel). "Matches agree 70%+ AND trend agrees": 40-43% on old, 54% on 52 test
  calls: noise. **Nothing reached 60% on old data, so v2 calls: 0% of charts. NO TRADE 100%.** The bar for calling again: a gate that
  reaches 60% on the old split with 150+ calls AND holds 55%+ on the newest 20%.
- Not tried yet: other exits (TP at 0.5R/2R, trailing), longer horizons, order-flow/funding/whale data, the CRT 9:45 rule from
  `crt-945` as its own gate. Next steps go there, judged the same way.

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

## Testing (what was run, 26 Nov 2026, v2)
`pack.sh` = unit tests (indicator math, call levels, grading incl. the limit fill-bar fix, detection incl. Kraken Prop URLs and
titles, a planted chart found at 100% and only causally, overlay mapping, context/CRT sweep, the call gate) + `test/e2e.mjs` in
Playwright Chromium with the unpacked extension on real pages: TradingView BTCUSDT 1h and NQ1! 15m (real mouse drag, mapped through
TradingView's API), XAUUSD, Hyperliquid BTC and xyz:XYZ100, Kraken Pro btc-usd, Kraken Prop xyz100-usd and gold-usd (signed out,
real address, his title), Binance SOL_USDT and BTC_USDT, GMGN JUP, typed GOLD 4h, engine-99 update; then the unzipped release.
Each read checks: every match ≥ 0.9, matches drawn over his candles, no projected path, the measured-factor card.

## Limits (say them, do not hide them)
- Read, not advice. No call has beaten chance on unseen history; v2 makes none.
- Rectangle→time mapping is exact only on tradingview.com; elsewhere the selection is the last N visible bars.
- Kraken Prop: Hyperliquid xyz is the stated source for XYZ100/S&P500; for GOLD Kraken names only "an external oracle", and xyz:GOLD
  is the same name on the same venue family, not proven identical. The signed-in Prop page was never opened by an agent.
- Process Alex set: builder, then independent inspector grades, repeat until the inspector passes AND it works in real life.

## Inspector grade v2 (independent inspector, 26 Nov 2026, ~17:45 Athens; nothing published, no code changed)
Checked with my own runs, not the builder's claims.
1. **Projected path removed: TRUE.** No code draws anything after the selection; e2e checks it on every page. Left behind: dead
   `candlesSVG` (can draw a faded "after" part, never called) and `.proj` CSS. Delete both at the next engine bump.
2. **Kraken Prop XYZ100 → xyz:XYZ100, GOLD → xyz:GOLD: TRUE.** Live at 15:19 UTC: xyz:XYZ100 mark 26,237.0, Kraken Futures
   PF_US100USD mark 26,237.02. xyz:GOLD oracle 3,575.7, PF_XAUUSD mark 3,575.77 (GC=F 3,605.6, futures premium, correctly not used).
   Over 40 matching 15m candles, the closes differ by 1.2 bp on average (XYZ100, max 24 bp) and 5.2 bp (GOLD, max 15 bp). The e2e's
   GOLD title "4,150.2" is made up: real Kraken gold is about 3,576. The signed-in Prop page was still never opened.
3. **Matching: TRUE.** 21 real windows (BTC 1h, XYZ100 15m, GOLD 1h, NQ 5m, SOL 4h; N 25-150). Every kept match is
   Pearson ≥ 0.900 (recomputed independently, error < 1e-14). No look-ahead (0 matches whose outcome ends after the selection). The overlay
   puts each match at his mean and spread exactly. Brute force over all 1.18M positions: when the engine returns 0, none exist (best 0.85).
   **Real-life gap:** his XYZ100 15m at N 40/60 and BTC 1h at N 120 had **0 matches** right now. The memory is too small for his main market.
4. **Harness honest: TRUE.** Re-run from scratch: 26,788 charts in 794 s, numbers match exactly (coin 48.8%, v1 48.3% / -0.03R,
   always-long 46.8%, model edge=false, 0 calls). NO TRADE 100% is checked in code (`MODEL.edge === false` → always NO TRADE).
   I found no train/test leakage: everything is chosen on old, test is only reported. The limit-fill fix is right, and a TP and stop
   on the same candle counts as a stop. Small flaws: (a) a 1d/4h match ending just before his selection can count an outcome candle
   that had not closed yet (tiny, and the matches show no edge anyway); (b) the R figures carry no fees or spread, so real R is worse;
   (c) AAPL/NVDA/TSLA are survivor stocks; (d) charts 16 bars apart with a 100-bar horizon overlap, and GC=F and xyz:GOLD repeat the
   same days, so the true sample is much smaller than 8,788.
5. **Browser: WORKS.** Playwright Chromium + unpacked extension: TradingView NQ1! 15m (real drag, mapped exactly: 25 Nov 13:00 →
   26 Nov 04:15 Athens), Hyperliquid xyz:XYZ100, Binance BTC_USDT, Kraken Prop xyz100-usd: all reads OK, every match ≥ 0.9.
   **Real-life bug:** Binance's chart was on **1D** but chartread read **15m** ("timeframe not on the page", default). Kraken Prop
   also falls back to 15m. On every site except TradingView, a whole-screen read is 100 bars, not what he sees.
   Look: clean Apple-style frosted cards, readable on dark (Hyperliquid, Binance) and light (TradingView). Calm, not broken. It reads
   as frosted glass, not "liquid" glass. The panel's crop thumbnail picked up a pink blur from TradingView's own pop-up.

**Gold 56% on 613 held-out calls: NOT an edge.** Against 50%, p = 0.002. But 531 of the 613 calls were SHORTS, made while gold
fell (test window Sep-Nov 2026). A random short in the same charts hit 56%, and the base rate for the same mix of sides is 55.1%. Against that,
p = 0.34: nothing. Shorts hit 307/531 = 57.8%, longs 36/82 = 44%. On old data gold v1 hit 50.9% (p = 0.09 vs its base). Split by halves
it does not hold: halves 22/36 vs 13/36 (xyz 5m) and 36/53 vs 33/54 (GC 15m), and the 15m GC and xyz feeds are the same days counted twice.
It is gold going down, not chartread. **Do not make a "call only on gold" mode.** If it is ever tested, the bar is: beats the
same-side base rate (not 50%), on old AND test, in 2+ separate time blocks, fees included.

**Grades (1-10):** (a) works on his real charts **6**: correct data, exact on TradingView, but the timeframe is wrong off TradingView and there are often 0 matches on XYZ100.
(b) honest accuracy **8**: the harness is clean and reproduces; it loses points for showing gold 56% as "best asset" without the shorts/beta explanation,
and for no fees. (c) design **7**. (d) usefulness **4**: it never calls a trade (correctly). Today it is a well-built description plus a
look-alike gallery, not a signal.

**Top 5 to fix next, in order:**
1. Timeframe off TradingView: read Binance's active interval (the 1D button), plus Hyperliquid and Kraken Prop. When it is still unknown,
   ask him in the panel. Never silently read 15m.
2. Off TradingView, map the rectangle to real candles (read the chart library's visible range where it is exposed: Binance and
   Hyperliquid use TradingView's charting library with the same `activeChart()` API inside an iframe), not "last N bars".
3. Memory coverage for his markets: more XYZ100/NQ/GOLD history (Kraken Futures PF_US100USD/PF_XAUUSD charts API, Yahoo NQ=F
   back-filled) so XYZ100 gets 8+ matches. When there are 0, say "no look-alike" clearly (it does) and show the closest at 0.85, labelled.
4. Report baselines per side (same-side base rate), not 50%. Add fees per venue to R. Space test charts at least one horizon apart, and count one
   feed per market, so the "N calls" is real. Rewrite the gold line in this skill and in the panel numbers accordingly.
5. Remove dead `candlesSVG` + `.proj` CSS. Prove the signed-in Kraken Prop page (Codex, live tab) to check title, URL and price against xyz.
