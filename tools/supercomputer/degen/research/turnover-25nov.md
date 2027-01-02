# Turnover (5-min volume / market cap): stress test and new uses (25 Nov 2026)

**Answer first.**
- **crowd_dip_safe still makes money over the whole test, but the newest data loses.** 25 Nov 08:38-13:11 UTC: 31 trades,
  74% win, +0.85 SOL (+0.57 without its best trade). The last part, 11:00-13:11, is negative: 12 trades, 67%, -0.49 SOL.
  The live tournament-2 copy is also negative: 15 trades, 73%, -0.33 SOL. Keep it as a forward paper test, not proven.
- **The turnover gate on the other entries:** no variant passes a strict test. The one that passes on paper
  (smart_pb_dev, k = 0.5) removes only 5 trades. It loses on the clean slices (D2, E).
- **Turnover as its own entry (16 variants):** every one loses money out of sample, including the gated ones.
- **Nothing was added to tourney.py.** No variant reached 60%+ win and a positive net on 20+ clean out-of-sample trades.

All numbers are at 0.5 SOL, 6% round-trip cost and a 9 s lag, from the real tourney.py Trade fills. Trades still open at a
recording's end are dropped, and so are trades held through our own outage. Times are UTC (Athens = UTC+2).

## Data
`turn25_cap.py` is bl25_cap.py plus 16 turnover systems that are registered only in the replay. It replays copies of the
recordings through the real tourney.py, using the live run's pinned wallet lists, and saves about 50 features at every signal.
`turn25_eval.py` prints every table below.

| slice | recordings | role |
|---|---|---|
| A | rec1 (24 Nov 06:44-09:03), rec2-outside (15:29-16:08), tourney-feed (25 Nov 00:35-04:05) | pick |
| D1 / D2 | rec-1125-0838+1118+1149+1158+1236 as one stream (25 Nov 08:38-13:11), split at 11:00 | test |
| E | copy of the live tourney2-feed (10:46-13:11) | live-coin check (overlaps D) |

smartwallets.json was trained on data up to 09:39, so for smart_pb only D2 and E are clean.

## 1. crowd_dip_safe stress test
| period | trades | win | net SOL | without its best trade |
|---|---|---|---|---|
| rec1 (24 Nov morning) | 14 | 79% | +0.51 | +0.16 |
| rec2 (24 Nov evening) | 1 | 0% | -0.01 | |
| tourney-feed (25 Nov night) | 8 | 88% | +0.16 | -0.02 |
| 25 Nov 08h | 1 | 100% | +0.14 | |
| 25 Nov 09h | 11 | 91% | +1.18 | +0.90 |
| 25 Nov 10h | 7 | 57% | +0.03 | -0.16 |
| 25 Nov 11h | 2 | 100% | +0.13 | |
| 25 Nov 12h | 7 | 71% | -0.27 | -0.34 |
| 25 Nov 13h (to 13:11) | 3 | 33% | -0.34 | |
| **A (pick)** | 23 | 78% | +0.66 | +0.31 |
| **D1 (08:38-11:00)** | 19 | 79% | +1.34 | +1.06 |
| **D2 (11:00-13:11)** | 12 | 67% | **-0.49** | -0.57 |
| **D total** | 31 | 74% | +0.85 | +0.57 |
| E (live copy) | 15 | 73% | -0.33 | -0.54 |

- **By hour (all slices):** 09h UTC (11h Athens) alone is +1.18 SOL. 12-13h UTC is -0.61 SOL.
- **Mayhem vs normal:** crowd_dip skips mayhem coins, so all 54 trades are normal coins.
- **Curve vs PumpSwap:** 53 trades are on the curve and 1 is on PumpSwap. Plain crowd_dip loses -1.49 SOL on its 11 PumpSwap
  trades (45% win), and the gate already removes almost all of them.
