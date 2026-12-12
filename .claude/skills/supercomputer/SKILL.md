---
name: supercomputer
description: supercomputer — Alex's eyes-only trading assistant: a Chrome extension on Kraken Pro that shows 5/15-min predictions, trade plans sized to a $10 stop, movers and Grok's view. Load when he says supercomputer, Kraken prop, "be my eyes", or predictions on his chart.
---
# supercomputer (Alex, 2026-11-21)
- "I don't want you to trade for me, I just want you to be my eyes… trims the fat and gives me predictions… make it legit." Name: "supercomputer".
- Eyes only: never clicks, never places orders, never reads his account.
- On Kraken Pro: next 5 min / 15 min Up-Down with calibrated %, price range, trade plan (entry, stop, target, size) sized so the stop costs max $10; movers (top 3 setups, coins discovered live); scorecard of every call; Grok's call beside ours (paste box until a Grok key exists).
- His account: Kraken Prop $5K Advanced ($20): target $450, daily loss $150, max drawdown $150, up to 10x. Best hours 15:30-23:00 Athens.
- If the model has no measured edge, it says "stand aside". Code: tools/supercomputer.
- Look (Alex): "perfect UI like Apple made it… blue line moving". Draws its own chart: live price as a smooth moving blue line (#0A84FF), prediction drawn ahead of now for 5 and 15 min in other colors with a shaded range, entry / stop (red) / target (green) lines, Grok's call as its own marker. Frosted glass, system font, 60fps.

## Facts read live, 2026-11-21 (build 1)
- Kraken Prop program rules (kraken.com/legal/program-rules): fees 0.04% per side; daily loss from BALANCE at 00:30 UTC (02:30 Athens winter), breach checked on equity; max drawdown STATIC from the start balance (Advanced 3%); leverage fixed per market (BTC 10x, ETH 5x, others 2-5x, GOLD 5x on his screen). The rules forbid "third-party strategy" and "copying third-party trade ideas and signals": tell Alex this before he trades from the card.
- Page URLs: `pro.kraken.com/app/trade/btc-usd` (title "56,068.5 | BTC/USD Spot Trading | Kraken Pro", proven with the release build in Chromium) and `pro.kraken.com/prop/account/<id>/trade/gold-usd` (title "3,513.4 | GOLD Kraken Prop", from his screen; not opened by an agent).
- Prop GOLD tracks Kraken Futures `PF_XAUUSD` (3,517 vs his 3,513; PAXG/XAUT spot were 3,500). Futures 1m candles: `futures.kraken.com/api/charts/v1/trade/PF_XAUUSD/1m?from&to` (720 max).
- Kraken spot OHLC gives only 720 bars, so training uses Coinbase 1m USD candles (150 days, 10 coins). WebSocket v2 ticker works inside the content script on the real page.
- Measured: direction accuracy 51-57% by band on unseen data, but NO band made money after 0.08% round-trip fees; chart patterns did not beat the base rate (breakouts were right only 39-46%: lesson 1 holds). The card therefore says "No trade now · waiting" until a retrain finds a real edge. Code: tools/supercomputer, STATUS.md has the numbers.

## Build 2 (Alex, 2026-11-21): whale eyes
- "Scout whales… crazy wallets with billions, millions… draw on the chart what whales are moving, where they sold… something clean to know where to sell and buy." Straight on Kraken, no TradingView.
- Sources: Kraken order-book walls and big trades (direct), Hyperliquid whale positions/entries/liquidation levels (public), on-chain big transfers for BTC, XRP, ETH, SOL where keyless. Drawn as bands/lines/markers on the widget chart + a Whales tab. Better icon.
- He trades calm, not in a rush; the widget gives information, not buy/sell signals (Kraken Prop forbids copying third-party signals).
- Alex, 2026-11-21, angry: "It shouldn't be a window… not a square around the screen blocking my view… just give me inside the Kraken." The look is NO box: draw directly on Kraken's own chart, glued to its price/time axes, clicks pass through. Any text lives in a tiny collapsed pill at most.

## Alex, 2026-11-21: the real spec for build 2 (not started until he approves the image)
- Whale moves the SECOND they happen (buy/sell), to copy them manually first, then copy-trade a bigger wallet later.
- Gather the biggest wallets on every major chain (BTC, SOL, ETH…), identified by size (BlackRock-sized). Assets he cares about: Bitcoin, gold, Nvidia, "all the important stuff".
- Two parts that coexist: a whale WEB PAGE (all whales, wallets, moves) and the EXTENSION on Kraken (each chart shows its own whales when opened).
- Prediction = ONE line only, forward from the last candle, following the chart's timeframe (1m shows 1m, 5m shows 5m, 15m shows 15m), Fibonacci as a rule.
- Alex approved the direction of tools/supercomputer/design-ref-v1.png (whale icons on the exact candle with "Whale #1 BOUGHT 1,200 BTC ($72M) · 12s ago", one blue forward line, "Supercomputer" pill) but wants it "way better Apple style". Must be able to become an auto-trader later; he plans a separate $5K Kraken wallet for it.
- Alex, 2026-11-21: the goal is an automated bot that copy-trades whales WITH filters and safety, 1-5 trades a day, careful not to lose; compares the last month's volume/data with now, decides in a second; trades on its own second Kraken account (a new $20 $5K Advanced eval, same as his). Still also an extension so Alex can trade himself. Open question before going live: does Kraken Prop allow API/bot trading on a prop account (Program Rules not public; earlier read found a ban on copying third-party signals).
- Kraken Prop program rules (kraken.com/legal/program-rules, read 2026-11-21) prohibit copy trading / trade ideas inspired by any third party, and trading multiple accounts from the same household, devices or IP. So the whale copy-bot must NOT run on a Prop account; it targets a normal Kraken Pro account via the official API. Prop stays manual.
- Alex, 2026-11-21, angry: "Did I mention API key? No, I mentioned a cursor." The bot is a CURSOR on the Kraken website in his own Chrome (like Magic Wand / the genie's hands): he opens it, it takes over Kraken only, moves a visible cursor and clicks Kraken's own buttons. Esc (or Pause) stops the cursor instantly. No API key.
- Alex, 2026-11-21: no trade-count target ("he can waste all day on 5 trades, I don't give a fuck"). The only goal is winning. Speed matters: it moves at the same moment the whale moves.
- Alex approved ("COOL") the autopilot cursor states from Claude Design (tools/supercomputer/design-ref-cursor.png): 1 idle "watching whales", 2 whale spotted "Whale #1 bought $72M → following", 3 typing quantity, 4 click Buy with ripple + "Long BTC · stop · target" tag, 5 filled "✓ Filled 0.02 BTC", 6 paused "press Esc again to resume"; "esc to stop" hint bottom-left.
- Alex, 2026-11-21: his own mouse stays free while the autopilot runs (the bot's cursor is its own drawn cursor clicking page elements, not his OS mouse). Plus ONE small widget with Pause / Stop / Continue and a clean profit line: net profit after fees, ready to withdraw.
- Alex approved ("ok cool") the widget design (tools/supercomputer/design-ref-widget.png): bottom-left pill bar "Autopilot · ⏸ · ■ · Net profit +$142.30 · esc stops"; clicking net profit opens a small glass card "Clean profit, ready to withdraw +$142.30 · since you started · 9 trades, 6 won · Gross / Kraken fees / Net · Withdraw on Kraken (always done by you) · before tax". His own mouse pointer stays visible and free beside the bot's glass cursor.

## Whale engine (logic, 2026-11-21): tools/supercomputer/engine
- Keyless live sources, proven 79 min: Hyperliquid trades WS (users = [buyer, seller]; HIP-3 `xyz:NVDA`, `xyz:GOLD` carry wallets too), Kraken spot v2 + futures trades (anonymous), mempool.space, XRPL, Ethereum (publicnode), Solana blockSubscribe (publicnode, ~10 MB/s, capped by setting). SOURCES.md cites every shape.
- Hyperliquid leaderboard accountValue is NOT trustworthy (58.3M listed vs 5,751 live): candidates only, rank by live clearinghouseState.
- Size cuts = each market's own top 0.1% (setting), never fixed. Nicknames "Whale #N" are stable forever; #1 = biggest live HL account at first seed.
- Measured: predictPath (Fibonacci line + build-1 direction) is no better than a flat line on 30 unseen days. First-candle rule and all-day variants (sessions, hourly, 15m) all lose after 0.04%/side fees and are worse than random entries with the same 3:1 bracket: `decide()` stands aside.
- Execution = an `executor` interface; first implementation planned = visible in-page cursor on kraken.com (no API key, Esc halts). Not built.

## Online whale watcher (24/7, 2026-11-21): tools/supercomputer/watcher
- LIVE: https://supercomputer-watcher.gardenbuddystore.workers.dev (Worker + one Durable Object "main", SQLite storage). Runs with the laptop closed.
- Reads: `/health`, `/events?since=<ms>&after=<id>&asset=&source=&wallet=&wait=<s>` (long-poll), `/whales?h=900&sort=score|size|moves|recent&asset=`, `/stream` (SSE: hello, whale). Agent tools: `/reconnect?feed=<name>|all`, `/restart`, `/settings` (GET, POST JSON), `/log`, `/probe?url=`. CORS open, no keys (rule 34).
- Same engine modules (parsers, thresholds, registry, scorer, price book); first boot seeded from engine/state/registry.json so Whale #N is the same wallet online and in the Node engine. Outcomes +1m/+5m/+15m/+1h are written on each event row; per-wallet hit rate / Wilson bound / avg move in `stats`. Retention: 50,000 events or 14 days; wallets, nicknames and scores kept.
- Cloudflare facts read 2026-11-21: outbound sockets from a DO do not hibernate and hold it in memory only up to 15 min, so an alarm every 10 s keeps it alive (plus a cron poke each minute). A deploy reached the running DO only after ~5 min: after a deploy call `/restart`.
- Measured from inside the DO: Kraken WebSockets refuse Cloudflare (spot HTTP 429, futures HTTP 526), so Kraken is read from its public REST trades every 10 s (auto fallback; REST futures side = WS taker side on 100/100 uids). xrplcluster.com rate-limits the shared Cloudflare IP: XRPL uses wss://s1.ripple.com. Solana is off (bandwidth).
- Deploy: `cd tools/supercomputer/watcher && node build.mjs && env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml`, then GET /restart. Tests: `node --test test/*.test.mjs`.
- The office (amethystus, build 3) reads this watcher first (`?watcher=off` or `?watcher=<url>` to override); while its stream is up the WHALES desk and the CHIEF's whale flow use only its events; when it drops the page's own Kraken/Hyperliquid reading takes over.

## Autopilot cursor, build 1 (2026-11-21): tools/supercomputer/cursor
- Chrome MV3 extension "supercomputer autopilot": drawn glass cursor on pro.kraken.com trade pages (/app/trade/<x>, /prop/account/<id>/trade/<x>) fills Kraken's own form for the office CHIEF's decision (contract v1, tools/amethystus/src/contract.js) and presses Kraken's Long/Short. Starts STOPPED; widget ▶/⏸/■ (Stop | Stop and close), Esc pauses instantly, Esc again resumes. Zip dist/supercomputer-autopilot-build-N.zip via ./pack.sh.
- Real-page facts (signed out, proven): data-testids buy-tab/sell-tab/market-order-tab/limit-order-tab/quantity-label/quantity-input; TP/SL label[aria-label="TP/SL"]; attachedOrders.0.price (TP) / .1.price (SL); "Estimated P&L: +$a / -$b"; react-aria buttons accept element.click(); the quantity needs key-by-key typing (a bare setter is overwritten from Total USD); Positions tab is flexlayout (pointer down/up).
- Guard before every press: exact order match, loss <= $15 incl. fees, equity at stop >= $4,880, Kraken daily loss, day stop -$50, leverage cap, margin <= "Available to trade", one order, one position. Alex: size = $15 / stop distance, capped by leverage and Available to trade (office CHIEF default risk now $15).
- Unproven until Alex watches: the first real signed-in click, where Prop prints Equity / Available to trade (unreadable = refuses everything), confirmation dialog, Positions columns, Close button. STATUS.md lists all.
- Autopilot build 4 (2026-11-22): the words it uses to find Kraken's form live ONLINE at https://supercomputer-office.gardenbuddystore.workers.dev/cursor-map.json (source: tools/amethystus/cursor-map.json, deployed with the office). Fix page-reading problems by editing that file and redeploying the office: the cursor reloads it every minute, no new build. Every refusal posts the page layout to https://daytrader.gardenbuddystore.workers.dev/diag — read it before changing anything.

## TradingView paper trading through the agent line (build 700+, read live 2026-11-22)
- The line (daytrader /agent/*) lives in Durable Object `Line`, object name `line-<LINE_VER>` (worker.mjs). Bump LINE_VER on
  every change to the Line class: a running object keeps its old code after deploy. GET /agent/ver shows the live version.
  Commands: ping (build, cursor, seen = really visible, tabInFront), controls, query, click {selector|text}, fill
  {selector|label}, say, go {url}, key {key}. Default ttl 30 s (send "ttl" for longer); each id runs once.
- Hyperliquid (app.hyperliquid.xyz/trade): market switcher = click the "<COIN>-USDC" text, fill input[placeholder*="earch"],
  click the exact "BTC-USDC" row text (or `go` /trade/BTC). Form: click "Market", "Sell / Short" / "Buy / Long"; fill labels
  "Size", "TP Price", "SL Price"; read "Order Value", "Margin Required", "Liquidation Price" before the "Place Order" button.
  After "Place Order" a "Confirm Order" box opens: click `[class*=modal] button`. Then ALWAYS read the position row's TP/SL
  column: on 22 Nov the form's TP/SL did not attach once ("-- / --"). Set them on the position: click
  `tbody tr td:last-child div:has(> svg)` (edit icon), TP = `[class*=modal] input`, SL =
  `[class*=modal] div:has(> div > input) ~ div:has(> div > input) input`, then `[class*=modal] button` (Confirm).
  While a position is open, never click the text "Market": the row has Close links "Limit / Market / Trailing / Reverse".
- Commands go to POST daytrader /agent/cmd with "host":"www.tradingview.com" (Kraken commands have no host). Never test against the live worker with host www.tradingview.com while Alex's tab is open: a test page and his tab race for the same command. Use another host for tests.
- Order panel (opens from the top "Trade" button, button #72 in a button query; clicking by text hits a wrapper div): side [data-testid="side-control-sell"] / [data-testid="side-control-buy"] (on Alex's logged-in tab it is data-testid, not data-name: data-name found nothing on 2026-11-22; send both, `[data-name="x"],[data-testid="x"]`); type: click text "Market"; size: input[aria-label="% balance"] (BTC: 1% ≈ $9.7K notional at 10x; gold CFD differs, read the button); take-profit switch: input[role="switch"] (first) or input[role="switch"]:not(:checked); take-profit price: input[inputmode="decimal"]:not([aria-label]); stop switch / price: M ~ M input[role="switch"] / M ~ M input[inputmode="decimal"] with M = div:has(input[role="switch"]):has(input[inputmode="decimal"]); submit: [data-name="place-and-modify-button"] (its text shows the exact order, e.g. "Sell 0.7697 BTCUSD MARKET": read it before pressing).
- Symbol: click #header-toolbar-symbol-search, fill input[role="searchbox"], click the result row by its exact text ([data-role="list-item"]).
- Switches toggle: read their checked state first. Gold (OANDA:XAUUSD) rejects market orders when the market is closed (weekend).
- Positions: query "tr, [role=\"row\"]" and read rows with Short/Long.
- Build 800 (2026-11-22): Kraken line on every Kraken page; Kraken `trade` takes {side, usd | pct ≤100, stop, target};
  Kraken `go` (same host); the guard REFUSES on a prop account any stop that could take equity below start − $150
  (Alex: "if you lose 150 in general, you lose the account"; propStartUsd/propMaxLossUsd limits). Anywhere `key` takes a
  chord {keys:["Space","q"]} for GMGN instant-trade hotkeys (Space + Q/W/E/R/A/S/D/F); the GMGN Instant window presets
  (0.01618 / 0.1 / 0.5 / 1 SOL, Sell 10/25/50/100%) are also clickable by text. Synthetic keys are untrusted events:
  prove on his GMGN tab once before relying on them; clicks are the fallback.
- GMGN (Alex): meme trading is different — open the coin's chart, read it, play it fast through Instant Trade.
- Build 801: fill types into chat boxes (contenteditable, e.g. Grok) and `read` {selector, last:true} returns an element's full text (Grok's last answer).
- Build 803: click {point:[x,y], expect:"Buy"} clicks the element at a screen point only if it reads as expected (GMGN has many "Buy" buttons; quick-buys in lists spend money); links report href. Note: never name a command field "at" (the line stamps every command with at = time).
- Build 850 (Kraken): trade {dry:true} fills everything, runs the guard, stops on the button and returns the numbers (nothing pressed); the same command without dry goes live. trade {market:"SOL"|slug} switches the Kraken market first (returns navigating; send again after load). Kraken trades only with the Kraken tab in front.
- **Build 854 (23 Nov, Alex: "you can give him any command … eyes on the screen in real time … I don't have to make new versions for any minor mistake"):** line commands `eval` {js} (any JS in the page, past its CSP), `reload` {hard}, `shot` (JPEG screenshot = eyes), `tabs` (every open tab), `cdp` {method, params} (any Chrome DevTools command: real mouse/keys). Native "Leave site?" dialogs are accepted automatically. Uses Chrome's debugger permission, so Chrome shows a "started debugging" bar on tabs it touches. Proven in Chromium: eval, screenshot and tab list answered.
- **Position boxes (23 Nov, Alex: "I wanna see these boxes"):** papertrade.py draws TradingView's long_position / short_position tool after each fill through `eval`: `TradingViewApi.activeChart().createMultipointShape([{time, price}], {shape, overrides:{profitLevel, stopLevel}})` (levels in ticks; tick = 10^-decimals of the price). Tested on Alex's chart (drawn, looked at, removed). Remove: `getAllShapes()` + `removeEntity(id)`.

## TV visuals (settled 23 Nov 2026, Alex: "now the visual is good")
- Every trading tab has a dark box with the balance, the P&L, the running trade P&L, WHY (the setup), and a NEXT CHECK countdown to the 15m close. The labels are green, never purple.
- Money pop-up (pnlfeed.py `popup`, `watch`): a full-width dark band with the Pricedown font (Typodermic's free font, the classic game-money look). Green `+$x` PAID with a cash sound on a win, red `-$x` STOPPED OUT on a loss, white "LONG ETH / TRADE ON" when a trade opens. The font is loaded into the page as bytes (fonts/pricedown.otf, gitignored, re-downloaded from dafont if missing).
- rotator.py brings the next tab up every 20 s. A trade or a pop-up holds the screen for 3 minutes (/tmp/screen-hold).

## TradingView look (24 Nov 2026, Alex: "make my chart appear like setuprush")
Chart overrides through TradingViewApi.activeChart().applyOverrides: background #d9d6cf, up candles #ffffff and down candles #141414 with #141414 borders and wicks, light grid. Studies: "Moving Average" 20 (createStudy rejects "Moving Average Exponential" and "EMA" here) and "Relative Strength Index" 14.

## Quiet mode (24 Nov 2026, Alex: "trade in the background without changing tabs, I want to watch full screen on the TV", and "only when the mode is on we don't change tabs, otherwise we do")
- `/tmp/quiet` exists = quiet mode. The shared line helper (scratchpad ln.py, copy in tools/supercomputer/ln_helper.py) and papertrade.py skip every `front` and `look` command, and rotator.py is stopped. Trades still go in on background tabs.
- Remove `/tmp/quiet` and restart rotator.py to get the normal tab switching back.

### Quiet mode leak, fixed 24 Nov 2026 (Alex: "you keep changing tabs … never change the tab again")
A click that finds nothing makes the extension take a picture (lookNow), and a picture brings that tab to the front. So a failed
TradingView click knocked the TV out of YouTube. Every line() (ln.py, ln_helper.py, papertrade.py, whalecopy.py) now sends
`look: false` on clicks while /tmp/quiet exists. Proven: failed click on TradingView with YouTube in front, YouTube stayed in front.
Also never touch a page that can hang (FundedNext country box) while Alex watches: a hung tab's Chrome dialog steals the screen.

## Build 856 + line v7: the bridge (24 Nov 2026, built and tested, NOT deployed; plan: tools/supercomputer/cursor/PLAN.md)
- A command with no host goes to the extension's BACKGROUND (host `bg`), which answers when a page is frozen: `tabs` {probe},
  `reload` {tab}, `close`, `open` {url}, `activate`/`front` {force}, `look`/`shot` {tab}, `eval` {tab, js}, `cdp` {tab, method,
  params}, `bg` {api:"tabs.query", args}, `quiet` {on}. `tab` = id, host, url words or "active". Page commands relayed to `tab`;
  with no tab they go to the Kraken tab, never the active (YouTube) one. A frozen page answers `hung` + the fix in 3 s.
- Quiet is ON by default inside the extension: nothing fronts a tab unless `force:true`. Pictures are CDP on the tab id, never fronting.
- A frozen tab is REPLACED (same address, same place, then the old one closed). Never use chrome.tabs.discard: it crashed
  Chromium (SIGSEGV) every time. Never debugger.attach without a timeout: it never returns on a frozen page.
- Line v7: answers kept by id 15 min; `POST /agent/cmd?wait=20` sends and waits; `GET /agent/result?id=&wait=20` long-polls.
- Packing/tests must never join the real line: test builds use CU_LINE_BASE, release-launch maps the line host to nowhere
  (a 127.0.0.1 stand-in Kraken page answers as pro.kraken.com, and the newest build gets the commands).
- Full simulation without touching anything real: `node tools/supercomputer/cursor/test/sim-bridge.mjs` (Miniflare + Chromium).

## Supercomputer X: what it is (Alex, 24 Nov 2026)
"He's basically a trader, first, mostly, and only. But we have to make it easy to do everything. Like Apple makes an app, it's a
whole ecosystem, it has thought behind it." So: every screen, command and update serves trading first; everything else (tabs,
pad, updates, repairs) just works with no step for Alex. One name, one look, one supervisor, one settings file, updates that land
by themselves, nothing half-built shipped.

## Build 857 = Supercomputer X (24 Nov 2026, built and tested, NOT deployed; full notes tools/supercomputer/cursor/PLAN.md)
- Name "Supercomputer X" on everything he sees; logo = split X (white arm + green #2ee07a arm, black glass),
  tools/supercomputer/design/icons-x/. One look on popup, /pad, widgets: black #07080d, panel #11131c, green #2ee07a,
  red #ff4d5e, system font, trading status first.
- Fixed id pdjibodkejpehohjbdhkfcglgkmldkde (manifest key, cursor/ext-key.json). Changed ONCE from 856: reloading the old
  card over the new files leaves it DISABLED (proven in Chromium), so 857 is: Remove the old card, Load unpacked, then
  double-click "Install auto-update.bat". After that builds install themselves.
- Self-update: native messaging helper com.supercomputer.x.updater (PowerShell 5.1, %LOCALAPPDATA%\SupercomputerX,
  HKCU\Software\Google\Chrome\NativeMessagingHosts). Core reads daytrader /x/ext/version.json {build, zip, sha256}
  every 5 min; helper checks SHA-256 + manifest, backs up, swaps, re-checks, restores on any failure; then
  chrome.runtime.reload(). Line: {type:"update"} now, {type:"update", rollback:true}. NEEDS Chrome Developer mode ON:
  off, Chromium disables an unpacked extension that reloads itself (unsupportedDeveloperExtension).
- Publishing a build = pack.sh writes tools/daytrader/x/ext.{zip,json}, then deploy the daytrader worker.
- Page agent served by the worker (/x/version.json, /x/agent.js, AGENT_V in tools/daytrader/src/x.mjs): injected by CDP
  into kraken / tradingview / hyperliquid / gmgn and any page with a TradingView charting-library frame; GTA timer +
  X Scalper. Change it = edit x.mjs, bump AGENT_V, deploy: background trading tabs reload, the front one swaps in place.
- X Scalper (pine/x-scalper.pine) ported once to pine/xscalper.js (+ pine/tf.js timeframes); drawn with the chart's
  own TradingView drawing tools on every timeframe; candles = chart exportData, else Hyperliquid candleSnapshot
  (has 1m 3m 5m 15m 30m 1h 2h 4h 8h 12h 1d 3d 1w 1M; refuses 45m/3h: aggregated) or GeckoTerminal for gmgn tokens
  (public, CORS *, rate-limited ~30/min). Python port must match: node tools/supercomputer/pine/compare.mjs.
  Real-site widget locations, exportData columns and shape names are TO VERIFY on the first live run.
- /pad: picture first, full screen (sideways on an upright phone, taps still click), ~0.5 s refresh, says why there is
  no picture. Popup: windows, P&L, line, X Scalper switch, quiet, auto-update, page agent, Phone controller.
