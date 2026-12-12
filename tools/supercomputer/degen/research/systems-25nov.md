# New pump.fun entry systems, 25 Nov 2026: four families that buy strength instead of the dip

**Verdict: no winner.** None of the four families is positive after cost on any out-of-sample set. Nothing goes live and nothing is
switched on. `settings.json` was not touched.

## How it was tested
- **Code:** `engine.py` `nx_entry()`, behind new values of `entry.filters`: `nx_brk`, `nx_leg2`, `nx_grad`, `nx_stair`. The existing
  filters (`full`, `rug_only`, `tourney_dip`) behave exactly as before. Checked two ways: `test/test_degen.py` passes the same with
  filters `full` on the old and the new code (same 0.04885 SOL restart check), and a `tourney_dip` replay of tf first half gives
  identical trades on the old code (e900b63a) and the new one (31 trades, -8.34%).
- **Core hooks** (`core.py`): `nx_*` filters get the same stream rug gate as `tourney_dip` (dev sold, dev / bundle / top 10 holdings,
  one wallet doing the buying). Mayhem coins are refused unless `entry.nx_mayhem` is set; their paper fills ignore the coin's own
  price impact. New exit switch `exit.xs_tp_exit` (default true = as before): false stops the X Scalper TP mark from cutting a trail.
- **Real numbers on every run:** entry_latency_s 8, exit_latency_s 8, cost_round_trip 0.07, pick 0.1, max_concurrent 5,
  daily_loss_sol 99. The fill is the stream price 8 s after the signal; the exit is the price 8 s after the decision.
- **Data:** tuning on the 25 Nov tournament feed (`tf.jsonl`, 3.18 h, 1,841 coins) **first half only** (tfA, the first 1.59 h).
  Out of sample: tf second half (tfB, 1.59 h, quieter: 68K trades vs 194K), rec1 (24 Nov, 2.32 h), rec2 (24 Nov, 0.65 h).
- **Exits**, crossed with every entry variant:
  | name | rule |
  |---|---|
  | fix15 | TP +15%, SL -10%, out at 90 s |
  | fix30 | TP +30%, SL -15%, out at 180 s |
  | trl10 | no TP; trail 10% from the best once +10%, SL -15%, out at 300 s, X Scalper TP off |
  | trl20 | no TP; trail 15% from the best once +20%, SL -20%, out at 600 s, X Scalper TP off |
  The dev-sold and biggest-buyer-dumping exits stay on everywhere.
- **The bar to pass:** the in-sample pick must be positive after cost on tfB, rec1 **and** rec2, with at least 15 trades in total
  out of sample.
- **Scripts** (scratchpad, not committed): `sys25/drive.py` runs the grid (2 replays at a time), `sys25/oos.py` runs the
  out-of-sample check, and `res-*.json` holds every cell.

## The families

