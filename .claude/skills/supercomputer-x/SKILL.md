---
name: supercomputer-x
description: Supercomputer X, the trading brain (tools/supercomputer/x): one supervisor for every account (Hyperliquid, Kraken Prop, TradingView paper / Nasdaq), orders ONLY through the cursor, one settings file, one journal, the learn loop, the whale spy, the weekly council and the X Scalper indicator. Load before starting, changing or answering anything about the bot, X, "the brain", the learn loop, or a trade it made.
---
# Supercomputer X (24 Nov 2026)

Alex: "He's basically a trader, first, mostly, and only. But we have to make it easy to do everything." And: "You're gonna do it
with a cursor, not with API." One supervisor, one settings file, one status line per job, one journal format; it starts, repairs
and resumes itself; every trade explains itself before it happens; nothing half-built is switched on.

## Start it
- Live: `python3 tools/supercomputer/x/run.py --live` (keeps itself running; state resumes from trading-why/x-state.json).
- First, once on Alex's real pages: `python3 tools/supercomputer/x/run.py --probe` (read-only report of every selector still
  marked "to verify": Hyperliquid Limit/GTC/ALO/Cancel/Market close, TradingView Close/Pine Editor/Save/Add to chart).
- X Scalper on his chart (one time): `python3 tools/supercomputer/x/run.py --pine` (reports TradingView's own compile errors).
- Default with no flag is dry: everything runs and journals; on the real line the cursor fills tickets but never presses.

## What trades (council 24 Nov; ledger trading-why/x-ledger.json decides paper vs live)
| rule | venue | what | status at start |
|---|---|---|---|
| daily_trend:BTC/ETH/SOL | Hyperliquid | daily close vs 20d avg, 15m dip to EMA20, maker limit, 2 ATR stop, 3R, flip closes | paper (BTC held: first half negative) |
| orb_btc:hyperliquid / :kraken | HL / Kraken | 16:30 5m bar side, 1h+4h trend, 10R or out 18:30 | paper |
| mnq_first5:tvpaper | TradingView paper | first 5m bar, stop 20-40 pts, 10R or out 23:00 | runs on paper (it IS paper) |
| learned rules | Hyperliquid | whatever the learn loop promoted | paper until 10 confirming trades |
A rule places real orders only when its status is "live" or Alex lists it in settings `live_override`.

## Daily-trend re-test (x/backtest_daily.py; Oct 2024-Nov 2026, HL fees, real hourly funding)
- Pure flip at 1x: BTC +45% (2024 +22, 2025 -24, 2026 +57; halves -11/+63, maxDD 39%); ETH +11%; SOL -6%. Funding cost 8-9 pts.
- Pure at 2x: BTC +53% (2025 -48%, DD 65%), ETH -38%, SOL -56%. **Fails: first half negative on all three; 2x blows up.**
- X version (15m pullback maker entry, 1.5% risk, 2 ATR stop, 3R): BTC +19% (halves -2.4/+21.7), ETH +16% (+1.3/+14.6), SOL +12%
  (+0.3/+11.3), max DD 8-9%. Thin but survivable; BTC stays paper until it confirms.

## X Scalper (pine/x-scalper.pine; Python port x/xscalper.py) = a VIEW
Crypto 2 years, HL fees, maker fill-through: every row loses (BTC 5m -0.40R over 3,786, 15m -0.11R, 30m -0.20R; ETH 30m -0.03R;
SOL 30m +0.004R with halves +11.6/-9.5). Gold (3.5 months only) -0.8 to -2.6R. Memes (40 busy SOL pools, 5m Oct 21-Nov 24, 5% round
trip, x/xscalper_meme.py): 5m n 1,289 win 10% avg -5.35%, 15m -5.24%, 30m -4.97%, both halves negative. Nothing trades on it.

## Files (tools/supercomputer/x)
`settings.json` (Alex's ONE file) · `run.py` supervisor · `core.py` (paths under X_TMP, journal, status, locks, line + must:
a timeout/hung/skip is never success, WHY) · `venues.py` (Hyperliquid via hltrade.HLPage + info API read-back, Kraken via the
GENERIC cursor `pagecursor.py`, see below, TradingView via papertrade.py, FundedNext refuses) · `strategies.py` · `spy.py` (proven
whales + insiders.json, $1M veto, alerts) · `learn.py` · `council.py` (weekly, trading-why/council-<date>.md) · `probe.py` ·
`pine_install.py` · `backtest_daily.py` · `xscalper.py` · `xscalper_meme.py` · `insiders.json` (Alex adds wallets here).
Tests: `python3 -m unittest discover -s tools/supercomputer/x/test` and the full simulation
`xvfb-run -a node tools/supercomputer/x/test/sim.mjs` (Miniflare line + current extension build in Chromium + stand-in pages in
background tabs, YouTube in front, quiet on; 52 checks).

## Kraken = every other venue: the generic cursor (Alex, 24 Nov 2026: "you hardcoded Kraken and made it suck")
- Never again a Kraken-only command, widget or fixed number. The extension's old Kraken road (`trade`/`page` commands, its
  pilot, the "Supercomputer X ▶ Net profit … esc stops" bar) is OFF the trading path; page agent v21 hides that bar everywhere.
