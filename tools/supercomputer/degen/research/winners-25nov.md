# What profitable pump.fun traders see when they buy, and whether we can copy it (25 Nov 2026)

**Answer first:** the profitable wallets are real and they stay profitable from one day to the next. Their buy moment has a
clear chart picture. **Neither copying that picture nor copying the wallets makes money for us at an 8 s delay and a 7% round
trip.** Every rule and every copy variant comes out between about -1% and -12% per trade on the held-out data. The best rule
(R4 below) cuts the bot's current loss to roughly a third, but it is still negative. Their edge is speed, low cost and a few
very big winners. Our entry and our costs remove that edge.

All times are Athens. No trading, no browser, no orders. engine.py and settings.json were not touched.

## Data

| recording | Athens time | trades (clean) | coins | wallets |
|---|---|---|---|---|
| tourney-feed.jsonl | 25 Nov 02:35-06:05 (3.49 h) | 260,673 | 2,773 | 38,832 |
| rec1.jsonl.gz (cut at EOF) | 24 Nov 08:44-11:03 (2.32 h) | 699,132 | 5,574 | 67,815 |
| rec2-outside.jsonl.gz | 24 Nov 17:29-18:08 (0.65 h) | 64,496 | 1,211 | 19,930 |

The format comes from `stream.py` pack()/unpack(), read before writing anything. Rows are `["T", t, mint, buy, sol, tok, px,
mc_sol, user, creator, amm, prog, mayhem, slot]`. "H" lines are skipped. Cleaning: rec1 had 2,933 PumpSwap rows over 100 SOL,
and one wallet appeared to have "invested" 2M SOL. Any trade over 100 SOL is dropped, and so is any PumpSwap trade whose own
SOL/token price is more than 50% away from its recorded px. A few coins still jump 10x to 600,000x between two recorded prices
(rec2 `6uE71C`, rec1 `GNd4M5`), so every simulated gain is capped at +100%. The number of capped trades is printed with each
result.

## Method

1. **Round trips** (`winners.py trips`). For each (wallet, coin) pair, a round trip runs from the first buy until 90%+ of the
   tokens bought are sold. Its net is SOL out minus SOL in minus 2% of SOL in. Sells of positions opened before the recording
   are ignored. A wallet qualifies with **>= 15 round trips, net > 0, net > 0 in both halves** of the recording.
   - Tourney: 43,043 trips; 311 wallets with >= 15 trips; 176 net-positive; **77 positive in both halves**.
   - rec1: 103,852 trips; 1,044 with >= 15; 456 net-positive; **216 positive in both halves**.
   - **Persistence:** 55 tourney winners also had >= 15 trips on rec1, and **42 of those 55 were net-positive there** (a
     different day). Of the 19 study wallets below, 12 have >= 15 trips on rec2, and 11 of those 12 were positive there too.
2. **Study set:** the wallets that pass on both the tourney and rec1, with a median hold of 5 s or more. That gives **19
   wallets**. Holds of 1-2 s belong to bots such as `BwWK17` (3,473 trips, 93% win, 2.6 s hold); a buy 8 s late cannot
   follow them.
3. **Features** (`winners_feats.py`) are measured from the trades before each buy: price against the 5-min high and low, how
   long ago the 5-min high was, run from launch (mc / 28 SOL), coin age, mc, buy and sell SOL over 30/60/300 s, unique buyers,
   the largest single buyer's share of 5-min buys, the top-10 net holders' share of supply, the last four 15 s candles, and
   higher lows / lower highs over three 40 s windows. The same features were taken at the bot's `tourney_dip` entries
   (engine.py lines 93-110 base filter: age >= 60 s, mc >= 42, 15-30% under the 5-min high, net60 > 0, vol60 >= 2), at random
   trades on coins with mc >= 42, at random trades on any coin, and at buys of losing wallets (>= 15 trips, net < 0).
4. **Rules** (`winners_rules.py`) are built from the clearest differences. Each one is checked at every trade, one entry per
   coin per 300 s. Entry is at the first price 8 s after the signal. Exit is TP, SL or time, filled at the first price 8 s
   later. Cost is 7% round trip on 0.1 SOL. **The exits for each rule were picked on the tourney FIRST HALF only**, from a grid
   of TP 15-60%, SL 10-40% and time 30-300 s. The second robust choice was used rather than the extreme best. Everything else
   is held out.
