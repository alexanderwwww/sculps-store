# Smart wallets: a bigger list from the chain, and every variant, out of sample (25 Nov 2026)

**Answer first.** No smart-wallet rule wins 70% with real profit out of sample. Following the wallets loses money in every
period on average, with every list, cluster size, window, entry and exit tested. One narrow variant (`smart_pb`, below) won
68-76% on the latest 1 h of data. Its profit there comes from one +5x gap. Without that trade it is break-even: -1.8% per
trade at 6% cost and +1.2% at 3%. Its neighbouring settings lose on the same data. It is in tourney.py as a forward paper test
only. Nothing was traded and no process was restarted. engine.py, settings.json and up.sh were not touched.

Times are Athens.

## Data and execution

| file | Athens | used as |
|---|---|---|
| rec1.jsonl.gz | 24 Nov 08:44-11:03 | training |
| rec2-outside.jsonl.gz | 24 Nov 17:29-18:08 | test fold 1, then training |
| tf.jsonl (tourney-feed) | 25 Nov 02:35-06:05 | test fold 1, then training |
| rec-1125-0838.jsonl.gz, 1st half | 25 Nov 10:38-11:39 | selection (fold 2), then training |
| rec-1125-0838.jsonl.gz, 2nd half | 25 Nov 11:39-12:40 | **final test (fold 3)** |
| tourney2-feed (first run, 1795599687) | 25 Nov 11:42-12:46 | final test, same hour as above (cross-check, not independent) |

The format is from stream.py pack()/unpack(): `["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog, mayhem,
slot]`. "H" lines are skipped. The loader is `sw_load.py`, with the same cleaning as winners_load.py. On the tourney feeds,
only coins with a create line are traded, as tourney.py does.

Execution copies tourney.py's Trade class:
- Entry at the first print >= signal + 9 s.
- TP, SL and time are checked on every print, and the exit fills at the first print >= decision + 9 s.
- A coin that stops trading sells at its last print.
- A trade still open when the recording ends is dropped.
- Cost is 6%, and 3% is also reported. The gross gain is capped at +300%.

The signal also copies s_kol: each listed wallet's FIRST buy only, with the age gate at the first print >= born + min age.

**Simulator check:** I replayed the tourney2 kol_cluster rule through the simulator. Every journal trade made under the
current 60 s age gate came out at the same signal second with the same exit reason. The gross differed by 0.2-3 points,
which is the slippage term the simulator leaves out. The tourney2 journal also holds older rows from before the age gate
(age_s 25), so the "20 trades, +0.22 SOL" figure mixes two rules.

## The wallet lists (chosen only on earlier files)

- **kol:** kols.json plus the kol-rank.json top 40. 99 of the 372 wallets ever appear in our recordings.
- **trips:** wallets with >= 15 round trips, net > 0 after 2% cost, net > 0 in both halves of their own trips, and a median
  hold >= 5 s (the winners.py rule). 201 on rec1, 146 on rec1+rec2+tf, 135 when rec-1125's first half is added.
- **fol4 (new):** for every wallet's first buy on every coin, our own copy is simulated (9 s late, TP +50 / SL -30 / 30 min,
  6%). A wallet qualifies with >= 4 coins, a mean > +5%, >= 50% wins, and both halves of its history positive. 390 / 370 /
  552 wallets in the three folds.
- **fol8:** the same with >= 8 coins and a mean > 0. 142 / 137 / 176 wallets.
- **all:** kol, trips and fol4 together. 680 / 609 / 779 wallets.

The fold-3 fol4 list (552 wallets, trained up to 11:39:39) is saved as `degen/smartwallets.json`.

## Grid

The grid covers 5 lists, x 2 buy sizes (any, >= 2 SOL), x 3 cluster sizes (1, 2, 3 wallets), x 3 windows (60, 300, 900 s),
x 2 minimum ages (60, 120 s), x 3 entries (at the signal, or the first 10% or 20% pullback from the high since the signal,
inside 180 s), x 30 exits (TP 10/15/25/50/100%, SL 15/30/50%, 10 or 30 min), each with and without "exit when 2+ of them
sell". Each combination was also scored under 14 filters at the signal:
- market cap <60, 60-200, >=200 or >=60 SOL
- top-10 holders' share <.25, <.35 or >=.35
- buyers in 60 s >=20 or >=30
- mayhem or not
- under or over 10% below the 5-minute high

That is about 2 million (configuration, filter, file) cells.

