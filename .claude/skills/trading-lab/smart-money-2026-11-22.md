# Smart-money rules, tested out of sample (2026-11-22)

Asked for the Kraken Prop $5K eval: which rules have an edge after fees, out of sample. Data, method and every number are
from code run on 2026-11-22 in `tools/supercomputer/engine` (scripts in `bin/`, results in `proof/`). Nothing is from memory.

## Bottom line (read this first)

**Nothing beat random out of sample.** Nine rule families (596 variants) on 180 days of 1m data on 11 markets, plus copying
the best Hyperliquid wallets (188 variants). In every family the variant chosen on the first half lost, or made close to zero, on the
second half. No rule is registered for the CHIEF. The honest call is: **no edge, so stand aside or trade tiny.**

**Smart wallets (Alex's top priority): no edge either.** 900 random high-volume Hyperliquid wallets, ranked on first-half
PnL only, fills of the best 150. Copying all 150 with the live bracket lost -0.29R a trade out of sample (t = -10, 25 signals
a day). The 8 wallets the first half picked made +1.49R a copy in the first half and +0.04R after (t = 0.08). Four of those
8 lost money themselves in the second half (-$44K to -$194K) and three stopped trading our coins. Yesterday's smartest
wallet is not tomorrow's. `state/smart-wallets.json` says stand aside and lists them as WATCH ONLY (engine `state/` is
gitignored; the same list is in the committed `proof/smart-wallets-backtest.json`).

Two facts matter more than any rule:
1. **The floor is $71 away at $25 a trade.** Start $4,951, floor $4,880: three straight stops end the eval. Run through
   Alex's live limits (one position, 3 a day, -$75 day stop, $25 fees in), 9 of the 10 picks hit the floor, most in the
   first two weeks of the test half (23 Aug to 6 Sep); the sweep came within $8 of it (low $4,887.55) and ended +$51.
   "Profit every day" is not what any of them did: green days were 17-55% (best: taker imbalance, 46 of 83 days). Simulated: with no edge, P(floor before +$250) is about 77% at ANY size. With a real +0.1R edge it
   is 65% at $25, 43% at $10, 23% at $5. Edge first, then small size; size cannot create an edge.
2. **Fees eat tight stops.** 0.04% a side = 0.08% a round trip. With the live bracket (stop 1.5 x ATR14 of 5m bars, often
   0.15-0.6%) fees cost 0.16-0.36R per trade before the idea earns anything; the reel's 20-25 Nasdaq-point stop
   (~0.09%) pays ~0.8R in fees. A rule needs a stop of 1% or more for fees to drop under 0.1R.

## Data (every API read before parsing)

| Source | What | Checked |
|---|---|---|
| Binance archive `data.binance.vision/data/futures/um/...` | 1m perp klines with taker-buy volume; 5m metrics (OI, top-trader and crowd long/short, taker ratio); funding (monthly); aggTrades | The REST API answers 451 (restricted location) here; the archive answers 200. Metrics rows are NOT sorted. A metrics row stamped T covers [T, T+5m): its taker ratio matched kline taker volume on 1880/2000 rows for that window, 24/2000 for the window before. So rows are used from T+6m (look-ahead trap avoided). |
| Kraken Futures `derivatives/api/v4/historicalfundingrates` | hourly `relativeFundingRate`, all 11 markets, a year back (gold from 5 Aug) | 200, read. |
| Kraken Futures charts `api/charts/v1/{trade,spot}/PF_US100USD/1m` | US100 | `trade` candles start ~1 Sep and are nearly empty (about one traded minute an hour); `spot` (the index) is continuous from ~25 Aug, volume always 0, moves around the clock. US100 tested on `spot`, only 3 months. |
| Hyperliquid `info` | `portfolio` (perpAllTime pnlHistory, ~100 points), `userFillsByTime` (aggregateByTime) | Docs: at most 2000 fills a response, **only the 10,000 most recent fills per wallet**; weights 20 + 1 per 20 fills, 1200/min. HIP-3 fills (xyz:NVDA, xyz:GOLD...) are included. |
| Gold | Binance XAUUSDT | 5m ATR falls from ~0.09% (weekdays) to ~0.012% (weekends); Kraken PF_XAUUSD prints ~1 contract an hour on Saturday vs ~177 on a Friday afternoon. Gold entries follow the CME session (no entries Fri 17:00 to Sun 18:00 New York, nor 17:00-18:00 daily). Without this, gold showed a fake -0.70R at t=-10.7. |

Not available historically: liquidations (Binance `liquidationSnapshot` 404; Hyperliquid has none). Tested by proxy:
OI drop with a price move (the `oi` unwind modes).

