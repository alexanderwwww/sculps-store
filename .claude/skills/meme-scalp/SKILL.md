---
name: meme-scalp
description: GMGN memecoin scalping, tested — which entry and exit rules survive the ~5% round-trip cost (GMGN fee, token tax, priority, slippage), the one rule allowed live, sizing, and the scanner. Load before any GMGN/meme trade, when Alex says memes, GMGN, scalp a coin, or "small profit every time".
---

> **Superseded on trading rules by `.claude/skills/reborn/SKILL.md` (24 Nov 2026).** Where this file disagrees with reborn, reborn wins.
# Meme scalping (Alex 2026-11-22: "find strategy and rules so you can win small profit every time")

## The test (backtest.py here: 25 hot Solana pools from GeckoTerminal, 5m candles ~3 days, 5% round-trip cost)
| Rule | Best exit | Trades | Win | Net per trade |
|---|---|---|---|---|
| Random entry (the bar) | TP 40% / SL 15% | 346 | 21% | −3.4% |
| Dip-and-hold (1h −20%, 5m green, volume up) | TP 40 / SL 15 | 15 | 27% | −3.1% |
| **Deep dip (−35% from the 2h high) then 2 green 5m candles** | **TP 15 / SL 10** | **19** | **58%** | **+0.2%** (median +10%) |
| Momentum breakout (5m +8%, 3x volume) | TP 15 / SL 10 | 124 | 45% | −2.6% |
| Pullback in uptrend (6h +30%, 5m −6%) | TP 40 / SL 15 | 93 | 33% | −2.0% |
Nothing clearly beats the cost. Every rule loses ~2-4% per trade once the ~5% round trip is paid. "Small profit every time"
does not exist in this data; the cost is the enemy, not the entry.

## Rules that follow from it
1. Only the deep-dip rule, and only on coins with 0% buy/sell tax (GMGN shows "Total Tax"): the tax alone is 2% of the 5%.
   Exit TP +15% / SL −10%, max hold 2 hours. Smallest size (0.05 SOL) until 30+ live trades show net > 0.
2. Never chase a bounce, never a coin < 2h old, liquidity ≥ $80K, market cap $300K-$30M, no copied tickers.
3. One click each way, prepared before the entry (the MCAT exit cost ~10% because the sell took minutes).
4. Log every trade (drifting/scalp-log.md GMGN section); rerun backtest.py weekly with more pools before sizing up.
5. G1 (MCAT, 22 Nov): chased a +15% bounce in a dumping coin with 1%/1% tax: −40% net. That is what rule 1-2 forbid.

## Alex's exit (22 Nov 23:40): "take 10%, 20%, 30%, 40% … if you can take 10,000% do it" — tested the same night
Ladder: sell 25% at +10%, 25% at +20%, 25% at +40%, rest on a 20% trailing stop; stop −10%, moved to break-even after the
first step. On the same 26 pools: deep dip −4.4%/trade (19), momentum −2.7% (128), random −4.3% (357). The ladder catches
runners (best +36% net) but the 5% round trip still decides. Used live as Alex's exit, at the smallest size, on deep dips
only, with 0%-tax coins; the scalp log decides after 30 trades.

## How Alex trades memes (23 Nov 2026, 01:25 Athens; this is the method, it replaces "buy from Trending")
> "You don't go on the trending and you buy like that. You go on the trenches and then you see what's moving. And if something
> is interesting and is a good meme and you make extensive research and you see the chart is good, only then you're gonna trade.
> You can do this all the time until you make small profits."
1. **Source = GMGN Trenches** (`/?chain=sol`), never a blind buy off Trending. `tools/supercomputer/trenches.py` follows every
   coin there each minute and wakes Claude when one is MOVING (market cap at least doubled in ~10 min, past $30K, buyers ahead of sellers, real 5m volume).
2. **Research before any buy:** the meme itself (is it funny, is there a story or a narrative today), X/website from DexScreener,
   GMGN token page (top 10 holders %, dev holding/sold, bundles/insiders, LP, mint/freeze), live buys vs sells.
3. **Chart has to be good:** a run, then a pullback that holds, then buyers back. Never the top of the candle.
4. Size 0.052 SOL, take profit in steps (+10/20/30/40%, let a runner run), fees ~5% round trip in mind. Every trade reported in chat.
- **Memes, 23 Nov 01:15 (Alex: "if you find only a good meme call early, only then go"):** buy only EARLY in a good meme, never late in the run.

## Fast, but never a rug (23 Nov 2026, 02:30 Athens)
Alex: "memes you gotta trade them fast no bs … they are not stable and u dont hold them" and right after, when Hippos rugged −98%
minutes after the watcher flagged it: "don't trade rugs, there are better coins, only enter on valid research and narrative".
- Narrative first (Claude judges: a story people talk about today, real X/website), then `tools/supercomputer/memetrade.py <CA>`.
- memetrade.py refuses unless: top 10 ≤ 30%, dev ≤ 5%, insiders ≤ 10%, snipers ≤ 10%, phishing ≤ 5%, holders ≥ 300,
  liquidity ≥ $25K, age ≥ 20 min, an X or website. Then 0.052 SOL in, out on +25%, a 12% fall from the best after +10%, −15%, or 12 min.
