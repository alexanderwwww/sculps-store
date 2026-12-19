---
name: edge-lab
description: What the best traders do and what actually survived our backtests on real data with real fees — scalping, candle reading, index day trading, memes, machine-speed edges. Load before adding or changing any trading rule.
---
# edge-lab (23 Nov 2026, Athens)

Alex, 23 Nov: "go on a journey to become smarter … learn from the best and all the tricks all the tactics … on both stable coins
day trading and memes." Five research tracks (majors, candles, index, memes, machine), each followed by a backtest on real data
with real fees. No order was placed by any test.

**Headline: the busy hours (15:00–19:00 and 22:00–01:00 Athens) are the only intraday crypto edge that came out positive after
costs in three separate tests. Maker entries add about +0.03 to +0.05R on top. Everything else (famous papers, candle patterns, ICT,
funding fades, cascade fades) lost after fees on crypto.**

## How every test was run (read before trusting a number)
- Crypto: the 15 busiest Hyperliquid perps (BTC ETH HYPE ZEC SOL XRP NEAR PUMP VVV ACE XMR LIT UNI AAVE SUI). Hyperliquid keeps
  only 5000 bars per interval: 15m = 2 Oct to 23 Nov 2026 (52 days), 1h ≈ 208 days, 5m 17 days, 1m 3.5 days. Longer crypto
  history came from data.binance.vision (Binance prices, checked within 3% of Hyperliquid; ACE dropped).
- Index: Yahoo ES=F / NQ=F 5m, 60 days (about 34–48 New York sessions). Enough to check code, too thin to prove anything.
- Costs: crypto taker 0.11–0.13% round trip (0.045% fee + slippage each side), maker 0.015% per side. ES 0.80 pt, NQ 1.25 pt round trip.
- A stop and target inside the same candle counts as a stop. In-sample (IS) = first 2/3 of time, out-of-sample (OOS) = last 1/3.
- **Survives = positive after costs in BOTH halves with at least 40 trades.** R = stop distance unless noted.
- Scripts (all read-only, public data): `tools/supercomputer/edgetests/majors.py`, `candles.py`, `index.py`, `machine.py`.

## 1) PROVEN (survived OOS after costs)

| Rule | Exact definition | n | win | avg R net | IS / OOS | Market, TF | Script |
|---|---|---|---|---|---|---|---|
| **A. Busy-hours break + retest** | 12h range (48×15m); 15m close beyond the edge; within 8 bars a candle returns to the edge and closes back on the break side → enter at that close. Only if the retest closes 15:00–19:00 or 22:00–01:00 Athens. | 564 / 248 / 276 (three tests) | 51% / 49% / 51% | +0.087 / +0.08 / +0.098 | +0.07/+0.125 · +0.03/+0.12 · +0.061/+0.183 | 15 HL perps, 15m | majors.py, candles.py, machine.py |
| **B. A + maker entry** | Same signal, entry as a post-only (ALO) limit at the best bid (long) / best ask (short), cancel after 90 s or if mid moves 0.10% away; take-profit a resting ALO limit; stop stays a taker trigger. | 258 | 52% | **+0.132** | +0.087 / +0.244 | 15 HL perps, 15m | machine.py |
| **C. Daily Donchian ensemble, long-only** (Zarattini/Pagani/Barbon) | Per coin, N ∈ {10,20,30,60,90,150,250} days: model_N = 1 after a daily close above the prior N-day high, back to 0 on a close below the N-day channel midpoint. Score = mean of the 7. Hold long, sized by Score. A separate daily system, not a filter. | 428 | 31% | +13.1% per position | +18.6% / +7.1% (Sharpe 1.82 / 1.39) | HL daily, 2020–2026 | majors.py |
| **D. Funding carry** | Spot long + same-size perp short (1x) on HL when the 24h average funding ≥ 0.0023%/h (~20% APR) and positive each of the last 24 h; exit when the 24h average < 0.0010%/h for 6 h in a row. ALO on both legs. | 111 | 85% | +1.26% of notional per trade | +1.37% / +0.45% | BTC ETH SOL HYPE best | machine.py |
| **E. Index noise area + VWAP trail** (thin) | RTH only. sigma_t = 14-day mean of \|close_t / open_09:30 − 1\|. Upper = max(open, prior close)·(1+sigma), Lower = min(…)·(1−sigma). Check at :00/:30 from 10:00 NY (17:00 Athens): long above Upper, short below Lower. Trailing stop max(Upper, VWAP) / min(Lower, VWAP). Flat 16:00 NY (23:00 Athens). | 68 | 44% | +19.9 bp | +8.0 / +31.1 bp | ES+NQ 5m, 48 sessions | index.py |
| **F. Index 5m opening-range direction, 10R** (thin) | First 5m bar 09:30–09:35 NY (16:30 Athens): green → long, red → short, doji → none. Enter 09:35 NY open; stop at the bar's other extreme; target 10R; else exit 16:00 NY. With the 24h trend filter: +0.96R (n 50). | 95 | 29% | +0.33R | +0.30 / +0.40 | ES+NQ 5m | index.py |

