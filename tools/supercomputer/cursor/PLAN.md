# Build 857: Supercomputer X (24 Nov 2026)

Status: **built and tested here, NOT deployed.** Nothing sent to the real line, Alex's browser not touched.

## What is in it
- **Name** "Supercomputer X" on everything he sees: extension name, toolbar title, widget bar, the pill on trading sites,
  the office page title (amethystus/index.html, not deployed). Internal ids, hosts, storage keys and the folder name in
  the zip (`supercomputer-autopilot`) are unchanged.
- **Logo**: split X (white arm + green #2ee07a arm on black glass), the strongest of 3 at 16 px.
  `../design/icons-x/` (icon.svg, render.mjs, candidates/), contact sheet `dist/logo-candidates.png`.
- **Popup** (toolbar): trading first (crypto + Nasdaq windows baked from schedule.py, TradingView P&L and open trade
  from /pnl, Kraken equity, autopilot net), then line (green/red), X Scalper switch, quiet switch, auto-update, page
  agent version, "Phone controller" (/pad).
- **Fixed extension id** `pdjibodkejpehohjbdhkfcglgkmldkde` from a manifest `key` (ext-key.json; key.pem kept for
  packing). It changes ONCE from 856's folder-based id: Chrome sees a new extension, so its local storage starts empty
  (quiet = on by default anyway, the autopilot starts STOPPED anyway; the autopilot's local profit ledger restarts at
  $0) and an office link that carries `?ext=<old id>` needs the new id. Every later build keeps this id.
- **Self-update** (src/bg/updater.js + updater/): a native messaging helper, installed once with
  "Install auto-update.bat" (PowerShell 5.1; registers HKCU\Software\Google\Chrome\NativeMessagingHosts\
  com.supercomputer.x.updater, files in %LOCALAPPDATA%\SupercomputerX). The core reads /x/ext/version.json every 5 min;
  a different build: the helper downloads the zip, checks SHA-256, unpacks, checks the manifest (same key, build number,
  every file the manifest needs), backs up the folder, copies, re-checks every file (any failure: the backup goes back),
  then `chrome.runtime.reload()`. The new core reloads the trading tabs in the background (never the one in front) and
  reports `update.lastUpdate` in ping. Line: `{type:"update"}` checks now, `{rollback:true}` puts the previous build back.
  **Needs Chrome's Developer mode left ON** (it is on: he loaded the folder unpacked). With it off Chromium disables an
  unpacked extension that reloads itself (seen in the simulation: `unsupportedDeveloperExtension`).
- **Served page agent** (src/bg/agents.js + tools/daytrader/src/x.mjs): /x/version.json + /x/agent.js, injected by CDP
  into kraken / tradingview / hyperliquid / gmgn tabs and any page whose content script finds a TradingView
  charting-library frame. New version: background trading tabs reload, the front one is swapped in place (quiet on).
  v1 = the GTA timer (banner.js) + X Scalper on the chart.
- **X Scalper on every chart** (tools/supercomputer/pine/xscalper.js, tf.js): the Pine logic ported once (Kalman,
  Supertrend on it, EMA 8/34 ribbon, VWMA OB/OS bands, BUY/SELL + target/stop boxes, R and TP marks, last-signal
  badge), drawn with the chart's own TradingView drawing tools. Candles: the chart's exportData, else Hyperliquid
  candleSnapshot (intervals read live: 1m..12h, 1d, 3d, 1w, 1M; 45m/3h refused) or GeckoTerminal for gmgn.ai tokens;
  any other timeframe is aggregated from a finer one (weeks from Monday UTC, calendar months). Python port: compare with
  `node ../pine/compare.mjs` (pending until xscalper.py exists).
  TO VERIFY on the first live run: where Kraken / Hyperliquid / GMGN keep the widget object, exportData's columns on
  tradingview.com, the shape names and overrides (polyline, rectangle, arrow_up/down, text), each site's symbol names,
  the gmgn.ai URL pattern /<chain>/token/<address>. Generic canvas charts without a TradingView API are not covered.
- **Bridge** `screen` command: picture + viewport + tab title in one answer (the phone's fast picture).
- **Phone page** /pad (tools/daytrader/src/pad.html): the live picture first and full width, full screen (turned
  sideways on an upright phone, taps still click), ~0.5 s refresh with the JPEG quality following the speed, trading
  windows + P&L chips, and a plain reason when there is no picture (no internet / laptop off or Chrome closed / old
  build / the tab gives no picture).

## Tests (pack.sh runs all of them)
unit (x.test.mjs: windows = schedule.py at 2,000 moments, Pine seeds, timeframes, agent manager, updater) ·
sim-bridge · sim-pad · sim-x (v1→v2→v3 with no extension reload, YouTube stand-in in front, X Scalper on 8 timeframes
from the chart and 8 from public candles, popup, chart switch) · sim-update (the real install.ps1/updater.ps1 under
PowerShell 7 as a Chromium native host: 857→858, corrupted zip and half build refused untouched, rollback) · e2e ·
release-launch.
Not runnable here: reg.exe, host.bat, "Install auto-update.bat", Windows PowerShell 5.1, Chrome on Windows.

## Rollout (when Alex says go)
1. Deploy the daytrader worker (line v7 + /pad + /x): `cd tools/daytrader && npx wrangler deploy -c wrangler.toml`
   after `--dry-run` (read the worker name), then GET /agent/ver = 7, /x/version.json, /x/ext/version.json = 857.
2. Alex, once (the id changes once, so the old card cannot just be reloaded: proven in Chromium, reloading the 856
   card over 857 files leaves it DISABLED and loads nothing): unzip `supercomputer-x-build-857.zip` (Replace all), at
   chrome://extensions press Remove on the old "supercomputer autopilot" card, press "Load unpacked" and pick the
   `supercomputer-autopilot` folder, then double-click `Install auto-update.bat` inside it. From then on every build
   installs itself.
3. Way back: `dist/supercomputer-autopilot-build-856.zip`; after 857 the helper's `{type:"update", rollback:true}`.

# Build 856 + agent line v7: the bridge (24 Nov 2026)

Status: **built and tested here, NOT deployed.** Alex was watching YouTube full screen on that Chrome. Nothing was sent to
the line, no build was published, the worker was not deployed.

## What changed

| Fault seen on 24 Nov | Fix | Where |
|---|---|---|
| A frozen tab (FundedNext country box, a Kraken tab) could not be reloaded: every command ran inside the frozen page | The **background** joins the line as host `bg` and answers by itself through `chrome.tabs` / `chrome.debugger`: `tabs` (`probe:true` marks frozen tabs), `reload`, `close`, `open`, `activate`/`front`, `look`/`shot`, `eval`, `cdp`, `detach`, `quiet`. A frozen tab is **replaced**: the same address in a new tab at the same place, front only if it was in front, then the old tab is closed. Page commands (`click`, `fill`, `read`...) are relayed to `{tab: id \| host \| "active"}` with a timeout, so a frozen page answers `hung` with the fix in 3 s instead of a 20 s timeout | `src/bg/bridge.js`, `src/background.js`, relay listener in `anywhere.js` and `kraken.js` |
| `look` and a failed `click` brought the tab to the front (captureVisibleTab) and knocked YouTube off the TV | Every picture is CDP `Page.captureScreenshot` on that tab id and never fronts it. **Quiet is ON by default**, stored in the extension: `front`/`activate`/`open active` do nothing unless `force:true`. Only `look {force:true}` takes the old screen picture | `bridge.js` `look`, `front`; `background.js` handlers |
| New needs meant a new build | `{type:"bg", api:"tabs.reload", args:[id]}` runs any `chrome.*` call by name; `{type:"cdp", tab, method, params}` runs any DevTools method on any tab id | `bridge.js` `api`, `cdp` |
| Results polled every 0.5 s from the last 40; a busy bot pushed a `tabs` answer out before its caller read it | Line v7 keeps every answer under its own id for 15 min. `GET /agent/result?id=…&wait=20` long-polls one id (returns the moment it lands). `POST /agent/cmd?wait=20` sends and waits in one call. `/agent/results` unchanged for old callers | `tools/daytrader/src/line.mjs` (moved out of `worker.mjs`, `LINE_VER` 6 → 7) |
| Commands without a host went to pro.kraken.com; with that tab dead, all of them timed out | A command with no host goes to `bg`. Page commands with no `tab` still go to the Kraken tab (never the active tab: that is YouTube, and a host-less `click Buy` must never land there); a dead Kraken tab now answers `hung` at once. With no `bg` on the line (old build) the worker keeps the old meaning | `line.mjs` push, `bridge.js` `target` |

Python: `tools/supercomputer/ln_helper.py` keeps `line(cmd, wait)` and uses send-and-wait / long-poll on v7, polling on v6,
so it is safe before and after the deploy. The scratchpad `ln.py` the running bots import was not touched.

Defects the real-Chromium simulation found and that are fixed in this build:
1. `chrome.debugger.attach` on a frozen page never returns, and the line runs commands in order, so it held every command
   after it. Attach is now bounded (4 s) and every background command has a 40 s ceiling.
2. A frozen tab went to "loading" after `tabs.reload` and stayed frozen. A reload now counts only when the new page's own
   agent answers a ping; a tab that does not answer a probe is replaced straight away (1.5 s).
3. `chrome.tabs.discard` crashed the whole browser (SIGSEGV) in every run, even on a healthy tab. It is not used.
4. Packing: the release-launch test would have joined the REAL line as pro.kraken.com build 856, and the line gives
   commands to the newest build. Its browser now resolves the line host to nowhere; test builds point at a dead address.

## Tests (all run here, 24 Nov)

- `node --test test/unit.test.mjs test/glide.test.mjs test/line.test.mjs test/bridge.test.mjs`: 84 pass (17 new bridge tests on a mocked Chrome: frozen tabs, quiet, never-front eyes, chrome.* bridge, a hung attach)
- `tools/daytrader`: `node --test test/line.test.mjs test/big.test.mjs`: 13 pass (7 new line v7 tests on a mocked Durable Object, through the real route code)
- `node test/sim-bridge.mjs`: **25/25.** The daytrader worker's own code runs in Miniflare locally, build 856 runs in Chromium on that local line, a tab is really frozen with `for(;;){}`, YouTube stand-in in front. Proven: the frozen tab answers `hung` in 3 s, `probe` marks it, a frozen background tab is replaced in 1.5 s without fronting, a frozen front tab is replaced and stays in front, a healthy tab reloads in place, CDP pictures of the front tab and a healthy background tab, YouTube still in front after every look/front/open, eval, chrome.* by name, an answer found by id after 100 newer ones, and `ln_helper.line()` end to end
- `node test/e2e.mjs`: 42/42 (the autopilot on the stand-in Kraken page, unchanged)
- Not provable here: a CDP picture of a **frozen** tab (none: the page cannot paint, so the answer is an error in 4 s, nothing is fronted).

## What must be deployed

1. **Worker** `tools/daytrader` (line v7). It works with build 855 still running: no `bg` on the line, so host-less still goes to Kraken; tabs on the v6 object still get their commands and their answers are still found.
2. **Extension build 856** (`CU_BUILD=856 ./pack.sh` → `dist/supercomputer-autopilot-build-856.zip` + `dist/version.json`). Chrome does not let an unpacked extension replace its own files, so the install is Alex's one step. Once 856 runs, fixes inside its reach (commands, chrome.* calls, CDP) need no new build.
3. After the extension reloads, tabs that were already open keep the old agent until they reload. The new background reloads them itself from the line, in the background, never fronting (all except the YouTube tab, which needs no agent).

## The rollout, when Alex says go

Claude does, in one go: pause the bots (rotator, papertrade, etc.), deploy the worker (`cd tools/daytrader && set -a; . ../../.dev.vars; set +a; export CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID; npx wrangler deploy`), check `GET /agent/ver` = 7, run `CU_BUILD=856 ./pack.sh`, publish the zip the way build 855 went out.

**Alex's one step:** unzip `supercomputer-autopilot-build-856.zip` over the old `supercomputer-autopilot` folder (Replace all),
then press the round reload arrow on the extension card at `chrome://extensions`.

Claude then: `{"type":"ping"}` (no host) answers `where: background, build 856, quiet: true`, `tabs` with `probe:true`, `reload`
each trading tab by id, `ping` each host, restart the bots, and shows him one line with the result.

Way back: build 855 stays in `dist/supercomputer-autopilot-build-855.zip`. Worker: `git revert` this commit's `tools/daytrader`
files and deploy. The v6 object still exists and the tabs on it keep working.