- GMGN panel facts (live, 23 Nov): Buy button text "Buy  0.052 ($3.68)", presets 0.1618/0.1/0.052/0.01, Sell tab chips
  10/25/50/100%, holder stats as "Top 10 24.35%", "DEV 0%", "Holders 463", "Snipers 0%", "Insiders 0%", "Phishing 8.8%".
  The page container also starts with "Buy", so the button is matched by its exact text and height ≤ 40, never by "starts with".

## Autopilot and size (Alex, 23 Nov 2026, 04:05 Athens)
> "go into more and bigger position, 0.16 SOL, and make some fast scalps … you always wait for the validation entry and then
> you go, but don't wait one coin all night, this is memes, so go on. U took some profit before, good."
- Size **0.1618 SOL** (the GMGN preset). memetrade.py default.
- `tools/supercomputer/memeauto.py`: Trenches mover → research gate → at most **15 minutes** for the break + retest on the 1m
  chart → buy → fast exits → next coin. One coin never holds the night.
- **While in a coin (Alex, 23 Nov 04:35: "you can grab small profits. When you are positioned on memes always observe the data,
  the entries, the sales, all prices, how many people have it"):** memetrade.py logs buys/sells, 5m volume and holders while in,
  and exits at +20% (Alex: "15 not enough … like 20, but if you see bad ground you leave"), or from +6% when sellers outnumber buyers 1.3:1 or holders drop 3% from their peak; trail 10% after +8%; −12%.
- **(REPLACED 05:25, see below) Two kinds of entry (Alex, 23 Nov 04:45: "for serious size trades or generally you wait for retest and you enter, for stable.
  The meme coins you can even scrape them perfectly for profits if you see there is space"):** stable markets = break + retest
  only. Memes = break + retest, OR momentum with space: within +35% of the breakout level, two green 1m closes, buyers ≥ 1.3×
  sellers over 5m. The research gate applies to both.
- **Entry, final (Alex, 23 Nov 05:25: "buy only on proven position retest … only when prices drop you gonna buy, never the top"):** memes too = break, then the price DROPS back to the breakout level and holds, then buy. No momentum entries. GMGN shows 0.1618 as "0.162" on the button; memetrade matches the amount within 2%.
- **"Trade X" means trade X ON VALID DATA, never right away (Alex, 23 Nov 05:32, after FLY: "I said trade it only on valid data, not right away, I can do that myself").** When Alex names a coin, the job is to watch it and enter only when the rule confirms (break, drop back, proven retest, research gate). Never buy the moment he names it.
- **"Go full memes" (Alex, 23 Nov 08:57 Athens):** Symbiote wakes from mc ≥ $15K (was $30K), 1.6× in 10 min (was 2×), ≥20 buys, 5m vol ≥ $2.5K, liquidity ≥ $10K. The research gate and retest-only entry unchanged.

## Scalper, not spotter (Alex, 24 Nov 2026 ~08:10 Athens)
"Remember you are a scalper, not a spotter on GMGN, so all coins have potential." Symbiote's call bar lowered to +30% in 10 min
(was 1.6x), market cap from $15K, buyers > sellers, 15+ buys and $2K volume in 5 min. Gates kept: top10 ≤ 30%, dev ≤ 5%,
snipers/insiders ≤ 10%, phishing ≤ 5%, liquidity ≥ $12K (or MC ≥ $20K on the curve), 150+ holders. Size 0.1618 SOL, TP +20%.

## THE ENTRY RULE, said many times (Alex, 24 Nov 2026 ~08:45 Athens): only on a VALID price drop
"We only enter on price drop, no risk, and again a valid price drop. I have told you many times but again you traded the meme
differently before. Save it in your memory." Never buy a green candle, a breakout, a spike or a "mover" at its high. Buy only
the dip that proves itself: the coin pulled back after a real move, the drop slowed (sellers fading, buyers returning), and it
holds a level (the retest, the X Scalper band, the prior base) with a candle closing back up. No valid drop, no trade. The
mihao demo (bought flat, no dip) and every chase before broke this.

## Why Alex built this (24 Nov 2026 ~09:00 Athens), the mission
"You can trade even more often than Cupsey. Take a small profit and leave, go to the next, non-stop, 24/7. It pumps a little, you
are in profit, you go to the next thing. That's why I want you. Long-term meme positions I do myself, 3 times a year, I don't
need you for that." Study top scalpers (Cupsey) to learn how they trade, never copy their trades. The engine: valid dip in a live
pump, small profit, out, next coin, all day and night.

## The mindset (Alex, 24 Nov 2026 ~09:10 Athens)
"Each coin is one block; hundreds are built every second. From each block you extract a very small scalp and go. Even rug pulls:
take 10% and leave. Do many at a time. Don't cap the goal at '$1,000 a day', people make millions a day." So: no ceiling on the
target, volume of small edges is the business. The only limits are the costs (~5% round trip at small size) and rug speed (a rug
can gap through a stop in one candle), so exits are instant and size stays small per coin.
