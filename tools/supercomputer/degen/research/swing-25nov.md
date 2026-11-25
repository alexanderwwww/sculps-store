# Swing on established Solana memes, 25 Nov 2026: nothing passes. The market fell, and long-only setups fell with it

**Verdict:** no rule reached ≥60% wins with positive net and ≥30 trades on the test weeks. Picking the rule *on the test
weeks themselves* (hindsight) also finds none. No paper runner was started. `swing_paper.py` stays a draft with no
`swing_pick.json`.

## Data (GeckoTerminal public API, read from live responses)
- OHLCV rows are `[ts, open, high, low, close, volume_usd]`, newest first, in USD. `token=<mint>` prices the meme side.
  The public API serves only the **last 180 days**, at about 30 calls/min (429s are returned both as HTTP 429 and as a 200 body with `status`).
- 34 established memes: one deep pool each, pool at least 21 days old, fdv $1M-$3B. Found by `/search/pools`. The top-volume list is all
  fresh pump.fun pools, plus SOL and stablecoins. The DOGE, SHIB and PEPE pools on Solana are wrapped clones and were left out. The USELESS and ANSEM
  pools returned only 134 bars. Pools with real trades in <60% of 5m slots were also dropped (BONK, FARTBOY, GOAT, JELLYJELLY), because fills on them would be invented.
  That leaves **28 tokens**. BTC comes from cbBTC/USDC on Orca.
- 5m candles from 29 Sep to 25 Nov (8 weeks). 15m and 1h are built from them. Cache: `/home/user/degen-rec/swing/` (23 MB, gzip).
- **Split:** train runs 29 Sep to 4 Nov 15:00 Athens (5 weeks). Train trades must also close before the cut. Test runs from 4 Nov to 25 Nov (3 weeks).

## Method (`swing_bt.py`, `swing_study.py`)
- Entry at the next 5m open after the signal bar closes (far slower than the 9 s lag). TP, SL and time exits are checked on 5m bars.
  When a bar touches both, the SL counts first. A gap through a level fills at the bar's open. One position per token at a time. 0.5 SOL per trade.
  The vectorised grid matches the plain loop trade for trade.
- Systems: pullback to EMA20 in an uptrend (20>50 or 50>200), 24h-high breakout with volume ×1.5/2/3/5, VWAP(24h) reclaim
  (with and without trend), RSI(14) crossing back above 30 (with and without a 50>200 trend), and a dip buy (8/12/20% under the 4h high).
  Each runs on 5m, 15m and 1h; with and without the 15:00-19:00 Athens window; with and without a BTC 1h EMA20>50 filter.
  Exits: TP 3/5/8/12/20%, SL 3/5/8/12/20%, hold 1/4/12/24 h. Costs are 1.5% and 3% per round trip. In total, 35,392 configs.

## Results
| | train (5 wk) | test (3 wk) |
|---|---|---|
| Median token move | **-26%** | **-25%** |
| BTC | -6% | **-26%** |

Best train config per system at a 1.5% cost (train → test, 0.5 SOL per trade):

| system | config | train n / win / avg / net | test n / win / avg / net / maxDD |
|---|---|---|---|
| EMA pullback | 50>200, 1h, window+BTC, TP8 SL20 12h | 32 / 28% / -0.7% / -0.11 | 16 / 13% / -3.8% / -0.30 / 0.30 |
| 24h breakout | vol×5, 1h, BTC, TP20 SL20 12h | 33 / 33% / 0.0% / +0.00 | 12 / 17% / -4.5% / -0.27 / 0.28 |
| VWAP reclaim | trend, 1h, window+BTC, TP20 SL12 4h | 30 / 37% / -1.0% / -0.16 | 13 / 15% / -3.1% / -0.20 / 0.20 |
| RSI<30 bounce | 15m, window+BTC, TP20 SL12 4h | 59 / 25% / -0.8% / -0.25 | 23 / 13% / -4.2% / -0.48 / 0.48 |
| **dip 20%** (the only positive train) | 15m, TP20 SL20 12h | 43 / 65% / +5.2% / **+1.13** | **18 / 44% / +1.4% / +0.13** / 0.17 |

- The dip pick was declared in advance as the highest train net among rules that pass on train. On test it made **44% wins on 18 trades**: a fail on both
  win % and count. At a 3% cost it is -0.01 SOL. **RETARDIO dominates the train result: +0.97 of +1.13 SOL.**
  RETARDIO is a $1M-fdv pool that ran +819% in the train weeks and fell 45% in the test weeks. PIPPIN (+0.19) carries its test net.
- 84 configs pass on train (all of them dip-20%, most leaning on RETARDIO). On test, 0 of them pass, and 17 of them are net positive.
- A high win % comes only from a tiny TP behind a wide SL (TP3/SL20: 90% wins), and it is net negative after costs.

## Why, and what this means
Both halves were a falling market: BTC -26% and memes -25% in the test weeks. Every long-only setup here buys strength or
buys a dip, and in a market that falls every week, both lose. Cost is not the problem: 1.5% against 20% swings. Direction is.
The low-lag, low-cost premise holds. What fails is long-only in this regime.

Next tests, if wanted:
1. The same grid mirrored to **short**, on memes with Hyperliquid perps (WIF, POPCAT, FARTCOIN, PENGU, TRUMP, MOODENG, kBONK…).
2. Re-run `swing_study.py` once BTC's 1h trend has turned up for 2+ weeks. The cache resumes, and the public API keeps 180 days.

Re-run: `python3 swing_discover.py; python3 swing_fetch.py 8; python3 swing_study.py` (about 1 h of API time, rate-limited).
