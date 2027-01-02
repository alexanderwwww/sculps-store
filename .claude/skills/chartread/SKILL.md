---
name: chartread
description: chartread — Alex's Chrome extension that works like a screenshot tool on any chart (TradingView, Hyperliquid, Kraken Pro and Kraken Prop, Binance, GMGN, NinjaTrader web): drag a rectangle, it reads the real candles, scores bearish→bullish 0-100, lays the past charts that ALIGN with his selection (90%+ correlation) over it, and gives LONG / SHORT / NO TRADE with entry, stop, TP1, TP2 — calling only what beat chance on held-out history. Load when the work touches chartread, "the chart extension", "the screenshot that reads the chart", the pattern memory, the call accuracy, or an update to it.
---
# chartread (v6 published 27 Nov 2026, 11:51 Athens: shell build 6, engine 7; engine 8 at 11:55; engine 9 at 12:50)
Live: `https://chartread.gardenbuddystore.workers.dev/version.json` → shell 6, engine 9, mem `/mem3/485e537816dd/`.
Zip (build 6): `https://kerberos.gardenbuddystore.workers.dev/media/chartread-6-3e69acd2e4a5324d.zip` (16 MB, sha256 3e69acd2…), published
after pack.sh: unit 24/24, coverage 6/6, e2e 489 checks ALL OK, unzipped release read OK, real-permissions (activeTab press) 240 checks
ALL OK; downloaded back byte-identical (HTTP 200). Engine 8 (label fix below) went up with `pack.sh --engine`; installs pick it up alone.
Way back (rule 17): engine 8 = `git show 052d0e84:tools/chartread/ext/engine.js` (publish it as engine 10 to roll back); build 5 zip `chartread-5-55cfe2b584ae7513.zip` and build 4 still in R2; engine 6/7 = git history of `ext/engine.js`.
Known flake: Binance 1D screen-candle read fell to "estimated" once (frame captured mid-redraw). It degrades honestly; a retry fixes it.

## Engine 9: the v6 inspector's minor defects (27 Nov 2026, 12:50 Athens, engine-only, no new zip; shell 6 installs self-update)
1. **429 storm.** `fetch429` backoff 0.5/1/2/4 s + 0-250 ms jitter each (`RETRY429`, ≤ ~8.5 s; unit test asserts < 10 s); the
   higher timeframes get the same backoff on 429. Every good read saves its candles (`saveCandles`: chrome.storage `data.cand.<venue|SYMBOL|tf>`,
   newest 6 in `data.cand.index`, older ones nulled; plus in memory). If the source still refuses after the backoff, `read()` goes on
   from the saved copy: label "(saved HH:MM Athens: <source> did not answer now, ...)", warning card, `stale.cached`, **NO TRADE**
   ("No call on saved candles ..."), higher timeframes one try each (no second 8 s wait). No saved copy → the honest error as before.
   e2e (default and real permissions) on live Hyperliquid XYZ100 15m wraps the panel's rpc: 429 for 3.5 s → fresh read in ~6 s;
   429 forever → saved-copy read, stale, NO TRADE, in ~9.5 s.
2. **Range label = its timeframe:** `CLOCK_NAME.cme(ref)` → 1m says "CME session 1h, as TradingView draws NQ1! / GC1!".
3. **Tests:** VWAP within 0.05 ATR of another line is merged and shown on it ("Day open / VWAP", `level.also`); e2e accepts it.
   `CR_DAY=1 CR_PERMS=real` now runs the 9 day cases (was 0), and a run with 0 chart cases FAILS.