## Method (same as the ORB test, `src/strategy/lab.js`)
- 180 days, 2026-05-25 to 2026-11-21; split 2026-08-23. First half picks ONE variant per family (best pooled average net R
  with >= 60 trades); markets kept = those positive in the first half; second half confirms once.
- Fill at the next 1m open; both stop and target touched in a bar = stop; a gapped stop fills at the bar's open; fee 0.04%/side.
- Brackets: "tight" = live bracket (structure stop when the rule has one, else 1.5 x ATR5m; 4 h max hold) and "wide"
  (6 x ATR5m, 24 h hold). Targets 1.5R / 2R / 3R. Every pick ended up "wide" (fees).
- Random baseline: for every real trade a random minute of the same day, random side, same stop %, R and hold; 5-10 seeds.
- Verdict: SURVIVES = out of sample > 0, above random, t >= 2, >= 60 trades. WEAK = > 0 and above random, t < 2.
- A test cuts the data at each signal's fill time and requires the same signal (no look-ahead), for all generators.

## Results (out of sample = second half only)

| Rule | First-half pick | Markets kept | OOS trades (/day) | Win | Avg net R | t | Random R | $ at $25 | Max DD $ | Variants + OOS | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Copy smart Hyperliquid wallets | 8 wallets positive in the first half, entries >= $100K, copy 60 s late, out when they are out (stop 1.5 ATR, 24 h cap) | 11 markets | 90 (1.0) | 14% | +0.037 | 0.08 | -0.335 | +42 | 577 | 5/188 | WEAK (zero) |
| Liquidity sweep (prior day / Asia / London high-low) + reclaim | London, reclaim <= 3 bars, 3R, wide | ETH XRP AVAX LTC SUI | 371 (4.1) | 41% | -0.022 | -0.31 | -0.095 | -187 | 718 | 3/48 | FAILS |
| Fair value gap retest | 5m, displacement 1 ATR, 1h EMA trend, 3R, wide | ETH SOL XRP GOLD ADA LINK LTC | 4671 (52) | 35% | +0.008 | 0.36 | -0.035 | +954 | 6304 | 5/48 | WEAK (zero) |
| Break of structure | 1h, 2-bar swings, swing stop, 3R, wide | BTC SOL GOLD AVAX LINK SUI | 60 (0.7) | 37% | -0.215 | -1.67 | -0.115 | -302 | 466 | 2/48 | FAILS |
| Funding extreme (Kraken hourly) | z >= 2.5, WITH the crowd, 3R, wide | 8 alts | 190 (2.1) | 36% | -0.097 | -1.04 | +0.051 | -449 | 1085 | 9/36 | FAILS |
| OI change vs price (incl. liquidation-cascade proxy) | 4h, z >= 3, OI falling: follow, 3R, wide | 8 markets | 50 (0.6) | 36% | -0.111 | -0.95 | -0.122 | -137 | 139 | 14/144 | FAILS |
| Binance top-trader positioning | 1h change z >= 3, crowd opposite, follow tops, 3R, wide | 10 markets | 584 (6.5) | 36% | -0.095 | -1.84 | +0.026 | -1364 | 1879 | 12/96 | FAILS |
| Taker imbalance (all trades) | 15m, z >= 3, follow, 3R, wide | 7 markets | 1431 (15.9) | 37% | -0.022 | -0.62 | +0.032 | -767 | 2539 | 6/72 | FAILS |
| Large taker prints (aggTrades, >= $250K per taker order) | 5m, z >= 3, FADE, 3R, wide | SOL | 366 (4.1) | 37% | -0.074 | -1.04 | -0.020 | -640 | 834 | 0/96 | FAILS |
| NY 15m range retest 1:2/1:3 (Alex's reel) | 1m break, 1.5 ATR stop, 3R | ETH | 46 (0.5) | 26% | -0.167 | -0.66 | -0.172 | -152 | 328 | 0/8 | FAILS |

Per market, out of sample (the kept markets): sweep ETH -0.08, XRP +0.04, AVAX +0.15, LTC -0.07, SUI -0.14 · FVG ETH -0.01,
SOL +0.05, XRP +0.09, GOLD -0.09, ADA -0.14, LINK +0.11, LTC +0.01 · funding SOL +0.33 (20 tr), XRP +0.23 (23), LTC -0.65 (19)
· top-trader AVAX +0.20, GOLD +0.06, the rest negative · taker AVAX +0.10, LINK +0.05, the rest negative · ORB retest
(1m-atr-3R) BTC +0.02, ETH -0.17, SOL -0.14, US100 -0.54 (18 trades, index only). Small positive cells are what noise
looks like across 11 markets; none repeats across families.

What the numbers say:
- **In-sample strength meant nothing.** FVG had t = 6.2 on 4,891 first-half trades and +0.008R after. Top-trader t = 2.3,
  taker t = 2.4, large prints t = 2.4: all negative after. Picking markets inside the first half is how they looked good.
- **Pooled over all markets, the best first-half variant of every family was negative even in-sample** before the market
  pick (tight bracket); fees took 0.16-0.36R a trade on gross edges of 0.02-0.16R.
- The ORB retest is the worst of all with the reel's own tight stop (wick: -0.45 to -0.60R, t down to -5): the fee is
  most of the stop.
- Following the large takers and the top traders did not work in either direction; fading them did not either.

## Smart wallets, in detail (`bin/fetch-hl-wallets.mjs`, `bin/backtest-smart-wallets.mjs`)
- Pool: 900 wallets drawn at random (fixed seed) from the 7,555 leaderboard wallets with >= $100M lifetime volume. Not
  drawn from the PnL ranking, because that ranking includes the test half. 818 existed before 25 May; 170 were profitable
  in the first half (portfolio pnlHistory cut at the split); fills fetched for the best 150.
- The 10,000-fill cap: 23 of the 150 had no first-half history at all (their 10,000 most recent fills start after the
  split: bots and market makers at 100+ fills a day) and 47 in total are partly cut. Those cannot be copied at 3 trades a
  day anyway.
- Event = a position open or flip on our 11 markets (fills, not trades: `startPosition` 0 to non-zero). 4,259 opens.
- They do not move together much: 619 of 4,259 opens (15%) had a second top-150 wallet open the same side of the same
  market within 60 minutes.
- 188 variants (delay 60/300 s; live bracket 1R/2R/3R or exit when the wallet exits; entry >= $0/$100K/$1M; all 150 /
  first-half winners / their top 10 / FADE the losers; one wallet or two agreeing). 5 of 188 were positive out of sample.
  - Copy all 150, live bracket: first half -0.25R (t = -7.9), second half -0.29R (t = -10.1), 25.6 signals a day.
  - Two wallets agreeing (k = 2), best first-half: +0.37R, then -0.19R (174 trades, 1.9 a day).
  - Fade the wallets whose first-half copies lost: -0.57R after (t = -4.8).
  - The pick: 90 trades in 90 days (1.0 a day), 14% wins, +0.037R; per market BTC -0.68R (31), ETH +0.10R (49), SOL
    +5.2R (5 trades, one big winner). Through the live limits: -$317, floor hit on 28 Aug.
- The only wallet that stayed good: `0x278d09971da58e9eb5b83279c3c2a502266e989a` (first half +$95.8K perp PnL, second half
  +$85.9K realized, 375 fills in 180 days). Copying it out of sample: 43 trades, 0.48 a day, 14% wins, +0.12R, t = 0.17.
  Noise, but it is the one worth watching live for another month before anything else.
- Prices: copies fill on Binance perp 1m bars, not Hyperliquid's own book; fees 0.04%/side as on Kraken.

## How the CHIEF should use this
- No rule from this test is in `src/strategy/registry.js`. `smartMoney.decide`, `orbRetest.decide` and `smartWallets.decide`
  return `stand-aside` with the reason, from `proof/smart-money-choice.json` (`rules: []`), `proof/orb-retest-choice.json`
  and `state/smart-wallets.json` (`variant: null`). If a rerun ever makes one survive, its choice file fills in and the
  same call starts answering `enter`; only then add it to the registry.
- The existing ORB entry (london-60m-far-1.5R-priorDay, t = 0.84) is still the only registered candidate. It is weak too.
- Whale flow and news can stay as a VETO (do not trade against a big move), never as the trigger: no evidence they predict.
- If Alex wants trades anyway: risk $5-10, not $25, until something passes this test. At $25 the eval ends after 3 stops.

## Files
- Bench: `tools/supercomputer/engine/src/strategy/lab.js` (bracket, matched random, account replay with live limits, CME gold hours).
- Rules: `src/strategy/smartMoney.js` (sweep, FVG, BOS, funding, OI, top-trader, taker, large prints + `decide`),
  `src/strategy/orbRetest.js`, `src/strategy/smartWallets.js`.
- Runs: `bin/fetch-binance.mjs`, `bin/fetch-hl-wallets.mjs`, `bin/backtest-smart-money.mjs`, `bin/backtest-orb-retest.mjs`,
  `bin/backtest-smart-wallets.mjs`. Cache in `engine/.cache` (gitignored, ~400 MB).
- Proof: `proof/smart-money-backtest.json`, `proof/orb-retest-backtest.json`, `proof/orb-retest-choice.json`,
  `proof/smart-wallets-backtest.json`, `state/smart-wallets.json`.
- Tests: `test/smart.test.mjs` (bench, no-look-ahead for every generator, gold hours, live decide = backtest).
