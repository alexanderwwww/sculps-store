# Meme perp shorts on Hyperliquid, 25 Nov 2026: one rule passes out of sample, and it only works while memes fall

**Verdict:** **SHORT the failed 24 h breakout** passes. The trigger is a completed 1h bar that pokes above the previous 24 h high and closes back under it.
Entry is the next 15m open, with TP 8%, SL 8% and a 24 h time exit.
- **Test** (4 Nov 15:00 to 25 Nov, Athens): **109 trades, 67% wins, +1.81% avg net, +$198 per $100 a trade, max DD $81.**
- **Train:** 187 trades, 66% wins, +1.66% avg net, +$311.

The rule was picked in advance as the highest train net among the train passers. The test was read once.
**The regime check fails:** in the rising 2-week blocks since May, the same rule won 49% and lost $326. Paper runner only: `perp_paper.py`.

## Data (Hyperliquid public `info` API; fields read from a live response)
- The candle fields are `{t,T,s,i,o,c,h,l,v,n}`, with prices as strings. Funding rows are `{coin,fundingRate,premium,time}`, one per hour.
- The API serves only the **last 5000 bars per interval**: 5m covers 17 days (not used), 15m covers 4 Oct to 25 Nov, and 1h covers 1 May to 25 Nov.
- **Coins (20):** kPEPE, kSHIB, kBONK, WIF, kFLOKI, BOME, POPCAT, TURBO, BRETT, kNEIRO, GOAT, MOODENG, PNUT, PENGU, FARTCOIN, SPX, MELANIA, USELESS, PEOPLE and MEME. BTC and ETH are filters only.
  DOGE and TRUMP are left out on purpose.
- **Cache:** `/home/user/degen-rec/perps/` (4 MB gzip). **Cost:** the taker fee is 0.045% a side (live `userFees` → `feeSchedule.cross`), plus 0.05% slippage a side, so **0.19% a round trip**.
  Funding is summed over each hold: a short receives a positive rate. Doubling the cost leaves the pick at +$177 on test.

## Method (`perp_bt.py`, `perp_study.py`, `perp_report.py`)
- Signals are read at the bar close. Entry is at the next 15m open, and exits are checked on 15m bars. If a bar touches both levels, SL counts first. A gap fills at the bar open.
  One position per coin. The numba sim matches a plain Python loop exactly.
- **Signals, both directions (longs mirrored):**
  - rally rejected at EMA20 under EMA50, with and without 1h lower highs
  - failed 24 h breakout
  - RSI(14) crossing back under 70, and RSI ≥ 75
  - 1h pump ≥ 3/5/8%
  - funding ≥ 0.003% or 0.006% an hour
- **Variants:** every signal runs on 15m and 1h bars. Filters in all 8 combinations: trend (1h EMA50 and 4h EMA20), BTC 1h EMA20<EMA50, and 15:00-19:00 Athens.
  Exits: TP 1/2/3/5/8%, SL 1/2/3/5/8%, hold 1/4/12/24 h. In total, **25,900 configs**.
- **Split:** train signals run from 6 Oct to 4 Nov 15:00 Athens, and train trades must close before the cut. Test runs from 4 Nov 15:00 Athens to 25 Nov (3 weeks).
  Both halves were falling markets: BTC was -4%, -5%, -18% and -8% by 2-week block.

## Results
| | train | test |
|---|---|---|
| **SHORT pick**: 1h failed breakout, no filter, TP8 SL8 24h | 187 / 66% / +1.66% / +$311 / DD $82 | **109 / 67% / +1.81% / +$198 / DD $81** |
| same + BTC-down filter | 99 / 66% / +1.05% / +$104 | 93 / 70% / +2.32% / +$216 / DD $39 |
| same + 15:00-19:00 Athens | 58 / 76% / +2.55% / +$148 | 66 / 73% / +2.78% / +$184 / DD $25 |
| same + trend filter (fewer trades, worse) | 23 / 57% / +0.77% | 26 / 46% / +0.37% |
| LONG pick: 1h RSI ≥ 75 chase, TP8 SL8 24h | 125 / 74% / +2.06% / +$257 | **94 / 56% / -0.34% / -$32: fails** |

Rows are trades / win % / avg net per trade / $ on $100 notional per trade / max drawdown.
- **Shorts:** 887 of 13,400 configs pass on train. On test, 771 of those pass too, and 809 are net positive. The short side is broad: most fades of a pump made money, because memes kept falling.
- **Longs:** 475 pass on train. On test, 147 pass, and the declared long pick fails.
- **Per coin, test:** 16 of 20 coins are net positive. MOODENG (-$7), SPX (-$4) and MELANIA (-$3) lose, and kFLOKI is flat.
  The best are kPEPE (+$28), PENGU (+$24) and BRETT (+$22). No single coin carries the result: the top coin is 14% of the net.
- **Clustering:** the 109 test trades fall on only **16 days**, and up to **14 shorts are open at once**. It behaves like one bet on "memes dump after a squeeze", not like 109 independent bets.

## Regime check (same rule on 1h bars, 3 May to 25 Nov, 2-week blocks tagged by BTC)
| blocks | trades | win | net |
|---|---|---|---|
| rising (BTC > +2%) | 524 | **49%** | **-$326** |
| flat | 424 | 54% | +$38 |
| falling (BTC < -2%) | 625 | 60% | +$623 |

- The worst block was **9 Aug, BTC +19%: 147 trades, 39% wins, -$358, DD $521.**
- With the BTC-down filter, the rising blocks lose $77 instead of $326, and 9 Aug turns +$23. The flat blocks still lose $75.
- **The rule is a falling-market rule.** It must not run on its own once BTC's trend turns up.

## Paper runner: `tools/supercomputer/degen/perp_paper.py` (paper only, no orders, no browser driving)
- **Each poll (every 5 min):** it pulls 15m candles per coin plus BTC 1h, about 21 public calls 1 s apart. It closes on TP, SL or 24 h with the backtest fill rules, then opens on a new signal.
  Paper size is $100 notional. Each open logs `btc_ok`, so the BTC-filtered version can be read from the same journal.
- **Files:** the journal is `/home/user/degen-rec/perp-paper.jsonl`, and the state is `perp-paper-state.json`. Every open and close sends a toast. To stop it: `touch /tmp/perp-paper-off`.
- **Proof:**
  - A replay of the test weeks through the runner's own `poll()` (mocked clock and API, cached data) reproduced all 109 backtest trades to the cent.
    It also took 3 more trades that the backtest had blocked with a train position still open: 112 trades, 68% wins, +$215.
  - One live poll ran at 18:13 Athens: no signal, `btc_ok` true. The runner is not left running.
- **Not for real money:** it fails reborn check 1 (the trend filter made it worse), and it fails the rising-week regime check. It needs 10+ confirming paper trades and a rising-week answer before any discussion of real money.

Re-run: `python3 perp_fetch.py; python3 perp_study.py; python3 perp_report.py` (about 2 min of API time, then 15 s).