Notes on the proven list:
- A is not one lucky run: three scripts, three cost models, all positive in both halves. Adding trend + volume to it was mixed:
  positive in both halves in candles.py (+0.06R, n 188), negative in-sample in majors.py (−0.008) and machine.py (−0.042). The
  busy hours carry the edge; trend and volume do not add reliably.
- E and F pass the letter of the rule on 60 days of data. F rests on 3 of 95 trades reaching 10R. Treat both as paper-only until
  a longer history (QQQ/SPY 5m) agrees. Topstep 50K simulation on F: MNQ passed 62% of 60-day runs vs 27% with random direction.
- D earns about 4–6% a year on capital at 1x. On a ~$53 account that is a few dollars a year: parking for idle cash, not income.
  ZEC and PUMP rose 53–58% during holds (a 2x short would be near liquidation): BTC/ETH/SOL/HYPE only.

## 2) PROMISING, NOT PROVEN
- **4h morning/evening star** (bar1 body ≥ 1 ATR, bar2 body ≤ 0.3× bar1, bar3 closes past bar1's mid; after a 10-bar SMA trend; 10-bar
  time exit): n 53, +0.11R, IS +0.10 / OOS +0.15 but only 15 OOS trades. Decides it: 1h data back to 2024 from Binance (≥ 40 OOS trades).
- **4h any 3-bar reversal, bars starting 18:00/22:00 Athens**: n 163, +0.12R, both halves positive. It is a time-of-day effect on two
  bar slots, not a pattern. Decides it: same longer 4h history.
- **Noise area on crypto with trend + volume + busy all on**: n 105, +20.3 bp, both halves (index.py). Filter-mined (one of many
  variants). Decides it: 150+ days of Binance 1m, rerun the exact filter set untouched.
- **VWAP trend on ES/NQ with all three filters**: +7 to +10 bp, both halves, filter-mined. Decides it: fresh 60 days of Yahoo data.
- **Donchian + funding gate as a filter on A**: OOS +0.30R but IS −0.18R. Decides it: the 1h break+retest over 208 days.
- **Funding gate (no new longs at ≥ 90th percentile and ≥ 30%/yr)**: the 24 trades it blocked averaged −0.53R. Too few. Keep as a veto,
  count blocks in the journal.
- **Whale copy (two named directional whales, maker entry)**: n 8, +0.08R. Too few; the wider wallet list loses −0.56R (n 36).
- **Last-30-min crypto, r_rest + volume filter**: +0.22R (n 84), both halves, one of 18 variants. Needs a clean rerun.