**Baseline (today's kol_cluster, TP 50 / SL 30 / 30 min):**

| | trades | win | net per trade at 6% |
|---|---|---|---|
| rec2 | 7 | 57% | +0.6% |
| tf | 5 | 20% | -12.8% |
| rec-1125 | 66 | 41% | -3.1% |
| tourney2 | 27 | 33% | -6.9% |

**What each choice does.** These are trade-weighted averages over all configurations in each test period. Each line below
gives win % and net per trade at 6%.

- **Every average is negative in every period**, from -4% to -17% per trade. No setting turns the family positive.
- **Cluster size:** 1 wallet gives 27-29% win and -10 to -12%. 2 wallets: 29-34%. 3 wallets: 31-33%, -9 to -10%. More
  wallets helps the win rate a little and the net hardly at all.
- **Window:** 60 s is slightly better than 300 or 900 s (+0.5 to 1 point).
- **Their buy >= 2 SOL:** worse out of sample (-15% against -11%).
- **Coin age >= 120 s** is not better than >= 60 s over the whole grid.
- **Pullback entry:** +5 points of win rate against buying at the signal, and the same net.
- **TP 10-15%** lifts the win rate to 33-37%, and the net stays about -10%. TP 100% has a 19-22% win rate.
- **Exit when 2+ of them sell:** 2-4 points less loss.
- **Filters:** 30+ buyers in 60 s and mc 60-200 SOL lose the least. Mayhem coins are the worst (-15 to -18%).

**The strict test.** 1,283 configurations passed selection on fold 1 plus fold 2 (>= 20 trades, >= 60% win, net > 0, and
positive in each part). On the final hour:
- median win 41%, median net -12.1%
- only 3% of them were net positive
- 1% (13 configurations, all one family) still passed

The best-ranked picks (fol8 2 wallets / 900 s / pb10, kol 2 wallets / 60 s / 30+ buyers) lost 20-40% per trade.

## The one family that held: `smart_pb`

The rule: fol4 list, 2+ first buys within 60 s, coin >= 120 s old, mc >= 60 SOL at that moment. Then buy the first print 10%
under the highest print since the signal (inside 180 s). TP +15%, SL -50%, 10 min.

| period | trades | win | net/trade 6% | 3% |
|---|---|---|---|---|
| selection (rec2+tf, rec-1125 1st half) | 33 | 67% | +4.9% | |
| final test, rec-1125 2nd half | 29 | **76%** | **+8.4%** (median +11%) | +11.4% |
| same, without its best trade (+300% cap hit) | 28 | 75% | **-1.8%** | +1.2% |
| tourney.py itself replaying tournament 2's first feed (0.5 SOL) | 25 | **68%** | +21.7% (+2.71 SOL) | |
| same, without CFJ2xJ (+563%: a 57 SOL buy inside the 9 s exit delay) | 24 | 67% | -0.6% (-0.07 SOL) | +2.4% |
| tournament 2 restart feed, 12:46-13:03 (forward, 17 min) | 2 | 1 of 2 | | |

**The shape of the trades:** about three in four close at +10 to +25%. One in four loses 47-72%, because the -50% stop fills
9 s late into a dump.

**Why it is fragile:**
1. It is an isolated peak. Pullback 20% instead of 10%, age 60 instead of 120 s, 3 wallets, or a 300 s window all lose on
   the same hour.
2. The same rule with the previous fold's list loses on that same hour (13 trades, -1.9%).
3. It needs about one 5x gap per 25 trades to be net positive at 6%.

At 3% cost it is about +1% per trade without the gap.

## Added to tourney.py

`@system("smart_pb")` loads `degen/smartwallets.json`. It was compiled with py_compile and replayed through tourney.py itself
on both tournament-2 feeds (results above). No process was restarted. To run it, add `smart_pb` to `--only`. It is a forward
test of one fragile candidate, not a winner.

## What this means

The wallets are real (the trips and fol lists carry over from day to day). Following their buys 9 s late does not carry their
edge, the same finding as winners-25nov.md. Win rates of 70%+ only appear with a small TP and a wide stop, and then the 6%
cost plus -50 to -70% fills on the losers eat the profit. The levers that would change this are cost (3% turns the best
family slightly positive) and delay. Wallet selection does not change it.

## Files (degen/research/)

- `sw_load.py`: a recording to per-coin arrays.
- `sw_lib.py`: the simulator (tourney Trade rules), the cluster signal, the pullback entry, coin context, and the trips and
  follow scores.
- `sw_run.py scores|grid DIR`: wallet scores per file, lists per fold, and the variant grid.
- `sw_eval.py DIR`: all cells, run in memory. The disk was 99% full on 25 Nov, so it writes no 0.5 GB rows pickle.
- `../smartwallets.json`: the 552-wallet list used by smart_pb.
