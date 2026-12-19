# High-win-rate trade structures and coin universes, 25 Nov 2026

**Goal (Alex, 25 Nov):** a pump.fun / PumpSwap scalp that wins >= 70% of its trades after cost and is net positive, out of sample.
**Answer: none found.** No universe x structure cell is >= 70% wins and net positive on the other day. Out of 2,075 tuned universes
(x 146 structures) on 24 Nov, 4 cells passed in sample; on 25 Nov they won 56% and lost -3.5% to -5.5% per trade. Tuned on 25 Nov,
0 cells passed at all. Every idea, alone, is negative on both days. Nothing implemented; engine.py and settings.json untouched.

## Execution (the same for every number below)
Entry at the first trade price >= 8 s after the signal (no fill within 60 s = no trade). Exit fills at the first price >= 8 s
after the trigger (TP, SL or time); a coin that never trades again exits at its last price. Net = gross - 7% round trip, 0.1 SOL.
Gross capped at +100% (bad prints). One entry per coin per 10-min clock window, no limit on open positions. A trade whose planned
horizon passes the end of the recording is dropped by its horizon, never by its outcome (a first version dropped by outcome and
kept the quick winners: it showed a fake 69-90% win rate on the last half hour; fixed before any result below).

## Data
| set | Athens time | trades | coins | checkpoints (10 s, >= 20 trades) |
|---|---|---|---|---|
| rec1 (24 Nov) | 08:44-11:03 | 699,132 | 5,574 | 75,655 |
| rec2 (24 Nov evening, extra check) | 17:29-18:08 | 64,496 | 1,211 | 8,231 |
| tf (25 Nov tournament feed) | 02:35-05:46 | 260,334 | 2,773 | 14,909 |
Halves = the first and second half of each recording's time. SOL = $69-72 (from the feed's "S" lines).

## Structures (146)
- Single exit: TP gross {10, 15, 19, 25, 35, 50, 100}% x SL {10, 20, 35, 50, none} x time stop {2, 10, 30, 60 min}.
  (TP 15% gross = +8% net, 19% = +12% net.)
- Scale-out: half at TP1 {10, 15, 25}%, the rest at TP2 {35, 50, 100}% or break-even / -35%, stop -35% before TP1, out at 30 min.

## Universes (filters, crossed: 23,040 combinations)
stage (all / bonding curve / PumpSwap) x market cap (any / $20-100K / $100K-3M / $300K-3M; on PumpSwap the pool SOL is a fixed
function of the cap, so "pool SOL >= X" is the same cut) x age (0 / 10 / 30 / 60 min) x unique buyers in 10 min (0 / 20 / 50 / 100)
x rank by 5-min volume (all / top 20 / top 5) x rug-proof (dev sold >= 10 min ago and quiet since, or not) x regime (all pump.fun
net SOL flow over 15 min > 0, or not) x trigger (any moment / flush: -15% in 60 s after a held 25-min base / 20-45% under the
30-min high / +20% in 5 min / coin already gave a winner today) x mayhem (excluded / only).

## Result 1: the full search
Pass in sample = n >= 30, win >= 70%, avg net > 0, both halves > 0, still > 0 without the best 3 trades.
| tune -> test | universes with n >= 30 | cells passing in sample | out of sample |
|---|---|---|---|
| 24 Nov rec1 -> 25 Nov tf | 2,075 | 4 (one family) | n16, **56% win, -3.5% / -5.5% per trade**, -18.6% without best 3 |
| 25 Nov tf -> 24 Nov rec1 | 841 | 0 | - |

The one family: PumpSwap (or any), $20-100K, age >= 10 min, >= 20 buyers in 10 min, 20-45% under the 30-min high, TP +25%,
SL -35%/-50%, 60 min. 24 Nov: n35-38, 71-74% wins, +5.7% to +8.2%. 25 Nov: n16, 56%, negative.
The highest in-sample win rates (~80%) all come with avg about 0% (wide or no stop, one -40..-90% loss eats 6-8 wins) and fall to
50-65% wins and -3% to -15% on the other day.