## 3) DISPROVEN / HYPE (lost after costs)
- Noise area + VWAP (Zarattini SPY paper) on crypto, 00:00 UTC anchor: −0.025R, Sharpe −3.1, n 8778. 13:30 UTC anchor: −0.061R.
- First half-hour → last half-hour (Shen/Urquhart/Wang; Gao et al.): crypto −0.27R (n 9385), maker fills still −0.15R OOS; ES/NQ −0.30 to −0.47R.
- Exchange-open windows (Tokyo/London/NY, moving with DST) instead of the Athens busy hours: −0.043R vs +0.087R. Keep the Athens hours.
- 14-day slot relative volume (Zarattini "stocks in play") on crypto: −0.05R. Adds nothing.
- Donchian ensemble as a side filter on A: IS −0.18R.
- Fade the last 15m candle: −11.0 bp per trade (n 72,602); gross ≈ 0 bp. No reversal edge on Hyperliquid at all.
- NR7 / inside-bar (Crabel) breakout on 1h: −0.11R (n 1007); as a pre-break filter on A: −0.17R.
- 1h three-bar reversals: −0.08 to −0.11R. Engulfing 1h: −0.11R; 4h: −0.19R. Pin bars: no study, marketing.
- Liquidity sweep standalone (1h): −0.11R (n 1594); with trend + busy + volume −0.20R. Timing only, never a trigger.
- FVG / BOS / CHoCH / order blocks (ICT): no published test; a 6-year grading of 13 famous strategies: 0 of 13 passed. In-house negative.
- ICT Silver Bullet / killzones: 25,000-variant test summary says 1.7% survive; GBB script on 15 years says not profitable. Marketing.
- Small gap fade ES/NQ: −0.38R (n 12). CRT 9:45 on crypto: −0.22R (1,267 trades, crt-945).
- Funding filter at fixed 0.0100%/h: fired once in 52 days. Re-fit per coin: OOS −0.10R.
- Quarter-hour opening imbalance (arXiv 2607.09426): no improvement; alone −8.1 bp before costs over 13,805 boundaries.
- Liquidation-cascade fade: −0.36R (HL 17 days, n 974), −0.20R (Binance 180 days, n 14,388). "Liquidation heatmap magnets": no study; a paid product.
- Binance → Hyperliquid lead-lag (600–800 ms): out of reach at 1–2 s browser latency. Listing/news pops: gone in seconds.
- Maker entry at the retest level (not best bid/ask): 15% fills and the fills are the losers (−0.20R).

**What the machine's speed is really for:** not prediction (sub-minute edges are smaller than the 0.09–0.13% fee). It is for
post-only maker orders re-posted without emotion, instant stops, and 24/7 discipline on rules that last hours.

## 4) MEMES (research only, NOTHING here is backtested)
No meme test ran in this lab. meme-scalp's own backtest still says no entry rule clearly beats the ~5% round trip; the items below
cut rug losses, they do not prove profit. Base rate: about 6% of Solana meme traders profitable over 90 days; the proven winners are
mostly creators and snipers with an inventory edge we do not have.

| Current gate (memetrade.py / meme-scalp) | Research says | Change (UNTESTED) |
|---|---|---|
| age ≥ 20 min | Median Solana rug pays out at 32–35 min (P75 1.2 h, SolRugDetector, 100,063 tokens). 60% of migrated pump.fun tokens fall below 0.2× the migration price inside 20 min (MemeTrans, 41,470 tokens). | Age = minutes since migration ≥ 20 AND lowest price in minutes 0–20 ≥ 0.7× migration price; prefer 60–240 min. Reject if it went below 0.3×. |
| top 10 ≤ 30% (per address) | Bundles hide ~36.5% of supply at migration; per-address stats understate it. | Keep as pre-screen. Add GMGN Bundle ≤ 10%, first-20 buyers ≤ 15%, dev + dev-funded wallets ≤ 5%. |
| (missing) | Freeze authority, liquidity pulls and honeypots are the three Solana rug types. | Reject if freeze or mint authority not null, LP not burned / not the canonical pump.fun pool, or a Jupiter sell quote for 100% fails or loses > 3% beyond the buy impact. |
| (missing) | Wash and bot volume pull in the crowd that pays the creator. | Reject on 5m volume ≥ 5× previous with \|price\| < 5%, avg buy > 2× median buy, or bonding sale < 1 min / < 100 holders at migration. |
| holders ≥ 300, liq ≥ $25K | Fine as pre-screens. | Keep. |
| Symbiote wakes from mc ≥ $15K | Winners pick small, early, unpopular coins but past the rug window. | Trade band mc $50K–$1.5M (our own choice, untested); never > 10× migration mc. |
| exits: +20%, trail 10% after +8%, sellers 1.3:1 from +6%, holders −3%, −12%, 12 min | Profitable snipers exit in under 1–5 min in 1–2 swaps; the largest cheap holder starts the dump. | Sell 50% at +20%, trail the rest 10% from its best. 12-min time stop only if +10% not reached. New: exit all when the dev, a dev-funded wallet or a top-10 cluster sells ≥ 25% in a minute. |
| any hour | pump.fun activity is concentrated 14:00–23:00 UTC. | New entries only 16:00–01:00 Athens (winter). |
| (KOL copy) | 457 KOL wallets: 42% average win rate; only 26% of leaderboard gains came from ordinary trading. | Never copy. At most a +1 ranking input. |

