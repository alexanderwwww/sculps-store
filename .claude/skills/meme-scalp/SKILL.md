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

## DEGEN, the real-time engine (built 24 Nov 2026, `tools/supercomputer/degen/`)
- **Data:** PumpPortal's trade stream needs a funded API key since 1 May 2026 and costs 0.01 SOL per 10,000 trades (read live 24 Nov), so every pump.fun curve trade and PumpSwap trade comes from the public Solana node's logs (`stream.py`), decoded with pump.fun's own IDLs. Checked: curve price vs fill 0.5%, PumpSwap 0.7% (PumpSwap price = (pool quote + virtual_quote_reserves) / pool base). ~60-110 trades/s. The public socket drops every 3-7 min: 0.7% of the time missed.
- **Law in code:** `systems.valid_dip` = a live pump (`core.phase`, not distribution/dead), a real move >= 25%, pullback 8-45% under the peak, sellers fading and buyers back, no sell burst right now, a level held (base top / 61.8% / X Scalper band), a 15 s close back up. ANDed into every entry. Rug signs are features + instant exits, not refusals (Alex: "get 10% and go").
- **Alex's settings (latest, 24 Nov ~10:45 Athens):** smallest preset (pick 1, read live), 1 coin at a time, 0.3 SOL day floor only, NO pauses he did not ask for, no re-entry into a coin that lost today, never a coin Grok says avoid, buyers ahead in the last 60 s, expected move >= 3x the round trip, TP 12% / stop 8% / trail / 90 s.
- **What 1.77 h of live data said (5% round trip, honest):** every entry system loses after costs on any real count (`reports/lab-24nov.txt`); the plain bracket beats the instant sell-burst exits (those cut near 0% and pay 5% each time); the calculated model looks great in-sample and is mixed out-of-sample. The final settings: 10 trades in 1.77 h, +5.3% avg but first half -6.2% / second +16.7% and one +70% outlier: NOT proven. reborn's law (both halves positive) is not met.
- **The public scalpers (372 kolscan wallets, 181 round trips in the recording):** 47% win, median -1.7% per trip, profit from the fat right tail; they trade ~$5.7K caps on the curve, coins ~60 s old, ~1.5 SOL, ~70 s holds. Winners bought 20% under the 5-min high after a 5-min drop; losers bought near the high after a rise: the dip law holds for them too. In $20-100K they LOST (26 trips, 27% win). Cupsey (2fg5QD1e…) did not trade in the window; his address gets ~1,000 failed transactions per 2 minutes, so the public node cannot page his history.
## Deeper chart read (24 Nov 2026, ~11:00 Athens; Alex: "read the charts more and learn deeper")
Data: rec1.jsonl.gz, first 1.96-2.07 h (576,707 trades, 1,609 coins). Fills +4 s, exits +3 s, 5% round trip, live exits
(TP 12 / SL 8 / trail 7.2-4.2 / 90 s / dev sell / whale dump). Gross capped at +100% (price glitches). Full output:
`degen/reports/deeper-24nov.txt`, scripts `degen/research/`, the score `degen/gut.py` (+ `gut_model.json`).
- **KOL trips (185 with a readable chart), winners vs losers, medians:** under the 5-min high -26% vs -15%; place in the 5-min
  range 0.43 vs 0.74; last 15 s candle red vs green; net flow last 15 s -0.14 vs +1.79 SOL (winners bought while sellers were
  still hitting); 60 s move -3.8% vs +7.7%; 5 min move -21% vs +23%; dip 35 s old vs 16 s; the pump before it 31 s vs 59 s;
  volume rate on the dip vs the pump 0.44 vs 0.62 (quiet dip); low of the dip 7.7 s vs 3.0 s ago; cap $5.1K vs $7.2K.
  The SAME for both: higher low yes, 1 earlier dip, small wick, dip sell share 0.60, coin age ~80 s.
- **Their entries with OUR exit and latency lose:** 28% win, -6.9% avg. Their edge is their own exit (hold ~70 s, ride runners), not something we can copy at +4 s.
- **Every dip moment (20,545, 529 coins, every 5 s >= 5% under the 5-min high after a >= 15% pump):** gross -1.5% avg at our
  latency, -0.6% even at 0 s latency. Every quintile of every feature (depth, speed, dip vs pump volume, buyers/sellers, age,
  bonding progress, higher low, wick, earlier dips, cap) nets -4% to -10% in both halves. Nothing separates by 5%.
