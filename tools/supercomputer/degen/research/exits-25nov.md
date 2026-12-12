# Exits from order flow: crowd_dip and smart_pb (25 Nov 2026)

**Verdict: no variant passes. Nothing was added to tourney.py.** No exit built from order flow keeps the win rate and cuts the
big losers out of sample. The losers are decided at the entry, not at the exit.

## Method
- `exits25_cap.py` replays each recording through the real `tourney.py` (crowd_dip and smart_pb only, 0.5 SOL, 6%). For every
  signal it saves the 300 s before it and every trade for the next 3,600 s: price, side, SOL, wallet, tokens, holder count and
  the coin's impact median. It also saves the top-10 holders at the signal and how the coin ended.
- `exits25_sim.py` simulates the exits with the tournament's execution: entry at the first price >= 9 s after the decision, exits
  filled >= 9 s after the trigger, the coin's own slippage, and a coin that ends sells at its last price. **Check: 188 of 188
  closed trades match the live `Trade` class to within 0.2% gross.**
- `exits25_grid.py` tests one exit family at a time on top of the entry's own exit, then the best ones combined. Each set is
  picked on TUNE only and printed on TEST. It is run in both directions.
- Data: rec1 and rec2 (24 Nov), tourney-feed (25 Nov 00:35-04:05 UTC), and rec-1125-0838 (08:38-11:02 UTC, which also covers
  the tourney2-feed-1795599687 window without its cut-off end). The tourney2-feed copy is counted only after 11:02 UTC.
  - **early** = before 25 Nov 09:39 UTC, the cut-off of the smart-wallet list.
  - **late** = after that cut-off.
  - Trades cut off by the end of a recording are dropped.
- Families tested:
  - TP 8-25% and SL -15 to -40%
  - time 60-900 s, and a time stop that fires only while the trade is under water (20-300 s)
  - net flow over 15 or 30 s below -0.5 to -8 SOL
  - the biggest holder, or one of the top 3 or top 10, sells 10-60% of their bag
  - a smart wallet sells, or the dev sells
  - holder growth stalls over 30 or 60 s
  - the price loses the low of the signal bar
  - a volume-dried stop
  - a break-even stop after +5, +8 or +10%, and trails
  - half out at +8 to +15%, the rest on a trail
  - one more confirmation tick (wait 0-15 s, price still within 5% of the signal, net flow positive)

## Results (6% cost, 3% in brackets)
| system / exit | early | late (out of sample) |
|---|---|---|
| crowd_dip as it is now (TP 15%, 30 min) | n57 68% +2.4% (+5.4%) | **n16 50% -16.9% (-13.9%)**, losers average -51% |
| crowd_dip + time stop under water 120 s | n57 61% +2.7% | n16 44% -11.5% |
| crowd_dip best combination picked on early (confirm + TP 20% + volume stop) | n48 81% +6.1% | n12 50% -10.5% |
| crowd_dip + flow exit 30 s / -2 SOL | n57 49% +1.0% | n16 31% -14.6% |
| smart_pb as it is now (TP 15%, SL -50%, 10 min) | n66 71% +6.0% (+9.0%) | n26 54% +10.4% (+13.4%), **without the best trade -11.4%** |
| smart_pb + confirmation tick (5 s, price within 5%) | n60 68% +5.1% | n23 65% +12.7%, without the best -12.0% |
| smart_pb + SL -40% | n66 68% +5.5% | n26 54% +13.2%, without the best -8.5% |
| smart_pb + a smart wallet sells 0.5 SOL or more | n66 62% +5.2% | n26 54% +14.0%, without the best -7.7% |
| smart_pb + half out at +15%, trail 20% | n66 59% +6.9% | n26 46% +10.9% |

## Why exits cannot fix it
- **smart_pb losers fall in one leg.** Most of them are -10% within 0-12 s of the entry and -50 to -78% inside 20-130 s. With the
  9 s exit delay, every stop fills near the bottom. 41% of the winners also dip -10% first, and 23% dip -20%. Any stop, flow,
  holder or smart-sell trigger tight enough to cut a loser also cuts a winner.
- **crowd_dip winners take profit in a median of 33 s, and its losers bleed for 5-30 min.** A time stop cuts the bleed (loss
  average -51% -> -33%), but on late data half the entries never reach +15% at all. The entry stopped working out of sample:
  50% wins.
- **The worst trade is the same in every variant (-94%).** It is a rug inside the 9 s delay, and no exit can catch it.
- **The TP itself loses money.** Several "tp" exits net -1% to -14%, because the fill comes 9 s after the touch.
- **The late result for smart_pb is one gap trade** (a +5x jump inside the exit delay). Without it, every variant loses on late.

## What would have to change
The edge, if there is one, is in choosing the entry, not in the exit. The next step is to filter the entry on what is known at
the signal (crowd_dip late fails on the entry itself), and to collect more than about 25 late trades per system before trusting
any number. smart_pb's late sample keeps growing in tournament 2.

Files: `research/exits25_cap.py`, `research/exits25_sim.py`, `research/exits25_grid.py`.