To decide any of these: GeckoTerminal 1m candles for PumpSwap pools + Solana RPC for authorities and holders, replayed through
memetrade's exits with the 5% cost. Until then, change the gate only when Alex says so.

## From the GitHub library (23 Nov)
Source: `tools/supercomputer/library/` (agiprolabs 68 skills, tradermonty 94, dreamineering meme-times 9), read as data only. Most of
it is equity screeners (CANSLIM, VCP, dividends, PEAD, COT), options, tax and API wrappers: skipped. What was mechanical and new was
tested in `tools/supercomputer/edgetests/library_ideas.py` (same method as above: 15 busiest HL perps read live, cost 0.11% RT,
ES/NQ max(tick cost, 1.2 bp), first 2/3 vs last 1/3, survive = both halves > 0 with ≥ 40 trades; "pos" = markets with a positive average).

**Proven (by the letter, daily swing, not intraday)**
| Rule | Exact definition | n | win | net | IS / OOS | pos | Source |
|---|---|---|---|---|---|---|---|
| **G. Momentum burst long + quality** (Stockbee) | Daily bar: close ≥ 1.04× prior close, volume > prior day's, close in the top 30% of the day's range, prior 3 days' move < +10%, no −4% day in the 5 days before, prior day's range < 20-day mean range. Enter next daily open (02:00/03:00 Athens), stop = trigger-day low, exit at the close of day 5 (day 3: +0.18R). | 280 | 47% | **+0.275R** (+230 bp) | +0.057 / +0.506 | 9/14 | tradermonty `skills/stockbee-momentum-burst-screener/SKILL.md` + `references/` |
- Control (buy EVERY day, same stop, hold 5d) = +0.046R (IS +0.009 / OOS +0.118): the burst adds about +0.23R over plain long drift.
  The plain burst without the quality filters: +0.115R (n 1398, IS +0.07 / OOS +0.156), barely above the control OOS.
- Caveats: trades overlap (a coin can fire on consecutive days), HL daily history is mostly 2023–2026 bull-leaning, IS is only +0.057.
  The SHORT mirror (−4% breakdown) loses: −0.006 to −0.094R. Long only. Paper it beside rule C before any money.

**Promising, not proven**
- **Rule A + ATR filter (agiprolabs `skills/regime-detection/SKILL.md`)**: skip A when ATR(14) on 15m sits above the 75th percentile of its last
  100 bars. A baseline here +0.112R (n 276, IS +0.076 / OOS +0.195). ATR pct > 75: −0.028R (n 143). ATR pct 25–75: **+0.214R** (n 109,
  IS +0.212 / OOS +0.217). One of six variants, 109 trades: log the ATR percentile in hl-journal and veto > 75 only after 40 live/paper signals agree.
- ADX gate on A: no help (ADX ≥ 25 +0.116R, ADX < 20 +0.131R, both ≈ baseline). Do not add.

**Disproven / not usable**
- **Z-score mean reversion** (agiprolabs `skills/mean-reversion/SKILL.md`: rolling W closes, |z| ≥ 2 fade, exit z crosses 0, stop |z| ≥ 3,
  max hold 1.5W): every base version loses on HL: 1h W20 −21.8 bp (n 3092), 1h W48 −17.2 bp, 15m W20 −14.7 bp, 15m W48 −10.7 bp. With the
  ADX < 20 "range" gate it gets WORSE (1h W20 −27.6 bp, 15m W20 −20.9 bp). Three of 20 variants pass on bp (1h W48 +busy +26 bp, 15m W48
  +ADX>25 +16 bp, 15m W20 +ADX>25 +2.6 bp) but all three are NEGATIVE in R (−0.07, −0.02, −0.20R): with fixed risk per trade they lose. Mined, 7–9/15 coins. Drop.