5. **Copy-trading** (`winners_copy.py`, Alex's addition) is covered in its own section below.

## The 19 wallets (net SOL after 2% cost)

| wallet | tourney trips / coins | tourney net | tourney H1 / H2 | win% | rec1 trips | rec1 net | rec1 H1 / H2 | rec2 trips / net | median hold s (tour / rec1) | median size SOL |
|---|---|---|---|---|---|---|---|---|---|---|
| `ARu4…5SZn` | 149 / 61 | +111.13 | +91.58 / +19.55 | 76% | 384 | +270.88 | +202.26 / +68.61 | 39 / +76.53 | 52 / 177 | 0.39 |
| `ssss…xe7d` | 261 / 100 | +13.39 | +9.89 / +3.50 | 50% | 464 | +23.57 | +12.26 / +11.31 | 17 / +1.49 | 19 / 21 | 0.94 |
| `ssss…Q57E` | 497 / 129 | +15.04 | +10.71 / +4.33 | 46% | 887 | +18.63 | +10.33 / +8.30 | 45 / +6.81 | 15 / 14 | 0.38 |
| `STor…SPwk` | 118 / 57 | +4.28 | +2.72 / +1.56 | 60% | 258 | +18.60 | +6.25 / +12.34 | 15 / +2.44 | 30 / 40 | 1.05 |
| `6Z91…VtAb` | 19 / 17 | +17.56 | +1.64 / +15.92 | 47% | 44 | +4.38 | +2.47 / +1.91 | <15 trips | 11 / 14 | 2.96 |
| `EB4v…DMF3` | 64 / 33 | +3.83 | +3.10 / +0.73 | 47% | 369 | +13.19 | +9.22 / +3.97 | 25 / +4.89 | 23 / 56 | 0.44 |
| `EMKY…gqzc` | 334 / 111 | +1.73 | +1.65 / +0.08 | 49% | 786 | +15.27 | +8.38 / +6.90 | 33 / +4.39 | 24 / 25 | 0.34 |
| `E2x1…yeJb` | 93 / 59 | +9.12 | +7.77 / +1.35 | 63% | 226 | +7.62 | +6.58 / +1.04 | <15 trips | 37 / 37 | 0.49 |
| `nnnP…iU9p` | 207 / 64 | +7.13 | +3.92 / +3.21 | 49% | 535 | +8.70 | +7.16 / +1.54 | 24 / +2.57 | 37 / 28 | 0.62 |
| `nnnL…PSUA` | 640 / 136 | +5.16 | +3.53 / +1.62 | 47% | 1213 | +7.91 | +4.00 / +3.91 | 78 / +2.62 | 9 / 9 | 0.45 |
| `743w…xLb4` | 36 / 16 | +1.66 | +0.32 / +1.35 | 47% | 270 | +8.55 | +6.68 / +1.86 | 15 / +0.71 | 79 / 83 | 0.99 |
| `3qvu…tqKr` | 201 / 97 | +3.91 | +3.23 / +0.68 | 40% | 408 | +5.09 | +3.37 / +1.73 | 21 / +0.09 | 22 / 31 | 0.35 |
| `nnnF…rKti` | 257 / 83 | +2.67 | +1.84 / +0.82 | 46% | 516 | +5.12 | +3.06 / +2.06 | 22 / -0.37 | 23 / 24 | 0.52 |
| `G3A4…hcRL` | 87 / 61 | +2.33 | +2.12 / +0.21 | 53% | 215 | +3.86 | +0.80 / +3.06 | 16 / +1.17 | 15 / 10 | 0.95 |
| `13bE…rKK6` | 130 / 65 | +3.12 | +2.55 / +0.57 | 49% | 231 | +2.43 | +1.61 / +0.82 | <15 trips | 60 / 48 | 0.25 |
| `SQHK…7TZq` | 15 / 10 | +1.06 | +0.31 / +0.75 | 47% | 37 | +3.94 | +3.47 / +0.47 | <15 trips | 27 / 38 | 1.39 |
| `6ua7…ezw6` | 17 / 17 | +0.14 | +0.04 / +0.11 | 65% | 73 | +3.92 | +0.48 / +3.44 | <15 trips | 64 / 123 | 0.02 |
| `bumm…3UzK` | 36 / 12 | +0.11 | +0.01 / +0.10 | 75% | 78 | +1.46 | +0.56 / +0.89 | <15 trips | 12 / 9 | 0.50 |
| `EZHy…2TwF` | 28 / 26 | +0.25 | +0.15 / +0.10 | 43% | 32 | +0.85 | +0.42 / +0.43 | <15 trips | 16 / 16 | 0.29 |

None of the KOL wallets (kols.json, kol-rank.json) made this list. Only 5 KOLs had >= 15 round trips on rec1, and none had
that many on the tourney. The "ssss…" and "nnn…" vanity addresses look like trading-bot platforms.

**Where their money comes from.** These wallets make +37.7% per round trip on average on the tourney (+79.5% on rec1), but
their median is about 0%. The best 10% of their trips earn 136% of their total profit (277 of 204 SOL on the tourney, 545 of
424 on rec1), and the other 90% lose money. They win by cutting fast (median hold about 20 s) and by catching a few very big
runs, at about 2% cost.

## What the chart looks like when they buy (medians)

`win+` and `win-` are their winning and losing trips. "bot" means our tourney_dip entries.

| feature | tourney: winners | losers' buys | bot | random mc>=42 | rec1: winners | losers' buys | bot | random mc>=42 |
|---|---|---|---|---|---|---|---|---|
| mc (SOL) | 89 | 52 | 128 | 503 | 75 | 86 | 115 | 625 |
| run from launch (x) | 3.2 | 1.8 | 4.6 | 18 | 2.7 | 3.1 | 4.1 | 22 |
| coin age (min) | 1.8 | 0.5 | 3.2 | 6.3 | 3.3 | 2.2 | 11.8 | 20 |
| under 5-min high | -15.5% | -26.8% | -18.2% | -9.1% | -16.5% | -5.0% | -19.1% | -2.8% |
| above 5-min low | +45% | +51% | +45% | +33% | +48% | +52% | +42% | +21% |
| position in 5-min range | 0.65 | 0.43 | 0.56 | 0.71 | 0.62 | 0.77 | 0.54 | 0.83 |
| **seconds since the 5-min high** | **18** | 10 | **43** | 25 | **29** | 13 | **72** | 26 |
| **buy SOL last 60 s** | **23.2** | 7.5 | 15.1 | 24.0 | **16.9** | 12.6 | 11.3 | 7.3 |
| sell SOL last 60 s | 19.7 | 4.4 | 11.2 | 18.9 | 14.2 | 5.7 | 8.1 | 5.2 |
| buy share 60 s | 0.55 | 0.55 | 0.54 | 0.53 | 0.56 | 0.60 | 0.56 | 0.58 |
| **net SOL last 5 min** | **+9.8** | +0.8 | **+2.5** | +8.3 | **+9.0** | +8.7 | **+2.4** | +7.9 |
| **unique buyers 60 s** | **38** | 12 | **24** | 88 | **30** | 31 | **16** | 48 |
| largest buyer's share (5 min) | 0.11 | 0.39 | 0.12 | 0.10 | 0.10 | 0.15 | 0.12 | 0.13 |
| top-10 holders' share | 0.20 | 0.12 | 0.15 | 0.09 | 0.25 | 0.24 | 0.22 | 0.20 |
| green of last four 15 s candles | 1 | 1 | 2 | 2 | 1 | 1 | 2 | 2 |
| % last 15 s candle green | 55% | 50% | 58% | 61% | 54% | 59% | 60% | 63% |
| % higher lows (3 x 40 s) | 18% | 8% | 19% | 26% | 19% | 19% | 21% | 42% |
| % lower highs | 13% | 5% | 14% | 11% | 15% | 6% | 18% | 12% |
| their hold (s) | 18 | 9 | - | - | 22 | 26 | - | - |
| next 60 s best / worst (win+) | +27% / -4% | | | | +27% / -4% | | | |
| next 60 s best / worst (win-) | +8% / -17% | | | | +8% / -14% | | | |
| our sim TP25/SL15/120 at +8 s, mSOL per 0.1 | -6.7 | -8.3 | -4.5 | -4.5 | -7.1 | -9.5 | -2.3 | -8.1 |

Samples: tourney 3,131 winner buys, 3,566 loser buys, 181 bot entries, 3,986 random; rec1 6,931 / 3,821 / 448 / 3,974.

**The picture, the same on both days.** The winners buy a young coin (2-3 min old, 75-90 SOL mc, about 3x from launch) that
has just pumped about 50% off its 5-min low. They buy the **first pullback of about 15%, only 18-29 s after the top**, while
the flow is heavy and two-sided: 17-23 SOL bought in 60 s by 30-38 different wallets, about 9-10 SOL net in over 5 minutes,
and no single wallet doing the buying. Candle colour and higher lows do not separate them from anyone else.

**Where our bot differs:** it buys a similar depth, but 43-72 s after the top. That is a pullback that has turned into a
decline. It also buys with half the buyers and a quarter of the 5-min net inflow.

**The winners cannot read the next minute.** The median winner buy ends -2% (tourney) and -8% (rec1) five minutes later. What
separates their winning trips from their losing ones only shows up after the buy, so it cannot be used as an entry filter.

## Candidate rules: honest test

| rule | definition (from the stream) | exits (from tourney H1 only) |
|---|---|---|
| bot (today) | engine.py tourney_dip base filter | TP 60 / SL 15 / 120 s |
| R1 fresh pullback | age 1-10 min, mc 50-250, 10-25% under the 5-min high, **high <= 30 s ago**, >= 30% above the 5-min low, buy60 >= 12 SOL, **>= 20 buyers in 60 s**, largest buyer <= 20% | TP 60 / SL 15 / 60 s |
| R2 = R1 + last 15 s candle green | | TP 60 / SL 25 / 300 s |
| R3 flow | age 1-15 min, mc >= 50, **net300 >= 8 SOL**, >= 25 buyers in 60 s, range position 0.4-0.8, >= 8% under the high, largest buyer <= 20% | TP 25 / SL 15 / 120 s |
| **R4 = bot + high <= 30 s ago + >= 20 buyers in 60 s** | | TP 60 / SL 25 / 120 s |
| R5 ARu4 style | age >= 2 min, mc 200-600, 5-12% under the high, range position 0.3-0.7, top-10 <= 12%, >= 10 buyers in 60 s | TP 25 / SL 15 / 180 s (fixed; too few H1 signals to tune) |

Results are per trade on 0.1 SOL after 7% cost, in mSOL (1 mSOL = 1% of the stake). Entry and exit are both filled 8 s late.

| rule | tourney H1 (exits tuned here) | tourney H2 | rec1 H1 | rec1 H2 | rec2 (whole) |
|---|---|---|---|---|---|
| bot (today) | n 117, 27% win, **-8.7** | n 55, 38%, **-4.2** | n 207, 29%, **-7.8** | n 210, 27%, **-6.9** | n 70, 37%, **-3.0** |
| R1 fresh pullback | n 24, 42%, +8.4 | n 12, 33%, -1.8 | n 41, 37%, -8.7 | n 36, 31%, -7.9 | n 15, 33%, -4.8 |
| R2 R1 + green | n 17, 41%, +0.3 | n 8, 50%, -2.3 | n 28, 29%, -13.7 | n 27, 44%, -4.3 | n 9, 44%, -7.4 |
| R3 flow | n 49, 39%, +0.2 | n 26, 46%, -4.4 | n 73, 45%, -7.1 | n 68, 28%, -10.5 | n 26, 42%, -9.1 |
| **R4 bot + fresh + crowd** | n 38, 42%, **-0.8** | n 22, 45%, **-0.6** | n 57, 33%, **-4.3** | n 56, 41%, **-0.6** | n 24, 38%, **-6.3** |
| R5 ARu4 style | n 7, 43%, -6.4 | n 2, +6.1 | n 8, 12%, -12.7 | n 4, 0%, -8.8 | n 7, 71%, +4.2 |

Medians are negative everywhere, between -3 and -30 mSOL. Every positive average depends on one or two trades: taking out the
best trade turns R1's tourney H1 +0.20 SOL into +0.11, and everything else into a loss. Capped trades: bot 5 on the tourney
and 11 on rec1; R4 2 on the tourney and 2 on rec1.

**Best rule: R4.** Add two conditions to today's dip filter: the 5-min high is no more than 30 s old, and at least 20
different wallets bought in the last 60 s. On every period it loses less than the bot does today: -0.7 against -7.2 mSOL per
trade on the tourney, -2.5 against -7.3 on rec1, and -6.3 against -3.0 on rec2, the one period where it is worse. It takes
about a third as many trades. **It is not profitable. It is a filter that loses less, not an edge.**

## Copy-trading (Alex's addition), out of sample

The wallet list is built only on training data, and the copy is simulated only on held-out data. Signal **1w**: one listed
wallet opens a position on a coin. Signal **2w/N**: a second listed wallet opens on the same coin within N s of another
listed wallet's open (N = 30, 60, 120). Our buy fills 8 s after the signal at 7% cost. **The exits are ours, whatever the
copied wallet does** (Alex): TP +10%, +15% or +20%, with a 15% stop and a 300 s limit. The stop and time limit were fixed
before the test. One position per coin at a time.

Wallets qualify on training data with >= 15 trips (>= 10 on a half recording), net > 0, net > 0 in both halves of the
training window, and, in the hold>=5s variant, a median hold >= 5 s.
- Split A: train on tourney H1, test on tourney H2. **76 wallets** qualify (95 with any hold).
- Split B: train on rec1 (24 Nov morning), test on rec2 (24 Nov evening) and on the tourney (25 Nov). **188 wallets** qualify
  (228 with any hold).

mSOL per 0.1 SOL trade, hold>=5s list:

| test | signal | TP +10% | TP +15% | TP +20% |
|---|---|---|---|---|
| tourney H2 (A), 1st / 2nd quarter | 1w | n 418, -9.0 / n 12, -7.4 | -9.0 / -11.1 | -9.4 / -10.3 |
| | 2w/30 s | n 251, -6.8 / n 7, -3.5 | -7.0 / -3.5 | -7.0 / +0.6 |
| | 2w/60 s | -7.2 / -3.5 | -7.4 / -3.5 | -7.7 / +0.6 |
| | 2w/120 s | -6.9 / -6.2 | -6.8 / -6.2 | -7.3 / -2.6 |
| rec2 (B) H1 / H2 | 1w | n 171, -5.4 / n 212, -7.6 | -6.3 / -7.2 | -6.2 / -6.7 |
| | 2w/30 s | n 82, -5.6 / n 112, -7.3 | -6.5 / -7.0 | -4.7 / -7.6 |
| | 2w/60 s | -5.0 / -7.4 | -5.8 / -7.2 | -4.0 / -7.2 |
| | 2w/120 s | -5.0 / -6.4 | -5.6 / -5.6 | -4.2 / -5.5 |
| tourney (B) H1 / H2 | 1w | n 689, -9.2 / n 387, -9.8 | -10.2 / -9.8 | -10.7 / -9.6 |
| | 2w/30 s | n 431, -6.8 / n 251, -10.3 | -7.4 / -11.7 | -7.8 / -11.5 |
| | 2w/60 s | -6.9 / -10.2 | -7.5 / -11.2 | -7.7 / -11.1 |
| | 2w/120 s | -6.6 / -9.7 | -7.5 / -10.5 | -8.1 / -10.7 |

Win rates run from 28% to 44%. With the any-hold list, the least bad result is rec2 1w TP +20%: -2.2 / -3.7 mSOL over 237 /
292 trades. On the tourney the any-hold list is worse, at -10 to -12. On split A almost every copy falls in the first quarter
of the test window: tourney trades thin out toward the end of the feed, and only 7-12 signals fall in its last quarter.
**Every copy variant loses, with any of the three TPs, on every held-out period.** Requiring 2+ wallets helps a little
(about 2 mSOL better than 1 wallet) but does not get close to zero.

**Why, measured directly** (`winners_delay.py`): copying the 19 wallets' exact trips, with their own sell times, at 7% cost:
- +0 s: avg -3.7% (tourney), -3.1% (rec1), -4.1% (rec2)
- +1 s: about -7%
- +8 s: -7.5% / -7.4% / -8.0%

The whole gross edge we could capture is about +3-4% per trip, and it is gone after one second. Fixed exits cannot catch the
rare 10x trips that carry their profit.

## What failed, and what it means

- Copying the picture (R1-R3, R5) and copying the wallets both fail out of sample. R1 looked strong on the half it was tuned
  on (+8.4 mSOL, +24 before the cap) and lost on every other period. This is exactly the one-file trap the brief warned about.
- Candle colour, higher lows and lower highs carry no signal. Winners, losers, bot and random moments show the same values.
- What does carry signal, consistently: **how fresh the high is** (18-29 s for the winners against 43-72 s for the bot),
  **how many different buyers there are**, and **5-min net inflow**. Bringing the first two into the bot (R4) cuts its loss
  by 60-90% on the two large recordings.
- The constraint is cost and delay, not the pattern. At 7% round trip and 8 s each way, nothing tested here is positive. The
  winners pay about 2% and act inside one second. If a change to the bot is wanted now, R4 is the one that loses least. The
  next step with a real chance is lower cost per trade, not another entry rule.

## Files

All in `tools/supercomputer/degen/research/`. The pickles are written to the scratchpad and are not committed.
- `winners_load.py SRC OUT.pkl`: recording to a time-sorted trade table, with the cleaning described above.
- `winners.py trips REC.pkl OUT.json`: round trips and wallet table. Also holds the library: features, the bot filter and
  the simulator.
- `winners_feats.py REC.pkl TRIPS.json WINNERS.txt OUT.pkl`: features at winner, loser, bot and random moments.
- `winners_rules.py grid|test`: candidate rules, exit grid on H1, held-out test.
- `winners_delay.py`: copy-their-trips delay curve, and rules at delay 0/2/4/8 s.
- `winners_copy.py TOUR.pkl REC1.pkl REC2.pkl`: out-of-sample copy-trading.