- **Exits do not rescue it:** TP8/SL8/60 s -5.5/-5.8%, live -5.9/-6.0%, TP20/SL12 -6.3/-6.2%, TP30/SL15/180 s -7.6/-7.3% (live caps, h1/h2).
- **Candidate rules, live caps $20-100K, one position at a time, no re-entry into a loser (h1 | h2):**
  live-like dip (8-45%, move >= 25%, buyers ahead 60 s, green 15 s) n 11, 0%, -6.0% | n 18, 33%, -7.1% ;
  R1 KOL dip (>= 20% under, dip >= 30 s, sellers in last 15 s, quiet dip) n 7, 57%, +2.6% | n 4, 25%, -3.7% ;
  R2 red-candle deep (20-45% under, red 15 s, 5 min down) n 5, 0%, -12.9% | n 9, 33%, +1.1% ;
  R3 2nd+ dip, higher low, wick >= 25% n 5, 20%, -6.4% | n 6, 33%, -2.5%. All caps: R1 n 23, -4.5% | n 21, -4.6%. NONE positive on both halves.
- **Gut score (gut.py, logistic on all features, fit h1):** AUC 0.61 fit / 0.59 unseen: a real but weak read. Live caps, trades:
  top 30% n 19 -3.1% | n 24 -4.2% (~20/h); top 10% n 15 -3.4% | n 17 -6.9% (~15/h); top 2% n 7 -13.1% | n 12 -1.9%.
  No threshold is net-positive on both halves. NOT wired into the engine (untested live).
- **Gates (chain proxies, only coins seen from creation, 3-16 coins per cell: too few to change a number):** dev > 5% refused
  worse in both halves (-7.1% vs -5.3%, -10.5% vs -4.3%); top10 > 30% refused 92% of live-cap moments; snipers > 10% refused
  moments did better (+3.0% vs -6.8%, -4.2% vs -6.6%) on 3 and 8 coins: untested, not a basis to loosen. Phishing is not in
  chain data; it stays a hard veto (Alex 24 Nov: "when you see scam wallets, move away"). Certain-rug flags: whale dump marks
  50% of dip moments, dev sold 16%; vetoed moments -7.0% / -7.6% vs kept -6.6%.
- **Flow:** the rules above fire 5-20 trades/h one at a time before the GMGN gate; the lab's valid_dip fired 12/h. The gate is
  not what stops trading; the 5% cost is what stops profit.
- **Conclusion:** no entry beats the 5% round trip on both halves in 2 h. No settings change is justified by this data. The one
  lever left is the cost itself (size up only when it lowers % cost, 0% tax coins, lower priority fee), then rerun on more hours:
  `python3 tools/supercomputer/degen/gut.py --fit /home/user/degen-rec/rec1.jsonl.gz /home/user/degen-rec/rec2.jsonl.gz`.
- **Recording:** rec1 runs to ~11:44 UTC; rec2 starts by itself when rec1 ends (12 h): `cd tools/supercomputer/degen &&
  python3 -u stream.py --record /home/user/degen-rec/rec2.jsonl.gz --hours 12 2>/home/user/degen-rec/rec2.log`.

- **Run:** `python3 tools/supercomputer/degen/engine.py` (dry, paper on the live stream) / `--live` (GMGN through the cursor, own background tabs) / `--replay FILE`. `lab.py`, `model.py`, `kol.py` on recordings (`stream.py --record`). Tests: `test/test_degen.py`, `node test/sim.mjs` (22 checks, real line + extension + stand-in GMGN).

## Scam wallets = move away (Alex, 24 Nov 2026)
GMGN phishing > 5% (scam wallets holding the coin) is a hard veto, never a weight in the gut score. Hard vetoes: scam wallets, dev selling, biggest buyer dumping. Everything else is weighed together in one gut score (Alex: "recreate the gut feeling"), so one weak point does not block a strong setup.

## GMGN in a background tab: keep it drawn (24 Nov 2026)
Chrome does not draw (no requestAnimationFrame) a tab that is not in front, so GMGN's coin page never rendered its trade panel: only the header and the SEO text existed, and every buy failed with "page did not load". Focus emulation and lifecycle "active" did not help. A tiny CDP `Page.startScreencast` (160x120, every 60th frame) on the tab makes Chrome keep drawing it without bringing it to the front: panel parts went 7 -> 224 and the Buy tab appeared. degen/gmgn.py Slot.drawn() runs it at start and after every navigation. Reads/clicks go through bg eval (page-agent timers are throttled in hidden tabs).