- **Z-score mean reversion on ES/NQ 5m** (10:00–15:50 NY entries, flat at the close): −2.0 bp (W20, n 265), −4.5 bp (W48); ADX<20 gate
  OOS −4.6 bp. Drop.
- **Chandelier exit / 25-25-25-25 ladder on rule A** (agiprolabs `skills/exit-strategies/SKILL.md`: trail = extreme since entry − 2.5×ATR(22);
  ladder 25% at 2R → stop to entry, 25% at 3R, 25% at 5R, last 25% on the chandelier): +0.030R and +0.044R vs the existing exit +0.112R
  (same 276 trades). Keep A's existing stop / range target / 48 bars.

**Meme-gate ideas (UNTESTED, compared with memetrade.py / meme-scalp)**
| Idea | Exact number | Source | vs our gate |
|---|---|---|---|
| Fee floor | pump.fun curve and PumpSwap each charge 1% per side → ~2% round trip before slippage, priority and tax. Graduation at 85 SOL real reserves; ~1.4% of tokens graduate. | agiprolabs `skills/pumpfun-mechanics/SKILL.md` | Confirms meme-scalp's ~5% cost; nothing to change. |
| Sybil holders | Unique-funder ratio (distinct SOL funders / holders) < 0.4 = bad, > 0.8 = good; ≥ 3 holders funded by one wallet = a cluster, cluster > 20 = bad; wallets buying in the first 3 slots / holders > 0.3 = bad; bundled supply > 20% = bad (< 5% good). | agiprolabs `skills/sybil-detection/SKILL.md` | NEW. Ours counts holders ≥ 300 but not who funded them; overlaps edge-lab §4's bundle ≤ 10%. Needs Helius/RPC funding traces. |
| Early holders | First buyers still holding > 20% of supply = HIGH risk (10–20% moderate); creator > 10% flagged; Gini > 0.95 extreme. | agiprolabs `skills/token-holder-analysis/SKILL.md` | Partly covered (dev ≤ 5%, top 10 ≤ 30%). "Early still holding ≤ 10%" is new. |
| Volume-decay exit | Exit when 1m buy volume < 0.3× the 5m average per minute. | agiprolabs `skills/exit-strategies/SKILL.md` (PumpFun section) | NEW. Ours exits on sellers 1.3:1 or holders −3%; this is a cheaper, faster read. |
| Time-decay exit | No 2× within 5 min or no 3× within 10 min → out (sniper style, on the bonding curve). | same | Does NOT fit us: we enter post-migration on a retest, targets +20%. Skip. |
| Wash flags | unique wallets / trades < 0.3, or daily volume / pool TVL > 10 → wash. | agiprolabs `skills/market-microstructure/SKILL.md` | NEW numbers for edge-lab §4's wash rule. |
| Execution sanity | Two price sources agree within 5%, quote ≤ 30–60 s old, order ≤ 5% of pool liquidity. | dreamineering `meme-executor/SKILL.md` | NEW. At 0.16 SOL vs ≥ $10K liquidity the size rule always passes; the two-source check is the useful part. |
Nothing in the dreamineering meme-trader/risk files is mechanical beyond example numbers (SL −24%, TP +55%) with no test behind them: ignored.

## 5) WIRING (describe only; nobody has edited these files for this)
**tools/supercomputer/hlauto.py**
1. Rule A as the gate. Today `sure = agree and trend and push and busy`. The tests say `busy` carries the edge and
   `trend`/`push` do not add reliably (majors IS −0.008R with them). Change to `sure = agree and busy`, keep logging trend/push/fib
   in the journal so the live grades keep testing them.
2. Rule B, maker entry. hltrade.py clicks the "Market" tab in the Hyperliquid page (line 29). Give it a limit mode: the
   "Limit" tab with the Post Only (ALO) time-in-force, price = the best bid
   (long) / ask (short) from `l2Book`, re-post up to 3 times on reject, cancel after 90 s or if mid moves 0.10% away; never chase with
   a market order. Take-profit as a resting ALO limit; the stop stays a trigger-market order. Log filled vs missed signals in
   hl-journal.jsonl so adverse selection is measured live. Do not place the entry at the retest level (that variant lost).
