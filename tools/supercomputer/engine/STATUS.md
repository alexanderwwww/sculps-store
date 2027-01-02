# Supercomputer whale engine · STATUS (2026-11-21, logic only, no UI, not deployed, not committed)

## The answer first
- **Live and keyless, proven here for 79 minutes (21:20-22:39 UTC = 23:20-00:39 Athens):** Hyperliquid (wallet + side + price on every
  trade, incl. NVDA and GOLD via HIP-3), Kraken spot + futures (anonymous big prints, incl. PF_XAUUSD), Bitcoin mempool, XRP Ledger,
  Ethereum (ETH + USDC/USDT), Solana (works keyless but streams ~10 MB/s, so it is capped at 3 minutes by a setting).
  **217 real events** in `proof/events-2026-11-21.jsonl`, 250 wallets in the registry.
- **Whale scoring works but nothing is "good" yet:** 283 checks settled; no wallet has the 20 moves needed to be judged.
- **predictPath (one Fibonacci line): no better than a flat line** on 30 days of unseen data (ratio 0.9985-1.0003).
- **First-candle rule (Alex's reel) and three all-day variants: every one loses after fees.** Out of sample they are worse than random
  entries with the same 3:1 bracket. `decide()` answers "stand-aside" until a retest finds something.

## Events per source (live run, `proof/summary-2026-11-21T21-19-59.json`)
| source | events | USD moved | assets | sides |
|---|---|---|---|---|
| hyperliquid | 49 | $35.0M | BTC 20, ETH 16, NVDA 7, SOL 3, GOLD 2, XRP 1 | 24 buy, 25 sell |
| ethereum | 103 | $1,609M | USDC 48, ETH 34, USDT 21 | 74 transfer, 22 withdraw_from_exchange, 7 deposit_to_exchange |
| bitcoin | 17 | $398.8M | BTC | 17 transfer (no BITB address moved) |
| xrpl | 15 | $2.2M | XRP | 5 withdraw, 4 deposit, 6 transfer |
| solana (3 min only) | 16 | $2.2M | SOL 12, USDT 3, USDC 1 | 16 transfer (0 swaps above the cut) |
| kraken-futures | 14 | $1.6M | BTC 13, SOL 1 | 13 buy, 1 sell |
| kraken-spot | 3 | $0.5M | BTC 2, SOL 1 | 3 buy |

The size cuts were learned live from each market's own tape (top 0.1%, with a $50K floor setting). Examples at the end:
Hyperliquid BTC $603K, ETH $235K, NVDA $174K, GOLD $96K; Bitcoin $3.04M; Ethereum USDC $13.9M; XRP $78K.

Real samples (from the JSONL):
- `22:11:31Z BTC sell 23.484 ($1.41M) @ 60,228 · Whale #170 0x1df835a7…76ee (account $377K) · hyperliquid · taker · conf 0.9`
- `22:05:18Z NVDA sell 5,000 ($656K) @ 131.12 · Whale #194 0x53d46373…d6d8 · hyperliquid xyz:NVDA · taker`
- `22:33:27Z GOLD buy 28.149 ($100K) @ 3,552.4 · Whale #241 0x9551e7d4…217f · hyperliquid xyz:GOLD · taker`
- `22:25:59Z USDC withdraw_from_exchange 26.8M · Whale #222 0x6a6cc896…e4ab · from "Coinbase 10" (etherscan label)`
- `22:04:40Z XRP deposit_to_exchange 218,690 ($203K) @ 0.9284 · Whale #157 rHfwtjak…Mr2 (balance $204K) · to "Kraken" (xrpscan)`
- `21:30:17Z BTC transfer 3,005 BTC ($181.5M) · Whale #142 33VQ4KxR…wYU · mempool (unconfirmed)`
- `22:28:56Z BTC buy 3.2329 ($194K) @ 60,118 · anonymous · kraken-futures PF_XBTUSD`
Checked against the source: the Hyperliquid event at 21:25:44Z (Whale #121, sell 5.2267 BTC) matches that wallet's own `userFills`:
12 fills, 5.22670 BTC, side A, "Close Long", crossed=true (taker).

## Whale registry
- Seeded from the Hyperliquid leaderboard (46,454 rows) as candidates only, ranked by LIVE `clearinghouseState` (the leaderboard's own
  accountValue was wrong by 10,000x for its top row). First run: nicknames handed out in order of live account value, so Whale #1 is the
  biggest Hyperliquid account ($72.5M, short $21.7M GOLD at 3,809.8), then #2 $46.3M, #3 $41.4M. Overall, the biggest sized wallet is an
  unlabeled Bitcoin address holding $1.45B (Whale #205): very likely an exchange or custodian, but no public label says so, so it is not called one. Nicknames never change after that; new wallets get the next number.
- Per asset top N by open position: BTC #1 Whale #11 long $59.2M @ 59,405.8 (liq 30,925); NVDA #1 Whale #13 short $34.8M @ 148.59.
- On-chain wallets are sized lazily (mempool.space, XRPL account_info, eth_getBalance, Solana getBalance); 42 of 217 events carried a
  size at the moment they fired, the rest got it in the registry seconds later.

## Scoring (per wallet / source / asset, 1m 5m 15m 1h, price from the Hyperliquid tape)
| source | 1m | 5m | 15m | 1h |
|---|---|---|---|---|
| hyperliquid | 57% of 49 | 55% of 49 | 60% of 45 | 39% of 23 |
| kraken-futures | 93% of 14 | 93% of 14 | 92% of 13 | 0% of 12 |
| ethereum (exchange flows only) | 50% of 8 | 50% of 8 | 50% of 8 | 50% of 4 |
| xrpl (exchange flows only) | 33% of 9 | 75% of 8 | 38% of 8 | 50% of 2 |
Too few to mean anything: the Kraken prints came in bursts in the same minutes, so they are not independent. No wallet has 20 settled
moves, so `good()` (Wilson 95% lower bound above 50%) is empty. This needs days of running, not an hour.

## predictPath (one line, Fibonacci of the latest swing + build-1 model direction)
30 days of Coinbase 1m (22 Oct-21 Nov, inside the model's TEST period). Gain and swing size chosen on the first 15 days, reported on the last 15.
| timeframe | line error | flat-line error | ratio | end direction right | always-majority baseline |
|---|---|---|---|---|---|
| 1m (12 min ahead) | 16.09 bps | 16.12 bps | 0.9985 | 52.7% of 16,537 | 51.6% |
| 5m (1 h ahead) | 35.85 | 35.90 | 0.9987 | 53.5% of 16,656 | 53.3% |
| 15m (3 h ahead) | 62.61 | 62.59 | 1.0003 | 53.3% of 5,416 | 55.0% |
| 1h (12 h ahead) | 124.06 | 124.02 | 1.0003 | 51.2% of 1,260 | 65.8% |
The line is within 0.15% of a flat line: it lands no closer than "price stays here". Direction is a hair above the majority side on 1m and
below it on 15m and 1h. The best gains picked were small (0.25-1), which is the model saying "stay close to flat". Honest reading: the
line is a drawing aid, not a forecast with an edge. `proof/predict-eval.json`.

## First-candle rule (Alex's reel) and the all-day variants
180 days of 1m (25 May-21 Nov) for BTC, ETH, SOL (Coinbase); gold = Kraken Futures PF_XAUUSD 1m, which the API serves only from 5 Aug.
Fill at the next 1m open, stop beyond the retest swing, 3R target, a bar touching both = stop, 0.04% fee per side. First 90 days = in-sample,
last 90 = out-of-sample. Random baseline = same anchors, windows, bracket and fees with a random minute and side, 10 seeds.
| variant | trades/day per market | in-sample avg R | out-of-sample avg R | random, same bracket |
|---|---|---|---|---|
| (a) NY open only | 0.3 | -0.75R (99) | -0.72R (97) | -0.28R |
| (b) Tokyo + London + NY opens | 0.9 | -1.10R (286) | -1.00R (287) | -0.48R |
| (c) first 5m of every hour | 6-7 | -1.27R (1,882) | -1.09R (1,975) | -0.57R |
| (d) first 15m of each session, 5m entries | 0.5-0.7 | -0.35R (186) | -0.42R (168) | -0.25R |
Why: stops beyond a 1-minute retest swing are tiny (about 0.1% of price), so the 0.08% round-trip fee alone costs 0.3-1.6R a trade. Before
fees the rule is about break-even (gross -0.4R to +0.4R). Best single cell: (d) ETH, -0.07R out of sample on 42 trades: still a loss.
Max drawdowns out of sample: (a) 20-30R per coin, (c) up to 951R. **Choice: none** (`proof/strategy-choice.json`), so `decide()` returns
`stand-aside`. Full table per market: `proof/first-candle-backtest.json`.

## Opening range breakout (classic ORB)
Same data, fills, fees, split and baseline as the first-candle test. 192 variants: NY 09:30 / London 08:00 (DST from Intl), range 5/15/30/60m, first 5m close beyond the range,
fill next 1m open, stop midpoint or far side, target 1R/1.5R/2R/range height, filter none / 1h close vs EMA20 / prior UTC day close vs open, weekdays, entries 4 h after the open,
flat 22:55 Athens, one trade per day per market. One variant chosen on the first half (pooled), confirmed once on the second.
| pick | in-sample | out-of-sample | random, same bracket |
|---|---|---|---|
| london-60m-far-1.5R-priorDay, pooled | +0.26R (123) | **+0.10R (114), win 50%, +3.4% at $15 risk, DD 3.7%, t=0.84** | -0.09R |
Per market out of sample: BTC +0.14R (29), ETH +0.24R (31), SOL +0.12R (33), GOLD -0.19R (21; negative in-sample too, so excluded from the choice).
Passes the rule, but weakly: t=0.84, 20 of 192 pooled variants positive out of sample, 9 of the top 10 in-sample went flat or negative. Per-market picks: BTC and ETH confirm,
SOL and GOLD fail. Sizing at $15 risk incl. fees: max notional $5.9K BTC, $5.3K ETH, $5.2K SOL; under every leverage cap (12 SOL variants with tiny stops would exceed 2x on up to 2.9% of trades).
`orb.decide()` reproduces the backtest's entries on real BTC bars (last 10 trades, 10/10). Registry: `src/strategy/registry.js`; the office CHIEF (amethystus brain.js) does NOT read it yet.
`node bin/backtest-orb.mjs 180` -> `proof/orb-backtest.json`, `proof/orb-choice.json`.

## Execution (not built, interface only)
`src/executor/executor.js`: balance, positions, placeOrder (stop and target required), cancel, closeAll, halt (Esc), symbolFor, plus
`validateOrder`. `src/executor/kraken-cursor.js` is the planned in-page cursor on kraken.com: every trading method throws "not built yet";
`halt()` answers. No exchange API, no keys. The engine never imports the executor.

## Tests
`node --test test/*.test.mjs`: 30 tests pass. Parsers on real captured messages (`test/fixtures/live-2026-11-21.json`), normalizer,
thresholds, registry ranking and stable nicknames, price book, scoring and Wilson bound, settings merge, executor interface,
predictPath / zigzag / Fibonacci / model direction, strategy: DST for NY, London, Tokyo, the full FVG-retest-engulfing sequence, fills, decide().

## Needs a key or a plan
Solana at sane bandwidth (Helius/QuickNode key), named entity labels (Arkham/Nansen, paid), BTC exchange cold wallets with owner
attribution (paid), real stock/gold flows with identity (do not exist publicly). See SOURCES.md.

## Not proven
- Solana swap detection ("this wallet sold SOL at this price") is unit-tested on the real message shape but fired 0 times live above $50K
  in the 3-minute window.
- No Bitwise BITB address moved during the run, so the ETF buy/sell path is unit-tested only.
- Wallet hit rates: an hour is far too short. No wallet can be called good or bad yet.
- Bandwidth: XRPL 734 MB and Ethereum 182 MB in 79 minutes; Solana 1.67 GB in 3 minutes. Fine on a server, heavy on a laptop.
- Labels are third-party (xrpscan names, a community Etherscan scrape) except Bitwise, which publishes its own addresses.

## Run it
`node bin/run.mjs 20` (live, writes proof/), `node bin/eval-predict.mjs 30`, `node bin/backtest-first-candle.mjs 180`, `npm test`.
Settings: `settings.json` (assets per venue are checked live at start; thresholds, horizons, Solana cap). State: `state/` (gitignored).