- The generic cursor: `cursor/src/page/generic.js` (one self-contained function), served by the daytrader worker inside the page
  agent as `window.__scxRun` (tools/daytrader/src/x.mjs, AGENT_V 21) on every trading host, called from `x/pagecursor.py` through
  the extension's background (`eval` on the tab): answers in a BACKGROUND tab, no content script, ships with an AGENT_V bump.
  Commands: ping, controls, inputs, query, click (exact text / pattern `match` / `row` words / point; `pointer` for tab strips
  that select on pointer down), fill (label / labelMatch), read, values (caption -> number, money controls), tables, clear.
- The words of the pages are `settings.json page_words` (shared; `accounts.<x>.page_words` overrides). The market's address is
  `accounts.kraken.market_path`; symbol, tick, best bid/ask and name aliases (XBT) come live from futures.kraken.com instruments/
  tickers; equity from its caption, else the money button at the top outside the order form (as read on the real page 22 Nov).
- Order: Long/Short -> Limit -> limit price at the best bid/ask -> quantity -> TP/SL (Simple) -> every box read back -> the page's
  own "Estimated P&L" at the stop must agree with ours (25%) -> submit (must not name the other side) -> the confirmation must
  name the market (BTC/XBT) and side, else Cancel -> read back off Positions/Orders: filled or resting, else NOT CONFIRMED + halt;
  unfilled after limit_wait_s / ran limit_away -> its own row's Cancel; after the fill TP and SL must show (Orders rows or the
  position row) else flattened + halt. Close: the row's Close + "Close position".
- Proven only on the stand-in (x/test/kraken-page.jsx). TO VERIFY ON THE FIRST LIVE RUN (`x/run.py --probe` first, read-only):
  the Orders table's columns on the signed-in page, how TP/SL show after a fill, the confirmation's words, "Positions" header
  having "Entry". Hyperliquid still runs on hltrade.HLPage (proven live); it can move onto pagecursor.Ticket after a probe.
