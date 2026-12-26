# Big losers of smart_pb_dev and crowd_dip: which trades to skip, how much to put in (25 Nov 2026)

**Answer first.**
- **crowd_dip:** one gate works out of sample. Skip the coin when its 5-minute volume is under 1.4x its market cap (the rule asks
  for only 0.5x). It is in tourney.py as **`crowd_dip_safe`**. Add it to `--only`.
- **smart_pb_dev:** no variant passes. Every skip rule that looks good is either picked after seeing the losers, or it is only
  positive because of the one +5x gap trade.
- **Sizing:** a smaller size on the risky trades (0.25 or 0.1 SOL instead of 0.5) never beats skipping them.
- **Liquidity cap:** skipping thin coins (low SOL depth) makes both rules worse. The big losers are not thin coins.

Every number is at 0.5 SOL, 6% round-trip cost and a 9 s lag, from the real tourney.py Trade fills. Times are UTC.

## Data
`bl25_cap.py` replays copies of the recordings through the real tourney.py (`--only smart_pb_dev,crowd_dip --dumpgate`, temporary
journal and status file, the live run's pinned wallet lists). It saves about 50 features at every signal.
- The live feed was copied first, and the copy was deleted afterwards.
- Trades still open at a recording's end are dropped.
- Trades held through our own outage ("blind") are dropped.

| slice | what | role |
|---|---|---|
| A | rec1 + rec2 (24 Nov) + tourney-feed (25 Nov 00:35-04:05) | the slice the rules are found on |
| D1 / D2 | rec-1125-* (25 Nov 08:38-13:06), split at the median signal | the test slices |
| E | copy of tourney2-feed (10:46-13:03, the live run's coins) | check that the replay matches the live board (overlaps D2) |

**Replay check:** E reproduces the live board exactly for smart_pb_dev: 25 trades, 72%, -0.475 SOL. crowd_dip gives 31 trades
here against the board's 29, because the feed copy is later than the board.

**One caveat for smart_pb_dev:** smartwallets.json was trained on data up to 09:39. So A and part of D1 are in-sample for the
wallet list, and only D2 / E are clean.

## Who the big losers are (net <= -30%, slices A + D)
**smart_pb_dev:** 86 trades, 14 big losers, -4.8 SOL. The 61 winners make +8.8 SOL.
- Almost all of them hit the -50% stop within 10-250 s of entry, with a peak of +0-22%. The pullback the rule buys is the start of
  a dump.
- 5 of the 14 had 90-100% of the last 10 s of SOL flow on the sell side (sr10 >= 0.9). The winners' median is 0.64.
- Graduated coins with a 50x+ run (CdGmFE, a 1,642 SOL cap) went to -100%.
- These do **not** separate them: smart-wallet count (median 5 vs 5) and smart buy size (0.74 vs 0.98 SOL max), dev state (the
  dump gate already removed the dev-sold-out coins), hour, time since the 5-min high (24 s vs 25 s), liquidity.

**crowd_dip:** 102 trades, 14 big losers (after dropping trades open at a recording's end), -5.9 SOL. The winners make +5.9 SOL.
- Most of them run the full 30 minutes ("no stop") and end -70% to -90%. Two are graduated 50x coins that rugged.
- They had **less crowd** than the winners:
  - 5-min volume / cap: 1.2 vs 1.5
  - buyers in 60 s: 70 vs 96
  - SOL in 60 s: 74 vs 107
  - fewer smart wallets: 3.5 vs 5.5
  - older: 189 s vs 105 s
- Only 3 of the 14 had volume >= 1.4x the cap, against 40 of the 70 winners.

## Strict test (found on A, tested on D)
The search tried every feature at 9 quantile thresholds, keep-above or keep-below, keeping at least 40% of A's trades. The
results below are its picks, scored on D.

**crowd_dip, volume >= 1.4x the cap.** This was the search's #2 pick on A. Its #1 pick, 2+ smart wallets, failed on D (63%,
-0.41 SOL). Replayed through the new tourney.py system:

| | A (found) | D1 | D2 | D (test) | E (live coins) |
|---|---|---|---|---|---|
| crowd_dip | n49 67% +0.10 | n29 69% +0.24 | n27 67% -0.28 | **n56 68% -0.05** | n30 67% -1.00 |
| crowd_dip_safe | n22 82% +0.67 | n16 81% +0.97 | n13 77% +0.65 | **n29 79% +1.62** | n12 83% +0.08 |

- Without its best trade, the test slice D is still **+1.34 SOL**.
- The neighbouring thresholds hold. From 1.2x to 1.8x, every slice A/D1/D2 wins 73-88% and makes money.
- On E, 1.2x is +0.42 SOL and 1.4x is +0.08 SOL.
- **Weak spots:** E has only 12 trades, and the #1 pick on A failed. Treat it as a forward paper test, not proof.

**smart_pb_dev.** The rules picked on A were depth < 34 SOL, top holder >= 4.2%, holders < 112, and 5-min volume < 264 SOL.
- On D they keep 37-43 trades at 62-68% and +2.7 to +3.6 SOL.
- Without the one +5x gap trade in D1, they are at -0.3 to +0.9 SOL.
- On D2 / E they are at -0.7 to +0.35 SOL.
- The rules that do clean up D2 / E were all read off the loser list after seeing every slice, so they are not out of sample:
  - skip graduated coins, or a run-up of 7x or more: D2 +0.27, E +0.03
  - skip sr10 >= 0.9 together with graduated coins: D2 +0.40, E +0.29
  - skip coins 180 s or older
- **Not added.** The criterion was 20+ clean out-of-sample trades without the gap carrying the result, and nothing met it.

## Sizing and the liquidity cap
- **crowd_dip, 0.5 SOL when volume >= 1.4x the cap, else 0.25 SOL:** A +0.39, D1 +0.84, D2 -0.09, E -0.46. Worse than skipping.
- **Same with 0.1 SOL instead of 0.25:** D2 +0.35, E -0.14. Still worse than skipping.
- **smart_pb_dev, 0.25 SOL when depth >= 34:** D2 -0.15, E -0.06. Still negative.
- **Skipping coins under X SOL depth (X = 20/25/30/40):** worse for both rules at every X. The big losers have average or larger
  caps, and their loss is a percentage dump, not slippage.

## Use
- `--only ...,crowd_dip_safe` adds the gated copy beside crowd_dip.
- It is a gate on crowd_dip's own first signal: a coin that fails the volume test is skipped for good. Firing instead at the first
  later moment when all the conditions hold gave 41 trades, 73%, +0.67 SOL on D, so the gate as tested is the better version.
- py_compile passes, and test/test_tourney.py passes (exit 0).
- engine.py, settings.json and up.sh were not touched. Nothing was restarted.

Files: `research/bl25_cap.py` (replay and features, `BL_ONLY` env picks the systems), `research/bl25_eval.py` (feature medians
and the pick/test search), `tourney.py` (`crowd_dip_safe`).
