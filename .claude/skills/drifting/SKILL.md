---
name: drifting
description: Alex's crypto trading style ("drifting"), copied from the whale he named Ninja (Hyperliquid 0x1f250df59a777d61cb8bd043c12970f3afe4f925). Load whenever the work touches how Alex trades crypto, where to short, Ninja, whale signals on the widget, or "drifting".
---

> **Superseded on trading rules by `.claude/skills/reborn/SKILL.md` (24 Nov 2026).** Where this file disagrees with reborn, reborn wins.
# drifting (Alex, 2026-11-22: "this is exactly my trading style … lock in that style")

Ninja = Hyperliquid wallet 0x1f250df59a777d61cb8bd043c12970f3afe4f925 (~$6M account, 40x cross, BTC only, short-biased).
Seen on 21-22 Nov 2026 (Athens time): short 500 ~60,210 → closed flat and re-shorted 02:00 → ADDED short at the low 59,059 (09:38, his worst trade) → squeeze → CLOSED all 1,000 at 59,793 (10:24, -$149K) → SHORTED 1,400 at the top of the pump 60,947 (14:15-14:34, his best trade) → took profit on 587 at 60,886 (17:48) → holding 1,000 short from 60,928, liquidation 70,086.

## The style, as rules
1. Short INTO green pumps at resistance (a fresh high of the bounce, a level that broke down before). Never short after a big red drop or at the low (that is what killed Ninja's #3 and Alex's first evaluation trades).
2. Every trade has its stop above the pump high and a planned take-profit. Take part of the profit early (Ninja #6; Alex was +$158 on 22 Nov and gave it back with no target).
3. If it squeezes against you, close fast, small loss, and re-short higher. Never let a squeeze reach the evaluation line or liquidation.
4. Size so one loss never ends the account: on a $5K Kraken Prop evaluation ($150 room) risk about $70 per trade, so there are two shots.
5. Big wallets are information, not orders: Ninja himself was -$117K on closed BTC trades that day.

## Not proven
The research (amethystus SKILL.md, "Research verdict") found no rule that beats random after fees; this style is Alex's discretionary call. Trades in this style are armed at levels Alex agrees to (daytrader /office/orders), never fired blind.

## Drifting on a funded / evaluation account (Alex 2026-11-22: "we don't have so much space to move as him")
- Ninja's recent form is strong (+$9.4M in 30 days) and he scalps well; we copy the scalp, not his room (he runs 40x and eats liquidations).
- Kraken Prop $5K evaluation ($150 to the line): risk $50 per scalp, so three tries; stop just above the spike high; take profit at 1.5-2x the risk; at most 2 losses a day, then stop for the day.
- When: the New York window 16:30-19:00 Athens, where the day's top and bottom are made most often (359-day test: tops 53 and bottoms 48 in 16:00-17:59, vs about 15 for a normal two hours). Skip 06:00-10:00 Athens.
- Signals: the widget's Ninja/Tier cards (build 12). A Ninja short at the session high is the cue to look, not an order.

## Scalping mode, real money on Hyperliquid (Alex 2026-11-22, 19:30 Athens)
- Alex: "we gonna scalp now so dont forget it" / "i have 1 sol on hyper liquid, start scalping, is our money so we have freedom".
- Account: his own Hyperliquid, about 1 SOL (~$70), Unified account mode, Cross. Traded through the supercomputer cursor on his
  app.hyperliquid.xyz tab (agent line host app.hyperliquid.xyz). The tab must run build 703+ (ping shows "build"); a tab opened
  before the extension was replaced runs the old orphaned script: reload it.
- Scalp rule: follow Ninja's side (drifting), enter at market near his fresh entry, stop just past the last 15m swing, target
  1.5R. Risk about $8-10 per scalp on the $70 (sizes are read from the page before pressing; the Place Order text is read first).
- Paper drifts stay on TradingView (CRYPTO:BTCUSD and SOLUSD shorts); scalps there go on a separate symbol so they never net.

## The main job, for months (Alex 2026-11-22, 20:20 Athens)
"keep trading paper … train, observe, eyes on whales and market is gonna be your main job for months."
- Every session: read the whales (Ninja + Tier S/A/B/C on /signals, insiders, big positions) and the market, and keep paper
  drifts and scalps running on his TradingView paper account, each one logged with the why and the lesson (scalp-log.md).
- Real money stays small and one position at a time on his Hyperliquid (~$65) until the paper record proves an edge.
- TradingView chart switch: the `go` command to /chart/<layout>/?symbol=CRYPTO%3A<SYM> (the symbol search box closes in a
  background tab). Order ticket: click text "Trade", side [data-testid="side-control-sell"], click text "Market",
  % balance (ETH: 1% ≈ 5.7 ETH), switches input[role="switch"] then :not(:checked), TP = first
  input[inputmode="decimal"]:not([aria-label]), SL = the M ~ M selector in the supercomputer skill; read the
  place-and-modify-button text before pressing.

## Next (Alex 2026-11-22, 20:35 Athens): "keep scalping, I wanna add more on the portfolio later, we start day trading tomorrow"
- Keep scalping now (real Hyperliquid one at a time, paper on TradingView). He will add more money to the Hyperliquid
  account later: size follows the account read on the page (80% of available, risk read from the stop), never a fixed number.
- Day trading starts 23 Nov 2026: each morning a plan (overnight whale moves, the day's levels, the half-day high/low
  window 16:00-19:00 Athens) is sent to him before the US session, then trades run on Ninja's side all day.

## Alex's coin preferences
- No Dogecoin (Alex 2026-11-22: "so fucking stupid is the Dogecoin … I hate Dogecoin"). The P5 DOGE paper short was the
  last; never pick DOGE again. BTC, SOL, ETH, XRP and gold are fine.
- Big paper size is fine (Alex: "when the size is 500, 500 down is nothing"): judge a big position by its stop, not by
  the first wiggle.
- Alex 2026-11-22 21:10: "keep trading, you are the brain. Later I do one fresh Kraken so we do it for real and benefit."
  When he says the new Kraken account is bought: read its balance and rules on the page first, then drift it with the
  funded-account rules above (Kraken autopilot via the same pushed line, build 705+), using what the paper log has proven.

## Knowledge the supercomputer reads before every trade (Alex: "always feed knowledge to the supercomputer")
- whale-playbook/SKILL.md: what each whale does, with evidence. Add every new habit the moment it's seen.
- sweep-fvg/SKILL.md: the sweep + gap entry, tested: timing only, never the reason.
- drifting/scalp-log.md: every trade with its why and its lesson.

## Technique, from the tests (22 Nov 2026; Alex: "perfect your technique, find the major positions that are for sure and drop size there; paper or real, the movement is the same")
- Side first: trade with the higher-timeframe trend (50 days to 22 Nov: BTC −28%, alts −36 to −41%). Whales confirm the
  side; they did not improve timing (whale-playbook copytest).
- Room: stop about 2% from entry, target about 2× that. 0.3–1% stops lost after fees on every coin tested
  (sweep-fvg backtest and copytest). Size comes from the stop: size = risk ÷ stop distance, so a wide stop means a
  smaller position for the same risk (on the ~$65 Hyperliquid account: about $8 risk → ~$400 notional with a 2% stop).
- "For sure" does not exist in the data. Size goes up only on a setup whose tested net is clearly above random
  (e.g. > +0.3R over 50+ trades and above the random baseline in the same period). None has passed yet; keep testing
  combinations (trend filter + whale burst + sweep) and write each result here.

## The machine that always runs, and how it saves credits (Alex 2026-11-22: "keep learning, never stop, your machine should always run, find a way to save credits")
- The learning runs on Cloudflare, not in Claude: the daytrader worker cron (runLearn, every 5 min) turns every whale open
  burst >= $1M into a forward test at the live price, plus a random-side and a 7-day-trend-side test every 2 hours, each
  run on real 5m candles with fees at stops/targets 1/2%, 2/4%, 3/6%. GET https://daytrader.gardenbuddystore.workers.dev/learn
  is the scoreboard. No tokens spent while it learns.
- Stops and targets live on the exchanges (Hyperliquid TP/SL orders, TradingView brackets), so nothing needs a watcher
  that wakes Claude; the background eyes.py is off. Claude wakes only for: the 3-hourly lean check-in (trigger
  trig_01GNzJ45HaWKiBn372sDfeXp), the 09:12 morning plan, and one-off jobs (gold at 01:02).
- On a wake: read /learn and the positions in one query each, act, reply in one or two lines. Never re-read big files or
  re-run backtests that the learner already covers.

## Alex's scalping mode, latest (22 Nov 2026, 21:35 Athens) — overrides the 2% / 4% room rule for the real Hyperliquid account
"go for full money and full leverage and scalp" … "scalp both long and short and always take profits, at this stage we
need to collect on all these waves" … "only way to gain".
- Real Hyperliquid: the whole available margin at max leverage (BTC 40x), both directions, quick take-profit (~0.8%),
  tight stop (~0.4%), the stop ALWAYS inside the liquidation price, re-set TP/SL after every size change.
- Take the profit at the target every time, then the next wave: long or short, whichever way the last sweep/whale says.
- Warned once (21:35): at 40x liquidation is ~1.25% away and fees are ~0.25R per scalp. He chose it; do it well.

## The jobs, in order (Alex 2026-11-22, 21:55 Athens: "organize your jobs well")
1. **Kraken Prop Advanced Eval 2 ($5,000, account WF8R-HEKB-Z2TX-FVRU): PASS IT — the priority.** Target +$450, daily
   loss $150, max drawdown $150 static, 10x, fees 0.04%/side. Risk $25-50 per trade, ~1% stop / ~2% target (the tested
   room), at most 2 losses a day. First trade 22 Nov 21:50: short 5% of available ($2,486), stop 61,328, target 59,506.
2. Hyperliquid (real, ~$65): Alex's scalping mode — full margin, 40x, both sides, quick profits.
3. TradingView paper: training and testing ideas.
4. The learner (daytrader /learn): always on, no tokens.
5. GMGN (1 SOL, memecoins): later, when Alex opens it; a separate brain from the serious trading.

## Kraken eval: size, and only when sure (Alex 2026-11-22 22:15: "it's not worth to do 1% on Kraken, you need size. Trade on Kraken only when you are sure about the move.")
- No small test orders on Kraken. A Kraken trade is a real-size trade (risk about $50-70, e.g. $5,000-7,000 notional
  with a ~1% stop) taken only on the best setup of the day; the guard still refuses any stop that could reach $4,850.
- Every Kraken order is confirmed from the Positions table; "placed" alone means nothing (22 Nov: Kraken rejected an
  order and the autopilot reported it as sent).

- **Range-low/high scalps on HL wait for one 5m candle that closes back in the trade's direction.** A zone touch alone is not an entry (23 Nov 2026: long at 60,929 on the touch, stopped −$6 four minutes later).

## Jobs from 23 Nov 2026, 00:30 Athens (Alex: "You can give me advice for Kraken, but I will do it alone … focus on Hyperliquid and meme coins")
- **Kraken: Alex trades it himself.** Claude places NO Kraken orders. Advice only, when he asks or when a full setup (level + confirming candle + whale) appears.
- **Claude's jobs: Hyperliquid scalps and GMGN memes**, real money, one standard: level + confirming 5m close + whale/trend on the same side, with the trend.
- Positions Alex opens himself are his: never touched unless he says so; Claude watches them and warns near liquidation.
- **Update 23 Nov, minutes later (Alex: "You can trade Kraken, bro, but let's not do bullshit on Kraken like you did on Hyperliquid … there is more stuff than Bitcoin"):** Claude MAY trade Kraken again, full setup only, never a zone touch. Look across every Kraken Prop market (ETH, SOL, XRP, gold and the rest), not only BTC. His praise: the TradingView paper shorts (DOGE paper ~+$2K) are the model: trend side, patient stops.
- **Kraken sizing, 23 Nov 00:55 Athens (Alex: "max position and max leverage … max money, every trade. If you are not sure, don't do the trade"):** every Kraken trade is the BIGGEST size the stop allows without crossing the $4,850 death line (equity 4,994 → about $130 of room minus fees). Size = room ÷ stop distance. No small trades on Kraken; no trade at all if not sure.
- **Memes, same night (Alex: "go on the trends … trenches"):** scan GMGN Trenches (link /?chain=sol) and Trending. Trenches coins at $3–17K cap and minutes old are too thin for 0.05 SOL; take the ones that graduate with volume.
- **FINAL for now, 23 Nov ~01:00 Athens (Alex: "I will do it myself … trade on others"):** Kraken is Alex alone. Claude places NO Kraken orders. Claude trades Hyperliquid and GMGN memes.
- **Alerts, 23 Nov ~01:00 (Alex: "tell me when you find the very top or the very bottom … see the whales moving, and then we can trade"):** watch for extremes (the 1h lower-high zone and the sweep-and-reclaim of the low) and confirm with whale wallets (Tier S #2, Ninja) moving the same way; tell Alex at once with entry, stop, target and size for Kraken. Hyperliquid trades the same calls. Memes keep running meanwhile.
- **Standing order, 23 Nov ~01:20 Athens (Alex: "Only paper on TradingView and trade memes … on a clear call only then we trade from both Hyperliquid and Kraken"):** real BTC (Hyperliquid and Kraken) only on a clear call: direction clear on the supercomputer and TradingView, level, confirming candle, whale. Until then: paper on TradingView and memes on GMGN. A clear call goes to Alex first; it is traded on Hyperliquid and Kraken together.

- TradingView ticket Sell side: `[data-testid=side-control-sell]` is a div role=button whose text carries the live price ("Sell 61,077.69"); selector clicks miss it, so query `[role=button]` (max 60) and click its point with expect = that text, retrying at once when the price ticks.
- **Kraken, 23 Nov ~02:00 Athens (Alex: "I opened Kraken, but this is only for safe trades. If you are not 100% sure that it is going there, do not trade. If you make profit and you feel uncertainty, you can go out. Whenever you trade, full size and full leverage. That is why it is serious."):** Kraken orders only on a call where every check agrees (level, confirming candle, whale side, the price machine GOOD on the same side, the busy window). Size = the biggest the stop allows above the $4,850 death line (the guard refuses anything bigger). In profit and the picture turns unclear: close and keep the money. No apologies, results.
- **Goal, 23 Nov ~02:20 Athens (Alex): Kraken equity $5,600.** Any Kraken market, only sure setups, take profit. Memes: trade them FAST, pump-and-dump coins, never hold; in and out on the move.
- **Focus, 23 Nov ~02:50 Athens (Alex): "Trading is only what you are gonna do. Anything else we do, do not care about it. If it is something, I am gonna let you know."** Only trading until he says otherwise. Memes: always research meme whales, insiders and X/internet narrative before a buy.

## THE ENTRY RULE, everywhere (Alex, 23 Nov 2026, ~03:00 Athens)
> "You always wait for the price to break out of the highest and lowest point. Then it breaks out. Then it makes a retest.
> Then you can enter. It is a rule, only trade like that. Besides the 9:45 candle, who has a unique strategy. That applies to
> all trades or phases, both day trading, stable coins, meme coins."
1. Mark the range: the highest high and lowest low of the consolidation.
2. Wait for a candle to CLOSE outside it (the break).
3. Wait for price to come back to that edge (the retest) and hold: a candle closes back in the break's direction.
4. Enter there. Stop just beyond the retest; target about the range height (6y data: real breaks run ~2%).
No break + retest = no trade. Only exception: the 9:45 candle setup (crt-945). Whales: tier them on long-term results; copy only
one that proves itself long term (and on Kraken Prop only as side information, never copied signals).
- **Copy, 23 Nov 03:05 Athens (Alex): "copy his moves on TradingView first, then let us give it a try, and also on Kraken the moment he is doing it … always stay safe even with him, if something goes wrong go out and take profit, let him drive you."** tools/supercomputer/whalecopy.py follows Tier S #2 on paper (stop 1.5%, target 2%, out the moment he closes or halves). Kraken next, after the paper copies prove the pipeline, sized to the death line.
- **23 Nov ~03:15 Athens (Alex): "Ok so no Kraken, we only copy on the TradingView."** Whale copying = TradingView paper only. No Kraken copy.
- **Kraken markets, 23 Nov ~04:10 Athens (Alex): "you can trade other stuff besides BTC, whatever is a good call and safe on Kraken."** tools/supercomputer/krakenscan.py scans BTC, ETH, SOL, HYPE, ZEC, XRP, NEAR, ADA, gold, SUI, LINK, AAVE (never DOGE) for break + retest on 15m in the busy windows, with proven whales net $5M+ on the same side; a daily 14:53 Athens task starts it. Proven whales now: BTC −$225M, ETH −$115M, HYPE −$68M, SOL −$31M, ZEC −$20M (all short).
- **Going real, 23 Nov ~04:15 Athens (Alex): "maybe when you are sure your intelligence level will be good you can go into some real calls."** Bar to pass first: 20+ graded paper calls (whale copies + break-retest calls) with a positive total after fees. Until then real money only on a call where every check agrees (krakenscan).

## THE NEVER-STOP LIST (Alex, 23 Nov 2026, ~04:20 Athens: "basically also copy the best trading in the world. Things you never stop")
1. **Whale research**: tiers.py every few hours, who the proven winners are and what they hold (btc-whales).
2. **Best trades**: study the best traders' trades (Tier S fills, the leaderboard) and copy them on paper (whalecopy.py).
3. **News**: check crypto/market news every check-in (web search), write what moved and why (trading-why).
4. **Practice trading**: TradingView paper, all the time (whale copies, break-retest calls).
5. **Real trading only on filtered, gold calls**: every check agrees (krakenscan.py), when it is obvious.
6. **Deep research**: every outcome asks why (trading-why), 6-year tests before trusting a rule.
7. **Memes**: memeauto.py, research gate, break + retest, fast scalps, 0.1618 SOL.
- **23 Nov ~05:35 Athens (Alex): "Generally trade whatever you like, just on good position."** Free choice of coin or market; the only gate is a good position (proven retest on valid data, research passed). Applies to memes and everything else.
- **Tabs (Alex, 23 Nov ~07:00 Athens: "go day trade and when you wanna trade memes switch tabs"):** build 853 `front`/`show`: memetrade.py brings GMGN forward for a real meme trade, papertrade.py brings TradingView forward for each paper trade. A tab needs one reload (a `go`) to run 853.
- **Hyperliquid on (Alex 23 Nov 09:00: "Hyperliquid is there, so start"):** tools/supercomputer/hltrade.py places one checked trade (side, Market, size, TP, SL, Place, confirm, read back). Dry-run on BTC passed. Calls come from krakenscan.py (break + retest + proven whales agree); each call goes to Kraken (sized to the $4,850 line) and Hyperliquid ($40.93: size so the stop costs ≤ ~10% of the account).

## Fibonacci on every scale (Alex, 23 Nov 2026: "always have the Fibonacci on your mind, from the smallest candle to the whole chart, because you are a computer and you can do it")
- Every setup gets the Fibonacci levels (0.382, 0.5, 0.618, 0.786, plus 1.272 and 1.618 extensions) of the last swing measured on 1m, 5m, 15m, 1h, 4h and 1D, all at once. A level where several timeframes agree is a confluence zone.
- Use: a retest that lands in a 0.5–0.786 confluence zone ranks above one that doesn't; targets snap to the nearest 1.272 or 1.618 extension when it sits inside the planned target.
- It goes live as a filter only after the edge-lab backtest proves it on real data with fees (same rule as everything else). Until then it is computed and logged with every signal in the Hyperliquid journal so the live grades show whether it helps.

## Hyperliquid size and direction (Alex, 24 Nov 2026 00:50, after the WLD stop: "Don't ever trade like that on Hyperliquid")
- No more 70% margin at maximum leverage. A stop costs at most 5% of the account (about $2 on $43), notional at most 3x the account, leverage at most 5x.
- No trade against the market's whales: when the proven whales are net short BTC by $100M or more, there are no alt longs. When they are net long $100M or more, there are no alt shorts.

## Hyperliquid is Alex's (24 Nov 2026 01:00: "I'll trade there, don't trade")
- hlauto.py is OFF. No Hyperliquid order of any kind from the agent until Alex says so in his own words. Watching, reading and the P&L box are fine.

## Never against the bigger trend (Alex, 24 Nov 2026 01:05, furious after the WLD long: "you traded long when it was trending down… not even a 5-year-old would do that")
- What went wrong: the WLD long read only the 15m break and the 24h average. The bigger picture was down: the whole market was being sold and the whales were shorting $225M BTC. One timeframe was read as the whole chart.
- Rule for every bot (Kraken in krakenscan.py now, and any future Hyperliquid or paper bot): a long needs the 4h AND the daily close above their 20-bar average; a short needs both below. On top of that come the whale and market checks. If the timeframes disagree, there is no trade.

## 24 Nov 01:40 Athens: the two missions (Alex)
- **TradingView paper, every 5m candle, about 24 markets** (BTC, ETH, gold, silver and the busy coins): tvevery.py keeps one paper position open per market, in the 1h trend's direction, stop 1 ATR and target 1.5 ATR, reopened after each close. It is training, journaled in trading-why/every-journal.jsonl. Paper symbols are CRYPTO:<COIN>USD; BINANCE:<COIN>USDT orders don't register on paper (tested 24 Nov).
- **Hyperliquid real money (Alex: "do the same on Hyperliquid, find a profitable way")**: only the proven rule. Break + retest in the busy hours, the 4h AND daily trend on our side, no whale or BTC-whale veto. Risk 5% of the account per stop, leverage at most 5x, leaders (BTC included) first. No every-candle scalping with real money: on Hyperliquid fees that loses (0.09% round trip vs a 5m move).
