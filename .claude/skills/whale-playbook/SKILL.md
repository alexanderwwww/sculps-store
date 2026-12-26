---
name: whale-playbook
description: The habits of the whales we follow (Ninja, the Tier S/A/B/C wallets), collected from their real Hyperliquid fills with the time, price and size as evidence. Load before taking a side, when a whale card shows up, when Alex asks what a whale is doing or "can we copy him", and every time a whale does something new (add it here).
---
# Whale playbook (Alex 2026-11-22: "collect skills from whales too if you see some and always feed knowledge to the supercomputer")

Every entry is a habit seen in real fills (from daytrader /signals, Hyperliquid userFillsByTime and clearinghouseState),
with the evidence. A habit seen once is a note; seen three times it becomes a rule in drifting/SKILL.md.

## Ninja (0x1f250df59a777d61cb8bd043c12970f3afe4f925): the style we copy (drifting)
- Builds huge shorts in one burst at a level and holds: 22 Nov 19:04 Athens, 500 BTC in one minute at ~60,880–60,914,
  taking the position to 2,074 BTC short from 60,915 (liquidation 64,935).
- Takes partial profit into a flush, not at a target: 22 Nov 20:08, covered 74 BTC at 60,581 inside the sweep candle
  (−3.5% of the position), kept the rest. Seen 1×.

- Covers in huge clips INTO a spike: 22 Nov 22:51-22:54 Athens closed ~1,151 BTC short ($70M) at 60,853-60,932 while BTC
  ran from 60,600 to 60,950 (his own buying drove the green candle Alex called manipulation). Stopped our 40x HL short at
  60,949. Seen 1×. Read: a Ninja cover spike tends to mark a short-term top; wait for the fade, don't chase it.

## Tier S #2 (0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00): alt-basket shorter that times BTC
- Covers shorts into the drop in slices: 22 Nov 19:04–19:14, closed 13 + 20 + 16 + 22 + 86 + 32 BTC short at
  60,918 → 60,764 as BTC fell.
- Buys the sweep of the lows and flips long: 22 Nov 20:07–20:08, closed 70 BTC short at 60,679, then opened 99 + 106
  BTC long at 60,510–60,552 while the 20:05 candle swept the lows to 60,449; added 11 BTC long at 60,574 at 20:28.
  That is the sweep-fvg pattern done by a whale. Seen 1×.
- Sells longs into a whale-driven spike: 22 Nov 22:53-22:54 closed 64 BTC long at 60,893-60,933 (bought ~60,510). Seen 1×.
- Read: when Tier S #2 flips, the drop is probably done for now; protect shorts (move stops to break-even). We did this
  on HL #1 at 21:06.

- Same wallet holds a short basket across ~30 alts (22 Nov: SOL $14M from 72.26, ETH $11.7M from 1,687.9, DOGE $3.4M,
  XRP $3.4M, …, small longs in TRX, ZRO, ARB, JUP, SUI): a slow macro bear bet on alts while it trades BTC both ways.
  (Corrected 22 Nov 21:30: first written as two whales; /signals shows Tier S #2 = 0xecb63….)

## Does copying pay? Tested 22 Nov 2026 (copytest.py, 50 days of real fills, 15m candles, taker fees both ways)
Ninja, 75 bursts of opens >= $3M on BTC/ETH/SOL/XRP, entered at the close of the burst's 15m candle:
| Stop / target | Win | Net per trade |
|---|---|---|
| 0.5% / 1% | 25% | −0.47R |
| 1% / 2% | 30% | −0.20R |
| 1% / 3% | 25% | −0.11R |
| **2% / 4%** | **45%** | **+0.31R** (+22.9R total) |
But in the same 50 days BTC fell 28%, ETH 36%, SOL 41%, XRP 38%, and RANDOM shorts with 2% / 4% made +0.54R per trade
(Ninja's side mix at random times: +0.14R). So the profit came from the trend, not from Ninja's timing: copying his
bursts did no better than shorting at random in a crash. Tier S #2 and Tier A #10 had too few big opens to test.
Lessons: (1) tight stops lose to fees and noise, give trades room (2%); (2) the side matters far more than the entry;
(3) a whale is a read on the side, not a timing signal; (4) nothing here is "for sure": re-test before sizing up.
