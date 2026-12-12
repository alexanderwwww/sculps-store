# ML on every candidate moment: is there a 70%-win pump.fun scalp entry? (25 Nov 2026)

**Answer:** no. No model, exit shape or threshold reaches 70% wins with a positive average out of sample, in either
direction. The rows picked on validation reached 70% there, then won 47-53% on the test day and lost 2-12% per trade.
**The best honest out-of-sample result is 55% wins at +0.04% per trade (break-even), 6 trades/h,** and only one test half
was positive. **No model was saved,** because none passed. engine.py and settings.json were not touched. There was no
trading, no browser and no orders.

## Data and set-up

The data was read with the stream.py/winners_load.py format: `["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog, mayhem, slot]`.
The cleaning is the same as in winners-25nov.md.

| file | Athens time | candidates (labelled) | coins |
|---|---|---|---|
| tourney-feed (= tf.jsonl) | 25 Nov 02:35-06:05 | 11,182 (9,716) | 159 |
| rec1 (read until EOF error) | 24 Nov 08:44-11:03 | 59,050 (50,738) | 448 |
| rec2-outside | 24 Nov 17:29-18:08 | 8,273 (6,985) | 155 |

- **Candidates** (`ml/build.py`): every 5 s per coin, from 10 min after the recording starts. Market cap at the last trade
  must be $8K-$3M at the recording's SOL price, with >= 3 trades and >= 0.5 SOL traded in the last 60 s.
- **56 features, all computed from past trades only:**
  - returns over 15/30/60/300 s
  - distance from the 5-min high and low, and seconds since each
  - the last four 15 s candles (return and range) and how many are green
  - buy and sell SOL and trade counts over 10/30/60/300 s, and the buy share
  - unique buyers and sellers over 60/300 s
  - the largest buyer's share over 5 min, and the share of new wallets (first seen < 5 min ago)
  - coin age, market cap, PumpSwap or curve
  - trade-rate acceleration (two forms)
  - the largest and the average buy
  - buys, sells and SOL from **winner wallets**. The winner list is rebuilt from each direction's training data only
    (`ml/mkwinners.py`: >= 15 round trips, net > 0 in both halves). That gives 228 wallets from rec1 and 73 from the first
    75% of the tourney.
- **Labels use the real execution:**
  - Entry fills at the first trade price >= 8 s after the moment.
  - Exit is triggered when TP or SL is touched, or when the time limit is reached. It fills at the first trade >= 8 s after
    the trigger.
  - Gross gain is capped at +100%. Net = gross - 7%. A win means net > 0.
  - 64 exit shapes: TP 10/15/20/30%, SL 10/20/30/40%, time limit 30/60/120/180 s.
- **Models** (`ml/train.py`, n_jobs=1): LightGBM, logistic regression and a depth-4 tree, one for each shape. The
  threshold is set from validation quantiles of p, from the top 0.25% to the top 20%.
- **Trades are taken one at a time per coin.** A new entry on a coin waits until the previous trade has filled out.
- **Splits:** by time, with a 200 s gap. No coin (by mint) appears in more than one of train, validation and test.
  - **A:** train on rec1 (first 75%). Validate on the rest of rec1 plus rec2, new coins only. **Test once on 25 Nov**
    (135 new coins, 3.3 h).
  - **B:** train on the tourney (first 75%). Validate on its last 25% (only 27 coins). **Test on 24 Nov**, rec1 + rec2
    (516 new coins, 2.6 h).

Base rate, all candidates: 18-35% wins and about -6% net per trade, whatever the shape.

## Results (the pick is made on validation; test is looked at once)

| direction | pick on validation | validation | test (whole) | test half 1 | test half 2 |
|---|---|---|---|---|---|
| A (24 -> 25) | LGBM, TP10 SL10 180 s, top 5% | n 27, **70% win, +2.7%** | n 14, **50%, -2.3%**, 4.2/h | n 12, 58%, -0.5% | n 2, 0%, -12.6% |
| A | LGBM, TP10 SL40 180 s, top 5% | n 30, 70%, +1.0% | n 34, **47%, -4.1%**, 10.2/h | n 25, 56%, -2.3% | n 9, 22%, -9.2% |
| A | LGBM, TP10 SL30 180 s, top 5% (val 64%) | n 28, 64%, +3.0% | n 20, **55%, +0.04%**, 6.0/h | n 14, 71%, +5.9% | n 6, 17%, -13.7% |
| A | best validation average: LGBM, TP30 SL30 60 s, top 2% | n 30, 63%, +12.8% | n 29, 45%, -11.0%, 8.7/h | n 19, 42%, -15.8% | n 10, 50%, -1.9% |
| B (25 -> 24) | logit, TP15 SL40 120 s, top 10% | n 24, **71%, +7.0%** | n 115, **53%, -11.9%**, 43.6/h | rec1: n 96, 51%, -13.0% | rec2: n 19, 63%, -6.3% |
| B | best validation average: logit, TP15 SL20 60 s, top 10% | n 30, 67%, +11.5% | n 242, 38%, -7.6%, 91.8/h | rec1: 37%, -7.6% | rec2: 44%, -7.3% |

**The precision/coverage curve on test** is the median over the 64 shapes. A model raises the win rate from the base rate
to about 40-47%, but the average stays negative at every coverage level:

- **A, LGBM:**

  | selection | trades/h | win | avg net |
  |---|---|---|---|
  | top 0.5% | 2.3 | 47% | -3.7% |
  | top 2% | 5.4 | 43% | -3.7% |
  | top 5% | 15 | 47% | -4.7% |
  | top 20% | 60 | 40% | -5.2% |

- **B, LGBM:**

  | selection | trades/h | win | avg net |
  |---|---|---|---|
  | top 0.5% | 38 | 38% | -9.4% |
  | top 5% | 102 | 36% | -9.1% |
  | top 20% | 254 | 31% | -8.8% |

  In B, none of the 64 shapes had a positive average on test at any LGBM threshold.

**Chosen on test (context only, not a result).** Out of 894 test rows (A) and 1,176 (B) with n >= 20, 91 and 24 were
positive. The best of them was a tree at 71% win and +4.9% on A. That same row had a 34% win rate and -13% on validation.
This is the spread that selection noise alone produces on samples of 20-40 trades.

## Why

- The 7% round trip plus an 8 s delay on both fills puts the bar at gross > +7%. Even the highest-ranked moments win less
  than half the time once they are out of sample.
- What the model learns does not carry over from one day to the next. The two days rank differently: A's validation
  favours fast 60 s exits, while the test day rewards slower 180 s exits. This is the same finding as
  winners-25nov.md: the edge that the profitable wallets have is speed and low cost, and it is gone within about 1 s.
- Direction B's validation set was small (27 coins), and the test confirmed that it was not reliable.

## Files

- `research/ml/build.py`: candidates, features and labels, written to an npz file.
- `research/ml/mkwinners.py`: the winner-wallet list from training data only.
- `research/ml/train.py A|B OUT.json`: fits every model and records validation and test results.
- `research/ml/report.py`: picks the row on validation only.

To rebuild: run winners_load.py to make the pkl files, then mkwinners.py, build.py (two winner lists x three recordings)
and train.py A and B. The run takes about 7 min per direction on one core.
