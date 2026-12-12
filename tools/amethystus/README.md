# SUPERCOMPUTER office (folder `amethystus`)

**v2 (build 5): three rooms on one screen** (OFFICE, RADAR, HOME) from Alex's v2 ChatGPT art in `refs/v2`, with ALEX and
PERLA (she stays home) living by free will, clock-seeded so every screen matches, food deliveries, and the couple's small buttons on the HOME room. Perla's phone
link: `?who=perla`. What each room does: STATUS.md. The office below works exactly as before.

A living pixel-art trading office: Alex's approved picture (`refs/office-approved.png`, his, made in ChatGPT) with
everything that moves or carries a number drawn on top of it from live public data. Seven desks and the CHIEF read the
market, walk notes to the CHIEF, and he decides. The page sends his decision to the supercomputer extension, which
will move the cursor on Kraken (not built yet) and send fills back.

## Open it

```
node serve.mjs            # then open http://127.0.0.1:8740/amethystus/
node serve.mjs --engine   # also runs the Node whale engine (adds on-chain whales; first run sizes accounts for a few minutes)
```

`serve.mjs` serves `tools/` (the page imports the supercomputer modules from `../supercomputer`) plus a GET relay for
the sources a web page cannot read because of CORS: the RSS feeds and Kraken Futures REST (allow-listed hosts only).
Opened from the extension later, the extension's own `fetch` relay replaces it (contract message `fetch`).

`?harness=1` loads a FAKE extension end (`test/fake-extension.js`) for tests; a red banner says so on screen.
`?ext=<extension id>` also connects through `chrome.runtime.connect` (needs `externally_connectable` in the extension).

## The desks (labels as painted on the approved picture)

| Desk | Job | Source |
|---|---|---|
| SCAN | hottest liquid movers, found live | Kraken `AssetPairs` + `Ticker` (all USD pairs, 24h volume >= $5M, range >= 1%) |
| VET | Fibonacci + the one blue line, model's honest state | engine `predictPath` on 5m candles + build-1 model band |
| WHALES | biggest prints, top 0.1% of each market's own tape | engine normalizers: Kraken spot/futures trades, Hyperliquid trades (wallets) |
| SIZE | size so the stop costs the risk budget, fees in | `brain.sizeFor`, leverage cap per market |
| SOCIAL | newest relevant headline | supercomputer `news.js` feeds (CoinDesk, Cointelegraph, Decrypt, The Block; Google News for gold) |
| RISK | Alex's limits, live | `brain.riskCheck` |
| GROK | X / sentiment by paste (no xAI key) | "Copy prompt for Grok" + paste box, `grok.js parse()`; one vote, 15 min |
| CHIEF | decides; trades only if the model has a measured edge AND whales agree AND risk OK | `brain.chiefDecide` |

Markets every day: BTC, ETH, SOL, XRP, GOLD (Kraken Futures `PF_XAUUSD`) plus the hot movers. Click a ticker item to
put it on the wall screen. Click a desk to hear what that worker is doing. Esc pauses / resumes.

## Limits (Alex, amethystus skill)
Risk per trade $10-15 including fees, stop for the day at -$50, never a stop that could push equity below $4,880;
Kraken Prop: daily loss $150 from the 00:30 UTC balance, equity never at $4,850, fees 0.04% a side. LIMITS dialog
changes them and clamps them to these bounds.

## Page <-> extension contract (v1, `src/contract.js`)
Envelope `{ ns:"amethystus", v:1, from:"page"|"ext", type, id, ts, payload }`, carried by `window.postMessage`
(the extension's content script relays) or `chrome.runtime.connect(extId)` (the page holds the port: an extension
cannot message a web page first).
- page -> ext: `hello {app, build}`, `state {state: RUNNING|PAUSED|STOPPED, by}`, `decision {id, market, side: buy|sell|none, size, stop, target, refPrice, why, ts}`, `fetch {id, url}`
- ext -> page: `hello {app, build, cursor: ready|not-built|halted}`, `state {state, by: esc|widget|extension}`, `fill {decisionId, orderId, market, side, size, price, fee, ts}`, `closed {decisionId, market, pnl, fee, ts}`, `account {equity, dayStartBalance?}`, `fetched {id, ok, status, body}`, `error {message}`
Every inbound envelope is validated; an order decision must carry a stop and a target on the right sides of the price
(the engine executor's own `validateOrder`). Trades and Net profit on screen come ONLY from `fill`/`closed`.

Extension side, to build later: content script on the office page relaying envelopes both ways, or in the manifest
`"externally_connectable": {"matches": ["http://127.0.0.1/*"]}` plus `runtime.onConnectExternal`.

## Tests
```
node --test test/*.test.mjs        # 52 unit tests: parsing, contract + ledger + Link, workers, brain, art/layout, world (free will, food, buttons), radar
node test/e2e.mjs shots            # Chromium + live data: prices vs Kraken, headline vs its feed, menu, contract, ledger, screenshots
node test/shoot-v2.mjs shots/v2    # the three rooms at 1920x1080, 1440x900 and a phone, the couple's actions, console errors
```
URL switches: `?who=perla` (her phone link), `?house=off` (no shared queue: buttons play locally), `?watcher=off`,
`?radar=<base>` (another source for /bigpositions and /insiders), `?harness=1` (fake extension).

## Art
v2: `python3 art/build-art-v2.py` makes everything in `art/v2/` from `refs/v2` (rooms at 768x512, empty-seat plates,
office walkers, Alex and Perla's frames, CAM close-ups, props). The game logic stays in 384x256 units (1 unit = 2 art px).
v1 (no longer loaded): `art/build-art.py` made `art/office-bg.png` and `art/walkers.png` from the approved v1 images.