- **Neighbouring thresholds on D:**
  - 1.2x: 38 trades, 76%, +0.95 SOL, and D2 -0.23.
  - 1.4x: 31 trades, 74%, +0.85 SOL, and D2 -0.49.
  - 1.8x: 15 trades, 80%, +0.68 SOL.
  - 1.2x is the most stable: E 21 trades, 76%, +0.01 SOL. It is still flat on the newest data.
- **Plain crowd_dip:** D 60 trades, 63%, -1.31 SOL, and D2 -2.01. The gate is still clearly better than no gate.

## 2. Turnover gate on the other entries (k picked on A from 0.25-4x, tested on D)
| entry | k picked on A | A | D (test) | D2 | E |
|---|---|---|---|---|---|
| smart_pb | 0.5 | n42 81% +0.91 | n84 58% +2.01 (-best -0.78) | n27 59% -0.41 | n35 57% -0.88 |
| smart_pb_dev | 0.5 | n25 84% +0.78 | n55 64% +3.14 (-best +0.36) | n18 67% -0.13 | n23 74% -0.10 |
| kol_cluster | 1.0 | n34 41% -0.09 | n83 41% -1.40 | | n34 38% -1.01 |
| older_dip | 0.25 | n10 80% +0.13 | n8 63% -0.26 | | |
| migration | 0.25 | n23 26% -2.72 | n29 31% -3.06 | | n13 38% -1.20 |
| r4 | 0.25 | n93 28% +2.22 | n138 32% -6.71 | | n68 29% -4.56 |
| crowd_dip | 1.7 | n15 87% +0.91 | n19 74% +0.09 | n6 -0.55 | n10 70% -0.64 |

- **smart_pb_dev, k = 0.5 passes on paper, but it fails on clean data.**
  - It removes only 5 of 60 D trades.
  - D1 is in-sample for the wallet list.
  - The clean slices are negative: D2 -0.13 and E -0.10. Its D result is the base rule's D1 gap trade. **Not added.**
- **smart_pb, gated at 1.7-2x, looks good on D (69%, +0.80), but it was negative on A.** Taking it would be picking after seeing
  the test, so it is not out of sample.
- **The gate helps where turnover was already the idea (crowd_dip).** It does nothing for KOL, migration or r4: all of them lose
  at every k.

## 3. Turnover as its own entry
The rule fires the first time the 5-min volume is k x the cap or more (k = 1, 1.5, 2 or 3, cap of 60 SOL or more), in one of
two zones:
- **hi:** within 5% of the 5-min high
- **pb:** 5-20% under it

Two exits were tested:
- **c:** TP +15%, no stop, 30 min
- **s:** TP +15%, stop -20%, 10 min

- **Every variant loses on A and on D.** The best on D is tv_20_hi_s: 33 trades, 52%, -0.93 SOL. The most active is tv_10_pb_c:
  141 trades, 56%, -7.4 SOL.
- **The gate search (mc, holder growth, buyers, sell ratio, age, top10, smart wallets, mayhem; picked on A with 15+ trades)
  has no winner on D.**
  - Its best pick on A was tv_10_hi_c with 3+ smart wallets: 33 trades, 88%, +2.00 SOL.
  - On D the same pick made 50 trades, 68%, -0.96 SOL.
  - On E it was +1.11, but E overlaps D and the smart list.
- **Heavy turnover alone is not the edge.** At the high it is often the top. In a shallow pullback it often keeps falling. It
  works inside crowd_dip because that rule already demands a 20-45% dip plus new holders.

## Use
- No new system. Keep `crowd_dip_safe` on `--only` as a paper test. If the main session wants one change, the evidence
  slightly favours a 1.2x gate over 1.4x (more trades, steadier on D and E), but neither is positive after 11:00 UTC.
- tourney.py, engine.py, settings.json and up.sh were not touched. Nothing was restarted. The recording copies and capture
  files were deleted.

Files: `research/turn25_cap.py` (replay plus the tv_* systems; `BL_ONLY` picks the stock systems) and
`research/turn25_eval.py` (all tables).
