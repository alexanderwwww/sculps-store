# SUPERCOMPUTER office (amethystus) · STATUS, build 2, 2026-11-21

Not deployed, not committed.

## Real (run here, against live data, in Chromium)
- **Look**: Alex's approved office (`refs/office-approved.png`) snapped to its pixel grid (384x256, shown at 3x on
  1440x900). Walk cycles cut from his approved sprite sheet. Seated workers nod while they type; a worker with a new
  fact gets up, walks to the CHIEF with a note, hands it over, walks back (the empty chair is inpainted from the desk
  around it). Torches flicker, server lights blink with the feeds' traffic, the dialogue box types letter by letter
  with a blinking ▼, the menu window has the ▶ cursor (RUN / PAUSE / STOP, LIMITS · GROK · ♪). Sound is off by default.
- **Ticker**: BTC ETH SOL XRP from Kraken WS v2 `ticker` (seeded by REST `Ticker`), GOLD from Kraken Futures WS
  `ticker` `PF_XAUUSD`, plus the 3 hottest liquid movers. e2e: BTC on screen = Kraken REST, GOLD = Futures REST.
- **Wall screen**: the selected market's live 5-minute candles (Kraken OHLC 1m resampled; GOLD from Futures charts via
  the relay) and ONE blue line from the engine's `predictPath` (Fibonacci target, build-1 model direction, per-coin
  settings read from `engine/proof/predict-eval.json`). The caption says what the line really does ("FLAT" when flat).
- **Desk monitors**: live series (BTC, ETH, SOL, XRP, GOLD, hot movers), the real print tape, the selected candles,
  fib levels, the risk gauge. GROK's right monitor keeps the painted X.
- **WHALES**: the engine's own normalizers run in the page on Kraken spot + futures trades and Hyperliquid trades
  (wallet addresses), thresholds warmed from the engine's saved tape (`engine/state/thresholds.json`, top 0.1%,
  $50K floor). With `serve.mjs --engine` the full Node engine streams its events (proved: on-chain ETH events with
  "Whale #110" names arrived over `/engine/events`); without it the line ends "on-chain: engine not connected".
- **SOCIAL**: real headline from the free RSS feeds; e2e checks the title is in that feed's live XML.
- **SCAN**: hot movers from all Kraken USD pairs (seen live: XMR +8%, ZEC +3.8%, TAO +2.6%).
- **CHIEF**: stands aside, and says why. Today the reason is "no measured edge after fees": every band of the
  build-1 model has `edge:false` (supercomputer STATUS.md). It would trade only with an edge band AND whales on the
  same side AND risk OK AND no opposing news/GROK majority; unit-tested with a synthetic edge.
- **Limits** (Alex): $10-15 risk per trade fees in, day stop -$50, never below $4,880, Kraken Prop $150 / $4,850.
  RISK shows them live; e2e: an `account {equity: 4949}` from the extension blocks the office ("day stop hit").
- **Contract** page <-> extension: implemented on the page (postMessage + `chrome.runtime.connect`), validated both
  ways, tested with a fake extension: hello, decisions, PAUSED both directions (page Esc, Kraken Esc), fills and
  closes updating LIVE DESK and Net profit after fees, equity tripping the day stop.
- **Zeros**: no fake trades or profit anywhere. Net profit $0.00, 0 OPEN, 0W 0L until the extension reports fills.
- Tests: `node --test test/*.test.mjs` 29 pass; `node test/e2e.mjs shots` all checks pass, no page errors.

## Unproven / not built
- **The extension side** (content-script relay or `externally_connectable`) and the Kraken cursor: not built. The
  contract is proven only against the fake. `externally_connectable` for `http://127.0.0.1/*` is from Chrome's docs,
  not run.
- **No trade has ever been decided** live, because no model band has an edge. The trading branch is unit-tested only.
- Equity: until the extension sends `account`, equity is estimated as start balance + real net (marked "est.").
- News and GROK are votes, never tested against prices. GROK has no key: paste only.
- The "first candle rule" strategy variants in the skill are NOT in this build.
- GOLD candles need the relay (serve.mjs or the extension); the browser cannot read Kraken Futures REST (no CORS).
- On a phone the office scales below 1x: it fits (no sideways scroll) but text is small.
- Walk sprites are the sheet's; the sheet's "up" row shows faces, so walking away looks like walking toward you.
- Self-update (rule 35) does not apply yet: this is a page served from the repo; it will update with the extension.

## Screenshots (`shots/`)
01 desktop 1440x900 · 02 desks close-up · 03 wall + chief close-up · 04 paused · 05 stopped · 06 GROK dialog ·
07 LIMITS dialog · 08 harness ledger (fake fills, red banner) · 09 phone 390 · 10 full engine connected