4. **Source line ≤ 2 lines:** full card width under the name, short form (`shortSource`: "TradingView's own 3000 1m candles · 10 min
   delayed · older: Hyperliquid xyz:XYZ100 ×1.0008"); tap "details" (or hover, tooltip) for the full wording + how the timeframe was found.
   e2e checks ≤ 2 rendered lines, not clipped, full label in the expander.
Runs before publish (27 Nov ~12:00-12:45 Athens, real Chromium): unit 26/26, coverage 6/6, full e2e 14 cases 492 ok ALL OK, real
permissions 6 cases 243 ok ALL OK, `CR_DAY=1 CR_PERMS=real` 9 cases 369 ok ALL OK (day levels error 0 on all 9), `pack.sh --engine`
published; live engine.js byte-identical; the PUBLISHED build-6 zip (bundled engine 7), unzipped, real permissions, read Hyperliquid
with "engine 9" on screen and passed both 429 simulations. Screenshots looked at (warning card + saved-copy line, 2-line source line).

## v6: the inspector's v5 FAIL and what was done (27 Nov 2026, shell 6, engine 7/8)
1. **Day levels only from TradingView itself.** Shell 6 `tvProbe` (now async) opens its OWN chart session on tradingview.com's own
   connection (probed live: `activeChart().chartModel().chartApi()._chartApi` → `createSession(sid,{onMessage})`, `chartCreateSession`,
   `resolveSymbol(sid,"sds_sym_1","="+JSON(mainSeries()._getResolvingSymbolObject()))`, `createSeries(sid,"sds_1","s1","sds_sym_1",res,count,null,cb)`;
   answers `data_update {plots:[{value:[t,o,h,l,c,v]}]}` then `series_completed`; a logged-out session takes ONE series, so one session
   per request, deleted after; 6 s timeout). It asks TradingView's **1D** (15 candles) and, on 1m-10m, the chart's own timeframe back
   52 h (1m: 3,000 = 50 h), merged only if every closed bar both have is identical. His chart is not touched. Engine: prior day H/L =
   TradingView's previous daily candle, day open = the current one's open, VWAP only when the chart's own candles reach that open.
   No daily candles (old shell / request failed) and the chart's own candles do not reach the prior day → the level is DROPPED and
   said ("Not shown: prior day ..."), never filled from the Hyperliquid stand-in.
   **Measured 27 Nov ~11:30 Athens, live, e2e `CR_DAY=1` (9 cases) vs TradingView's own 1D chart opened in another tab: NQ1!, MNQ1!,
   GC1! × 1m, 5m, 15m: prior-day high, low and day open error 0 in all 9** (NQ 25,027.5-26,350.75 open 26,068.5; MNQ 25,027-26,351.75
   open 26,064; GC 3,425.2-3,588.9 open 3,619.8). v5 was 122/213 pts off on NQ 1m. Every read candle = the chart's bar, error 0.
2. **Stopped chart = stale.** Shell 6 reads `activeChart().marketStatus()` ("market" = open) and `symbolExt().delay`. Engine: market
   open and the chart's last candle older than its delay + max(3 candles, 10 min) → warning "Your TradingView chart stopped updating
   ..." and NO TRADE. e2e simulates it (NQ1! 1m, candles cut 2 h): warning + NO TRADE. Closed market = not stale.
3. **Forming candle.** "Closed" is judged on the feed's clock: now − delay (CME logged-out = 600 s). Before, a 10-min-delayed 1m
   candle still forming counted as closed (the 2.25-pt candle). Unit test: a forming spike appears in no level and no CRT range.
4. **Half days, TradingView's way.** Prior day/day open follow TradingView's daily candles: its 27 Nov NQ1! candle opens Wed 25 Nov
   17:00 Chicago and holds the 26 Nov half session, so on 27 Nov "prior day" = 25 Nov. Labelled: "TradingView's 27 Nov daily candle,
   opened 26 Nov 01:00 Athens, with the 26 Nov half session folded in". Engine 8: a past selection inside that candle names it 27 Nov too.
5. **Labels.** Card name = the chart's own root (MNQ1! → MNQ, GC1! → GC); "its feed is 10 min delayed" in the source line; the source
   line wraps in full (no ellipsis; e2e checks).
e2e now also: TradingView NQ1! 1m (whole screen + stopped-chart sim), MNQ1! 5m (drag), GC1! 1m; CRT on 1m checked against the real 1h.
Not changed: no calls (0 rules pass), no future path, the look. (The 1m "CME session 4h" leftover is fixed in engine 9.)

## v5: the inspector's v4 FAIL and what was done (27 Nov 2026, shell 5, engine 6; was published 11:06 Athens)
1. **TradingView: the chart's OWN candles first.** Shell 5's `tvProbe` reads `activeChart().getSeries().data().each()` → `[t s, o, h,
   l, c, v]` (300 on load on tradingview.com, more if he scrolled back; capped 3,000). `mapSelection` keeps them as `sm.own` with the
   chart's resolution. `read()` (venue tradingview, same timeframe as the chart, intraday only): `spliceOwn` = feed candles OLDER than
   the chart's first candle + the chart's own candles; a scaled xyz stand-in's older part is re-priced by the median close ratio on the
   overlap; stale flag cleared (the chart is the truth). 1h/4h for the trend chips = `ownHigher` (the chart's candles aggregated on its
   clock, a half-covered first bucket dropped); 5m below the chart's timeframe and 1D still from the feed. CRT range = the chart's
   own candles on the CME 4h grid (src "TradingView's own 15m candles"). Label: "TradingView's own 300 15m candles from <date> Athens;
   older from <feed>". If every feed fails, the chart's own candles alone still read. Feeds stay for older history and pattern memory.
   **Measured 27 Nov (live, e2e reading the chart object itself): NQ1! 15m 269 closed candles, GC1! 15m 299: max point error 0, mean 0;
   price = the chart's close; CRT = TradingView's real 4h candle opened at 240 in another tab: NQ 26,133.5-26,317 = 26,133.5-26,317,
   GC 3,583.9-3,664.2 = 3,583.9-3,664.2 (error 0).** (v4 was NQ max 14.6 pts, GC max 4.5.)
2. **activeTab proven.** `CR_PERMS=real node test/e2e.mjs EXT SHOTS`: the extension keeps the manifest's permissions (no page hosts);
   the test first proves the page is NOT reachable, then presses the toolbar button through CDP `Extensions.triggerAction` (Chromium
   flag `--enable-unsafe-extension-debugging`, browser endpoint from the profile's `DevToolsActivePort`, target type "tab"), which
   grants activeTab exactly like his click. TradingView NQ1!/GC1!, Hyperliquid XYZ100, Kraken Pro BTC, Kraken Prop xyz100 stand-in
   (address `/prop/account/TEST/trade/xyz100-usd`, Prop title, account switch): ALL OK. In pack.sh on the unzipped release.
   The signed-in Prop page itself is still unseen (needs his login); the press path is the same one.
3. **Kraken Pro label:** the range now reads "Binance's own 4h (UTC), standing in for Kraken's chart" (its candles come from Binance).
4. **Halt day:** the CRT range ends at its last candle's close (`min(grid end, last candle + tf)`): Thanksgiving 10:00-14:00 NY 4h =
   "17:00-20:00 Athens". e2e checks the span on every read.
5. **Past selection:** the read card says "last candle 26 Nov 14:15 Athens" (date whenever it is not today).
6. **Typed GOLD:** a later source records `fallback {from, why}` and says it in the label ("Gold futures did not answer: ... 429",
   or "GC=F candles stop ..." for the stale stand-in). e2e accepts GC=F, or xyz:GOLD only with that declared fallback, and fails if
   the source on screen differs from the source used (checked on every case).
Also: the higher-timeframe fetch retries twice (0.9 s, 2.5 s) (Hyperliquid 429 dropped 2 trend chips once in a run); fetch errors are kept (`htfErr`).
The main candle fetch now retries a 429 twice too (`fetch429`, 0.9 s + 2.5 s; other errors fail at once): Hyperliquid answered 429 to
xyz:XYZ100 15m in the first release run and the whole read died ("Could not find candles"). Unit test drives it (two 429s, then candles).

## v4: the inspector's top 5 and what was done (27 Nov 2026)
1. **Both v3 fixes shipped + a better one.** Shell 4 probe walks the chart's `getTimeScale().coordinateToTime()` pixel by pixel
   (runs `[x where a candle starts, its time]`, ≤2,000 steps) and reads the chart's own last candle `getSeries().data().last()`
   (time + close; same API on tradingview.com and the charting library). The rectangle = the chart's OWN time under each edge
   (`chartTimeAt`): nothing counted, holidays and halts exact. Slot counting stays only as the build-3 fallback.
   Stale stand-in (Yahoo NQ=F/GC=F stale, OR Yahoo 429 — seen from the container 27 Nov): Hyperliquid xyz on CME hours, priced to
   Yahoo's live quote or else the chart's own last close, CME-clock 4h built from 1h, and cut to the candles the chart itself has.
   Data older than the chart's own last candle = stale warning + NO TRADE.
2. **The read on top, one screen:** a `.read` card first: name, timeframe, price, trend chips 5m/15m/1h/4h/1D, CRT line ("Swept the
   low of the 06:00-10:00 Athens 4h · back inside: yes · 12:45 Athens", "Swept and broke the high", "No sweep yet"), range bar,
   which clock, the 3 nearest levels with ± points and $ per 1 MNQ / 1 MGC (CME accounts) or per 1 XYZ100 / 1 GOLD (Kraken Prop /
   Hyperliquid), and the account's round trip. Then NO TRADE (compact), look-alikes, all levels, CRT words, tested table, selection,
   score. Crop moved to the bottom. Measured in e2e: the read card ends at 606-702 px of an 874 px panel on every page.
3. **CRT on the venue's own 4h.** `bucketStart(t, ms, clock)`: "cme" = TradingView NQ1!/GC1! (read off TradingView's NQ1! 4h on 26 Nov:
   bars 18:00, 22:00, 02:00, 06:00, 10:00, 14:00 New York; the 14:00 candle ends at the 17:00 close; CME day 18:00-17:00) for any
   Yahoo `=F` or stand-in spec; "utc" for Hyperliquid, Kraken Prop (= Hyperliquid xyz), Binance, and there the range high/low is the
   venue's OWN 4h candle (`got["4h"]`), not rebuilt. Previous candle = the one of the last bar before (skips weekends/halts).
   `context()` default is "legacy" (UTC blocks, what EVAL measured) so the evaluation stays reproducible; the panel passes its clock.
4. **Fees for his account** (Account select in the control card, stored in `chrome.storage` key `data.acct`, default FundedNext MNQ):
   FundedNext MNQ $1.80 per micro round trip (Alex's figure; FundedNext publishes none; editable), Bulenox MNQ $1.90 (Bulenox publishes
   none: highest third-party MNQ figure; editable), CME + 1 tick slip, MNQ $2/pt, MGC $10 per $1. Kraken Prop 0.04% per side (Kraken
   support "Understanding Fees on Kraken Prop"; swap 0.033%/day not counted). Hyperliquid read LIVE: tier-0 taker 0.045% × (growth mode
   ? 0.1 : 1) × (1 + deployerFeeScale) → xyz:XYZ100 0.009%, xyz:GOLD 0.09%, BTC 0.045% (26 Nov meta); % venues + 0.02% slip.
   judge.py now stores fee-free parts per rule/split (gross R, m1 = mean 1/risk, m2 = mean 1/(price·risk)); `netR` re-costs any
   account; `judgeFor` re-runs the gate on his fees (Holm over every rule that beat its base on old data, fee-free, so fees cannot
   game it). Check: Kraken Futures taker reproduces judge.py's net R in every cell (unit test). Result: still 0 calls on all 4
   accounts. NQ 5m on FundedNext costs ~0.05R (Kraken Futures ~1.3R), so the old "fees eat 1.3R" line was venue-specific; gross
   R ~0 is why nothing calls. BTC on a CME account is costed on Hyperliquid's fees (said on screen).
5. **Tests that test the claim.** e2e now FAILS on: data older than the chart's own last candle (or >2 candles old on 24/7 venues);
   selection edges ≠ the chart's own `coordinateToTime` at the drag x (asked by the test itself); CRT range not on the CME grid
   (TradingView) or not equal to Hyperliquid's own 4h candle (HL/Kraken); match count ≠ an independent brute force over every
   memory position (exact Pearson, same one-per-moment rule) within 10%, zero iff zero; the read card not on top or below the fold.
   The old "minMatches 8" check that passed on 0 is gone; 8+ coverage stays coverage.mjs's claim. New case: TradingView GC1! 15m.
   Kraken Prop case switches the account to Kraken Prop in the panel and checks the table re-costs.
   Run 27 Nov ~07:40 Athens: unit 20/20, e2e 322 checks ALL OK. Live XYZ100 15m: 40 matches, brute force 40 (10,219 raw ≥0.9).
Glass: frame keeps flip-ui numbers (blur 24, sat 1.7, 6% tint, rim 1.6px/35%); the read card gets flip-ui's one 13% specular sweep
on arrival (2.6 s, 0.45/0/0.55/1). Cards stay frosted 78→64%: dark ink must stay readable over dark Hyperliquid/Binance pages
(looked at on TradingView light, Hyperliquid/Kraken dark).

## v3: the inspector's top 5 and what was done (26 Nov 2026)
1. **Timeframe off TradingView.** background.js probes EVERY frame in the page's own world: tradingview.com's `TradingViewApi` and the
   charting library's `tradingViewApi` (Hyperliquid, Kraken Pro/Prop, Binance's "TradingView" tab, GMGN) — note Hyperliquid's chart
   frame ALSO has a `TradingViewApi` without `activeChart`, take the one that has it. Same-origin about:blank/blob iframes are walked
   from the top frame. Binance's own "Original" chart: the interval button with `id="1d"` painted bright, else localStorage
   `chart_spot` / `chart_futures` `{state:{interval}}`. Other sites: only an aria-pressed/selected button among 3+ interval buttons
   (a lone "active" class was wrong on Hyperliquid). Nothing found → the panel tries reading it off the screen candles (below), else
   **asks** ("Which timeframe is this chart?", chips pulse). Unsupported intervals (1s, 1M, 3d) are asked, never swapped for a "nearest".
2. **Rectangle → exact candles off TradingView.** Chart object found (Hyperliquid, Kraken Pro/Prop): its visible range + the pane's
   rect (iframe offsets added) → candle slots, as on TradingView. Whole screen = everything the chart shows. No chart object (Binance
   "Original", NinjaTrader web, anything): `plotCandles` reads candles off the screenshot (green/red runs per column, volume pane by
   its common baseline, legend glyph rows, price-label boxes dropped), `gridCandles` finds the spacing by a periodogram,
   `alignPixels` slides them along the real bars (straight-line fit screen-y ↔ high/low, colour agreement, two outlier passes);
   accepted only at fit ≥ 98.5% and colour ≥ 75%, else "estimated" with a warning. Live Binance: 1D fit 99.7%, 15m 99.6%; selection
   times checked against Binance's own axis (UTC). Also gives price at any y (lines on the crop).
3. **History for his markets** (`memory/fetch_deep.py` → `memory/build3.py`): Dukascopy USATECHIDXUSD (Nasdaq 100) and XAUUSD 1h/4h
   since 2012/2014 (monthly hour files) and 5m/15m since 27 Dec 2024 (daily minute files; the datafeed answers ~1 request in 2
   through the proxy, a full run takes ~2 h; cache in the scratch `_duka`), NQ=F 1h ratio-stitched at its rolls (basis vs the cash
   index at the same UTC hours), GC=F 1h, Kraken Futures PF_US100USD/PF_XAUUSD (since Aug 2026; 87% of their 5m bars are flat
   zero-volume = dropped), Hyperliquid xyz:XYZ100/xyz:GOLD. MNQ=F/MGC=F and Yahoo 5m/15m left out (same days twice).
   Memory v3 = v2 + 570,657 deep candles = 1,797,067, mem.bin 25.2 MB (Cloudflare's static file limit is 25 MiB: pack.sh refuses
   above it; Dukascopy 5m keeps its newest 100,438). **Measured honestly (`test/coverage.mjs`, in pack.sh):** XYZ100 15m windows with
   8+ matches 27-33 of 40, GOLD 25-29 of 40, median 40 — and v2 gave almost the same. The limit is not memory: a choppy window is
   mostly noise and rarely repeats at 0.9 (zero-match windows have |trend| < ~7 sd; best achievable 0.80-0.89). Then the panel says
   so and shows the closest charts **labelled "closest, under 90%", never counted**.
4. **Honest evaluation** (`test/evaluate.mjs` → `memory/judge.py` → `memory/inject_eval.py`, table `memory/eval-table.txt`,
   full `memory/eval-report.json`): NQ, GOLD, BTC × 5m/15m/1h/4h; one feed per cell (the deepest: Dukascopy for NQ/gold, Binance for
   BTC), charts 100 candles apart (no shared outcome windows), matches causal on CLOSED candles, R marked to market at the horizon,
   fees per round trip (NQ/gold Kraken Futures taker 0.05%×2 + 0.02% slip from its public fee schedule; BTC Hyperliquid 0.045%×2 +
   0.02%; Kraken Prop's own fees are not public). Six pre-registered rules (v1 score, aligned matches 60%+, trend on both higher TFs,
   CRT sweep, CRT sweep with trend, failed breakout) judged against the **same-side base rate** (Poisson-binomial p). A rule calls
   only if OLD (40-80% of time): n≥30, p<0.05, net R>0; and TEST (newest 20%): Holm-adjusted p<0.05, net R>0, n≥20.
   **Result: 7,082 charts, 72 rule×cell tests; 1 passed old (BTC 1h failed breakout, 60.5% vs 50.0%, p 0.037), it failed unseen
   (51% vs 52%, -0.22R). Calls switched on: 0. NO TRADE everywhere**, the panel line names the cell's best rule and its numbers.
   Facts worth telling Alex: after fees, a random 1R trade on 5m costs ~1.3R in NQ/gold/BTC (fees are a big slice of a 5m stop);
   on 1h about -0.2 to -0.6R; on 4h -0.5 to +0.2R. Gold 4h base: longs hit 70% in the test window (gold rose), shorts 33%: that is
   the market, not a signal. Old gold-shorts "56%" from v2 is dead: it was the same-side base rate.
5. **Clean-up:** `candlesSVG` and `.proj` CSS deleted; old `fit.py`, `inject_model.py`, `features.cjs`, the MODEL and the
   logistic panel card removed (replaced by judge.py/EVAL). Kraken Prop tested as realistically as possible (below).

## Usefulness (v3 panel, top to bottom)
Header + crop · symbol/price/**timeframe (and how it was found)** · call (NO TRADE + one line why) · **Levels to watch** (previous
4h high/low with Athens times, swing highs/lows, prior day high/low (UTC day = 02:00 Athens), day open, VWAP, New York open 09:30 NY,
London open 08:00 London; each with distance in points, %, ATR; price row between) · **Range sweep (CRT)**: inside / swept above-below
and back inside (with the extreme and its time) / broke and holding, with a range bar · **Trend across 5m/15m/1h/4h/1D** (count up/down)
· **What the aligned past charts did next** (10/20/50 candles: x of n up, median %, range; long/short TP1-first counts) · **Tested on
unseen <market> charts** table (base long/short, best rule test hit vs base, p, net R) · selection (how mapped) · score gauge +
8 factors (a description, not a call) · call record.

## Where things are
- Code: `tools/chartread/ext` (extension), `tools/chartread/memory` (fetch.py, build2.py = v2 memory; fetch_deep.py, build3.py = v3;
  evalprep.py, judge.py, inject_eval.py, eval-table.txt, eval-report.json), `tools/chartread/test` (unit.test.mjs, e2e.mjs,
  coverage.mjs, evaluate.mjs).
- Rebuild the evaluation: `fetch_deep.py OUT 2020-01-01 live`, `DUKA_MINUTES=100 fetch_deep.py OUT 2020-01-01 duka`, `build3.py
  V2MEMDIR OUT MEMDIR`, `evalprep.py RAW EV` + `evalprep.py OUT EV`, `node test/evaluate.mjs EV MEMDIR ev.jsonl 6` (~5 min),
  `judge.py ev.jsonl eval.json memory/eval-table.txt`, `inject_eval.py eval.json ext/engine.js`.
- Publish: `tools/chartread/pack.sh --publish` (CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID in env). Order: unit tests, coverage,
  memory online, e2e on live pages, zip, unzipped e2e, R2, then version.json. Engine-only: bump `ENGINE_BUILD`, `pack.sh --engine`.

## Kraken Prop
- Routing unchanged: venue `kraken-prop` → `hl xyz:<BASE>` (XYZ100 → xyz:XYZ100, GOLD → xyz:GOLD, S&P500 → xyz:SP500), then crypto.
  NQ/gold typed or on TradingView: Yahoo first, and when Yahoo refuses (429 seen 26 Nov) Hyperliquid's xyz market.
- **Test (v3):** signed out, Prop's app leaves for id.kraken.com, so the e2e stand-in is Kraken's real trade app with its real chart
  library (blob iframe, `tradingViewApi`) at his Prop address `/prop/account/TEST/trade/xyz100-usd` (and gold-usd), his tab title
  with the live xyz price held on the tab, the chart set to 15m through the chart API. Read: timeframe 15m from the chart, rectangle
  mapped on the chart's time axis, data from Hyperliquid xyz:XYZ100 / xyz:GOLD. The chart there shows BTC/USD (Kraken Pro has no
  XYZ100), so times are checked, not candle shapes. The signed-in Prop page is still unseen: Codex, live tab, should confirm its chart
  frame has `tradingViewApi` (expected: same app).

## How it works (unchanged parts)
Capture → frozen frame → drag (click/Enter = whole screen) → detection → candles (Binance klines, Yahoo v8, Hyperliquid incl. xyz,
GeckoTerminal) → score 0-100 (8 capped factors, a description) → context (prior day, VWAP, CRT, failed breakout, BOS/CHoCH, ATR
percentile, session) → aligned matches (z-normalised close path, PAA prefilter, exact rerank, Pearson ≥ 0.9, one vote per moment,
causal on closed candles) → decide (EVAL: tested rule for that market+tf, else NO TRADE with the cell's verdict). Levels when a rule
ever calls: v1 rules (`levelsFor`). Stale feed = NO TRADE. Call record in `chrome.storage.local`.

## Updating it (rule 35)
Sandboxed panel evals a newer published engine (`version.json` engine > bundled). Shell changes (manifest, background.js, content.js,
panel.js) need a new zip; the panel shows "New chartread build N: download". Not Chrome Web Store material (remote code).

## Install (Alex, 3 clicks after the download)
1. Unzip. 2. `chrome://extensions` → Developer mode → **Remove** the old chartread card → **Load unpacked** → the `chartread` folder.
3. Pin it. Then press it on a chart, or Alt+Shift+S.

## Look (liquid glass, numbers from flip-ui)
Frame: blur 24, saturate 1.7, tint 6% white, top rim 1.6px at 35%, inner shadow 12px 16% black, outer 24px 12% 4px down, edge light
.52/.30, one 13% specular sweep on arrival (2.6 s). v3 adds: **refraction at the rim** — the page behind bends along the edge normal
in a 22px band (squared ease, R/G/B displaced 40/34/28 px for a faint prism) and a 1.5px **specular ring** (bright top-left, cool
bottom-right). **Chromium cannot put an SVG displacement inside `backdrop-filter`** (tried: it blurred the panel's own text), so the rim
lens is drawn from the frame captured at the press, under a mask; the middle stays the live native blur. Cards: frosted white 78→64%
with a lit 1px edge. Looked at on Binance (dark) and TradingView (light): text sharp, rim bends the chart behind.

## Testing (26 Nov 2026, v3, all passed, then published)
`pack.sh`: 16 unit tests (incl. Binance/charting-library/none timeframe detection, the call gate per cell, R grading, levels/CRT
text with Athens times, screen-candle reading on a synthetic Binance-style chart with legend, label box, average line and volume
pane, wrong bars refused) + coverage.mjs (6/6) + e2e (234 checks) in Chromium with the unpacked extension: TradingView BTC 1h and
NQ1! 15m (real drag, mapped), Binance BTC/USDT on **1D** (detected from its bar, rectangle read off the screen, fit 99.7%) and on
**15m** (clicked like him, fit 99.6%), Hyperliquid **xyz:XYZ100 15m** (chart set to 15m, timeframe from the chart object, mapped),
Hyperliquid BTC, Kraken Pro BTC, Kraken Prop xyz100/gold stand-ins, GMGN (blocked by Cloudflare here: the panel asked), typed
GOLD with no timeframe (asked, then 4h), engine-99 update; then the unzipped release. Screenshots looked at.

## Limits (say them, do not hide them)
- Read, not advice. No rule beat the same-side base rate after fees on unseen data; v3 makes no call.
- Screen-candle reading needs green/red candles (hollow or custom colours fall back to "estimated", said on screen).
- GMGN and NinjaTrader web were not opened here (GMGN blocks the container; NinjaTrader needs a login): GMGN should answer through its
  charting library; NinjaTrader falls to its interval buttons or the screen candles, else asks.
- Kraken Prop's signed-in page unseen (stand-in above). Kraken Prop fees not public (R uses Kraken Futures' public taker fee).
- Test windows: 5m/15m only since 9 Jul 2026 for NQ/gold (87-274 charts per cell): small samples, wide p.
- Process: builder, then independent inspector, until the inspector passes AND it works in real life.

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

## Inspector grade v3 (independent inspector, 26 Nov 2026, ~20:30 Athens; no build published)
Checked with my own runs (Playwright Chromium + the unpacked extension, live pages), not the builder's claims.
1. **Timeframe off TradingView: TRUE.** Binance read 1D and 15m (builder's runs), and ALSO 1h and 1D after a page reload with no
   click first (its saved setting); Hyperliquid xyz:XYZ100 15m from the chart object; Kraken Prop stand-in 15m. Once Hyperliquid's
   chart had not loaded yet: the panel ASKED (right behaviour, the e2e marks it FAIL).
2. **Rectangle → exact candles: TRUE on Hyperliquid/Kraken/TradingView BTC, was WRONG on TradingView NQ (fixed, not published).**
   The empty space right of the last candle was counted in clock time; on NQ1! it spanned the Thanksgiving halt, so 7.5 h = 30
   "slots" instead of the chart's 10 and the rectangle landed 3 h late (seen as soon as Yahoo was stale). Builder's own NQ run was
   5 candles late at the start and only "right" at the end because Yahoo's data stopped there. Fix: the shell reads the chart's
   own `getTimeScale()` (barSpacing, rightOffset, width: present on tradingview.com AND in Hyperliquid's charting library) and the
   engine uses width/barSpacing as the slot count. Re-run: drag x 300-640 → 25 Nov 13:45 → 26 Nov 05:00 UTC, matching the axis.
   Binance screen-candles: BTC 1D fit 99.7% (exact); **ETH 1h with Binance's 3 MA lines did not fit → "estimated"** (said on screen).
3. **8+ aligned matches on XYZ100 15m: NOT in live use.** Live Hyperliquid xyz:XYZ100 15m, 79-candle drag: **0 matches, twice**
   (closest 86-88%, labelled, not counted: honest). Kraken Prop stand-in (87 candles): 9. coverage.mjs reproduces 25-35 of 40
   windows with 8+. The e2e check named "minMatches: 8" passes on 0: it does not test the claim.
4. **Evaluation: reproduced exactly** (7,082 charts, 569 s, table identical byte for byte). No leakage found: one feed per cell,
   charts ≥ 100 candles apart, 1,430 matches spot-checked all ended (with their 50-candle outcome) before the chart; TP = exactly
   1R; same-side base rates and the Poisson-binomial p are right; Holm over the 1 rule that reached test. Gross mean R is ~0 in
   every cell, so "no call" does not depend on fees. **Flaw:** the fee line ("a random 1R 5m trade costs ~1.3R") is Kraken Futures
   taker 0.05%×2 + 0.02% slip. On his FundedNext MNQ (CME) the cost is ~0.004% = ~0.05R on 5m: the statement is wrong for that
   account; say which venue. Power is low (NQ/gold 5m-15m: 87-274 test charts; 4h: ~40), so "nothing passed" is "nothing big".
5. **Real-life bug found and fixed (not published): TradingView NQ on stale Yahoo.** Today Yahoo's NQ=F candles stopped at
   06:45 Athens while the quote was live (26,226): the panel showed a stale-warning but every level, the CRT (02:00-06:00 range)
   and the price (26,389) were 13 hours old. Fix: when Yahoo is stale, the fresh Hyperliquid xyz market stands in, scaled to
   Yahoo's live futures quote (basis ~0.2%: ×1.0017-1.0020) and cut to CME hours (Sun 18:00-Fri 17:00 NY, 17:00 break) so the
   candle slots match NQ1!. Label says so. Unit test + live re-run: levels now from 26,1xx with distances right.
   **To publish:** run `pack.sh --publish` with ENGINE_BUILD 5 and SHELL_BUILD 4 (background.js changed: new zip for Alex).
6. **Look:** frosted cards, readable on dark Binance/Hyperliquid and light TradingView, rim refraction visible. But the panel is
   ~3,600 px tall and opens with the crop + the look-alike gallery; Levels, Sweep and Trend (what he actually uses) are below the
   fold.

**Grades (1-10):** (a) works in real life **6** as found (7 once the two fixes ship): exact on Hyperliquid/Kraken, timeframe
right everywhere I tried, but TradingView NQ was stale and mis-mapped today, and XYZ100 live gets 0 look-alikes.
(b) honesty **8**: clean, reproducible, no leakage, says "no call" and why; loses for the venue-less fee claim and e2e checks
whose names claim more than they test. (c) design **7**: good glass, wrong order for his job. (d) usefulness **6** (up from 4):
levels with distances in points/%/ATR, the CRT sweep state with Athens times, and the trend row are what he asked for.

**Satisfying and gets the job done in real life?** On Hyperliquid / Kraken Prop XYZ100 and gold: **yes** for reading levels,
the sweep state and the trend quickly (after one scroll). On TradingView NQ: **not until the fixed build ships** (today it gave
13-hour-old levels). It makes no calls, correctly.

**Top 5 next fixes, in order:**
1. Ship the two fixes above (engine 5, shell 4), full `pack.sh` first.
2. Put Levels, Range sweep and Trend directly under the symbol line; crop and look-alikes below. One screen = the read.
3. CRT range = the VENUE's own 4h candle (crt-945 rule): on TradingView NQ1!/GC1! the CME 4h candles start 18:00 NY, not UTC
   blocks; also CME holidays (today's 13:00 NY halt) for the xyz stand-in.
4. Fees per his venue (MNQ/MGC on CME for FundedNext, Kraken Prop when known) in the tested table and the skill text; space test
   charts by trade length, not 100 candles, to get power.
5. Make the e2e test the claims: fail on 0 matches where 8+ is claimed, compare mapped times with the chart's
   `coordinateToTime`, and make Binance screen-candles ignore the MA lines (ETH 1h fell to "estimated").

## Inspector grade v4 (independent inspector, 27 Nov 2026, ~08:10 Athens; nothing changed in code)
Checked the PUBLISHED zip (sha256 1ccf7322… re-downloaded, byte-identical to `ext/`), unzipped, in Playwright Chromium on live pages.
- Tests: unit 20/20; e2e on the unzipped zip 321 ok, 1 FAIL (typed GOLD: Yahoo 429 → read from xyz:GOLD instead of GC=F; the
  fallback worked, the test's expectation is brittle). judgeFor on all 4 accounts: 0 calls (honest; no drawn future path anywhere).
- **Selection alignment: EXACT.** My own drags at x found from the chart's own `coordinateToTime`: TradingView NQ1! 15m and GC1! 15m
  across the Thanksgiving halt (chart gap 17:45→23:00 UTC NQ, 19:15→23:00 GC) and to the right edge, Hyperliquid xyz:XYZ100 15m
  (edge + mid): start and end candle exact, 0 missing / 0 extra candles vs the chart's own bars (`getSeries().data()`).
- **Prices on TradingView NQ1!/GC1!: NOT exact (the one blocker).** Yahoo NQ=F/GC=F 15m candles stop 26 Nov 04:45 UTC (quote live), so
  the read is Hyperliquid xyz ×k. Against the chart's own CME OHLC: NQ mean 4.5-5.5 pts, max 14.6 pts ($29/MNQ) per price; GC mean
  1.6-2.7, max 4.5 ($45/MGC). CRT range NQ 26,211.0-26,316.2 vs the chart's own 4h 26,214-26,322; GC 3,590.4-3,592.7 vs 3,592.1-3,595.4
  (the range does not even overlap right). A sweep inside that gap reads wrong. Fix: the shell already holds the chart object: read
  the chart's OWN bars (`getSeries().data().each`, 300 bars on tradingview.com; same for the 4h via a hidden resolution read or
  aggregating 15m on the CME grid) and use them first; external feeds only for history/memory.
- Hyperliquid XYZ100: candles identical to its API, CRT = its own 4h exactly. $ maths right (MNQ $2/pt, MGC $10/pt, FundedNext
  $1.80 = 0.90 pts; Kraken Prop 0.04%+0.02% re-costs the table: +0.10R → -0.62R). Read card on top, readable (looked at TV, HL, Kraken).
- Small: Kraken Pro BTC read from Binance candles but labelled "Kraken's own 4h"; on a halt day the CME 4h label says 17:00-21:00
  Athens for a candle that ended 20:00; a past selection reads "last candle 04:00 Athens" with the date only in the banner above;
  Kraken Prop signed-in page still unseen (stand-in only); real install is activeTab only (tests add <all_urls>).
**Verdict: FAIL on "align perfectly" for TradingView NQ1!/GC1! while Yahoo is stale (it is today), PASS everywhere else.**
Grades: works in real life 7, honesty 9, design 8, usefulness 7. Next: chart's own OHLC on TradingView (above), then the labels.

## Inspector grade v5 (independent inspector, 27 Nov 2026, ~11:30 Athens; nothing changed in code)
Tested the PUBLISHED zip (sha256 55cfe2b5… re-downloaded, = `ext/`, live engine.js identical), unzipped, Playwright Chromium, live pages.
Repo tests: unit 23/23; e2e real permissions (activeTab press) ALL OK 191; default e2e ALL OK 355; coverage 6/6.
  Own checks (script in the inspector scratch, not committed): TradingView 1D/240/60 opened in other tabs as the reference.
- **Fixed and reproduced: 15m on TradingView is exact.** NQ1! 15m (past drag), MNQ1! 15m whole screen, GC1! 15m past: every read
  candle and every selection candle = the chart's own bar (249-299 compared, error 0); selection edges = the chart's time under the
  drag; CRT = TradingView's real 4h (240 tab) exactly on NQ1!/MNQ1!/GC1! 5m and 15m, and the real 1h on NQ1! 1m; prior day high/low on
  15m = TradingView's own daily candle (NQ 26,350.75/25,027.5, GC 3,588.9/3,425.2). $ per MNQ ($2/pt) and per MGC ($10/pt) right on
  every card. Hyperliquid xyz:XYZ100 15m with two 429s injected: 1,000 candles = its API, error 0; CRT = its own 4h. Stale feed
  (Hyperliquid cut 3 h back): warning + "No call on stale candles". NO TRADE everywhere, no drawn path. Kraken Pro label, halt-day
  span, past-selection date: all honest.
- **DEFECT 1 (the blocker): on 1m and 5m the day levels are NOT TradingView's.** The chart loads 300 bars (5m = 25 h, 1m = 5 h), so
  the prior CME day (and on 1m the day open and VWAP) comes from the Hyperliquid xyz stand-in ×k, shown unrounded as if exact.
  Against TradingView's own 1h bars for the same session (H 26,436 / L 25,997.5): NQ1! 1m prior day 26,314.27/26,210.07 =
  **122 and 213 pts off ($243 / $425 per MNQ)**, day open 26,234.12 vs 26,241.75 (7.6 pts); NQ1! 5m low 26,001.66 (4.2 pts off),
  MNQ1! 5m 4.75 pts; GC1! 5m 0.13/0.16. A day trader on 1m/5m gets a wrong prior-day line. Fix: build day levels only from the chart's
  own candles (read the chart at 15m/1D through the API, or ask the series for more history), else drop or mark the level.
- 2: a TradingView chart that stops updating (simulated: its own candles cut 2 h back, BTCUSDT 15m) reads as fresh, no stale warning.
- 3: one run on NQ1! 1m had a candle 2.25 pts off the chart (the forming candle at the press treated as closed); not reproduced.
- 4: Thanksgiving week: "Prior day" = the 26 Nov half session, while TradingView's daily candle merges it into Friday (definition).
- 5: on MNQ1! the card says "NQ"; the chart's "10 min delayed" feed (logged-out) is read without saying so.
Looked at: read card on top, ends 620-702 px of 874, sharp on light TradingView and dark Hyperliquid; source line truncated with "…".
**Verdict: FAIL (narrow).** 15m is perfect; 1m/5m prior-day levels are not his chart's. Grades: works in real life 7, honesty 8,
design 8, usefulness 7.

## Inspector grade v6 (independent inspector, 27 Nov 2026, ~12:25 Athens; nothing changed in code)
Tested the PUBLISHED zip (sha256 3e69acd2… re-downloaded, HTTP 200; zip engine 7 self-updates to live engine 8 = repo `ext/engine.js`),
unzipped, Playwright Chromium, ONLY the manifest's permissions (activeTab via the toolbar press; page proven unreachable before it).
Repo tests: unit 24/24, coverage 6/6, `CR_DAY=1` matrix (9 cases) ALL OK 369, real-permission e2e 239 ok / 1 FAIL (below, a test artefact).
Own probe (inspector scratch, not committed), TradingView 1D opened in a separate tab as the reference:
- **Day levels: EXACT.** NQ1!, MNQ1!, GC1! × 1m, 5m, 15m whole screen + GC1! 15m and NQ1! 5m past drags (11 reads): prior-day high,
  low and day open error 0 in all 11 (NQ 25,027.5-26,350.75 open 26,068.5; MNQ 25,027-26,351.75 open 26,064; GC 3,425.2-3,588.9 open
  3,619.8). TradingView's daily candle starts at the session (25 Nov 23:00 UTC); VWAP is taken from there. Nothing dropped, nothing
  from Hyperliquid. Every read candle = the chart's own bar (250-299 closed candles per read, error 0). CRT = TradingView's real 4h /
  1h. Daily 15 candles and the 1m/5m extension (3,000 / 624, 0 disagreements) came back every time.
- **His chart is not disturbed:** 0 page reloads, 0 TradingView error frames, same symbol/timeframe/bar count after the read, still
  ticking 65 s later; 3 more presses on NQ1! 1m gave identical day levels. A read takes 6-7.5 s.
- Hyperliquid xyz:XYZ100 1m/5m/15m with two 429s injected: 1,000 candles = its API, error 0; CRT = its own 1h/4h exactly.
- Stopped chart (e2e sim): stale warning + NO TRADE. NO TRADE everywhere, no drawn path. Labels: MNQ/GC names, "10 min delayed",
  Thanksgiving fold named in the day-open note. Screenshots looked at: read card on top, sharp on TradingView light and Hyperliquid dark.
Defects, by harm: (1) Hyperliquid answering 429 for ~3.5 s (every request, 3 tries) kills the whole XYZ100 read ("Could not find
candles ... 429"): honest, but no read; retry for longer or fall back. (2) 1m: the range is the 1h but its source line says "CME session
4h, as TradingView draws ..." (engine.js line 914 `clockName`); the sweep line itself says 1h correctly. Low harm. (3) e2e brittle: VWAP
within 0.05 ATR of the day open is merged into "Day open" by the de-dupe, and the "prior day high/low and VWAP" check FAILs (GC1! 15m
drag); also `CR_DAY=1 CR_PERMS=real` without a name filter runs 0 cases and prints ALL OK. (4) the source line runs 6 lines on 1m.
Not provable here: a signed-in / real-time TradingView plan (no delay, its own session limits) and his Mac.
**Verdict: PASS.** The v5 blocker is fixed and reproduced. Grades: works in real life 9, honesty 9, design 8, usefulness 8.