- Next extension build (not needed for trading): drop kraken.js from the manifest and let anywhere.js run on pro.kraken.com, so
  the glass cursor glides there too (the office's Kraken pilot goes with it; it never traded).

## Rules learned building it
- A position:fixed dialog has no offsetParent: find dialogs by getClientRects() (the sim caught the close confirm never clicked).
- X tags inputs with its own ids (sc-size, sc-price): a page that looks its boxes up by id breaks; stand-ins hold references.
- Playwright emulates focus, so document.visibilityState lies in tests: ask Chrome (tabs, active) whether a tab is in front.
- Cancel only X's own orders (matched by price), never "everything on the coin".

## First install, 24 Nov 2026 ~05:00 Athens: what the real Chrome showed
- 857 running ("Supercomputer X", bg host answers). Auto-update helper NOT registered yet (helper:false): Alex had not run Install auto-update.bat.
- Old tabs kept the old agent until reloaded. `reload` with how:"replace" opened fresh Kraken/TradingView/Hyperliquid/office tabs, but the old TradingView tab was left open (closed by id afterwards) and the new TradingView tab ended up in front. To fix in the next page/core update: replace must close the old tab and must never activate the new one unless the old was the active tab AND quiet is off.

## X Scalper = Pro Scalper rebuild (24 Nov 2026, calibrated)
Logic (tools/supercomputer/pine/xscalper.js): Kalman of hl2 (gains 0.9/0.005), ATR = SMA(TR,7), bands kal ± 2·ATR ratcheted like
ta.supertrend, close crosses the band -> BUY/SELL. Matches the official Pro Scalper chart (OANDA gold 1m, 6 Aug 2025; histdata is
UTC-4 in August) on 174/180 bars, all flips on the same minute. TP: low reaches the outer oversold line with a bounce (short), mirror
for long. Clouds: approximated (4 lines, 3 fills fading), formula not cracked. Look: red cloud above, green below, small solid
BUY/SELL tags, TP crosses, target/stop boxes to the trade's exit with a dashed line; no stripes. On tradingview.com no drawings
(30-drawing limit): Pine there. After fees it does NOT make money alone (2y: 5m/15m lose everywhere; 30m with the 4H trend filter
roughly flat year 2 except gold). A view, not a trader.
- Boxes = the reel's recipe (24 Nov): always in the market; a trade runs from its tag to the next opposite tag. Big box = entry to
  exit price (blue for a winning buy, purple for a winning sell, the other colour if it lost); faint box on the other side = 1.5 ATR
  stop; dashed line entry -> exit. Colours: blue = buy, purple = sell (clouds, tags, boxes). No TP crosses, no stripes.

## hl_scalp: the 24/7 leveraged dip scalp (Alex's order, 24 Nov 2026 10:40 Athens)
- Job `hl_scalp` in run.py, settings `strategies.hl_scalp`, live through `live_override`. 24/7: his order overrides the schedule for
  THIS rule only. BTC, ETH, SOL in that order (leader first), one position at a time, never stacked on resting orders or a coin X
  already holds.
- Entry: 5m bar, >= 1 ATR pullback from the 12-bar high without closing beyond the EMA50, EMA9 beyond EMA21 and rising our way,
  bar closes beyond the previous bar's high; 1h AND 4h trend; seen within 45 s of the close. Stop beyond the dip +0.05%
  (0.15-1.2%), target 1R, out at market after 90 min. WHY first (60 s, hl-stop cancels), then the live price is re-checked
  (late / through stop / target >= 3x round trip) and re-sized at it; post-only limit at the bid/ask with TP/SL on the ticket
  through the cursor, leverage set to 5x on the page (calc caps any rule at 5x / 5%), 1.5% risk, max 3x notional.
- Exits are read back from the exchange's own fills (userFillsByTime dir "Close Long/Short", closedPnl, fee).
- Day floor (its ONLY stop): rule's realised loss or the account's drop >= 6% of the day's starting equity -> `day_floor` in the
  journal, rule off until the next Athens day.
- 24-month test: IS -0.158R, OOS -0.203R, ~12 trades/day (hlscalp skill). Expect the floor to be hit often.

## whale_copy: copy the 7 whales (Alex's order, 24 Nov 2026 13:05 Athens, after hearing the risk once)
"Copy trade all 7 of them, all at the same time. Whoever moves first, it's ok. Whatever they trade, full leverage." Then "put stop
loss is ok", then three take profits "like the gold" preset. Code `x/whalecopy.py`, settings `strategies.whale_copy`, live via live_override.
- Wallets: Tier S 0xb83de012, 0xecb63caa, 0x7fdafde5, 0x45d26f28, 0x87f9cd15; Tier A 0xb695651d, 0xdf954bbe (full addresses in settings).
- Reads every 3 s (public clearinghouseState) in its OWN thread of the live worker (a round of the other jobs takes ~70 s). A baseline
  is taken first: positions they already hold are never copied. A NEW open (coin was flat, or a side flip) -> same coin and side.
- Order through the cursor only: the coin's max leverage (meta, live) set on the page, 90% of the free margin (room for the taker fee and
  the page's margin check), MARKET, stop on the ticket = 2% or 80% of the way to liquidation if closer (BTC 40x: ~1.2%, loss ~$19 on $43).
  After the fill: stop + liquidation read back (missing / beyond liquidation -> flattened + halted), then 3 reduce-only GTC limits at
  +15/+50/+100% ROE (price move = ROE / leverage), 1/3 each, read back. One copy at a time; first mover wins; never DOGE/TRUMP; main
  perps only; skipped under $10. WHY 5 s (hl-stop cancels). Other HL rules do not enter while a copy is open; hl_scalp is OFF.
- Exit: the copied whale closes, cuts 50%+ from its peak since the copy, or flips -> rest closed at market via the page's row; X's
  leftover orders cancelled by price. Or the stop / the TPs fill (fills read back).
- Tab: one app.hyperliquid.xyz tab. Reuses any listed one; opens ONE (active false) only when a 3x-read, non-empty tab list shows none,
  and never twice within 10 min. State: trading-why/whale-copy-state.json (open copy, baseline, tab id, halted).
- TO VERIFY on the first real copy: "Reduce Only" box on his page (probe lists it), GTC chosen back after ALO, SL-only ticket (TP empty).
- Sim (x/test/sim.mjs, section W): baseline, DOGE skip, BTC long at 40x market with SL only, stop at 80% to liq, 3 TPs, TP1 fill, second
  whale skipped, whale cut -> close, flip short, ETH at 25x, stop fill, unlisted coin, missing stop -> flattened+halted, one tab opened.
- First live copy FAILED (24 Nov 14:39-14:40 Athens): Tier A #2 flipped ACE short; X ran the WHY, set 3x, filled the ticket, pressed
  Place Order -> "NOT CONFIRMED: no position on the exchange" -> halted (correct). Evidence, read-only: historicalOrders has NO ACE order
  at all (newest is the 23 Nov WLD), so it never reached the exchange (not an exchange reject). The tab (1436595874, hidden) stays
  undrawn: requestAnimationFrame ran 1 frame in 3 s, the order book is empty, "Slippage Est: 0.0000%"; a CDP Page.startScreencast did
  NOT restart it here (unlike GMGN). Mark 0.0707 vs oracle 0.0548 (30% gap), 24h volume $2.99M. Likely cause: the page does not
  act on Place Order while the background tab is not rendering (no book -> no market price). NOT FIXED (Alex stopped it). Next time:
  make the tab render (and prove the click lands) before any HL order, and skip coins with a mark/oracle gap > 2% or 24h volume < $5M.

## A background Hyperliquid tab is not drawn: the fix (measured on Alex's real page, 24 Nov 17:05-17:35, read-only)
Hidden tab: visibilityState "hidden", 0 animation frames, EMPTY order book, "Slippage Est: 0%" (why the ACE market order never
reached the exchange). CDP Page.startScreencast alone: still 0 frames. **Emulation.setFocusEmulationEnabled {enabled:true} +
Page.setWebLifecycleState active** (bg cdp on the tab id): "visible", 28-176 frames, live book, a 300 ms timer takes 307 ms; YouTube
stays the active tab. Off again with setFocusEmulationEnabled false. An undrawn tab KEEPS its last book in the DOM (17 stale rows),
so "is it drawn" = visible + frames running + book near the API price (x/crthl.py RENDER), checked before every order.

## crt_hl: the CRT 9:45 Nasdaq candle on xyz:XYZ100 (Alex, 24 Nov 2026 17:00: "trade it, bro")
The only Hyperliquid rule (`accounts.hyperliquid.hold_except`). Rules, sizes and the trail: crt-945 skill. Code x/crthl.py, own thread
(5 s) in the live worker, state trading-why/crt-hl-state.json. HIP-3 reads need "dex": "xyz" (hltrade.dex_of adds it from the
coin's name); fills come back in userFills with coin "xyz:XYZ100". New page action: HLPage.stop_market (Pro -> Stop Market ->
"Trigger Price (USDC)", Reduce Only), words read on the real page. TO VERIFY on the first live trade (never pressed on the real page
yet): the Confirm Order card on a market entry from this tab, the TP1 reduce-only limit, the Stop Market move, the position row's
Market close and how rows print the coin ("XYZ100" assumed, both names are matched).

## Hyperliquid ON HOLD (Alex, 24 Nov 2026 ~14:45 Athens: "fuck it, hold the Hyperliquid money for the Nasdaq candle")
He trades xyz:XYZ100 himself at 16:45 with the $43.44. settings accounts.hyperliquid.hold = true: run.enter refuses every Hyperliquid
entry; daily_trend and learned report "off: on hold"; hl_scalp and whale_copy off and out of live_override; orb_btc runs on Kraken only.
Kraken and TradingView paper untouched. Switch back only when Alex says.
17:00: crt_hl is the one exception (hold_except), live from Wed 25 Nov.

## shrink_green_2h (MNQ, paper) — added 13 Dec 2026, Alex: "trade both MNQ and MGC"
- Code x/shrink2h.py, registered in futures.RULES, settings futures.rules.shrink_green_2h (mode paper, own risk: $1,200 a trade,
  $2,000 day = rule 42, dll_margin 0). Three GREEN 2h candles (anchored 18:00 NY) with strictly shrinking bodies -> BUY,
  target +0.25 ATR14(2h), stop -3 ATR14(2h), flat by the futures flat time. Prints while CME is closed are ignored; the short
  16:00-18:00 candle counts from 10 minutes (matches the Dukascopy backtest).
- Proof: replay of 120 days of Dukascopy 1m through shrink2h.signal = 17/17 backtest signals (the 18th fired at Friday 18:00,
  market closed). Full futures.cycle minute-by-minute over 45 days in a scratch X_JOURNAL_DIR: 1 paper trade (+$132, target),
  3 skips "size 0" (at Dec 2026 volatility the stop is ~540+ pts = $1,090+ on ONE micro). test/test_shrink2h.py 4/4.
- Live only on Alex's switch. MGC: no gold rule fits the $500 gold day (rule 41); gold_asia stays paper.
- test_x.py WhaleCopyRule.test_settings fails on main state (wallet 0xb83d... not in tiers) - not from this change.

## gold_asia_range (MGC, PAPER until the Lucid page is probed) — added 14 Dec 2026, Alex: "Trade gold go"
- Code x/goldrange.py, futures.RULES gold_asia_range, settings futures.rules.gold_asia_range (rule 41: $380 a trade, $450 day, 15 micro).
- Asia range 18:00-02:00 NY; first minute 02:00-11:00 at/above high+0.2 BUY or at/below low-0.2 SELL; stop range middle -/+0.2;
  target edge +/- half the range; one trade a day; flat by the bot's 16:40. Same triggers as the backtest on 216/216 days of 2026.
- Full futures.cycle replay every 30 s on real gold 12 Nov-11 Dec 2026 (paper, scratch dirs): 17 trades, 12 wins, +$1,590, worst -$528
  at the old $450 risk (slippage) -> risk lowered to $380.
- LIVE needs: the bot laptop's Chrome with TradingView + Tradovate (Lucid) connected and the Supercomputer cursor answering;
  run x/tvfut_probe.py, set accounts.lucid.account, then mode "live". 14 Dec 02:13 Athens the TradingView tab did not answer.
- Page agent v23 (15 Dec 2026, Alex: "I don't see my profit right when I close … exactly like GTA … and sound … money stack green or red"): `tools/supercomputer/pnlpop.js`, served inside the page agent on tradingview.com only. Reads the account panel's Realized P&L (never "Unrealized"; Balance as fallback) 4x a second; on a change pops the exact amount in Pricedown with Alex's GTA cash stack (`tools/daytrader/src/cashstack.mjs`, red-tinted on a loss) right ABOVE THE SPOT HE CLICKED to close (else above the account panel), rises and fades in 3.4 s, ka-ching on a win / falling notes on a loss. The bottom account panel must be open. Read only. Console test: `__scPnlPop(425)`. Simulated in Chromium (fake panel + the whole served agent.js), deployed, /x/version.json = 23.
