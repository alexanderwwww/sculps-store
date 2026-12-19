# Human-trader hypotheses for pump.fun scalping (running table, started 25 Nov 2026)

Alex, 25 Nov: "keep finding new systems, make assumptions, think like a human." Target: >= 70% wins and net positive out of
sample. Not re-tunes of old rules (dip, breakout, second leg, migration, staircase, copy-trading, ML, universes: see the other
files in this folder).

## How every row was tested (hyp25_build.py, hyp25_eval.py)
- **Data:** 24 Nov = rec1 (08:44-11:03 Athens) + rec2 (17:29-18:08). 25 Nov = tf tournament feed (02:35-05:46) + rec-1125-0838
  (10:38-12:25, read to the EOF error) + tourney2-feed (11:42-12:25, 44K duplicate trades of rec-1125 dropped). 1.63M trades,
  13,779 coins, 146,428 checkpoints (one per coin per 5 s, cap >= 30 SOL, >= 0.5 SOL traded in 60 s). Mayhem coins excluded.
- **Execution:** fill at the first trade >= 8 s after the signal (none within 60 s = no trade); exit fills at the first trade
  >= 8 s after TP / SL / time; gain capped +100%; a trade whose horizon passes the recording's end is dropped by horizon. Net =
  gross - 6% (0.5 SOL, Alex's size) and gross - 3%. One entry per coin per 300 s.
- **Exits searched:** TP 10/15/20/30/50/100% or "sell at mc 10x launch (280 SOL)" x SL 10/20/30%/none x 60/180/600/1800 s.
- **Split:** parameters AND exit picked on one day only (best avg at 6% with n >= 25, both halves positive preferred), then run
  once on the other day; coins seen on the tune day are removed from the test. Both directions were run.
  Halves: 24 Nov = rec1 first half | rec1 second half + rec2; 25 Nov = night (tf) | morning (rec-1125 + tourney2).
- Cells: n, win %, avg net % of stake per trade. "w3" = the same trades at 3% cost.

## The table
Forward = tune 24 Nov -> test 25 Nov. Reverse = tune 25 Nov -> test 24 Nov. Test numbers only (the tune-day numbers are in
`hyp25/all-eval.json` / `all-rev.json` in the scratchpad).

| # | hypothesis | why a human believes it | forward test (6% / 3%) | reverse test (6% / 3%) | verdict |
|---|---|---|---|---|---|
| H1 | organic crowd: >= 50% of buys are first-time buyers, many small buys, no wallet > 15-30% of buy SOL | real people, not one bot, means it keeps going | n130 39% -6.0 / -3.0 | n82 28% -26.1 / -23.1 | no |
| H2 | holder count growing and accelerating | more holders = more future buyers | n983 51% -6.9 / -3.9 | n281 44% -16.5 / -13.5 | no |
| H3a | retail sizes: median buy <= 0.1 SOL, 60+ buys a minute | retail FOMO wave | n198 35% -6.6 / -3.6 | n171 40% -18.7 / -15.7 | no |
| H3b | bigger fish: average buy size doubled vs the minute before | smart size arriving | n125 67% -4.0 / -1.0 | n90 57% -6.3 / -3.3 | no (close to 70% win, still negative) |
| H4a | first-time dev, dev still holding, young coin | serial launchers rug, a first-timer cares | n514 25% -12.3 / -9.3 | n408 44% -15.5 / -12.5 | no (worse than average) |
| H4b | serial dev whose previous coin ran 5x+ | proven dev brings his crowd | no pick (n < 25) | n19 21% -10.5 / -7.5 | no |
| H4c | serial launcher (3+ coins, none ran) | the fade: avoid; checked if it is worse | n16 25% -16.0 / -13.0 | no pick | confirms: avoid |
| H5a | copycat: 2nd/3rd coin of a narrative (same word within 1 h) | the trend is hot, late coins ride it | n41 46% -2.4 / +0.6 | n66 32% -17.4 / -14.4 | no |
| H5b | the original once 2+ copycats appear | copycats advertise the original | n24 33% -16.5 / -13.5 | n66 27% -10.6 / -7.6 | no |
| H6a | new all-time high right after a 50%+ dump | buyers proved they come back | no pick (n < 25) | no pick | too rare |
| H6b | near the high after a reclaimed 50%+ dump | same, entered on the hold | n17 24% +2.9 / +5.9 | n55 60% -1.2 / +1.8 | no (n17, wins 24%) |
| H7 | no big sell for 2-10 min, still rising, 15+ buyers | sellers exhausted | n144 68% -5.2 / -2.2 | n186 23% -9.6 / -6.6 | no |
| H8 | whale sell (>= 3 SOL) bought back 1.5x within 15-45 s, price recovered | someone strong absorbs | n65 51% -9.3 / -6.3 | n74 24% -8.3 / -5.3 | no |
| H9 | turnover: 5-min volume >= 0.5-1x the cap, cap >= 100 SOL | real money relative to size | n128 44% -2.4 / +0.6 | n127 68% +1.9 / +4.9 (halves -4.4 / +16.0) | weak (one direction, unstable halves) |
| H10 | fade the first 10x: young crowd entry, sell at cap 10x launch | take the life-changing run, not +15% | picks avoid the 10x exit: n185 40% -10.7 | n180 44% -14.3 | no (the 10x exit is never best) |
| H11 | the whole pump.fun market is net buying (10 min) | rising tide | n246 52% -8.1 / -5.1 | n505 42% -12.8 / -9.8 | no |
| H12 | snipers out: first 10 buyers hold <= 20% of their bag | the overhang is gone | n186 52% -6.6 / -3.6 | n131 42% -4.8 / -1.8 | no |
| H13 | sell exhaustion on a dip: sells per minute halved, buys steady | sellers dried up | n166 22% -8.8 / -5.8 | n112 20% -8.0 / -5.0 | no |
| H14 | seasoned wallets (10+ coins traded) buying, few fresh wallets | real traders, not bundles | n659 51% -7.3 / -4.3 | n291 47% -11.5 / -8.5 | no |
| H15 | holders rising into a dip (+20 holders in 60 s, 20%+ under the 5-min high) | accumulation on red | n217 66% -3.5 / -0.5 | n169 63% -0.2 / +2.8 | close, not alone |
| H16 | hour of day (3-h Athens blocks) | the US/EU sessions bring buyers | no test (25 Nov has no 15-18 h; 12-15 h only on 25 Nov) | 12-15 h: 25 min of data | untestable yet |
| H17 | volume ignition: 60 s volume 10x the quiet minutes before | a call / raid just hit | n35 29% -13.0 / -10.0 | n45 31% -0.9 / +2.1 | no |
| H18 | relative strength: up 15% while the market sells | it has its own buyers | n9 (too few) | n87 47% -14.0 / -11.0 | no |
| H19 | survivor (seen 30-60 min) at a fresh 5-min high, holders growing | old coin, new money | n4 (too few) | n123 29% -4.3 / -1.3 | no |
| H20 | community takeover: dev sold, holders still growing | the crowd owns it now | n17 47% -8.0 / -5.0 | n47 32% -6.6 / -3.6 | no |
| **H21** | **H9 + H15: real turnover AND holders rising into a dip** | money and new holders both arrive while it is red: a dip people are buying, not a dump | n71 56% -5.1 / -2.1 (pick TP50) | **n75 73% +4.4 / +7.4**, w/o best 3 +1.5, halves -1.4 / +16.8 | **pass in the reverse direction: added to the tournament** |

## H21 "crowd dip" in detail
**Rule:** cap >= 100 SOL; price 20-45% under the 5-min high; 5-min volume >= 0.5x the market cap; holders (wallets holding > 1
token) up by 10+ in the last 60 s; not mayhem. **Exit:** TP +15%, no stop, out at 30 min (plus the tournament's rug/stall end).
- Picked on 25 Nov only (reverse direction): n96, 75% wins, +1.8% (halves +2.1 / +1.5). Tested once on 24 Nov: **n75, 73% wins,
  +4.4% at 6%, +7.4% at 3%**, -1.4% / +16.8% by half.
- The forward direction picked a different exit (TP50) on 24 Nov and lost (-5.1%). Honest reading: the entry is a real
  improvement on the plain dip, the edge is thin and depends on the exit (TP 15% no stop is best; TP 10% or 20% is about +1%,
  any stop turns it negative because the stop sits in the noise).
- Neighbourhood (all data, one entry per coin per 300 s, TP15 no stop 30 min): 22 of 27 cells of turnover {0.3, 0.5, 0.7} x
  holders {5, 10, 20} x dip {15, 20, 25%} are positive at 6%; all at 3% except two. The 25%+ dip cells are the negative ones.
- What each part adds (same exit, all data): plain dip (cap >= 100, 15-45% under the high) n676 63% -5.7%; + turnover n310 73%
  +0.3%; + holders n239 74% +0.4%; both n159 79% +4.3%.
- **One trade per coin, as the tournament trades it** (first signal only): n108, **80% wins, +7.8% at 6%, +10.8% at 3%**, positive
  in all four periods: 24 Nov H1 n24 +2.2%, 24 Nov H2 n18 +19.7%, 25 Nov night n36 +3.8%, 25 Nov morning n30 +10.1%.
- **Full simulation in the tournament engine** (`tourney.py --only crowd_dip`, the real Trade class: 9 s lag, own-impact slip at
  0.5 SOL, one trade per coin, new launches only, no entry under 60 s): 25 Nov night (tf feed) **n14, 64% wins, -14.1% at 6%,
  -11.1% at 3%** (four rugs of -66% to -89%); 25 Nov tournament 2 (11:42-12:42) **n11, 73% wins, +6.9% at 6%, +9.9% at 3%**.
  Together n25, -4.8%. The tournament only enrolls new launches, so its entries are 1-3 min old coins, where one rug decides
  the night; in the research sim most of the edge on 25 Nov night came from coins born before the recording (n30, 80%, +4.5%).
  The 8 s vs 9 s lag alone flips single trades (EqTQMf: +7% vs -69%). Verdict stays "candidate, unproven": the live forward
  test decides.
- **Risk:** no stop. The losers average -44% (worst -94%: rugs). 34 of 159 trades lost. Eight wins of ~+9% pay for one loser.
  One bad day of rugs can wipe it. It needs the forward test before any real money.

## Status
- `tourney.py` has the new system `crowd_dip` (H21, exactly the rule above); `up.sh` lists it in tournament 2's `--only`, so it trades
  from the next restart. Coins now also count holders (`Coin.on_holder`, `Coin.holders_at`). Restart is left to the main session.
- Everything else in the table: no.