3. Funding veto (promising, not proven): once an hour read `fundingHistory`; skip new longs when the coin's 24h average sits at
   ≥ its 90th percentile of 90 days AND ≥ 30%/yr. Log every block.
- Separate new scripts, not inside hlauto: Rule C as a daily job (once a day after the 02:00/03:00 Athens daily close: compute the 7
  Donchian models per coin, hold long sized by Score, flat at Score 0). Rule D as a carry job on BTC/ETH/SOL/HYPE with idle cash.

**tools/supercomputer/nq15.py** (paper on TradingView)
- Its 4h-range break+retest and sweep rules were not tested here; the sweep on crypto lost. Add the two thin index rules as paper
  signals alongside, logged to crt-945/nq-paper.log: Rule F at 16:35 Athens (first 5m bar direction, stop at its other extreme,
  target 10R, flat 23:00 Athens; needs 5m bars, nq15 uses 15m) and Rule E checked at :00/:30 from 17:00 Athens. Convert with
  ZoneInfo("America/New_York") per date, never a fixed +7 h (the gap is 6 h in DST change weeks).

**tools/supercomputer/memeauto.py / memetrade.py**: no proven meme rule. Section 4 changes go into memetrade.py's gate (age since
migration + 0.7× hold, bundle/first-20, authorities, Jupiter sell quote) only on Alex's word, and are marked untested in the log.

## Rerun
`python3 tools/supercomputer/edgetests/majors.py [--rules 1,1x,2,3,4,5,7]` · `candles.py` · `index.py` · `machine.py [--only 1,2,3,4,5,6]` ·
`library_ideas.py [--only 1,2,4,5]` (2 runs both the A regime gate and the A exits).
Rerun monthly: the 15m window is only 52 days, and every "thin" verdict above changes with more data.

## The bigger-trend rule (24 Nov 2026, after the WLD long against the daily downtrend)
Test: tools/supercomputer/edgetests/mtf_trend.py. Hyperliquid top-25 perps, 15m break + retest in the busy hours, 3 weeks, fees in, graded on whether target or stop came first.
| version | trades | win | avg R | first 2/3 | last 1/3 |
|---|---|---|---|---|---|
| busy hours, no trend check | 214 | 49% | +0.05 | +0.06 | +0.02 |
| **busy + 4h AND daily close on our side of their 20-bar average** | **105** | **61%** | **+0.32** | **+0.31** | **+0.34** |
| busy + against the 4h or daily (the WLD trade) | 109 | 37% | -0.21 | -0.10 | -0.42 |
| busy + 4h/daily + BTC daily with us | 103 | 60% | +0.31 | +0.31 | +0.30 |
PROVEN: trading with the 4h and daily trend is the biggest single improvement found so far, six times the edge. Trading against it loses. This is now required in every bot (krakenscan.py enforces it), and in any Hyperliquid bot if Alex ever turns one back on.

## 5-minute scalper (tvscalp.py, 24 Nov 2026, Alex: "constantly scalp BTC, ETH, Nasdaq, gold, silver until you learn")
Backtest (`python3 tools/supercomputer/tvscalp.py --backtest`; 5m break+retest of the 4h range, 2R target, fees in, about 2 weeks for crypto and about 7 days for metals):
| market | with 1h+4h trend | against |
|---|---|---|
| BTC | n 73, 56% win, +0.18R (halves +0.49 / -0.41) | n 61, 23%, -0.66R |
| ETH | n 49, 49%, +0.02R | n 50, 26%, -0.55R |
| Gold | n 67, 49%, +0.09R (halves +0.50 / -0.69) | n 48, -0.05R |
| Silver | n 36, 39%, -0.13R | n 58, -0.27R |
Verdict: going against the trend loses everywhere. Going with the trend is slightly positive in total (+0.07R over 225 trades) but not stable between the two halves, so it is NOT proven. It runs on TradingView PAPER only as training, every signal journaled in trading-why/scalp-journal.jsonl and graded. Silver is the weakest. Nasdaq runs in nq15.py on 15m.

