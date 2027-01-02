# Dump gate: predict the -30% dump at the entry (25 Nov 2026)

**Verdict: there is no general dump predictor in this data.** Trained on one half and tested on the other, the models score test
AUC 0.51-0.59 (0.50 is a coin flip), and a flag's precision is 37-50% against a base rate of 36-38%. One simple dev rule helps one
system (smart_pb) in both halves. It went into tourney.py as an optional gate (`--dumpgate`, off by default) that adds the system
**`smart_pb_dev`**. It is fragile. The 70% goal is not reached out of sample.

## Method
- `dump25_cap.py` replays rec1, rec2, tourney-feed, rec-1125-0838 and the tourney2-feed copy in time order, in one process, through
  the real `tourney.py` (0.5 SOL, 6%, min-age 60 s). The systems are crowd_dip, smart_pb, second_leg, kol_cluster, kol_15,
  migration and older_dip. The copy only counts signals after 11:02 UTC, where rec-1125-0838 ends.
- At each signal it saves 55 features, using only what is known at that moment:
  - who holds the coin: top 1/5/10 share, bundles (the first 3 slots, how much of them is still held), clusters of 3+ buyers in one slot
  - which wallets are in it: fresh wallets (never seen before in the recordings) and flippers (sold within 60 s on earlier coins)
  - the dev: what they bought and sold, what they still hold, their earlier coins and whether those rugged
  - how people trade it: buy-size spread and repeats, the sell ratio over 15/30/60/120 s and its trend, net flow
  - liquidity (impact per SOL), age, market cap, graduation, mayhem, the KOL and smart-wallet counts
- Each trade's P&L is the live `Trade` class's own fill.
- Label: the lowest price within 120 s after the realistic entry (the first price >= 9 s after the signal) is <= -30% of the entry.
- 680 closed trades. 36% are dumps. Dumps average -21% gross, non-dumps +18%. 53% of the losing trades are dumps.
- Halves:
  - **P1**: 24 Nov, and 25 Nov 00:35-04:05 UTC. 306 trades.
  - **P2**: 25 Nov 08:38-11:47 UTC. 374 trades.
  - **late**: 25 Nov after 09:39 UTC, after the smart-wallet list's cut-off.

## Results (6% cost, 3% in brackets)
- **Even a perfect dump flag gives no 70% system.** If every dump were known in advance and skipped (both halves together):
  - smart_pb: 81%, +21.5%
  - crowd_dip: 69%, +4.5%
  - second_leg: 49%
  - kol_cluster: 63%
- **The models carry nothing from one half to the other:**
  - gradient boosting: test AUC 0.54 (P1 -> P2) and 0.51 (P2 -> P1)
  - logistic regression: test AUC 0.54 and 0.59
  - The best single features hold at AUC ~0.60 in both halves: earlier coins by the same dev, the dev having sold out, bundles
    already gone, KOL count, 15 s volume.
  - The P1 -> P2 gates made crowd_dip worse: from 69% +2.0% to 47-61%, losing money.
- **14 simple rules, each picked on one half and tested on the other:**
  - Pick on P1, test on P2: crowd_dip gated 67% +1.2% (ungated 69% +2.0%), smart_pb 58% +8.4% (ungated 58% +8.0%). No lift.
  - Pick on P2, test on P1: smart_pb with "dev sold out OR the dev launched an earlier coin" gives 85% +6.4% (+9.4%) on 27
    trades. Ungated: 80% +3.7%.
- **`smart_pb_dev`, replayed through the real tourney.py with `--dumpgate`:**

| half | smart_pb | smart_pb_dev |
|---|---|---|
| P1 | n46 78% +3.4% (+6.4%) | **n27 85% +6.4% (+9.4%)** |
| P2 | n66 58% +8.0% (+11.0%) | **n46 63% +14.3% (+17.3%)** |

  - In the research script P2 was 65% on 43 trades. The live code gives 63% on 46, because it counts a dev's earlier coins within
    one run, not across recordings.
  - **Without its single best trade (+563%, the known gap trade), late is -5.2% per trade.**
  - The same gate on crowd_dip: P1 65% +2.1%, P2 75% +7.9%, late 62% -1.7%. It fails late, so it was not added.

## Use
`python3 tourney.py ... --dumpgate --only smart_pb,smart_pb_dev,...` runs the gated copy beside the old one. Nothing running was
changed or restarted.

Files: `research/dump25_cap.py`, `research/dump25_eval.py`, `tourney.py` (`dump_flag`, `_smart_core`, `--dumpgate`).