## Result 2: each idea alone (structure chosen on the tune day, best avg with n >= 20)
Tune 24 Nov rec1 -> test 25 Nov tf (rec2 = 24 Nov evening, shown when the structure fits in its 39 min):
| idea | structure | 24 Nov (tune) | 25 Nov (test) | 25 Nov H1 / H2 |
|---|---|---|---|---|
| all non-mayhem (baseline) | TP10 SL10 2m | n2905 11% -8.8% | n708 23% -7.4% | -6.7% / -8.8% |
| mayhem only | TP10 SL10 60m | n525 30% -12.6% | n370 30% -14.2% | -14.2% / - |
| PumpSwap only | TP10 SL20 60m | n932 29% -6.5% | n218 22% -6.0% | -6.0% / - |
| PumpSwap $100K-3M | TP15 SL20 60m | n288 32% -5.2% | n91 22% -10.7% | -10.7% / - |
| PumpSwap $300K-3M (deeper pool) | TP100 SL20 60m | n185 24% -4.6% | n49 8% -10.5% | -10.5% / - |
| age >= 10 min | TP10 SL20 30m | n1698 22% -7.1% | n330 30% -6.0% | -6.2% / -3.7% |
| age >= 30 min | TP10 SL20 60m | n802 28% -6.3% | n110 21% -5.8% | -5.8% / - |
| age >= 60 min | TP50 SL20 60m | n364 19% -5.9% | n44 9% -9.3% | -9.3% / - |
| >= 50 buyers / 10 min | TP10 SL10 2m | n723 21% -10.0% | n242 25% -9.5% | -8.6% / -11.4% |
| >= 100 buyers / 10 min | TP15 SL10 10m | n411 31% -8.8% | n159 36% -6.9% | -6.7% / -7.3% |
| top 5 by 5-min volume | TP35 SL20 60m | n126 33% -6.4% | n74 28% -16.6% | -16.6% / - |
| top 20 by 5-min volume | TP10 SL10 2m | n731 22% -9.3% | n415 28% -8.8% | -7.7% / -10.0% |
| rug-proof: dev sold >= 10 min ago, alive | TP10 SL20 2m | n37 30% -8.3% | n12 17% -13.2% | -14.8% / -10.1% |
| rug-proof: graduated >= 10 min ago | TP10 SL20 60m | n863 26% -6.8% | n176 23% -5.0% | -5.0% / - |
| flush after a held base (mean reversion) | TP25 SL10 30m | n29 34% -4.3% | n13 31% -9.0% | -6.2% / -24.5% |
| dip 20-45% under 30-min high, 100+ buyers | TP10 no SL 2m | n196 44% -7.3% | n89 46% -5.1% | -5.5% / -4.3% |
| re-entry on a coin that already won | TP35 SL10 2m | n1021 17% -6.8% | n286 24% -8.4% | -8.8% / -7.3% |
| regime: pump.fun 15-min net flow > 0 | TP10 SL10 2m | n2857 11% -8.6% | n695 23% -7.4% | -6.6% / -8.8% |
| regime + PumpSwap + age >= 10 min | TP10 SL20 60m | n858 26% -6.8% | n185 23% -5.8% | -5.8% / - |

Reverse (tune 25 Nov tf -> test 24 Nov rec1), out of sample on rec1: every idea negative, -6.5% (age >= 30 min) to -15.6% (mayhem);
best win rates 41-42% (top 20 by volume -12.5%, re-entry -9.1%). Full table: `python3 struct_ideas.py rec1.npz tf.npz rec2.npz`.
"-" in H2 = 60-min structures cannot start in the last hour of a 3 h recording.

By Athens hour (TP15, no stop, 30 min, all non-mayhem): 24 Nov 08-10 h: 21-30% wins, -10.5% to -11.0%; 25 Nov 02-05 h: 30-40% wins,
-3.9% to -17.1%; 24 Nov 17 h: 30%, -10.1%. No hour is positive; 15:00-19:00 is only covered by rec2's 39 min.

## Why a 70% win rate does not come out
- A random checkpoint touches +15% gross within 30 min only ~25-40% of the time. Filters that lift that toward 70-80% (dip under
  the 30-min high with many buyers, no stop, long hold) do it by never stopping out, and the 20-30% that do not recover lose
  -30% to -90% (rugs and dead coins), which eats the +8% net wins: avg about 0% in sample, negative out of sample.
- At +8% net per win, 70% wins pays only if the average loss is under ~-18% net, i.e. a stop around -10% gross. A -10% stop sits in
  the noise of these coins (filled 8 s late), so the win rate falls to 20-35%. The two requirements contradict each other here.
- No universe (older coins, deeper PumpSwap pools, many buyers, top volume, graduated, dev gone, positive regime) moves the gross
  edge above the 7% cost. The best universes (PumpSwap, age >= 30 min, graduated) lose least: -5% to -6% per trade, about the
  cost, i.e. ~0% gross.

## Honest best
Least-bad repeatable: **PumpSwap coins that graduated >= 10 min ago / age >= 30 min, TP +10%, SL -20%, out at 30-60 min:
-5% to -6.5% per trade on both days, 21-28% wins**. Gross ~+1%. It needs the round trip near 1-2% (Jupiter on large caps, see the
port test) before it is even break-even. Not a candidate; nothing to trade.

## Files
`struct_load.py` (loader, keeps mayhem/dev/graduation), `struct_feats.py` (checkpoints, features, 146 structure outcomes, numba),
`struct_search.py` (23,040 universes x 146 structures, tune/test), `struct_ideas.py` (one line per idea, both directions, by hour).
Run: `struct_load.py SRC X.pkl; struct_feats.py X.pkl X.npz; struct_search.py TUNE.npz TEST.npz [EXTRA.npz]`.