## API scalper test (hlscalp, 24 Nov 2026: 24 months Binance 1m BTC/ETH/SOL, maker entries, Hyperliquid and Kraken real fees)
Seven families (break+retest, VWAP+EMA9, NY opening-range retest, Zarattini 5m ORB direction, liquidity sweep, VWAP resting bid, whale
VWAP fade) x ~67 variants, chosen on the first 2/3, judged on the last 1/3. Only **orb5_dir (16:30 Athens 5m candle direction, stop at
its other end, 10R or out 18:30, with the 1h+4h trend)** stayed positive: Hyperliquid n 264, 27% win, +0.22R (IS +0.29 / OOS +0.085);
Kraken +0.19R (+0.26 / +0.05). Thin, not a retest. Break+retest 5m/15m with maker entries: -0.02 to -0.09R in both halves. Metals:
all negative. MNQ 60 days: too thin. Full table and files: .claude/skills/hlscalp/SKILL.md.

## Council verdict, 24 Nov 2026 (quant, pro scalper, risk; all on 2 years of data with real fees)
- The 15m break + retest (reborn's live rule) LOSES over 2 years: 655 trades, 41% win, -0.165R. Its +0.32R on the last 52 days is the BTC slide (211 of 237 trades were shorts).
- Every 5m/15m crypto scalp family loses after fees (-0.06 to -0.26R). tvevery (every-candle) graded -1.21R on 11 signals: paper-only for good.
- The only survivor: 5m opening-range direction at 16:30 Athens, 1h+4h trend filter, 10R target or out at 18:30: +0.22R HL / +0.19R Kraken over 264 trades, last third only +0.085 / +0.05 (thin; carried by BTC).
- The daily trend itself is the edge: side = daily close vs 20-day average, flip on cross (~0.8/week): BTC +60%, ETH +56%, SOL +41% over 2 years, unlevered, after fees, both halves. 4h version loses.
- Crypto night 22:00-01:00 beats day 15:00-19:00 (2y: -0.03R vs -0.21R; 52d: +0.32R vs +0.01R): the size split in schedule.py is the wrong way round. Pending Alex.
- MNQ is 5-10x cheaper to scalp than crypto. The $150/trade cap refuses every 4h-range Nasdaq stop (95-200 pts); use the first-5m-bar rule (stop 20-40 pts).
- Sizing: Kraken max ~$25-27/trade (room/5), Hyperliquid 1-1.5% until a rule proves live (Kelly for orb5 ~2.3%, half-Kelly 1.2%).
- Whale veto (>=$1M against) saved +1.3R on 4 blocked longs: keep. Maker entries everywhere.

## Supercomputer X re-tests, 24 Nov 2026 (x/backtest_daily.py, x/learn.py, x/xscalper*.py)
- Daily trend WITH funding (HL hourly) and 1-2x leverage, Oct 2024-Nov 2026: pure 1x BTC +45% / ETH +11% / SOL -6%, first half negative
  on all three, 2025 negative on all three; 2x: ETH -38%, SOL -56%. The council's "+60% both halves" does not hold once funding is paid.
  The X version (15m pullback maker entry, 1.5% risk, 2 ATR stop, 3R): BTC +19% (halves -2.4/+21.7), ETH +16% (+1.3/+14.6), SOL +12% (+0.3/+11.3).
- Learn loop first pass (31 ideas, cursor fills, fees + funding, both halves): 14 paper (incl. donchian n20 on all three, trend_ma ETH n50,
  trend_ma+funding cap ETH/SOL, funding_fade BTC 0.3), 16 rejected (all cascade fade/follow, most ma variants), 1 collecting (whale agreement).
- X Scalper (Kalman + Supertrend flips): loses on BTC/ETH/SOL 5/15/30m over 2 years and on memes after the 5% round trip. A view only.

## 24/7 dip scalp with leverage (hlscalp/dipscalp.py, 24 Nov 2026)
Valid dip in the 1h+4h trend, momentum resuming, target >= 3x round trip, 1m and 5m, 1-2R, 24/7, maker in: all 12 variants lose
(-0.16 to -0.46R). Best on IS: dip-pull 5m 1R, IS -0.158R / OOS -0.203R. Live by Alex's order as `hl_scalp`, not because it tested well.

## The YouTube chart canon (hlscalp/chartcanon.py, 28 Nov 2026; full table: chart-canon-2026-11-28.md)
Eight families not tested before (VWAP reclaim/rejection, FVG retest, BOS/CHoCH, previous-day high/low sweep, Asian range breakout,
RSI divergence, Bollinger squeeze, volume-spike continuation) x 5m/15m/1h/4h x 1.5/2/3R x maker/taker x 24/7 or Alex's windows,
24 months Binance 1m BTC/ETH/SOL, HL fees (0.015/0.045% + 0.02% slip), SL+TP always on, trend + not-late checks, chosen on the first 2/3.
- **Every 5m and 15m version of every family loses** (-0.06 to -0.34R OOS). RSI divergence and PDH/PDL sweeps barely fire with the trend.
- Only survivor by the letter (OOS n >= 40): **VWAP reclaim/rejection 4h, 4h+daily trend**: 24/7 3R maker n 289, +0.147R, IS +0.216 / OOS +0.013
  (0.37/day); Alex windows 3R taker n 224, +0.069R, OOS +0.022 (0.29/day). Break-even OOS. Compounded at 1.5% risk, 3x cap, -6% day floor:
  last third -1.4% / +0.4%, monthly -11% to +16%, max drawdown 21-24%.
- Positive both halves, too few OOS trades (21-36), paper only: 1h FVG, 1h volume spike, 1h BOS, 1h Bollinger squeeze in Alex's windows.
- Cooldown after a stop (1h / 4h / rest of session): -0.12 to +0.05R, turns no loser into a winner. Not an edge.
- The pro scalper's S1 orb-maker / S2 EMA20 pullback / S3 range break-retest (prorules.py, his sizing and session rules): all lose in
  both halves: S1 -0.24R (n 463), S2 -0.12R (n 1084), S3 -0.15R (n 135). The maker midpoint entry turns orb5_dir's +0.22R into -0.24R.
- Alex's "$1 every 5 minutes at full leverage" (dip-pull entry, TP = +$1 net, stop 1R/2R or liquidation only, $100/$1,000, max and 10x):
  all 72 variants lose on average per trade; no-stop wins 94-99% and is liquidated within 0.4-15 days median; no stopped variant ever doubled.

## Bear-regime SHORT-ONLY scalps (hlscalp/bearshorts.py, 28 Nov 2026; full: bear-shorts-2026-11-28.md)
Alex's idea tested exactly: short only, only while BTC is in a bear regime (5 definitions: daily < SMA20; < SMA50 with SMA20 < SMA50;
daily lower highs/lows; + 4h < EMA50; + below the weekly open), 6 short setups x 1m/5m/15m/1h x 7 exits x maker/taker x 24/7 or his
windows, BTC/ETH/SOL 24 months, HL fees, IS = first 2/3 of each regime's bear days, OOS = last 1/3.
- **The regime filter is real**: short-only with no regime passes both halves in 0-10 of ~450 variants; inside a bear regime in his
  windows, 24-52 of ~400 do. 1m and 5m shorts still lose in every regime (fees). 10:00 Athens session shorts lose.
