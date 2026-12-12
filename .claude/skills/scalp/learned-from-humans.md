# Learned from humans: 37 more scalper videos and 8 written guides, every concrete pattern tested (25 Nov 2026)

Alex: "Go on YouTube and learn, go read everywhere and learn, copy the learning method of humans: muscle memory, pattern
recognition, real brain." Target: a win rate of 60-70% and net positive after costs. Second goal: find what is not losing.
This file follows `research/youtube-25nov.md` and `research/youtube-videos-25nov.md`. Those two already covered 21 videos and
the dip, RSI, break-of-the-low, dev-sell and floor rules, so none of that is repeated here.

**Answer first: no survivor. Nothing was added to tourney.py or up.sh.**
- 10 new patterns were tested in 2,900 cells (pattern variant x exit).
- Picked on TRAIN, not one cell reaches 60%+ wins with net >= 0 on TEST with 30+ trades.
- Not one cell holds 60%+ wins with net >= 0 in both periods.
- The win-rate trap is the same as before. "TP +15%, no stop, 30 min" gives 70-80% wins on TRAIN for flag, ema_cross,
  final_stretch and velocity. On TEST the wins fall to 50-60% and a few -60..-90% losers make the net -12% to -18% per trade.

## Test (the same for every row)
- **Data:** the merged recordings in `degen/research/proven/` (`load.py`: 3.31M de-duplicated chain trades, 24 Nov 08:44 to
  25 Nov 22:24 Athens). Non-mayhem coins with 20+ trades only: 4,696 coins.
- **Fills:** `proven/sim.py`, the same as tourney.Trade: entry at the first print >= signal + 9 s, exit at the first print
  >= decision + 9 s, own impact at 0.5 SOL. Cost is 6% on the curve, and 5.6/4.7/3.0% on PumpSwap by cap (the deep-pool table).
- **Split:** TRAIN = the first 60% of the trades (to 25 Nov 13:53 Athens), TEST = the last 40%, also cut into halves h1/h2.
- **Trades:** one trade per coin per variant (its first signal).
- **Pass rule:** chosen on TRAIN; TEST n >= 30, win >= 60%, net > 0, and still > 0 without its best 3 trades.
- **Exits:** 30 per entry: TP 15/30/50% x SL 10/20/35% x 2/5/15 min, plus TP 15/30% with no stop for 30 min, plus a 15% trail.
  Flag and double bottom also got their own measured-move target and a stop at the pattern low.
- **Scripts:** `tools/supercomputer/degen/research/humans/` (`hum.py` the patterns and the test, `rep.py` the train pick, `both.py`
  the 60%-win scan). Run: `PAT=flag SLICE=0:8 python3 -I hum.py <dir with trades.pkl, creates.pkl> out.json`.