### (a) nx_brk: volume breakout through the 5-min high
**Rule.** The coin is at least 120 s old with at least 120 s of tape. Price is above the 5-min high, where that high leaves out the
last `bk_lb_s` seconds, and no more than `bk_chase` above it. Price is at most `bk_max_run` (3x) above the 5-min low. At least
`bk_vol60` SOL traded in the last 60 s. Buy SOL over 5 min is at least `bk_bs5` times sell SOL (the research's 1.6). There are more
unique buyers in the last 60 s than in the 60 s before (at least 5).
**Grid.** bk_vol60 {3, 10} x bk_bs5 {1.2, 1.6, 2.2} x bk_lb_s {20, 60} x bk_chase {0.05, 0.15} x 4 exits = 96 cells.
**In sample (tfA).** **0 of 96 cells positive.** Mean per exit: fix15 -6.5%, fix30 -8.3%, trl10 -8.0%, trl20 -16.3%; 3-31
trades a cell, 12-22% wins. The gross move is about 0% (the smoke run: +0.5% gross, so -6.5% net). The trail exits lose most:
the 8 s exit lag gives back the run.
**Best in sample:** bk_vol60 10, bk_bs5 1.2, bk_lb_s 20, bk_chase 0.05, trl20: n16, 38% wins, avg -2.1%, median -9.5%,
halves -30.1% / +25.9%, -21.9% without the best 3.
**Out of sample:**
| set | trades | win | avg net | median | halves | w/o best 3 |
|---|---|---|---|---|---|---|
| tfB | 10 | 20% | -6.3% | -12.3% | -8.0% / -4.6% | -17.1% |
| rec1 | 41 | 29% | -2.4% | -5.7% | -9.7% / +4.6% | -10.2% |
| rec2 | 8 | 25% | -13.4% | -5.7% | -4.5% / -22.3% | -23.6% |
**Fails** (59 trades, negative on all three).

### (b) nx_leg2: the second leg
**Rule.** On the last 10 min of closed 15 s bars: a first leg from its low L0 to its peak of at least `l2_leg` (+50% / +100%). Then
a pullback of `l2_pb_min`..50% that keeps at least 38.2% of the leg (L1 >= L0 + 0.382 x leg). The pullback low has held for
`l2_hold` closed bars, and the peak is at least 2 bars old. The live price then breaks the leg high, with at least `l2_vol60` SOL
in 60 s and buy SOL at least 1.2x sell SOL.
**Grid.** l2_leg {0.5, 1.0} x l2_pb_min {0.10, 0.20} x l2_hold {1, 3} x l2_vol60 {1, 4} x 4 exits = 64 cells.
**In sample.** The setup almost never completes: **0-4 trades a cell in 1.6 h**, none positive. In the funnel, ~1,400
coin-seconds got as far as "waiting for the leg high to break", and almost none broke it. On pump.fun a held pullback rarely makes
a new high. This matches the 24 Nov desk test of the second leg (-12% on H2).
**Pick** (fallback, n1): l2_leg 0.5, l2_pb_min 0.2, l2_hold 1, l2_vol60 1, fix30.
**Out of sample:** tfB n3 -15.2% (0% wins). rec1 n6 +3.9% (50% wins, halves +9.6% / -1.8%, -10.7% without the best 3). rec2 n2
-0.8%. **Fails** (11 trades; negative on tfB and rec2; rec1's +3.9% is two trades).

### (c) nx_grad: PumpSwap migration momentum
**Rule.** The coin is on the AMM, `gr_min_s`..`gr_max_s` after graduation. Price is above the graduation price (the close of the
1-min bar at migration) and up at least `gr_ret60` in 60 s. It is within 3% of the 5-min high, with at least `gr_vol60` SOL in
60 s and buy SOL at least 1.2x sell SOL.
**Grid.** gr_min_s {30, 120} x gr_max_s {600, 1800} x gr_ret60 {0.02, 0.08} x gr_vol60 {3, 10} x 4 exits = 64 cells.
**In sample.** **0 of 64 positive.** Mean per exit: fix15 -6.4%, fix30 -7.5%, trl10 -8.5%, trl20 -19.7%; 5-23 trades a cell.
**Best:** gr_min_s 120, gr_max_s 600, gr_ret60 0.08, gr_vol60 10, fix15: n6, 50% wins, avg -0.9%, halves -5.1% / +3.2%.
**Out of sample:** tfB n4 -10.6% (0% wins). rec1 n7 -4.7% (29%). rec2 n5 -7.9% (20%). **Fails** (16 trades).
Side study on tfA (no engine): of curve coins that reached 93% bonding progress, 12 of 17 graduated, and the price 5 min later was
-26% after cost (at 85%: -8.5%). Migration is a dump point, not a launch.
Note: the 7% cost is fixed by the brief. Real AMM cost on GMGN is ~5-6% (port test). Even at 4%, the best in-sample cell is only
about +2% on n6.

### (d) nx_stair: 1-min higher lows, break of the last 1-min high (suggested by the research: slow structure survives 8 s)
**Rule.** The last `st_n` closed 1-min bars have strictly rising lows, and the last bar is green. The live price breaks that bar's
high. The run from the first low is at most `st_max_run`. Buy/sell SOL over 5 min is at least `st_bs5`, and at least `st_vol60`
SOL traded in 60 s.
**Grid.** st_n {3, 4} x st_bs5 {1.2, 1.6} x st_vol60 {1, 4} x st_max_run {0.5, 1.5} x 4 exits = 64 cells.
**In sample.** **1 of 64 positive**, and it had 3 trades (st_n 4, st_bs5 1.6, st_vol60 1, run 0.5, trl20: +1.9%). Mean per exit
-6.8% to -8.9%.
**Pick** (best with n >= 5): st_n 4, st_bs5 1.2, st_vol60 1, st_max_run 1.5, fix15: n6, avg -3.7%.
**Out of sample:** tfB n1 -2.9%. rec1 n40 -9.0% (17% wins, halves -8.3% / -9.8%). rec2 n12 -19.1% (17%). **Fails** (53 trades).

## Summary
| family | in-sample cells positive | in-sample pick (n, avg) | OOS trades | tfB | rec1 | rec2 | pass? |
|---|---|---|---|---|---|---|---|
| nx_brk | 0 / 96 | 16, -2.1% | 59 | -6.3% | -2.4% | -13.4% | no |
| nx_leg2 | 0 / 64 | 1, -3.7% | 11 | -15.2% | +3.9% | -0.8% | no |
| nx_grad | 0 / 64 | 6, -0.9% | 16 | -10.6% | -4.7% | -7.9% | no |
| nx_stair | 1 / 64 (n3) | 6, -3.7% | 53 | -2.9% | -9.0% | -19.1% | no |

288 cells in sample, 1 positive (3 trades). 0 families pass out of sample. Breakouts at 8 s latency show about 0% gross per trade
(signal-to-fill drift is about -2% on average), so the 7% round trip is the whole loss, the same as the dip. Letting winners run
(trail exits) was worse than a fixed TP in every family: an 8 s exit gives back most of the run on a pump.fun reversal. This
agrees with the 24 Nov outside review and the desk: at 8 s and 7%, buying strength (breakout, second leg, migration, staircase)
has no edge on these recordings, just like the dip.

What would change the math is not a new filter. It is lower cost (the GMGN tip and priority, ~3.3% of a 0.1 SOL buy), speed
(a sub-second signer instead of 8 s), and more data. The `nx_*` filters stay in the engine so the same rules can be rerun at once
on new recordings or at a lower cost/latency, for example:
`python3 degen/engine.py --replay REC --override '{"entry": {..., "filters": "nx_brk"}, "cost_round_trip": 0.04, "entry_latency_s": 2}'`.