- **R1 survives**: 15m breakdown + retest short, wide stop (range low + half range), post-only, 3R, out after 6h, Alex windows,
  BTC < SMA20 and < weekly open: n 190, 46% win, +0.28R, IS +0.27 / OOS +0.29 (71), 0.37/day; positive in all 5 regimes, every
  target 1-3R, all three coins; 24/7 it is ~0R. Same rule without the regime +0.11R.
- **R2 survives**: 16:30 New York open, first 1m close under the 16:30 5m candle's low within 60 min -> short, stop above that candle,
  out after 2h, only while BTC < SMA50 and SMA20 < SMA50: n 155, +0.38R, IS +0.36 / OOS +0.43 (46), every bear leg positive.
  Without the regime +0.00R: the regime is the edge.
- Money at 1.5% risk (5x/10x caps change nothing at ~1% stops): R1 OOS 1.23x, max DD 4.9%, ~$1.06/day on $1,000, $0.04 on $40;
  R2 ~$1.08/day on $1,000. Fixed 10x notional: R1 $4.41/day on $1,000 with a 33% OOS drawdown, R2 $5.32 with 46%.
- 28 Nov live: BTC 59.2K, regimes a/b/d/e ON, c OFF; whales short $24.9M vs long $11.7M. Paper until Alex says (HL hold = true).