## Results, win rate first (TEST = after 25 Nov 13:53 Athens; avg = net per trade after cost)
| Pattern (source) | Rule as measured | Train pick, train | **Test win** | Test avg, SOL @0.5 | Verdict |
|---|---|---|---|---|---|
| **Bull flag** (DEXTools, coin360, marketmasters dev.to) | pole +30/60% in <= 2 min, flag 3-16 bars of 15 s retracing 20-50% / 38-62% of the pole on volume <= 0.5/0.8x the pole's, breakout close over every flag high on >= 1-1.5x flag volume | 71% / +2.3% n48 | **50%** | -12.0%, -2.15 (n36) | dead. Median test cell 32% win, -8.6% |
| **KOTH** (Will's Pump.fun doc; Dave Maxxer: KOTH ~35% of the curve) | curve progress first crosses 30/40/50%, coin >= 60 s, 60 s volume >= 0/5/15 SOL | 56% / +2.1% n82 | **41%** | -8.4%, -1.63 (n39) | dead |
| **Curve velocity** (solanatools: 20% of the curve in 5 min = strong; arXiv 2602.14860) | 20/30% of the curve reached at age <= 3/5 min | 47% / +13.7% n30 | **37%** | -14.6%, -1.97 (n27) | dead. Sajad (GMGN video): coins that bond in a minute are usually scams; the data agrees |
| **Final stretch** (solanatools "pre-graduation 50-80%"; fomo; Vladify filters) | curve crosses 70/80/90%, with or without 10 SOL in 60 s | 78% / +1.4% n64 | **56%** | -18.3%, -5.03 (n55) | dead (closest high-win line, see below) |
| **Migration-line reclaim** (gist.ly summary of ZiOn5jBKixg: "draw a line at 69K") | after graduation, the price dips >= 5/12/25% under the graduation cap (411 SOL), then a print back over it | 46% / -5.9% n44 | **40%** | -6.8%, -1.42 (n42) | dead |
| **Dev buy >= 1 SOL** (gengengen dev.to: "52.7% win, +40 SOL/h", 0 s lag, 1 h in sample) | the creator's opening buy >= 1/2/3 SOL, enter at the create (+9 s) | 28% / -12.0% n475 | **30%** | -8.1%, -11.2 (n277) | dead. Our 9 s lag removes their sniping edge |
| **EMA cross on 15 s bars** (Leah Farnsworth: "5 s/15 s EMA cross buy signal"; Kilo/Koda/Vladify fee filters) | EMA 5/13 or 9/21 crosses up, close over both, bar volume >= 0.5/2/5 SOL, cap 100-2,000 SOL, >= 25 SOL traded (~0.3 SOL fees), coin <= 70 min | 75% / +4.8% n65 | **60%** | -15.6%, -3.66 (n47) | dead. 60% win, but losing |
| **Double bottom** (MemeCoinNinja; Sajad "higher low") | >= 30/50% under the prior high, low 1, bounce >= 10/20% (neckline), low 2 within 3/6%, close over the neckline | 26% / -9.7% n51 | **30%** | -6.6%, -1.75 (n53) | dead |
| **Round-number breakout** (starwifpump: 20K, 40-50K, 100K are resistance; "coins that break 100K go") | under $20/50/100K (SOL $70) for >= 2/10 min, then a print 2% over it | 26% / -6.9% n31 | **36%** | -5.5% (n14, too few) | dead, and rare |
| **Volume anomaly** (Rainy Rave: "a red volume spike on a small candle means it goes up") | 1 m bar volume >= 4/8x the prior 10, body <= 3/8%, red or any | 29% / -4.8% n99 | **34%** | -8.8%, -1.55 (n35) | dead |

**60%+ win and at least flat (Alex's flag):**
- **Picked fairly: none.**
- **Seen with hindsight on TEST (not tradable, listed so it is not rediscovered):**
  - `ema_cross 9/21, vmin 2 SOL, TP 50 / SL 35 / 5 min`: TEST 64% win, +17%/trade, +3.1 SOL (n36). The same cell lost on TRAIN:
    29% win, -8.4%.
  - `final_stretch p 0.7 + 10 SOL/60 s, TP 15 no stop 30 min`: TEST 75% win, +1.6% (n48), but -0.56 SOL without its best 3.
    TRAIN 71% win, -4.5%. This is the closest thing to "not losing": high wins in both periods, net near zero. It is still
    negative on TRAIN and without its best 3, so it fails the rule.

## The patterns that could not be measured on our tape (most of what the videos actually do)
- **Narrative and attention.** Alex Choi, Orangie, TILLA, Daumen, Decu, Sebastian, Crypto Shifter, Monty and Kilo all buy because
  of the story: a tweet's views, a TikTok going viral, a KOL in it, a coin that is "the runner" of its narrative, an X community
  with the contract address pinned. Alex Choi: "No technical analysis. Memecoins are pure attention markets." This edge is in
  X/TikTok, not in the trade stream; it is what the Grok scout exists for.
- **Technical analysis only on big, old coins.** TILLA: technical analysis works only on migrated coins that "held over a million
  market cap after like 48 hours"; below 50K "you're going to get rinsed". Sajad (charts): "wave 2" pullbacks on coins that
  already reached $500K-5M. Rainy Rave reads volume anomalies on 1 h charts of $10M+ coins. Our recordings hold very few such
  coins. The earlier swing study (`research/swing-25nov.md`) tested established memes and found nothing in a falling market.
- **Selling in clips.** Razzo, Alex Choi, Daumen, Kavo and Leck sell 10-25% at a time ("take initials"). That is an exit for
  runners, not a scalp. Exit "half" in tourney.py already tests the closest form.

## Filters the videos agree on (numbers as they said them)
- **Minimum market cap:** $7-13K (Vladify 7K, Alex Choi 10-13K, Koda 3.5-6K, Sajad "under 25-30K is dead").
- **Global fees paid:** new pairs >= 0.2-0.4 SOL (VeyraTrade 0.2, Vladify 0.3, Kilo 0.4, Koda 0.3); final stretch >= 0.5;
  migrated >= 2 SOL (Koda). Vladify: a $61K coin with 0.6 SOL of fees is "100% bundled".
- **Age:** new pairs max 5-15 min (Koda 5, Kilo 15); final stretch max 60-70 min (Koda, Vladify); migrated max 2 h (Koda).
- **Holders:** top 10 <= 40%, dev <= 5-10%, snipers <= 30%, bundles <= 50% (Koda); dev > 5% means no buy (Uche Crypt).
- **Settings:** slippage 30-40%, priority and bribe 0.001-0.03 SOL. The fee warning repeats everywhere: "In the Trenches" at
  0.1 SOL: "a single buy will cost you 0.02 and a sell the same, that's already 50% of the ape gone". fomo: terminals charge
  up to 5% a click. This is the same cost wall our 6-7% round trip hits.
- **What they refuse:** coins that bond within a minute (Sajad), bundled launch candles, wallets that buy and sell within 10 s
  (Crypto Smith), copy trading low caps ("his buy alone moves the price 30-50%... at your expense", Crypto Smith; matches our
  copy test).

## How they say they learned (the "human learning method")
- **Screen time:** "the first year I was trading 10, 12, 14 hours a day... thousands of hours" (Orangie, RUFnm5LW_ZM). fomo:
  "competing with kids who sit at the computer 16 hours a day". Bez Trades' title alone claims 1,500 hours.
- **A journal after every trade, winners and losers.** Alex Choi asks four questions after each trade: what was the narrative,
  why did I buy where I did, why did I hold as long as I did, why did I sell where I did. Then: what to do better, and what went
  well. Kilo: "I journal every day... a bad trade, yes, you're going to journal it; a great trade, you better journal that".
  Sebastian: "when you lose, you write down... why the trade didn't work". The youmind degen guide: entry, reason, cut, result,
  plus a weekly audit of trade count, total fees and slippage, and whether each position still matches its thesis.
- **Paper first:** Koda names a paper-trading sniper site. Kilo and Orangie learned by trading small, live.
- **Pattern recognition in quiet markets:** the fomo.family six-figure trader says to use slow periods to "develop pattern
  recognition".
- **What we copy from this.** `degen/memory.py` is already the journal plus the pattern memory: every closed trade is
  remembered as its entry picture plus its result, and k-nearest recall runs before each entry. What the humans add is the
  four "why" questions. Our journal rows should carry the reason for the buy, the hold and the sell, which tourney.py already
  writes (`why`, `why_out`). They also say a journal is reviewed weekly, against fees. No new code was needed.

## Hype and course selling (marked, not built on)
- **Affiliate or course links in the video:** Alex Choi (Fortune Collective, Axiom code), Leah Farnsworth (her own bot's "runner
  score"), Sajad (GMGN raffle), Crypto Smith (raffle), Crypto Shifter ("$2,387,834, I'm 18, dropped-out millionaire"), Uche Crypt,
  VeyraTrade, Koda, starwifpump (Axiom discounts), and fomo (its own terminal).
- **Profit claims with no wallet shown:** the gengengen "+$4,000/day" bot (one hour, 0 s lag, sells an API), the marketmasters
  "72% bull flags" (its 83% is 12 trades; it sells alerts), and the Leah Farnsworth "proven results".
- **Honest ones:** Vladify ran a dev-sniping bot for 24 h, sniped 2 coins and made nothing: "manual trading wins". The
  gengengen author admits part of his result is "luck in a nice suit" and that an earlier 74%-win set-up lost money. That is
  our finding too.

## Sources
**YouTube transcripts.** Downloaded with yt-dlp's `web_embedded` player client; the other clients answered "sign in, not a
bot" or 429. All are new, not among the 21 in `research/youtube-videos-25nov.md`. Views are at the time of the search.
1. [Full Crypto & Memecoin Trading Course In 2026](https://www.youtube.com/watch?v=Q4Y0eIsNarU), Alex Choi, 639K
2. [The World's Shortest Memecoin Trading Guide](https://www.youtube.com/watch?v=nI_sejt9EpY), Alex Choi, 555K
3. [Learn To Read The Chart & Scalp Quickly](https://www.youtube.com/watch?v=WH4nXuTBi80), Day Trading Addict, 568K (index scalping: trend + swing-low support, 2:1)
4. [How To Use GMGN.AI Trading Bot](https://www.youtube.com/watch?v=ij8JFfuLe-A), Sajad, 236K
5. [How To COPY Good Solana Memecoin Traders](https://www.youtube.com/watch?v=Q0gu9yH2O0s), Orangie, 200K
6. [How I Make $500/Day Trading Memecoins](https://www.youtube.com/watch?v=RUFnm5LW_ZM), Orangie, 153K
7. [How to Trade Memecoins with Photon](https://www.youtube.com/watch?v=09Y-a9sBhrA), Crypto Gorilla, 120K
8. [Full Memecoin Trading Guide for 2026](https://www.youtube.com/watch?v=85-qG_F9X0w), Vladify, 94K
9. [How to Trade Memecoins on Axiom](https://www.youtube.com/watch?v=0m2IR52DvuY), VeyraTrade, 90K
10. [How To Make $200 DAILY on PUMP.FUN](https://www.youtube.com/watch?v=xOdNhgQUKnQ), Uche Crypt, 79K
11. [How to Trade Meme Coins in 2026 (Full Course)](https://www.youtube.com/watch?v=g0cbPGqKH4o), fomo, 73K
12. [Watch Me Make $18,540 Trading Memecoins (LIVE)](https://www.youtube.com/watch?v=zc9YLvfjoAU), Orangie, 70K
13. [4 Years of Memecoin Trading in 17 Minutes](https://www.youtube.com/watch?v=FYf28QaZMUY), Kilo, 60K
14. [How To Make Crazy Gains with Memecoins (Sniping)](https://www.youtube.com/watch?v=JUafjdTEWko), leensx100, 59K
15. [How To Use GMGN AI To Make $500 EVERY Day](https://www.youtube.com/watch?v=_8118Rj8Giw), Crypto Smith, 48K
16. [Turning $20 Into $20,000 (PumpFun Challenge)](https://www.youtube.com/watch?v=qE6tdH8L5rw), In the Trenches, 48K
17. [How to Snipe Memecoins Before Anyone Else](https://www.youtube.com/watch?v=SLnbbx0oKVI), starwifpump, 46K
18. [Sniping vs Trading Memecoins](https://www.youtube.com/watch?v=mrZWBGWU0Uo), Vladify, 44K
19. [1 SOL to 100 SOL Memecoin Challenge EP.1](https://www.youtube.com/watch?v=0iWbvVB8ZBw), starwifpump, 37K
20. [Trading Memecoins With Just $35](https://www.youtube.com/watch?v=zvHCVN3zj5o), Razzo, 37K
21. [PUMP.FUN BONDING CURVE: DEEP DIVE](https://www.youtube.com/watch?v=geUxzPUIc-g), Dave Maxxer, 31K (KOTH at ~45 SOL, 35% of the curve)
22. [Turning $10 Into $250 Trading Memecoins](https://www.youtube.com/watch?v=nUqa_FDCb3k), Monty, 27K
23. [These 2 Strategies Made Me $200,000 in 7 Days](https://www.youtube.com/watch?v=x-ftKnGzTho), Sebastian Orellana, 27K
24. [How I Made $70K Last Week (9 Memecoins)](https://www.youtube.com/watch?v=31AeGqX56jo), Daumen, 26K
25. [How to Trade Memecoins With 0.1 SOL in 2026](https://www.youtube.com/watch?v=NL40BKxdb0A), starwifpump, 25K
26. [I Use This Strategy To Find Easy Meme Coin 2X's](https://www.youtube.com/watch?v=pERD-Qr9sDk), Sajad, 23K
27. [The ULTIMATE Guide to Scalping Memecoins](https://www.youtube.com/watch?v=qPpsvnoZbEU), starwifpump, 23K (psychological levels)
28. [How To Read Memecoin Charts For Beginners](https://www.youtube.com/watch?v=Ybl1wQ--MsE), Sajad, 21K
29. [A Realistic Day of Memecoin Trading in 2026](https://www.youtube.com/watch?v=eTQPfNOt6xM), starwifpump, 18K
30. [How to Trade Memecoins with 0.1 SOL](https://www.youtube.com/watch?v=78ucliooMs0), Koda, 17K (full filter set)
31. [The GMGN Strategy That Made Me Over $2,387,834](https://www.youtube.com/watch?v=hd9FaCAAlL0), Crypto Shifter, 16K [HYPE]
32. [How to Trade MEMECOINS with Volume ANOMALIES](https://www.youtube.com/watch?v=ZpypKH2nQpQ), Rainy Rave, 15K
33. [6 Steps to ACTUALLY Master Technical Analysis for Memecoins](https://www.youtube.com/watch?v=XDgtbMYytlE), TILLA, 9K
34. [This Simple Meme Coin Scalping Strategy Finds Runners](https://www.youtube.com/watch?v=A3M4UNsRVJI), Leah Farnsworth, 3K [sells a bot]
35. [How Decu Made +$10k Scalping Solana Memecoins](https://www.youtube.com/watch?v=YK_P0lceER8), Decu, 1K (a live stream, narrative calls)
36. [Double Top and Double Bottom in Meme Coin Trading](https://www.youtube.com/watch?v=bLLAVeYFdqk), MemeCoinNinja
37. [3x to 10x Meme Coin Trading Strategy for 2025](https://www.youtube.com/watch?v=ZiOn5jBKixg), the migration-line method (also read as the [gist.ly summary](https://gist.ly/youtube-summarizer/3x-to-10x-meme-coin-trading-strategy-for-2025))

Not fetched (no subtitles came back after 3 rounds): Bez Trades (1,500 Hours, If I started from 0), Megga, Orangie 2026 course,
insentos, Ethan Prosper LIVE.

**Written:** [gengengen, dev.to pump.fun bot](https://dev.to/gengengen/my-pumpfun-bot-makes-4000-a-day-here-are-the-4-numbers-51oa) ·
[solanatools pump.fun strategy](https://solanatools-io.pages.dev/blog/pump-fun-trading-strategy) ·
[marketmasters bull flags](https://dev.to/marketmastersai/the-complete-guide-to-trading-bull-flags-in-crypto-340-returns-6lg) ·
["Will's analysis", Pump.fun KOTH entries (Google Doc)](https://docs.google.com/document/d/1j7GaHFDEfidnnghfG01N_9RtXfJXUtFEExW_wueNQs4) ·
[fomo.family six-figure trader](https://fomo.family/blog/learn/memecoin-trading-strategies-lessons-from-six-figure-trader) ·
[youmind degen guide 2026](https://youmind.com/landing/x-viral-articles/degen-guide-2026-memecoin) ·
[Marino et al., arXiv 2602.14860](https://arxiv.org/html/2602.14860v1) ·
[kooroot pump.fun bot research](http://kooroot.dev/projects/pumpfun-bot-research) (qualitative only, no numbers).

## What it means
1. The tenth family of chart rules tested this week loses after 9 s and 6% cost. The pattern of failure is the same each
   time: TRAIN finds a 70-80% "TP +15%, no stop" shape that pays a little, then TEST wins less and is eaten by 3-5 deep losers.
2. The humans who win, by their own words, win on narrative and attention plus speed. The chart is used for timing on coins
   they already chose. Our tape has no narrative input, so the next lever is the Grok/X scout, not another chart rule.
3. The one shape worth watching forward stays crowd_dip_safe (another agent is validating it in `research/cds/`).