## Audit 24 Nov 2026 14:10-14:45 Athens (Alex: "something is wrong, get someone who will solve it")
Evidence: journal + live log + the code, the replay of rec1 (2.32 h) at today's settings, and READ-ONLY runs of the cursor
code on the real GMGN page (one background tab, no clicks, closed after). What was wrong, with the number that proves it:
- **The buy could not be fast.** The tab opened at each buy on Trenches (GMGN's heaviest page), slept 2 s, navigated, waited
  40 x 10 s. Real page, measured: a cold coin page takes 24-64 s in a background tab (twice never in 90 s), and while it loads
  Alex's other tabs stop answering (6 s): that cold load IS the laptop lag. 12:06 live: 5.5 min to "did not load".
  Replay: entry at 4-8 s ~ -1 to -2%/trade, at 15-30 s -4.7%/trade (the dip is gone). **Fix: ONE warm GMGN tab** (loaded
  once, not drawn between trades: his tabs answer in 0.3 s), coin switched IN the page with GMGN's own Next.js router
  (`window.next.router.push`, 1.3-1.8 s real, gate read by 1.8-3.3 s). A cold tab is never loaded inside a buy. Load
  ceiling 12 s per buy, 90 s for the one warm-up. `DEGEN_TAB=per_trade` brings back open-and-close.
- **The holder gate misread the real page.** "Holders 1.78K 8.63%" was read as 9 holders (last word), so real coins were
  refused "holders < 60"; "Snipers \ue230 23.14%" has an icon first. Now the first number after the name, with K/M.
- **"wallet 0.1 SOL" refusals (7) were a misread**, all on coins already traded (JD9LQ3, nip): the 0.1 SOL put in was taken
  as the wallet. The wallet is now the largest "x SOL" line; the refusal lists every line it saw.
- **A restart forgot the day**: day P&L and "no re-entry into a loser" reset on every start (JD9LQ3 lost 11:34, restart,
  tried again 11:53). Now rebuilt from the journal for the Athens day.
- **A refused coin was retried every second** (4pf9 13x in 11 s, each try = a GMGN load on his laptop). Now it rests 10 min
  after a gate refusal, 1 min after anything else; a short wallet holds buys 2 min.
- **Exit took ~12 line round trips** before the Sell click. Now the buy leaves Sell + 100% pressed and the exit is one read +
  one click when the button's amount equals the holding (sim: decision to click < 0.1 s); else the old path.
- A buy whose holding showed after 10 s was a coin held with no exit: the wait is 30 s now.
- **P&L**: the button $ are quotes (Buy $ = 0.1 x SOL price; Sell $ = tokens x price before the sell fee), so they cannot
  show the round-trip cost. The journal now has the wallet SOL before the buy and after the sell (used as the P&L when one
  coin at a time), the real fill (SOL / tokens), slippage vs the stream, how far price moved from signal to holding, and
  each step's seconds. Today: 4 live trades, not 2 (JD9LQ3 -36.8%, 8RKV -3.3%, nip +9.8%, CNT5 -8.5%; -0.039 SOL).
- The first line call after a quiet spell takes ~5 s (then 0.33 s): the engine pings the line every 20 s.
- Grok answers in ~3 min; it was asked only when the pullback formed, after the dip trade was over. Now asked when the coin
  is in a live pump in range (one per 2 min), so the cached verdict exists before the dip. Never waited on.
- **The warm tab goes stale if untouched**: after 5.5 min the coin switch was fine (2.0 s) but holder numbers took 27 s. The
  engine switches it quietly to a live coin every 3 min (drawn ~1-4 s, then not); real page: 6 min after warm-up, switch
  0.7 s, gate 1.2 s, his tabs 0.3 s. A holder COUNT that comes late no longer blocks (top 10 / dev / snipers / insiders are read).
- **Not proven live (read-only rule):** the clicks themselves. The Buy/Sell click path is the one that filled 4 trades today;
  the new one-click exit falls back to it when the Sell button's amount does not match the holding.
**What still loses (replay rec1, 2.32 h, today's settings, 5% cost):** ~9 trades/h, 35-50% win, h1 negative in every
variant; median -2%/trade; one +105% outlier makes the average positive. Stops at -8% land at -13% to -24% net (gaps). gut.py:
no threshold net-positive on both halves. The cost and the gaps, not the plumbing, decide it now.
