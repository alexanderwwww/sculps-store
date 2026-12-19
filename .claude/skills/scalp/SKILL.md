---
name: scalp
description: The scalp loop, the one job of the meme scalper (Alex, 24 Nov 2026): find one coin, scalp it, get out, find the next, nonstop. Load before touching the GMGN engine, before any meme trade, or when Alex says scalp, go, GMGN, memes.
---
# scalp: find one, scalp it, go, next (Alex 24 Nov 2026: "Find 1 coin, scalp it, go. Find another coin, scalp it, go. This is your job.")

## The loop (degen/engine.py --live, runs 24/7, no pauses)
1. **FIND** - the chain stream sees every pump.fun / PumpSwap trade. Candidates: $20K-$100K market cap, real buyers (5+ trades/min, 4+ buyers in 2 min), moving enough to beat the cost.
2. **CHECK** - instant exits/vetoes only for real scam signs: dev selling, the biggest buyer dumping, Grok saying avoid (Grok is asked the moment a coin starts pumping, so his answer is ready; entries never wait for him). GMGN safety numbers are read in the same tab (holders read as 1.78K = 1,780, never "9").
3. **ENTER ON THE DIP, never the top** - buy only a valid pullback inside a pump that is still alive (buyers ahead in the last 60 s). Size: the GMGN preset nearest 0.1 SOL.
4. **GET OUT** - take profit +15%; from +10% a 4% trail locks the win; stop -8%; out after 90 s if nothing happens. Sell 100% in one click (Sell 100% is pre-selected at the buy).
5. **NEXT** - straight to the next coin. One coin at a time.

## Hard rules (each one cost money or Alex's time)
- **Never re-buy a coin that lost today.** Rebuilt from the journal on every restart. Never say or plan otherwise.
- **ONE GMGN tab, coins switched inside it** (GMGN's own in-page navigation, never a reload, never a new tab). This is what Alex meant from day one. A full page load in a background tab takes 24-64 s and lags his laptop; the in-page switch takes 1-2 s.
- The tab is drawn (tiny CDP screencast) only around a buy or sell; idle it costs nothing.
- Every read/click goes through the extension background (bg eval), never the page agent (throttled in a hidden tab).
- A refused coin rests (10 min after a failed safety check, 1 min otherwise): no hammering GMGN.
- Every closed trade: GTA pop-up "+X SOL · +$Y" on the tab in front, one line to Alex, a journal row with wallet before/after (the real P&L), fill price, slippage, seconds per step.
- Only hard floor: -0.3 SOL a day.

## The honest numbers (keep them in front, re-measure weekly)
- Real round trip on GMGN ~5% at 0.1 SOL (GMGN fee + pump.fun fee + priority/tip). Measure it from the wallet before/after, not the button quotes.
- Speed decides: entering 4-8 s late costs ~1-2% per trade, 15-30 s late ~4.7%. Target: signal to holding under 5 s.
- 24 Nov: 4 live trades, -0.039 SOL (JD9LQ3 -37% on a 61 s entry, FoolCoin -3%, nip +10%, CNT5 -8.5%). Replay at today's settings: ~9 trades/h, 35-50% wins, not yet positive in both halves.
- So the levers, in order: faster entries, lower cost (priority fee/tip, coins already on PumpSwap), better dips. Not more filters.

## Files
degen/engine.py (loop), core.py (scoring, dip law), gmgn.py (the one tab: switch, read, buy, sell), stream.py (chain feed), settings.json (every number above), test/sim.mjs (full simulation: must pass before any restart). Deeper history: meme-scalp/SKILL.md.

## Trade the volume (Alex 24 Nov 15:40, after ANvsL4 -15%)
"You go on stupid coins, you do not go on the good volume." and "If you cannot trade now, wait, it is not the time yet." Entry needs ALL: >= 5 SOL traded in the last 60 s, buyers >= 60%, >= +0.5 SOL net flowing in, pullback <= 30% from the top (deeper is a dump), the run <= 4x from its base. No good call = no trade: waiting is correct.
- Never chase: the buy is cancelled if the price ran more than 3% between the signal and the Buy click (7Kn92x +8.4%, ANvsL4 +3.6%: both bought the spike, both stopped out).
- 24 Nov 17:25 PAUSED by Claude after 7 live trades (1 win, -0.09 SOL): every stop hit within a minute, ~7% lost per round trip to fees and fill gap. Restart only when a replay on recorded data is net positive in both halves. /tmp/degen-stop set; the watchdog must not restart it.
- 24 Nov 17:30 Alex: "start the scalps, there must be a way": restarted on the current rules while the outside review works.

## Outside review, 24 Nov (fresh eyes, judged from the code and the data only)
Data: rec1 (2.32 h, 702K chain trades, 1,510 coins; rec-final.jsonl.gz is a prefix copy of it, not new data), today's 11 live journal trades, kols.json.
Harness (scratchpad ox/): buy at the stream price 8 s after the signal, sell at the price 9 s after the exit decision (journal lat_buy 7-12 s,
lat_sell 8-13 s), round trip **7%** (median of wallet-before/after minus stream gross on the 5 clean live trades: 3.0, 6.1, 7.4, 7.5, 9.7%).
H1 = first 1.16 h chooses, H2 = second 1.16 h confirms. One coin at a time unless noted.

**What was wrong (in order of money):**
1. **The cost is bigger than the move.** A coin in $20-100K moves a median 4.8% in 60 s; the round trip costs 7%. A random entry in range
   has ~0% mean forward return at every horizon (60 s: -0.6%). So any rule must find > 7% of real edge before it breaks even. At 0.1 SOL
   the fixed parts (priority fee, tip) are a big share of that 7%: check the GMGN preset's priority/tip, it is the cheapest lever we have.
2. **A -8% stop sits inside the noise.** 24% of random in-range entries touch -8% within 60 s, 32% within 120 s. The stop is hit by noise,
   then the 9 s sell lag adds slippage (live exits printed -9 to -29% on "-8%" stops).
3. **The dip entry has no edge.** The live rules replayed: -5% (H1, n=27) and -11% (H2, n=30) per trade, matching the live -15%.
   Top wallets do the opposite: kolscan wallets in the recording buy fresh coins (age ~60 s, $3.6-11K, 84% on the curve) AFTER a rise
   (ret60 +9%), only 3% of their entries are after a dip.
4. **The stream is broken half the day.** The public node drops the socket every 8-20 s: rec1 (morning) lost 0.7% of the time, the
   15:30 UTC stream (live engine and rec2) lost **26-29%**. vol60, buy_share60, candles and dips are computed on a quarter-missing tape.
   Fix before any restart: a paid/dedicated RPC websocket (needs a key on the environment).
5. Smaller: features are correct against the raw trades (vol60, buy_share60, ret60 checked); vol60 is gated on but never written to the journal.

**What was tested and failed (all after 7% and 8/9 s):**
- 2,588 entry/exit cells in $20-100K (volume, buyer share, ret60 bands, dip/top/any, TP 15-50%/none, SL -8/-20/none, hold 60-600 s):
  6 positive in H1, 3 in both, all n<25 = noise.
- Chart-structure tournament on 15 s bars ($5-100K, 16,351 bar-closes, 15 features incl. volume spike, higher lows, breakout, wick,
  buyer share, age; every single and pair rule x 40 exits = 411,840 cells): 189 H1 winners (n>=25, one trade per coin per hold),
  **5 stayed positive in H2**, the rest flipped to about -20%. Even at 1 s latency and 3% cost only 29/336 held. A chart image read by a
  vision model sees the same bars and only adds seconds, so it cannot fix this.
- Copying the top KOL wallets 8 s late (exit 9 s after they sell): median -20% per trade; even at 0 s latency at the stream price,
  median -12 to -17%. Their edge is being first (their 1-3 SOL buy IS the move) and selling into the followers. We are the followers.
- Buying graduations (PumpSwap migration) +0/30/60/180 s, hold 60-900 s: negative medians in both halves.
- Grok as picker: 63 verdicts today, 60 "wait" (empty reason), 3 "avoid", 0 "play"; HOT marked 0 coins every run, ~1 call per 2.7 min.
  There is no Grok list to trade, so the GROK book cannot be tested yet.

**The only family near break-even:** volume breakout at the high, not the dip: >= 30 SOL traded in 60 s, buyers >= sellers, price within
3% of the 5-min high, +10% in 60 s, $5-100K, stop -15%, out at 180 s, no TP. Chosen on H1: +12.5%/trade (n=28) -> H2 +3.6% (n=25),
win rate ~30%, median -5%. **Without its best 2 trades it is -16% (H1) and -8% (H2); at 11-12 s latency H2 turns -5%.** A lottery that
lives on 2 outliers, not a scalp. NOT implemented, NOT to trade live.

**Guide for the operator:**
- Keep it paused. The current rules lose ~7-11% per trade in replay and lost ~15% live. Restarting them only spends the 0.3 SOL floor.
- Nothing tested beats 7% cost at 8-11 s on this data. What changes the math is not a filter: (a) the stream (dedicated RPC, no 26% gaps);
  (b) the cost (priority/tip down; measure the wallet cost per side); (c) speed (a sub-second signer, not a browser cursor); (d) more data
  (record 2-3 clean days, rerun the same harness: ox/events.py + ox/tour.py, ox/brk.py for the breakout family).
- A new rule goes live only if, chosen on one period, it is net positive after 7% on a later period with n >= 50 AND without its best 3 trades.
- If Alex wants a forward test now: run the breakout family in **dry** mode (paper, no money) as the CLAUDE book for a day; the GROK book
  waits until Grok returns "play" calls with timestamps that can be joined to a recording.
- Helius (24 Nov): account getsculps / project "aquarius", free plan, 1M/1M credits USED (Aquarius burned them), resets 16 Dec 2026. Keys are masked on the page; the key is useless until the reset or a paid plan (~$49/mo).
- Feed (24 Nov): Chainstack free (Google getsculps) works with 0 drops and 3x the trades of the public node, but the free 3M messages/month last ~25 min at the real load (~1,800 msg/s). 24/7 needs paid (~$15/day by Alchemy PAYG estimate). Key in /root/.solana_rpc (not in git); stream.py falls back to the public node when it is exhausted.

## Cupsey, studied 24 Nov (735 of his real round trips, every one with its chart)
26 Nov: a PAPER copy book of him runs as up.sh job "cupsey" (degen/cupsey_copy.py). Wallet sources, backtest, restart rules: `cupsey.md`.
Alex: "go study Cupsey, his charts for real, volume and caps, how he does it." Wallet `2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f` (kols.json).
**Sources (read-only, one background tab on Alex's Chrome, closed after):** kolscan `/api/account` (daily P&L since June, last 30 days of trades);
GMGN `/vas/api/v1/wallet_activity/sol` (history paged by a slot cursor `base64("<slot>00000000:0::")`, which jumps straight to any date);
GMGN `token_mcap_candles` 1 s (market cap + $ volume, 10 min before his buy to 3 min after his sell), GMGN `token_trades` with from/to
(buyers, sellers, KOL tags), GMGN `mutil_window_token_info` (creation + migration time). Our recordings do NOT cover any of his trades
(he made 4 buys on 24 Nov, all before rec1 started). Scripts, trips and per-trip features: `tools/supercomputer/degen/research/cupsey/`.

**The first fact: he is not winning now.** kolscan daily P&L: Jun +789 SOL, Jul +9, Aug +646, **Sep -201, Oct -136**, Nov almost idle
(12 trips, mostly 1 SOL buys never sold). So I studied his winning stretch (**3-7 Aug, 583 trips, +733 SOL**) and his losing one
(**23 Oct-24 Nov, 152 trips, -79 SOL**). Same method both times; the market stopped paying it.

**His playbook (3-7 Aug, medians):**
- **What he buys:** a pump.fun coin **26 s old** (63% under 60 s), **$6.1K market cap** (69% under $10K, 81% still on the bonding curve),
  that already ran **+46% in the last 60 s** (65% of entries after a +20% run; only 21% after a dip). About **48 different buyers in
  that minute**, buyers 64% of the flow, ~$6K traded, and **80% of the minute's volume in the last 15 s**: he buys INTO the first burst.
  A GMGN-tagged KOL wallet was already in on 91%. This is the opposite of our dip rule: he buys the first leg, not the pullback.
- **Size:** first buy **~1.2-1.3 SOL**, then **adds on strength** (median 2 adds; 90% of a winner's adds are at a HIGHER price than his first),
  total ~2.2 SOL. Big bets (>= 3 SOL, 32% of trips) won only 39% but carried the P&L (+413 SOL).
- **Exit:** **one sell of everything** (78%), **median hold 44 s** (winners 32 s, losers 64 s; 25% out within 15 s).
- **Results:** **56% wins, average win +85% (median +34%), average loss -28% (median -26%)**; per trip +3.05 SOL won vs -1.05 SOL lost.
  Without his 5 best trips still +459 SOL. Pace: ~180-210 trips a day, one every ~2.5 min, 14:00-08:00 Athens.
- **Winners vs losers:** losers were bought later and hotter: cap $8.3K vs $4.8K, 42 s old vs 17 s, +64% in the last minute vs +36%
  (+130% vs +56% over 5 min), 62 buyers vs 39, and he had added more (2.75 vs 1.68 SOL). Cheap, very young, first burst = his edge.
- **In Oct the same entries lost:** age 17 s, $6.3K, +44% in 60 s, 58 buyers, but **31% wins, median -26%**, losers held 57 s.
  Only his under-15 s flips (+5.6% median) and single-buy trips (+4.4%) stayed positive.

**Can WE copy it? No.** (charts: `charts/cupsey-win-1..3-*.png`, typical Aug winners with candles, volume, his real fills)
- **His buy IS the move.** His ~1.3 SOL lands on a ~$5K coin; in the second after his buy the cap is a median **+58% higher**
  (his own impact plus the bots that copy him). Buying at the price right after his buy and selling right after his sell, with
  **zero latency and zero cost, lost median -31%** on his own Aug winners' period (21% wins).
- At our **9 s and 7% round trip: Aug mean -22.5%, median -38%, 16% wins; Oct median -30%.** At 11 s: the same.
- Filtering his trips (age, cap, run, buyers, curve/migrated; 616 filters) chosen on the first half of Aug: 6 positive, 2 held in
  the second half, and the best of those (migrated coins, <= +100% in 60 s, >= 60 buyers) is H1 +11.6% n27, H2 +6.4% n30 but
  **median -20% and Oct -19%**. Fails our rule (n >= 50, positive without the best 3).
- His trigger replayed on our recordings (fresh coin <= 30-120 s, $3-20K, +30-100% run, 20-60 buyers/60 s, hold 30-180 s, 9 s late,
  7%; 324 filters): the best on H1 gives **-12.5% on H2**. 11 filters positive on both halves (+2 to +4%) are lotteries: **-15% to
  -21% without their best 3**, 21-30% wins. rec2 (0.65 h): 0 filters positive on both.
- **Why he could and we cannot:** he is first (seconds-old coins, sub-second bot), his size moves a $5K coin 10-60%, he sells into
  the crowd he attracts, and he pays ~1% where we pay 7%. All four are structural; none is a setting.
- **What to take from him:** (1) a scalper's money is made in the first 60 s of a coin, by the first wallets in; (2) cut fast: his
  winners last 32 s, his losers are the trades he sat in; (3) even the best scalper's method stopped paying in Sep-Oct. Nothing here
  is a rule to switch on. A Cupsey-style book only makes sense with a sub-second signer, a dedicated RPC and ~1% cost; at 8-11 s
  through the browser it loses on every cut we tried.

## Desk, 24-25 Nov (Alex: "ask Grok, find the scalp, get a team of traders to judge you"). Four roles, in turn.
Harness: scratchpad desk/fam.py (rec1 2.32 h split H1/H2 + rec2 0.65 h holdout), engine replays at 7% / 9 s in, 9 s out.
**SCOUT (Grok).** The 60 "wait" were not Grok: grok.com keeps only ~9 bubbles in the page, the old reader waited for the bubble
count to grow, timed out after 150 s and saved the empty answer as "wait" (63/63 waits had no text). Fixed in grokworker.py:
it finds OUR question in the page and reads the bubble after it; an empty read is never a verdict. Grok got BRIEF V2 (scanner
bots count 0, "no X" is never avoid, play = 3+ real posters or a 10K+ account in the last 15 min) and a new command FRESH
(every 5 min, settings "grok"). His plays are time-stamped into DEGEN_TMP/degen-grok-play.json for the GROK book; the engine
does not trade them. First run: FRESH NONE, HOT 1 play ($HOPE). His 24 HOT calls of 24-25 Nov, bought 9 s after the call on
GeckoTerminal 1-min bars at 7%: 5 min median -7%, 15 min -12% (n 20), the "rising" ones no better. HOT = paid callers = exit liquidity.
**TRADER.** New families, chosen on H1, at 7%/9 s: sustained volume (3-5 full minutes each >= 5-40 SOL, buyers >= 50-60%, at the
high) and the second leg (>= 1.5-3x first leg, 15-35% pullback that held, back at the high on volume), caps $5K-$1M, 36 exits:
7,344 cells, 79 positive on H1, **1 positive on H2, 0 pass the rule** (n >= 50, both halves, positive without the best 3). The
H1 winners average -8% (sustained) and -12% (second leg) on H2. At 4% cost: 0 pass. At 4% and 3 s: 0 pass. No opportunity found.
**Alex's counterfactual ("the judge rejects tiny scalps").** entry.filters "rug_only" (setting, default "full") takes every
in-range signal with only the dev-sold veto: rec1 n52 -7.2%/trade (H1 -7.3%, H2 -7.0%, gross -0.1%: coins go quiet, the 90 s
exit sells flat and pays the 7%), rec2 n57 -5.9%. The 15 coins GMGN's gate/page refused live on 24 Nov would have paid median
-16% at 2 min (gate-refused 10: median -13%). The rejected coins lose; the filters are not the bug, the cost is.
**RISK JUDGE.** Verdict: nothing goes live. Every H1 "winner" here was a few outliers (best cell H1 +24.7% with median -14.6%,
-8.5% without its best 3). Stops slip: the bracket fills 9 s late, live "-8%" exits printed -9 to -29%; model stops at -15/-25%.
Grok's HOT sample is 20 coins = anecdote. Size if anything ever passes: 0.1 SOL, one at a time, day floor -0.3 SOL, stays.
**ENGINEER (where the 7% goes, read from GMGN's own saved settings on Alex's tab, read-only).** Buy preset 1: priority 0.0003 SOL
+ **Jito tip 0.003 SOL (anti-MEV on)** = 0.0033 SOL = **3.3% of a 0.1 SOL buy on its own**. Sell preset 1: priority and tip on
auto. GMGN fee 1% a side = 2%. The rest (~1-2%) is the pool fee and slippage. Alex can lower in GMGN, Buy and Sell preset 1:
tip 0.003 -> 0.0005 (or anti-MEV off, tip 0), priority 0.0003 -> 0.0001, sell tip/priority from auto to the same fixed small
numbers. That takes ~2.5-3% off (7% -> ~4-4.5%). Fixed SOL fees shrink with size (0.0033 SOL is 0.7% of 0.5 SOL) but size is risk.
Even at 4% nothing tested passes: cost is needed but not enough; speed (sub-second signer) and a clean feed stay the real levers.

## Port test, 25 Nov: the scalping methods moved to migrated coins (Alex: "find the way that makes money in scalping, then apply it to memes")
Scripts: `degen/research/port/` (bt.py fills+costs, strats.py the 3 methods, run.py grid + halves, recload.py the unbiased tape, collect.py/fresh.py GeckoTerminal).
- Data: 180 PumpSwap pools from GeckoTerminal's top-volume lists, 1m candles (5m resampled), one 36 h window (23-25 Nov) split at its midpoint;
  plus every PumpSwap coin in rec1/rec2 (278 coins, 39 graduations) as the unbiased check. Most migrated coins live 30 min to a few hours.
- Real cost, measured 24 Nov with Jupiter buy->sell quotes at 0.1 SOL: the Pump AMM fee is NOT 0.25%. It is dynamic by market cap:
  round trip 3.0-3.5% under ~1K SOL cap, 2.2-2.4% at 3-4K SOL, 1.8% at 16K, 1.1% at 52K, 0.6% at 200K+. GMGN column = that + 1%/side
  + 0.0003 SOL/side priority; Jupiter column = that + 0.1%/side. Fills: 8 s in (+0.15% measured on the tape), 9 s out, stop before target.
- Results (net per trade H1 -> H2, best variant chosen on H1, one-coin-at-a-time trades/day):
  CRT 15-240 min block sweep + close back inside, target the far side >= 3x cost: GMGN -3.7% -> -4.9%; Jupiter -0.1% -> -2.7% (~50-80/day). 0 variants positive in both halves.
  ORB first-volume-burst (green burst bar, stop at its low, 3-5R): GMGN +1.8% -> -0.8%; Jupiter +3.6% -> +1.3%, but n 27/37 and -3.5%/-4.6% without the best 3. Not proven.
  ORB after migration: +112% -> +57% on the GT list, which is SURVIVORSHIP (the list is today's top-volume coins, 79% win). On the unbiased
  tape the same rule is -37% -> +54% (n 11/12, medians -38%/+6%). Not proven; it needs >= 50 unbiased graduations (fresh.py polls new pools).
  X Scalper BUY flip 1m/5m + trend filter, out on SELL/stop/target: GMGN -1.3% -> -4.2%; Jupiter +0.5% -> -2.5% (~60/day). 0/36 both halves.
- Even at the hoped-for 0.25% pool fee + Jupiter, every "both halves positive" cell goes negative without its best 3 trades.
- Verdict: no candidate. Nothing implemented in the engine. The gross edge (+1 to +6%/trade) is real but smaller than the cost on these caps;
  the cheapest lever is still the fee: coins above ~50K SOL cap (~$7M) cost ~1% round trip on Jupiter, where these rules have not been tested yet.

## THE LAW (Alex, 25 Nov 2026)
"First find a winning recipe and don't stop discovering. Only on proven data you will trade, otherwise no." No meme trade with real money until a recipe is net positive after real cost on proven data (paper/replay, both halves). Keep discovering until then.

## Snipe + the 1,000-coin tournament, 25 Nov (Alex: "Snipe the coin then, you and Grok, but with extensive research" / "Trade the next 1000 memes on pump.fun starting 02:32, paper. Try 10 different systems on each one of them." / "Only on proven data will you trade, otherwise no.")
**All PAPER. No order, no browser tab.** Restart after a container restart (starts only what is down, everything resumes from its files):
`bash /home/user/sculps-store/tools/supercomputer/degen/up.sh` (watchdog command). Logs /tmp/tourney-record.log, /tmp/tourney.log, /tmp/snipe.log.
- **snipe.py** (conviction picks): candidates = the chain tape (fresh but alive: $30K-3M, 30+ SOL and 30+ distinct buyers in 15 min,
  buyers >= sellers, still trading) + Grok FRESH/HOT plays. Dossier per candidate: DexScreener (age, cap, liquidity), RugCheck (mint/freeze,
  top 10 ex-pools, insider networks, danger risks, LP), pump.fun `frontend-api-v3/coins?creator=` (the dev's other coins, how they ended),
  Helius (creation-slot tx count = bundles, dev wallet age), GeckoTerminal (1m candles -> 1m/5m structure; last 300 trades -> buyers,
  sellers, KOLs), the tape (5/15/60 min volume, dev sells), Grok "MEME <CA>". Hard checks (any = no) + 0-100 score with a reason per point.
  Entry score >= 70; 0.1 SOL; max 2 open; floor -0.3 SOL/day. Exits: 38.2% at +61.8%, 23.6% at +100%, 23.6% at +161.8%, 14.6% trailed 23.6%
  off the peak; stop -35% (break-even after rung 1, +61.8% after rung 2); 3 h max; dev sell or Grok "avoid" = out. Fills at decision + 9 s, 7%.
  Signal study (shadows, same exits, no score gate): Cupsey's buys, 2+ of the kolscan top-40 (weekly profit) buying within 15 min,
  every tape candidate, every Grok play. `snipe.py --study` = per source, halves, without the best 3. Live gate: `proof.check_paper`
  (>= 10 closed picks, net > 0, both halves > 0, cost >= 7%); the live executor is NOT wired, so even a passed gate does nothing yet.
- **Helius, measured 25 Nov:** pump-program logs = ~640-800 KB/s = ~46K credits/hour (2 credits / 0.1 MB). The free plan is 1M/month, so the
  firehose on Helius is only for the tournament (cap 300K credits, ~6.5 h, then the pump program moves to the node). snipe uses Helius for
  1-credit dossier reads and one mint socket per open pick only (cap 25K/day, own meter helius-credits-snipe.json).
- **snipe v1 backtest (tape-only part of the score, max 64/100, ladder, 9 s / 7%):** rec1 n5 -36%/pick (H1 n2 -58%, H2 n3 -22%);
  rec2 n3 +3.6% (H1 n2 +9.6%, H2 n1 -8.5%); at tape score >= 45: rec1 n0, rec2 n1 +8.6%. Nothing proven: too few "alive after 15 min" coins
  in 3 h of tape. The forward paper journal is the test.
- **tourney.py** (forward, from 00:32 UTC = 02:32 Athens, first 1,000 launches, one trade per coin per system, 0.1 SOL, +9 s in, +9 s out, 7%,
  every coin to rug (<10% of peak) / stall (15 min no trade) / 3 h): cupsey (first-60 s momentum), dip (the old scalp rule), breakout,
  second_leg, kol_cluster, grok_play, migration, xscalper (1m flip), crt (5-bar sweep, >= 21% range), snipe (tape score >= 45 + ladder).
  Feed: tourney.py --record -> /home/user/degen-rec/tourney-feed.jsonl (Helius pump logs + the node for PumpSwap); 00:32-00:35:47 from
  tourney-safety.jsonl.gz (stream.py --record, Chainstack). The engine replays the feed from line 1 on every start, journal rows once per
  (system, coin). Board: /tmp/tourney-status.json. Journal: trading-why/tourney-journal.jsonl. Sim: degen/test/test_tourney.py (rec2, 300 coins,
  73 trades, restart adds 0 rows). On rec2 every system but migration (+0.036 SOL, n3) was net negative.
- **Tourney v2 (25 Nov 02:48 Athens):** ~2/3 of launches tonight are pump.fun **mayhem-mode** coins (agent wallet BwWK1.. trades only them;
  5THovn printed 3.4e-8 -> 7.6e-7 -> 4.4e-8 in 30 s). They stay enrolled, but every fill now pays the coin's own impact for 0.1 SOL
  (median ln-move per SOL of its last 50 prints, half of it per side: ~0.2% on normal curve coins, ~1-7% on mayhem), and the board
  shows normal vs mayhem and net without each system's best 3. Container restart at 00:39-00:41 UTC: ~90 s of feed missing.

## 25 Nov 05:30 Athens: dip buys LIVE on Alex's order
Alex: "you buy the dips... keep doing that... go on GMGN... we can try." engine.py --live --alex-order, settings entry.filters "tourney_dip" = the tournament's dip rule exactly (60 s+ old, 1.5x+ from launch, 15-30% under the 5-min high, net buys and 2+ SOL in 60 s; TP +15%, SL -8%, 90 s, no trail), mayhem coins allowed, rug veto = dev sold, GMGN gate holders_min 15. 0.1 SOL, one coin at a time, day floor -0.3 SOL. Known fact: 0.64 of the tournament's +0.72 SOL came from two mayhem exits the paper filled 9 s late at +544%/+892%; a live sell cannot count on that. Back to the old law: filters "full", mc 20K-100K, trail_arm 0.1, holders_min 60.
- 25 Nov 05:55, "watch the coin before the dip" tested: engine replay of the tournament's 1,000 coins (real filters, 5% cost): plain dip 20 trades 40% win -5.2%/trade (h1 -, h2 -); watched dip (no new low 10 s, +2% off the low, buyers ahead 10 s; entry.dip_confirm_s 10) 10 trades 40% win -7.8%/trade. Both lose; watching did not help. dip_confirm_s stays 0 (off).
- 25 Nov 07:00 sweep.py, 48 variants of the dip (depth 10-20% to 30-45%, 2 or 8 SOL/min, TP 15/30%, SL 8/15%) on the tournament coins at 8 s lag and 7% cost: ALL 48 lost, best -10%/trade (reports/sweep-train.json). Same best rule at 4 s/7%: -1.1%; 2 s/5%: -1.4%; 1 s/3%: -2.0%. Speed cuts the loss but does not make this rule win: no edge in the dip itself.
- 25 Nov 07:45 night-paper bugs fixed: birth time lost in stream gaps (0 trades for an hour), stream moved to Helius (public node loses ~26% of trades), rug signs from the stream now refuse tourney_dip entries (two exits filled -39%/-45% after a rug inside the 8 s exit), one trade per coin per 10 min (5Uvrv7 was bought 3x). Replay -10.3% -> -7.1%/trade. Still negative.
- 25 Nov 09:05 the -$7 paper rug (5oCbWP, chart in the chat): slow grind up, top 07:44, lower highs and growing red volume for 5 min, bought the bounce 2 s before it went to zero; the stream had no holder data (dev/top10 None on 7 of 8 night trades: only coins watched from birth). Added: chain holder check (getTokenLargestAccounts, top 10 after the curve/pool > 30% refused, live only, cannot be replayed). Tried td_phase (refuse core.phase distribution/dead): replay WORSE, -6.0% -> -8.1%/trade, left off.
- 25 Nov 09:25 research rules tested on top of the current dip (green turn, rug gate, 10 min cooldown; -6.0%/trade, 43): buy/sell >= 1.6 over 5 min -> 2 trades only (-2.1%), too few to judge; higher low after the top -> 25 trades -8.1% (worse); both -> 1 trade. None adopted. Research (21 sources): nobody profitable buys a plain 15-30% dip under the 5-min high.
- 25 Nov 09:00 MUSCLE MEMORY (Alex: "what made you win and lose, just be a muscle memory"): degen/memory.py remembers every closed trade as the coin's picture at entry (11 features from the journal "in") + net; before an entry the engine recalls the 15 most similar (k-nearest, standardized, distance-weighted) and logs their expected net/win rate in the trade's "in.memory"; every close (paper/live) is learned into memory.jsonl (seeded with 264 replay + journal trades). Gate (settings memory_gate) OFF: honest test, remember 24 Nov -> gate 25 Nov (and the reverse): the kept trades were no better (-7.3% vs -8.8%, n=4; looser threshold -9.8% vs -8.8%). 264 examples, almost all losers: not enough to find a winning pocket yet. Turn the gate on only when a walk-forward test on 500+ remembered trades shows kept > skipped in both halves.
- 25 Nov 11:00 four NEW families that buy strength, not the dip (entry.filters nx_brk volume breakout through the 5-min high + buy/sell 5m >= 1.6 + buyers rising; nx_leg2 second leg; nx_grad PumpSwap migration momentum; nx_stair 1-min higher lows), each x 4 exits (fixed TP vs trails), tuned on tf first half (288 cells: 1 positive, n3), checked on tf second half + rec1 + rec2 at 8 s / 7%: NO winner (brk -6.3/-2.4/-13.4%, leg2 too rare (11 trades), grad -10.6/-4.7/-7.9%, stair -2.9/-9.0/-19.1%). Gross about 0% at 8 s; trails worse than fixed TP. Full table: degen/research/systems-25nov.md.
- 25 Nov 10:00 Athens paper books since 09:25 (morning, the quietest hours): R4 3 trades 0% win -20.4%/trade; loose 8, 12% win, -17.7%; wide 11, 18% win, -13.6%. Live paper is far worse than the replays (-4..-10%). Memory walk-forward (remember the 212 replay trades, judge the 19 new paper trades): it would have refused all 19, avg -15.3% -> the memory is right to say no in these hours. Next idea to test: trade only 15:00-19:00 Athens (btc-whales: 29% of volume) and compare books by hour.
- 25 Nov 10:45 R4 at 3% round trip (8 s lag): 25 Nov 29 trades +0.2% (h1 -2.7, h2 +2.9), 24 Nov rec1 11 trades +5.9% (h1 +0.4, h2 +10.4). At 7% it was -4.3% / +1.9%. Cost, not the rule, is what flips it: GMGN tip 0.003 SOL/side is 3.3% at 0.1 SOL; lower tip or bigger size.
- 25 Nov 11:10 paper since 09:25 (R4 13 trades 23% win -17.8%; loose 31, 10%, -16.3%; wide 47, 28%, -13.0%): far worse than the replays. Memory walk-forward on these 78: would refuse 77. Loose book gated by memory (thr -3%) vs wide ungated. Bug hunter checking the paper fill math.
- 25 Nov 12:10 bugs: up.sh pattern 'engine.py --night' matched the variant books, so a killed main book was never restarted (and the 0.5 SOL size never loaded: it traded 0.1); fixed to 'engine.py --night --show'. Paper buys now pop on Alex's screen too. Tournament 2 restarts itself on the next 1,000 coins when one finishes (board kept as tourney2-final-<start>.json).
- 25 Nov 12:15 STANDING ORDER (Alex): 'keep trading system on meme coins until we figure it out. We will not stop even if it takes 1 year.' Paper books + chained 1,000-coin tournaments + research agents never stop; real money only on proof.
- 25 Nov 12:50 tournament 2 (1,116 coins, 0.5 SOL, 6% cost, 9 s lag): kol_cluster TP50/SL30 20 trades 50% win +0.22 SOL (the leader); kol TP15 -0.07, TP10 -0.20, TP15/SL5 -0.26, TP50/SL5 -0.71; second_leg TP50/SL20 -0.24, TP10/15 -1.19/-1.37, SL5 -1.01/-1.51. Alex's 'out at +10-15%, stop -5%' made every rule worse: with a 9 s delay a -5% stop fires on noise and the fill is lower anyway; the worst losses (-0.27..-0.35 SOL = -55..-70%) are dumps inside the delay, unchanged by the stop level.
- 25 Nov 12:55 FIX for the big losses: coin age. Tournament 2 (0.5 SOL): age <30 s 150 trades, 19% win, -13.6%/trade, -10.2 SOL, 53 of 84 losses over 30%; 30-60 s -9%; 60-120 -7%; 120-300 +0.4%. Tournament 1: <60 s 160 trades -17%. Tourney systems now never enter a coin under 60 s (--min-age); the engine books already wait 60 s.
- 25 Nov 12:35 what Alex saw as a wall of losses: every time tournament 2 was restarted with new systems (4x in 40 min), it re-read the feed and toasted the last 10 min of the NEW systems' old trades (fast-exit and -5% stop versions, the worst ones). Toasts now only for closes < 2 min old after the feed is caught up. Holder reads moved off the tick (background thread).
- 25 Nov 12:46 Alex 'test 3000 new': tournament 2 run 1 (11:42-12:46, 1,466 coins) saved as degen-rec/tourney2-board-1795599687-at1466.json: crowd_dip 12 trades 75% +0.57 SOL, snipe 2 +0.36, older_dip 2 +0.19, second_leg 27 41% +0.19, migration 5 -0.52, kol_15 32 34% -1.12, kol_cluster 29 35% -1.23. A fresh 3,000 started 12:46 with the same 8 systems.
- 25 Nov 13:05 Alex: 'crazy narratives: take 50% when it goes up, leave the other, find the best time'. tourney.py exit mode "half": 50% out at +30% (filled 9 s later), the rest trails 25% under its peak, never under the entry, max 3 h; trade = average of the two halves. crowd_dip_half and second_leg_half in the fresh 3,000 beside the fixed-exit versions.
- 25 Nov 13:15 smart wallets, built from the chain (research/smartwallets-25nov.md): lists of wallets that made money across recordings (trips, and 'follow' = our own 9 s-late copy of their first buys), chosen only on earlier files; 2M variant cells (1/2/3 wallets, 60/300/900 s, first buy, >= 2 SOL buys, age 60/120, entry at signal or first 10/20% pullback, TP 10-100, SL 15-50, 10/30 min, exit on 2+ sells, mc/top-10/buyers/mayhem filters). Every average is negative in every period (-4..-17%/trade); 1,283 picks that passed on earlier data had a median of 41% win, -12% on the last hour. One family held: smart_pb (fol4 list in degen/smartwallets.json, 2+ first buys in 60 s, age >= 120 s, mc >= 60 SOL, buy the first 10% pullback, TP 15 / SL 50 / 10 min): 29 trades 76% win +8.4% OOS, tourney replay 25 trades 68% +2.71 SOL, BUT both rest on one +5x gap; without it -1.8%/trade at 6%, +1.2% at 3%. In tourney.py as a forward paper test only. Win rates of 70%+ need a small TP and a wide stop, and then 6% cost and late -50..-70% stop fills eat the edge.
- 25 Nov 15:20 crowd_dip_safe (biglosers-25nov.md): crowd dip + 5-min volume >= 1.4x the cap. Picked on 24 Nov + 25 Nov night, tested 25 Nov 08:38-13:06 UTC: 29 trades, 79% win, +1.62 SOL at 0.5 SOL/6%/9 s (+1.34 without the best); thresholds 1.2-1.8x also hold; on tournament 2's own coins 12 trades 83% +0.08. First rule at 70%+ win AND profit out of sample. Now in tournament 2.
- 25 Nov 18:20 PERP SHORTS PASS (research/perp-shorts-25nov.md): short Hyperliquid meme perps when a 1h bar pokes above the prior 24 h high and closes back under; TP 8% / SL 8% / 24 h; picked on earlier weeks 187 trades 66% +1.66%, test (last 3 weeks) 109 trades 67% win +1.81% avg, max DD $81 per $100/trade; 16/20 coins positive. Only in falling markets: May-Sep 49% -$326 (BTC-down filter -$77). perp_paper.py runs it on paper ($100/trade) from up.sh.
- 25 Nov 20:50 Athens **Low-cap pump start: REJECTED** (Alex: "Take the coin that seems like it's gonna pump, low cap. You take it and you're out."). Rule tested as a human meme trader reads it: cap <= $8-15K (SOL $70 = 115-215 SOL cap), coin >= 60 s, 3-12+ NEW unique buyers in 30 s, buys >= 65-85% of the 30 s SOL, 60 s volume >= 1-2.5x the minute before, fresh high over the 30-300 s high, a base (range <= 50%), no dev / top-10 selling, no chase (+30% in 30 s). Exits: TP 10/15/20/30/50/100%, SL 5/10/20%/none, 30-300 s, trails (10% under the peak from +20%, 15% from +30%, 20% from +30%). Fills like tourney.Trade (9 s in, 9 s out, own impact per side, 6%, 0.5 SOL). Train = 24 Nov + 25 Nov to 12:36 UTC (709 coins), test = 25 Nov 12:36-19:44 UTC (248 coins). Scripts: degen/research/lp_cap.py, lp_eval.py.
  - **Of 51,212 cells not one was positive on train** (non-mayhem only: 23,296, best -6.3%/trade). Median cell -15%/trade. Every feature bin of every feature was negative on train (-6 to -14%/trade).
  - At the first moment a low-cap coin shows a buy burst at a fresh high, the forward move is ~0 (median +0.1% at 9 s, -0.7% at 30 s, -2.7% at 90 s). The round trip costs ~8.5% (6% + ~1.2% impact a side at 0.5 SOL). Wins are 17-27%, not the 73% a +10/-5 shape needs.
  - Speed and cost do not save it: the same rule at 0 s lag and 2% cost is still -4.7%/trade on train (39% win). There is no edge in the signal itself.
  - **Mayhem coins are untradeable at this size**: median impact 68% a side for 0.5 SOL (the BwWK1 bot moves them on dust).
  - In tourney.py as **lowcap_pump** (cap <= $15K, 3+ new buyers/30 s, buys >= 65%, vol accel 1.5x, fresh 5-min high, clean; TP +10 / SL -5 / 60 s), a forward paper test only. Real tourney replay on test: **64 trades, 23% win, -3.00 SOL (-4.70 without the best 3)**, both halves negative (-1.19, -1.81). crowd_dip_safe on the same window: 9 trades, 78% win, +0.12 SOL (too few to judge, but it beats lowcap_pump). No lowcap_pump_trail: every trail was worse than or no better than the fixed exit on train.
- 25 Nov 22:20 Athens **Deep pools (attack the cost): REJECTED.** Idea: trade PumpSwap pools where 0.5 SOL barely moves the price, so the round trip is ~2-3% instead of 6-8.5%. Data: every non-mayhem SOL-quoted PumpSwap print in rec1, rec2-outside and rec-1125-* (1,609 coin-windows, 1.5M prints; 110 dropped as multi-pool/non-SOL garbage: XKpELt.. printed 0.73 -> 8.8e-8 -> 0.024 in seconds and alone made a fake +50%/trade cell). Scripts: degen/research/deep/ (load, depth, feat, bad, grid, test); grid: degen/reports/deep-train.json.
  - **Measured cost at 0.5 SOL by pool depth** (pool SOL from each print's own move, Q = sol/(sqrt(ratio)-1), median per coin; Q ~ 4.3 x sqrt(cap in SOL), ~86 SOL at graduation). Impact = 0.5 SOL in and out; pool fee from the 24 Nov Jupiter quotes; GMGN = +1%/side + 0.16% priority/tip, Jupiter = +0.1%/side:
    pool <50 SOL (87 coins, cap ~80 SOL): impact 2.6%, total GMGN 8.2% / Jupiter 6.1%; 50-100 (240, cap ~350): 1.2%, 6.8% / 4.7%; 100-200 (210, cap ~850): 0.8%, 6.4% / 4.3%; 200-500 (135, cap ~3.7K): 0.3%, 5.0% / 2.8%; 500+ (244, cap ~380K): 0.0%, **3.0% / 0.8%**. On GMGN the 1%/side platform fee is the floor: ~2.3% even on the deepest pool.
  - Rules (fills through tourney.Trade: 9 s in, 9 s out, own impact per side at 0.5 SOL; cost by the coin's cap; one coin re-entered only after a win, 5 min after the close): dip 5-12/8-20/12-30% under the 5- or 15-min high, 60 s volume >= 1/3/10 SOL, net buys or not; momentum +3/5/8/12% in 60 s at the 5-min high with buys >= 60%; pool >= 50/100/200/500 SOL; TP +10/15%, SL -5%, hold 2/5/10 min = 1,152 cells. Train = 24 Nov + 25 Nov to 12:36 UTC, test = 25 Nov 12:36-20:15 UTC.
  - **Train: 0 of 970 cells (n >= 30) positive at GMGN cost, 5 at Jupiter cost, 0 positive without their best 3.** Median gross per trade is about 0% (pool >= 200: -0.2%; >= 500: -0.9%): the cost drops but there is no gross edge left to keep. A -5% stop filled 9 s late on these pools pays ~-4% gross plus the cost; 20 of 34 exits of the best cell were the time stop.
  - Best train cell (dip 12-30% under the 5-min high, 10+ SOL/60 s, net buys, pool >= 200 SOL, TP 15 / SL 5 / 2 min): train 34 trades 32% win -0.6%/trade; **held-out 33 trades, 27% win, -2.8%/trade, -0.46 SOL at 0.5 SOL** (Jupiter cost -0.8%, still negative). Not added to tourney.py: nothing to forward-test that has not already lost out of sample.
  - Lesson: cost was never the only problem. On pump.fun curves the signals had no gross edge; on deep pools they have none either. The one lead stays crowd_dip_safe (curve, too few trades to judge).
- 25 Nov 23:10 Athens **Copy the proven winners (measured by us): REJECTED** (Alex: "copy the winners, if you gather a lot of them"). Scripts: degen/research/proven/ (load.py merges every recording, 3.93M -> 3.31M trades after de-duplicating overlapping recorders by (mint, user, side, sol, tok, slot); wallets.py; sim.py fills as tourney.Trade; run.py; robust.py).
  - Selection (TRAIN = everything before 25 Nov 14:03 UTC, 9.5 recorded hours): realized PnL per (wallet, coin) from chain amounts, closed = sold >= 90% of what it bought, pnl = sold SOL - bought SOL - 2%. Bots out: any buy in the creation slot (2,137), >= 20% of coins sold within 3 s (5,158), > 200 coins/day (350); creator trades on its own coin dropped. Kept: 10+ closed coins, 60%+ wins, net > 0 = **199 proven wallets** (median 14 coins, 67% wins, +0.31 SOL, median hold 54 s).
  - **They do not stay winners:** 123 of the 199 traded in the TEST window (25 Nov 14:03-20:24 UTC), only 57 were net positive there, together -3.37 SOL, median 50% wins.
  - Copy test (TEST, 9 s lag in and out, own impact at 0.5 SOL, 6% curve / 3-5.6% PumpSwap): single copy (first proven buy per coin) and clusters 2+/3+ wallets in 30/60/300 s; exits mirror their first sell, TP 10/15/20 SL 5, TP 15 no stop, trail 10% armed at +10%, trail 20%; age 0/60 s, with/without mayhem. **0 of 192 cells with 30+ trades positive.** Single copy, non-mayhem, age >= 60 s: 207 trades, 25-40% wins, -10..-12%/trade. All coins: 844 trades, -33..-44%/trade (mayhem impact). Mirror is the worst exit (-20..-44%): the wallets sell inside our 9 s lag.
  - Robustness (robust.py): stricter lists (15+ coins & 70%+ wins, slow holders >= 120 s, big buyers >= 0.5 SOL, loose 5+ coins), a second fold (train < 25 Nov 08:38 UTC, test 08:38-14:03): **0 of 48 cells with 30+ trades positive.** The only positive cells have 12 and 19 trades and turn negative without their best 3.
  - **No edge even at zero lag and zero fee** (impact only): single copy -0.6..-12.7%/trade, 2-of-proven in 300 s -0.01..-18%; the one +1.85% cell (k2/300 s, TP 15 no stop, 72% win) is +0.006 SOL without its best 3 and negative on fold B. Their PnL is speed and first-seconds entries we cannot copy. Nothing added to tourney.py; proven_copy not built. The lead stays crowd_dip_safe.
- 25 Nov 23:50 Athens **crowd_dip_safe on ALL the data: NOT a real edge. No crowd_dip_v2.** Scripts: degen/research/cds/ (stream.py turns the proven/ merge, 3.31M trades, 15,030 coins, 24 Nov 08:44 - 25 Nov 22:25 Athens, into one feed; replay.py runs it through the REAL tourney.py once at 0.5 SOL / 6% / 9 s / --dumpgate; sim.py re-plays variants and reproduces the real rows exactly: 74/74 crowd_dip_safe, 197/197 crowd_dip, pnl diff 0; eval.py, exits.py).
  - As is, every hour: **74 trades, 73% win, +0.82 SOL, -0.03 SOL without its best 3.** 24 Nov n15 +0.51, 25 Nov n59 +0.31. crowd_dip (no gate) n197 -4.36. By 4 h Athens block: 08-12h n26 85% +14%/trade; 12-16h n28 68% -2.3%; 16-24h n12 50% -14%. The +1.62 SOL sample was the 08-15h window.
  - What makes it lose: 5-min volume under 1.4x cap (0.5-1.4x: n123, 53-55% win, -7..-12%/trade) - the gate itself is right; coins on PumpSwap (n9 -28%); cap >= 800 SOL (n7 -52%); afternoon/evening Athens; dips deeper than 25% (-8..-18%/trade). Mayhem coins never trade (skipped by the rule; 48% of coins). Coin age and dev-sold-out do not separate.
  - 60/40 split (cut 25 Nov 07:22 Athens), grid vol gate 0.8-3.0 x holders 5-20 x deepest dip 35-60% x cap 50-200: train pick = vol 1.4, holders 10, dip <= 35%, cap 100 (the rule itself). TEST n50, 70% win, +0.13 SOL, **-0.57 without best 3**. Every neighbour is flat or negative; cap 50 or vol 1.7 collapses (-5.6 SOL).
  - Walk-forward 3 folds: OOS n59, 73% win, +0.48 SOL, **-0.22 without best 3**; fold 3 (25 Nov 12:58-22:18) n28 64% -1.05 SOL.
  - Exits (TP 6-30% x stop none/-15/-25% x hold 5-30 min): the train pick (TP 20 / SL -15) is 50% win on test, -0.51 without best 3. Stop -25% versions are +0.1..+0.4 without best 3 on test but win only 58-62% and were not the train pick (hindsight).
  - An 08-16h Athens window looks good (25 Nov n40 75% +1.00, +0.30 w/o best 3) but was found by looking at all the data; 24 Nov has only n14 (-0.06 w/o best 3). Not proven - needs a fresh day.
  - Verdict: the 70%+ win rate is real (~70-73% on every split) but the money is not: each win is ~+9% after cost and a few -40..-60% losers erase it; without its best 3 trades it is flat or negative everywhere. No recipe yet. Keep it in tournament 2 as a forward test only; the next lead to test on fresh data is the 08-16h Athens window + the -25% stop, decided BEFORE looking.
- **PRE-REGISTERED 25 Nov, judged on 26 Nov+ only: crowd_dip_morning** (tourney.py, in up.sh's --only list; takes effect at the next tournament-2 start, jobs NOT restarted). Frozen rule: crowd_dip_safe's own first signal (not mayhem, cap >= 100 SOL, 20-45% under the 5-min high, +10 holders in 60 s, 5-min volume >= 1.4x the cap; a first signal failing the gate kills the coin), taken ONLY when it fires 08:00-15:59 Europe/Athens (a first signal outside the window skips the coin for good); TP +15%, stop -25%, out at 30 min; 0.5 SOL, 6%, 9 s. In-sample (hindsight, real tourney replay of all the data): 55 trades, 67% win, +1.71 SOL, +0.86 without its best 3. Pass on fresh data = 30+ trades from 26 Nov 00:00 Athens on, 60%+ win, net > 0 AND net > 0 without its best 3. No change to these numbers before the verdict.
- 25 Nov 23:35 Athens **Learned from humans: REJECTED, no survivor** (Alex: "go on YouTube and learn... copy the learning method of humans"). 37 new scalper transcripts + 8 written guides -> 10 concrete patterns (bull flag, KOTH, curve velocity, final stretch, migration-line reclaim, dev buy >= 1 SOL, 15 s EMA cross, double bottom, round-number breakout, volume anomaly), 2,900 cells on the merged 3.31M-trade tape (9 s lag, 6%/PumpSwap table, 0.5 SOL; train = first 60%, test = last 40%). Picked on train: test wins 30-60%, every one negative (-6..-18%/trade); 0 cells with 60%+ wins and net >= 0 in both periods. "TP +15% no stop 30 min" gives 70-80% train wins on four patterns, then deep losers eat it on test. What the winners say they do is narrative/attention + speed; the chart only times coins they already picked. Full notes, sources and the journaling method: learned-from-humans.md; scripts degen/research/humans/.
- 25 Nov 23:50 Athens **PRE-REGISTERED, judged on 26 Nov+ only (frozen as found, no re-tuning):** `final_stretch` = the trade where a non-mayhem pump.fun curve FIRST reaches 70% (price >= (30 + 0.7 x 85)^2 / (30 x 1.073e9) SOL/token), coin >= 60 s old at that crossing, >= 10 SOL traded in the 60 s up to it; one decision per coin; TP +15%, no stop, out at 30 min. `final_stretch_sl` = the same entry, TP +15%, SL -30%, out at 30 min (caps the -60..-90% losers). Research (learned-from-humans.md): train 71% win -4.5%/trade n65, test 75% win +1.6% n48, negative without its best 3. In tourney.py and the tourney2 --only list in up.sh; paper only. Judge rule: 60%+ wins AND net >= 0 on 30+ trades from 26 Nov on.
- 25 Nov 23:55 Athens **THE BRAIN (a learned chart-reading model, not hand rules): REJECTED.** Alex: "muscle memory, pattern recognition, a real brain". Scripts: degen/research/brain/ (feat.py = the picture, build.py, train.py, shape.py; results result-25nov.json, train-25nov.log).
  - Data: the proven/ merge (3.31M trades, 13.9 recorded hours over 37.5 h, 20 recorder gaps excluded). Every 5 s per active coin (>= 60 s old, >= 3 trades and 0.5 SOL in 60 s): **577,988 pictures**, 53 features from the last 300 s only: returns at 5-300 s, drawdown/rise from the 1- and 5-min high/low, ten 30 s candles (last 6 returns, ranges, higher lows, low/high slopes, green count), SOL per bucket, buy share 30/60/300 s, unique buyers/sellers, new buyers, big-buyer and top-3 share, avg/max buy, age, cap, curve %, PumpSwap, mayhem, pool depth (impact per SOL), dev sold.
  - Label = what the trade really paid: in at the first print >= t+9 s, TP +10/15/20% or SL -5%, out at 60/120/300 s, filled 9 s after the decision, own impact at 0.5 SOL, 6% curve / 3-5.6% PumpSwap by cap. **Base rate: 11-19% wins, -11 to -13% per trade** for every config.
  - LightGBM (classifier on win, regressor on net), 9 exits x 2 = 18 models per split; validation picks config + threshold (top 0.1-20%, n >= 30), one open trade per coin, test looked at once.
  - **Main (60/20/20): not one model was positive even on VALIDATION (best -1.19 SOL). Chosen: TP15/SL5/120 s -> TEST 40 trades, 45% win, -9.2%/trade, -1.83 SOL at 0.5 SOL, -2.25 without the best 3.**
  - Walk-forward (test 55-70 / 70-85 / 85-100%): 48 trades 29% -3.28 SOL; 44 trades 52% +0.20 SOL (-0.33 without best 3); 38 trades 50% -1.35 SOL. 2 of 3 folds lose, the third is a best-3 lottery. 0 pass.
  - What the brain looks at (gain): pool depth/impact 66%, mayhem 12%, cap 8%: it mostly learns WHERE THE COST IS LOW, not a chart shape. With the cost features removed (shape.py, non-mayhem) the eye does see something: test AUC 0.73, top 1% wins 44% vs 17% base, but still -7.3%/trade; it reads volatility (max 30 s candle range 43%, rise off the 5-min low 11%), i.e. which coins will move, not which way enough to beat 6% + a 9 s late fill.
  - Verdict: no model saved, no "brain" system in tourney.py, up.sh untouched. The learned eye raises the win rate from ~15% to ~45-50% but never to 60%, and never net positive after cost on held-out time. Same conclusion as every hand rule: the edge a picture carries is smaller than cost + 9 s lag. What would change it is still speed (sub-second signer) and cost, then rerun build.py/train.py unchanged on the new data.
- 26 Nov 00:30 Athens **Narrative/meta proxy (what the human winners pick on): REJECTED, no survivor, nothing added to tourney.py or up.sh.** Scripts: degen/research/meta/ (load.py = the proven/ merge + launch names + the two newest files: 3.54M trades, 15,784 launches, 24 Nov 08:44 - 25 Nov 23:57 Athens; meta.py; socials.py; soc_test.py). Same honest test: proven/sim.py fills (9 s in, 9 s out, own impact at 0.5 SOL, 6% curve / PumpSwap table), non-mayhem only, one trade per coin per variant, TRAIN = first 60% of trades (to 25 Nov 14:22 Athens), TEST = the rest.
  - **(a) Metas.** A meta = a word in launch names/symbols that in the last 30/60 min appears in >= 4/6 launches from as many distinct creators and >= 3x its earlier share (causal baseline). 251-459 events (real ones: ansem, jensen, pompompurin, justice, zelensky, egg, pnut, pigeon; plenty of noise words too). Entries on the member ranked 1/2/3/2-3 by cap within 30 min: at the event, dip 15-35% under the 5-min high with net buys, breakout at the 5-min high (+5%/60 s, buys >= 55%), or attention velocity; cap >= 0/60/150 SOL, unique buyers 60 s >= 0/10/25; 30 exits = 10,620 cells. Train median -11%/trade; 0 cells with 60%+ wins and >= 0 on train; 0 in both periods. The 2nd-3rd coin of a meta is far worse than the leader (wins 8-18%, -11..-14%/trade): the copies die. Fair picks: best train avg (60 min, 6 creators, leader at the event, cap >= 60 SOL, TP 50 / SL 25 / 5 min) train 50% win +7.6% n44 -> **TEST 41% win, +1.2%/trade, +0.24 SOL, -1.5 SOL without best 3 (n41)**; best train with 60%+ wins (30 min, leader dip, TP 15 / SL 35) train 69% -1.3% -> **TEST 37% win, -14.5%, -4.5 SOL (n62)**.
  - **(b) Socials.** The launch's own metadata (Token-2022 mint -> uri -> JSON, public RPC + IPFS, 1,572 of 1,640 coins that ever reached 30 SOL / 50 trades): 88% have a twitter link (69% a tweet link, not an account), 49% a website, 2% telegram. Socials do not separate winners: "any socials" = all coins; website or 2+ links are WORSE (-10..-12%/trade on both periods); no socials looked +13% on train but n 11-29, test n 9-17, -2.5% median. The pump.fun creator listing misses ~half the coins (other launch front-ends), so socials.py reads the chain, not that API.
  - **(c) Attention velocity** (unique buyers 60 s >= 10/20/30 and >= 1.5/2x the minute before, cap >= 60/150 SOL, coin already >= 30 SOL / 50 trades) alone and x socials x meta: 4,320 cells. Fair pick (best train avg with 60%+ wins: in a meta + socials, U 20, 2x, cap >= 60, TP 15 no stop 30 min) train 60% +2.5% n60 -> **TEST 62% win, -8.3%/trade, -2.08 SOL, -3.04 without best 3 (n50)**. Of the 10 train cells with 60%+ wins and >= 0, 1 stayed >= 0 on test (all coins, U 30, 2x, cap >= 150, TP 15 no stop: 62.5% win, +0.5%, +0.32 SOL, **-2.67 without best 3**, n120): 1 in 10, the 10th-ranked, a best-3 lottery, not a pick.
  - Verdict: the name/meta and socials proxies carry no edge over the chart on our tape. Attention velocity raises wins to ~60% with TP 15 no stop (the same win-rate trap: a few -60..-90% losers eat it). The narrative the humans trade is on X/TikTok (who posted, views), which a name or a pasted tweet link does not measure; the next real test needs Grok/X calls time-stamped and joined to the tape.

## Why grok_play never traded, and every Grok call on the tape (25 Nov 2026, 22:15 UTC = 00:15 Athens 26 Nov)
- **The pipe is right, the source is dry.** grokworker.py -> /tmp/degen-grok-play.json {mint: [{at, cmd, line}]} -> tourney.py --record
  writes ["P", t, mint, cmd] for enrolled coins -> replay sets c.grok_t -> grok_play. File, key and mint format match; it did trade twice
  (6G9BfxTT, GV7iihnQ, 25 Nov 15:51/16:02 Athens, both rugs). Two real causes:
  1. **Grok is capped.** The live page says "You've hit your weekly limit. Resets November 30". Since ~06:30 UTC (08:30 Athens) 95% of
     MEME answers were Grok's empty bubble (text "Grok"); the reader took it as an answer, saved "wait" and marked the coin done forever
     (~400 fake waits). Fixed in grokworker.py: an answer with no body is no answer; the limit banner stops all asking (checked before
     sending, 15-min back-off, state in DEGEN_TMP/degen-grok-status.json). No play is possible until the cap resets or Alex raises it.
  2. **Coverage.** Grok is only asked about snipe.py's candidates. Of 3,150 coins per tourney2 batch, 41-54 were ever asked; HOT plays
     are older coins, never enrolled. Even with Grok answering, grok_play sees ~1-2% of the field.
- **Every Grok play ever logged:** 86 events on 31 coins (66 HOT, 20 MEME), 24 Nov 23:55 - 25 Nov 20:23 UTC. Tape found for 20 events /
  13 first calls (the HOT ones mostly fell before any recorder ran). Replay: in at call + 9 s, 7% round trip, out at 30 min, exits
  filled 9 s after the trigger.
  | first call per coin (n13: MEME 11, HOT 2) | win | mean/trade | 
  |---|---|---|
  | TP 15 / SL -5  | 54% | +2.6% |
  | TP 15 / SL -25 | **69%** | **+3.9%** (MEME 73% +1.1%, HOT 50% +19.5%) |
  | TP 20 / SL -5  | 46% | +1.6% |
  | TP 20 / SL -25 | 62% | +3.7% |
  Every event incl. repeats (n20), TP 15 / SL -25: 55% win, -1.7%. Best cell without its best 3 trades: **-7%/trade**. n13 is anecdote,
  and the cell was picked from 4. Needs 30 covered first calls: ~2 covered per hour while Grok answers -> ~9 more hours of an uncapped Grok.
- **Pre-registered 25 Nov (frozen, judged 26 Nov+ only):** grok_play = Grok's first play, in at +9 s, TP +15%, SL -25%, out at 30 min
  (was: golden ladder, stop -35%, 3 h). Already in up.sh --only. Paper only; nothing goes live on this.

## Speed x cost grid, 26 Nov 2026 (00:30-01:10 Athens): how fast and how cheap before anything wins 60%+ AND is net >= 0?
Scripts: degen/research/latcost/ (tape.py = proven/ merge, 3.31M trades, fills as tourney.Trade with the lag as a parameter and the cost
subtracted per cell; grid.py = crowd_dip_safe family (36 entries, from cds/replay.py's real tourney capture), final_stretch family (12),
lowcap_pump family (16), proven-wallet copy (8, wallet lists chosen on EARLIER data only), each x 48-77 exits; brain_build.py +
brain_grid.py = the brain's 578K pictures relabelled for every lag, LightGBM refit per lag and cost). Results: grid-26nov.json/.log,
brain-grid-26nov.json/.log. Check: the fill reproduces the real tourney crowd_dip_safe rows (74 trades, +0.822 vs +0.817 SOL).
Honest test: TRAIN = first 60% of the tape (to 25 Nov 14:33 Athens), TEST = last 40%. Per (candidate, lag, cost) ONE variant chosen on
TRAIN (n >= 30; rule A = best train average among 60%+ win & net >= 0; rule B = best train net without its best 3), read once on TEST.
PASS = test n >= 30, win >= 60%, net >= 0. STRICT = also net >= 0 without the best 3. Lag = tape seconds from signal to fill, both sides.
Cost = every fee on top of own impact (0.5 SOL, impact modelled per coin).

| candidate (test of the train pick) | 0.5 s | 1 s | 2 s | 4 s | 9 s |
|---|---|---|---|---|---|
| crowd_dip_safe @1.5% | 54% -8.1% (n26) | 62% -15.4% | 65% -11.6% | 73% -3.0% (B) | 65% -5.3% |
| final_stretch @1.5% rule A | 60% -12.8% | 64% -9.2% | 64% -10.1% | 56% -8.7% | 45% -13.8% |
| final_stretch @1.5% / 2.5% / 4% rule B | 67% -1.4% | **74% +2.9% / +1.9% / +0.4% PASS** | **67-71% +2.7% / +2.9% / +1.4% PASS** | 48% -1.6% | 45% -13.8% |
| lowcap_pump @1.5% | 41% -2.6% | 40% -0.3% | 40% +3.8% (wins too low) | 38-43% | 34-36% |
| copy proven wallets @1.5% | 67% -4.5% (n86) | 71% -4.5% | 65% -4.8% | 65% -6.2% | 52% -5.6% |
| brain @1.5% | 51% -0.1% (n82) | 44% -2.9% | 47% -1.9% | 51% -1.1% | 49% -1.1% |
At 6% (today's GMGN) every candidate fails in every lag column. Brain: 0 of 20 cells pass (best 0.5 s / 1.5%: 51% win, -0.1%/trade).
- **Smallest cell where anything passes: 1 s lag and 4% round trip (or 2 s and 4%): final_stretch, test n42, 69% win, +0.4% / +1.4%/trade.
  It is NOT strict anywhere: without its best 3 trades it is -0.5 to -1.2 SOL in every passing cell.** And it passes only under pick rule B
  (rule A, same data, picks a variant that loses -9..-13%/trade), not at 0.5 s or 4 s (not monotonic in speed = noise in n42).
- The frozen pre-registered final_stretch (curve 70%, >= 10 SOL/60 s, TP 15, no stop, 30 min), by cell: TEST is positive at every lag
  (83-88% win, +6..+13%/trade, wo3 > 0 at 0.5-4 s up to 6%), but TRAIN is negative in almost every cell (-0.4..-5.6%/trade). Both
  periods >= 0 only at 0.5 s with <= 4% and 4 s with <= 2.5%. The last 10 h were a good regime for it, the first 24 h were not. Tomorrow's
  pre-registered forward test (unchanged) is the real answer; this grid says speed + cost would roughly add +4-8%/trade to it.
- Verdict: no candidate is a proven recipe even at 0.5 s / 1.5%. Speed and cost are necessary (at 9 s / 6% nothing comes close) but not
  sufficient: the only near-pass is one entry family on 42 test trades, lottery-shaped. THE LAW stands: no real money.

### What it would take to reach ~1-2 s and ~2.5-4% (read-only research, no keys, no transactions)
- **Fee floor is the venue, not the bot.** pump.fun bonding curve = 1.25%/side (0.95% protocol + 0.30% creator) = **2.5% round trip before
  any bot fee**; PumpSwap 1.25%/side under 420 SOL cap, 1.2% at 420-1,470 SOL, falling to a 0.30%/side floor at 98K+ SOL cap
  (pump.fun/docs/fees). So 1.5% round trip is impossible on the curve and on young PumpSwap coins; final_stretch (a curve trade) can
  never cost less than ~2.6%.
- **Cost per route, 0.1 SOL round trip** (curve fee 2.5% in all): GMGN 1%/side + its tip/priority (measured 0.0033 SOL buy = 3.3%) ~7%
  (measured); GMGN with tip 0.0005 / priority 0.0001 ~5%; PumpPortal Lightning API 1%/side -> ~4.6%; **PumpPortal Local API 0.5%/side
  (we sign and send ourselves) -> ~3.6%**; our own transaction (solders/solana-py building the pump / pump-amm buy/sell from the official
  IDL in github.com/pump-fun/pump-public-docs, no platform fee) -> ~2.6-2.8% with priority 0.0001 SOL/side and a minimum Jito tip
  (1,000 lamports, ~0.001%). At 0.5 SOL the fixed SOL fees shrink 5x. Building our own drops 1-2% vs PumpPortal but means tracking pump's
  program upgrades (account lists change, e.g. the fee-recipient change Chainstack documents).
- **Latency, measured from this container 26 Nov:** our feed already lags the chain: Helius logsSubscribe (processed) prints arrive a
  median **1.8 s after the block time** (p10 0.7, p90 5.6; n16), the public-node recorder **4.3 s** (n25). HTTPS first byte (cold, through
  the container proxy, incl. TLS): PumpPortal 0.20 s, Jito NY block engine 0.35 s, Jito Frankfurt / mainnet 0.43 s, public RPC 0.16 s.
  A Solana slot is ~0.4 s; a well-tipped transaction usually lands in 1-2 slots. So the tape lag we would really get =
  feed delay + decide (ms) + build/sign (ms; +0.2 s for a PumpPortal Local round trip) + send (0.1-0.4 s) + land (0.4-0.8 s):
  **~3-4 s with today's Helius websocket, ~1.5-2 s with a geyser/gRPC feed (Helius LaserStream, Yellowstone; paid) and a kept-alive
  connection to Jito / Helius Sender**. Sub-1 s needs a colocated server in a validator region (NY/Frankfurt/Amsterdam), not this container.
- **So the passing cell (1-2 s, <= 4%) needs all three:** (1) a paid gRPC/LaserStream feed (also fixes the 26% gaps); (2) a local signer
  with its own hot wallet sending through Jito/Helius Sender with a fixed small priority + tip (PumpPortal Local is the fastest build,
  0.5%/side; own solders build is cheaper); (3) the 0.1-0.5 SOL size and one-at-a-time rules unchanged. None of it is built, none of it
  is justified until a candidate passes STRICT on fresh data. Next step if ever: re-run grid.py + brain_grid.py unchanged on 2-3 new days.
- Sources: pumpportal.fun/fees (Lightning 1%, Local 0.5% per trade); pumpportal.fun/trading-api and /local-trading-api/trading-api
  (pools pump / pump-amm / auto, priorityFee, jitoOnly); pump.fun/docs/fees (curve 1.25%, PumpSwap tiers 1.25% -> 0.30%);
  docs.jito.wtf/lowlatencytxnsend (1,000-lamport minimum tip, regional block engines); helius.dev/docs/laserstream and
  helius.dev/blog/laserstream-websockets (LaserStream, up to 200 ms faster than standard RPC websockets); helius.dev/sender (SWQoS + Jito
  dual send); defillama.com/protocol/gmgn and coincodecap.com/gmgn-review (GMGN 1% per trade, each side).

## Perps (Hyperliquid meme perps): cost 0.19% round trip, lag irrelevant on 1h bars
- 26 Nov 01:40 Athens **PERP STUDY 2: two new rules PASS, added to perp_paper.py as paper rules, frozen 26 Nov** (research/perp2_fetch.py, perp2_study.py, perp2_check.py, perp2_picks.json; replay test degen/test/perp2_replay.py).
  - Coins read live from metaAndAssetCtxs (no meme tag exists in the API: k-prefix + meme names, never DOGE/TRUMP/kLUNC): 24 memes. 1h bars 4 May -> 26 Nov (Hyperliquid serves the last 5000), hourly funding. Signals and exits on 1h bars, SL first when a bar touches both; cost 0.19% (taker 0.045% x2 + slip 0.05% x2) + funding.
  - Tested both sides, filter none / BTC regime, TP 2-8% x SL 4-12% x hold 4-48 h: failed breakout/breakdown, range fade (48 h range <= 8/15%, flat EMAs), funding extreme (|rate| >= 0.0025/0.005/0.01%/h), BTC-led lag (BTC 1-3% in 1/4 h, meme < 30% of it), session open (00 UTC, 10:00 and 16:00 Athens first hour, fade and follow). Train first 60% (to 4 Sep), test last 40%, plus 3-fold anchored walk-forward re-picking each fold. Pass = test >= 30 trades, >= 60% win, net > 0, still > 0 without the best 3, WF pooled >= 60% and > 0, 2+ folds positive.
  - **us_open_short** (SHORT when the 16:00-17:00 Athens bar closes >= 1% down; entry 17:00; TP 3% SL 8% 48 h): **test 237 trades, 75% win, +0.72%/trade, +$172 per $100/trade** (+$163 without best 3, DD $86); WF 320 trades 65% +$170. Holds in rising BTC blocks too (whole history: rising 72% +$124, falling 74% +$202), 18/24 coins positive, cost x2 still +$127, every neighbouring exit positive (64-81% win). Weak spot: Oct -$27; 54 distinct days, up to 23 open at once (one correlated bet per day).
  - **utc0_dip_long** (LONG when the 00:00-01:00 UTC bar closes >= 2% down; entry 01:00 UTC; TP 3% SL 4% 12 h): **test 57 trades, 81% win, +1.51%/trade, +$86** (+$77 ex best 3, DD $10); WF 74 trades 70% +$111, 3/3 folds positive; 20/23 coins positive; cost x2 +$75. Weak spot: only 20 days, Oct carries it (+$91), mostly falling weeks.
  - Passed the bar but NOT added: utc0 follow long with BTC-up filter (test 69, 88%, +$51) - only 2/3 folds, flat weeks lose, Sep carries it.
  - **Failed:** funding fade (both sides), BTC-led lag (best: long after a BTC 1% hour, test 52 81% +$134 but only 1 fold positive), range fade (high win, WF negative), failed breakdown long, London/UTC0 fades. Asymmetric TP2/SL12 shapes give 75-88% win on many families but the WF net goes negative - win rate alone proves nothing.
  - **The current paper rule (failbo short TP8/SL8/24h) on the long 1h history: May-4 Sep 1,167 trades 51% win -$304; 4 Sep-26 Nov 689 trades 57% win +$452.** It is below 60% on both halves on 1h exits; its 67% was a 3-week falling-market read.
  - Paper runner proof: the runner's own poll() replayed hour by hour over 52 days of cached 15m data matched the backtest on 178 of 181 trades to <0.002%/trade (3 differ on NOT/HMSTR, where the native 1h open differs from the first 15m open). `perp_paper.py --dry2` ran the signal code on live candles: 2 hits in 3 days (MOODENG 25 Nov 17:00, USELESS 24 Nov 17:00), wrote nothing. The running perp_paper.py picks the new rules up only after a restart; its state gains a "rules" key, journal rows carry rule=<name>.
- 26 Nov 05:10 Athens **PERP STUDY 3 (research/perp3_study.py, perp3_check.py, perp3_nullc.py, perp3_fetch.py; results /home/user/degen-rec/perps3/study3.json): NO new rule added.** perp_paper.py unchanged (the running one, started 26 Nov 01:30 Athens, already runs both frozen rules: no restart).
  - (a) Hour scan on the 24 memes: every Athens hour x bar down/up x 1%/2% x follow/fade = 192 families, perp2 exit grid, picked on train. Strict bar (perp2's bar + ALL 3 WF folds positive): 12 pass; perp2's 2/3-fold bar: 23 pass. **Chance passes expected among 192:** random bars (null A) 3.6-4.6 strict / 15-17 at 2/3; random hour, same move (null B) 4.6-5.2 / 15; **day-clustered null C (each family's mask rolled by one random non-whole-day shift, all coins together, so coins still fire on the same bars) 6.9 strict / 22.4 at 2/3, against 12 / 23 found.** Clustering is the trap: an hour family is ~45 days, not 200 independent trades.
  - Best two: 08h Athens down >= 1% FOLLOW short (TP8 SL10 24h, test 199 65% +$320, WF 260 63% +$358, 3/3 folds, cost x2 +$282, 18/24 coins) and 05h down >= 1% FADE long (TP5 SL8 12h, test 249 62% +$214, WF 363 66% +$259, 3/3). Both: chance-as-good under null C 0.58 and 1.15 families out of 192, and BOTH neighbouring hours lose (07h/09h short -$404/-$170 whole; 04h/06h mixed). That is the noise signature; not added. Re-test them on the paper journal's data in 4 weeks, not before.
  - The frozen rules on null C: us_open_short single-family chance 1.2%, utc0_dip_long 2.1%. Fine for one family, not strong for perp2's ~100: the paper run is the real proof.
  - (b) Frozen rules unchanged on 16 non-meme majors and 16 HIP-3 xyz assets (top by volume, cost kept 0.19%; confirmation only, HIP-3 fees not checked): **us_open_short is general** - majors 425 trades 71% +$77 (13/16 coins +), HIP-3 364 68% +$170 (13/16 +; NVDA, MU, SNDK lead) - but only on test (Sep-Nov: majors 79% +$168, HIP-3 76% +$174), flat-to-negative on train (-$91 / -$4). On memes it was positive in both halves. **utc0_dip_long is NOT general**: majors 58% +$24, test 51% ~$0; HIP-3 44% -$36. Treat it as meme-only and the weaker of the two.
  - (c) Daily cap, top-N coins by |16:00 bar move|: us_open_short top-3 keeps the win rate (whole 73%, test 79% vs 75%) and cuts whole-history drawdown $172 -> $40 (net/DD 2.0 -> 3.9), net $345 -> $153; bottom-3 is worse (net/DD 1.4), so the biggest movers are the better half, but most of the gain is fewer correlated bets. **utc0_dip_long must NOT be capped**: top-3 drops it to 61% / +$21; its edge lives on the broad-dump days when many coins fire. Not applied to the frozen rules (they stay as registered); a top-3 cap on us_open_short is a candidate for the live sizing decision.

## Stops vs rug exits on final_stretch, 26 Nov 2026 02:40 Athens (Alex: "you put stops always")
- **Tonight's tourney2 (from 23:54 Athens, feed replayed through tourney.py's own code = the live journal on all 32 rows, 0 mismatches;
  worst = lowest print between our fill and our exit fill).** final_stretch 13 closed on the board: 10 won (77%), -0.17 SOL. final_stretch_sl
  16 closed: 8 won (50%), -1.91 SOL.
  - **Dips that came back (the stop sold them, no stop won):** 9w6QTJ (worst -47%, then TP: no stop +0.17, stop -0.36), EN9T3c (worst -62%,
    then TP 11 min later: +0.28 vs -0.44), 2wFZyx (worst -22%, TP after 16 min, both won). GFThBN: stop -0.35 at -37%, no stop still open.
  - **Real rugs (equal loss with or without the stop, ~-0.95 each):** D4iwkk, 8Uk5mR, GNt1fC = a **bundle dump**: 10-17 different wallets
    each sell 1-3 SOL / 1-4% of supply in the SAME second, the curve goes from 90% to 15-50% in one slot. The -30% stop "filled" at -89%
    because the 9 s exit lag lands after the crash. r5QmMe: same dump, then the dev sold 10.8% of supply 40 s later (already at -88%).
    No single seller was big (largest 2-7 SOL), no dev sale before the crash, no liquidity pull (a pump.fun curve cannot pull liquidity;
    PumpSwap LP removals are not in our feed).
  - **Small losers: TP decided, filled under cost** (6xHaYB +2% gross -> -4% net, 45wGzH): the 9 s lag, not a dip.
  - D4iwkk shows the lag twice: TP +15% decided at +24%, the bundle dumped inside the 9 s, filled at -90%.
- **final_stretch_rug, PRE-REGISTERED 26 Nov, frozen, judged on live signals after 26 Nov 02:40 Athens only:** final_stretch's entry, TP +15%,
  out at 30 min, NO price stop; out at once (fills +9 s) when the trade just printed is the dev selling, a top-10 holder (by balance before
  the sell) selling >= 5% of supply in one trade, or one sell >= 12 SOL. Tune: research/fs_rug_tune.py, merged tape (research/proven/load.py
  pickle, 3.31M trades) through tourney.py's own code at 9 s / 6% / 0.5 SOL, split at the 60% time quantile (25 Nov 11:49 Athens), 84 cells.
  Pick rule set before reading the test half: all three signals on, best train win %, ties by train net.
  | 9 s / 6% / 0.5 SOL | train n62 win | train net | test n46 win | test net | test net w/o best 3 |
  |---|---|---|---|---|---|
  | final_stretch (no stop) | 66.1% | -2.46 | **76.1%** | **+0.50** | -0.45 |
  | final_stretch_sl (-30%) | 54.8% | -2.87 | 71.7% | +0.01 | -0.92 |
  | **final_stretch_rug** (dev, 5%, 12 SOL) | 64.5% | -2.60 | **76.1%** | **+0.46** | -0.49 |
  | dev sells only | 66.1% | -2.47 | 76.1% | +0.50 | -0.45 |
  | one sell >= 2 SOL (best train net) | 35.5% | -1.10 | 47.8% | -0.64 | -1.19 |
  | top-10 >= 1% | 50.0% | -1.84 | 63.0% | -1.03 | -1.66 |
- **Verdict: no rug exit beats no-stop on this entry.** Every tighter threshold cuts the win rate (they fire on normal profit taking at the
  70-90% curve) and loses on test; the loose ones barely fire and equal final_stretch. The rugs that cost money are one-slot bundle dumps:
  any exit we see on the tape arrives after them at 9 s. A -30% price stop only adds losses (sells recovering dips) and saves nothing on a
  bundle dump. The only thing that would help is seeing the dump before it lands (a bundle of fresh wallets that bought together in one
  slot near launch, all still holding) -> an ENTRY filter, not an exit; untested. Tonight's feed with the frozen rule: 15 closed, 67%,
  -0.64 SOL (r5QmMe closed on the dev sale at -94%; final_stretch still holds it, blind).
- Wiring: tourney.py `rug_signal()` + `fs_rug()` + `final_stretch_rug` (Coin.on_holder now keeps `last_tok`); in up.sh's tourney2 --only list.
  final_stretch and final_stretch_sl unchanged. The running tourney2 process picks it up only after a restart; a restart replays the feed
  from line 1, so its rows before 02:40 Athens are in-sample (seen in this study) and are not part of the judgement.

## Dynamic exits + LEECH re-entry, 26 Nov 2026 (02:15-03:30 Athens): REJECTED, nothing added to tourney.py or up.sh
Alex: "you work with take profit / stop loss always, test your system, don't stop until it's done" and "scalp more than one dip in a coin, like a leech, suck it dry".
Scripts: degen/research/dyn/ (load.py = the proven/ merge + every newer file: 4.11M trades, 24 Nov 08:44 - 26 Nov 02:12 Athens; core.py = signals, exit
components, fills; build.py; brain_sigs.py; run.py; results result-rules-26nov.json, result-brain-26nov.json, run-26nov.log).
- Entries exactly as tourney.py decides them (checked against tourney2's own rows tonight: final_stretch 14/14 coins matched, median |net diff| 1.8%;
  crowd_dip_safe 20/24, smart_pb_dev 51/55; the rest of the diff is the merged tape's earlier timestamps). final_stretch_rug not touched.
  Brain = research/brain/build.py pictures (720K) scored walk-forward in 5% blocks by a model trained only on earlier blocks, top 1% / 0.2%, first pick per coin.
- Fills as tourney.Trade: 9 s in, 9 s out, own impact at 0.5 SOL, 6% curve / PumpSwap table, coin ends at rug (no lag) / 15-min stall / 3 h.
- Exit components (each alone and combined, 28,544 variants per family): TP 10-40% / SL -20/-35% / 5-30 min as the frame; momentum fade (buy share
  15/30 s < 30/40/50%; net SOL flow 15/30/60 s < 0 or < -1 SOL); volume dry-up (30 s volume < 10/25/50% of the 30 s before entry); structure (break of
  the last confirmed swing low on 10/20 s bars, 0/3% buffer); ATR trail (1.5/2.5/4 x the coin's own 15 s true range from the peak); profit lock (from
  +8/12/20%, never below cost+1%); rug exits (dev sell, a 2%+ holder sells, one sell >= 2/5 SOL); partial (half at +10/15%, rest on any of the above,
  optional back-to-entry stop).
- LEECH: after each exit, the same coin is bought again on the next dip (12-35% under the 5-min high, buys >= 55%), momentum return (at the 5-min high,
  +5%/60 s, buys >= 60%), higher low (2-min low above the 2-min low before, at the 30 s high), any of them, or crowd dip's own signal; only while alive
  (60 s volume >= 3/10 SOL, not mayhem, dev not sold out, no dev sell 120 s, no 5 SOL sell 60 s, < 2.5 h old, > 10% of peak); cooldown 30/120 s; max 2/3/5.
- Method, declared before any test number: train = before the 60% trade quantile (25 Nov 17:02 Athens), test = after; walk-forward 3 folds (test 55-70,
  70-85, 85-100%, re-picked each fold). Pick per family and exit type on train only (n >= 30): best net without its best 3 among 60%+ win & net > 0,
  else the best net without best 3. STRICT = test n >= 30, 60%+ win, net > 0, net without best 3 > 0, the same on the pooled walk-forward, 2 of 3 folds > 0.
- **Result: 0 of 33 picks (11 exit types x 3 judgeable families) and 0 of 33 leech picks pass. Not one is positive on test.** Every type's pick
  wins 30-56% on test at -4..-15%/trade. The dynamic exits cut winners early more often than they cut losers: at 9 s the signal is already old.
  Even HINDSIGHT (best test cell of 28,544, never a pick): final_stretch tp25/5 min/atr1.5 66% +1.4% +0.48 SOL but -0.23 without best 3 (its train 49%
  -2.0 SOL); smart_pb_dev 64% -1.65 SOL; brain top 1% 60% -4.82 SOL; crowd_dip_safe (test n27): no 60% cell at all.
- The frozen rules on the whole tape: final_stretch train 70% -2.32 SOL / test 65% -1.40 (n74/68, the 75% tonight is the same 65-70% win rate, losers
  -40..-90% eat it); crowd_dip_safe train 77% +1.75 / test 52% -1.92 (n27, too few); smart_pb_dev train 74% +2.66 / test 64% -2.30 (wallet list trained
  before 25 Nov 11:39, so its train is in-sample); brain top 1% 62% -13.8%/trade (n101; the 0.2% cut leaves 10 trades).
- crowd_dip_morning CANNOT be judged on this tape: no 08-16 Athens hour after the split (train only: n55 67% +1.71). Its frozen forward test stands.
- **Leech answer: the 2nd and later entries in a coin win LESS and lose MORE than the first, on every family and setup** (all data, frozen exit):
  final_stretch #1 68% -5.2% (n142), #2 52-65% -10..-20%, #3+ 49-59% -14..-21%; crowd_dip_safe #1 70% -0.4%, #2 53-71% -3..-24%, #3+ 51-61% -14..-20%;
  smart_pb_dev #1 70% +0.5%, #2 54-65% -7..-9%, #3+ 53-58% -7..-11%; crowd_dip_morning #1 67% +6.2%, #2 41-53% -2..-12%. The only exception, brain #2
  (67-70%, -5..-7%) is still negative. The first dip is the trade; a coin bought back after an exit is a coin whose move is spent. No <entry>_leech.
- Verdict: no <entry>_dyn and no <entry>_leech registered; tourney2 untouched (no restart needed). Exits were never the missing piece: at 9 s / 6% the
  entries carry no edge that any exit can keep. Rerun unchanged on new days: python3 load.py DIR; build.py DIR; run.py DIR OUT.json.

### Full table (TEST = after 25 Nov 17:02 Athens; each cell: win%, net %/trade, net SOL at 0.5 SOL, (net without best 3), n; leech cfg = setup/floor SOL/cooldown s/max entries)

| exit (pick on train) | final_stretch | crowd_dip_safe | smart_pb_dev |
|---|---|---|---|
| frozen rule, TEST | 65% -4.1% -1.40 (-2.10) n68 | 52% -14.2% -1.92 (-2.77) n27 | 64% -8.8% -2.30 (-3.04) n52 |
| fixed: TEST | 46% -13.1% -4.44 (-5.44) n68 | 41% -10.1% -1.36 (-1.90) n27 | 48% -9.2% -2.40 (-4.21) n52 |
| fixed: walk-forward | 60% -6.0% -2.20 (-2.96) n73 | 47% -11.9% -2.02 (-2.56) n34 | 50% -11.6% -3.37 (-4.10) n58 |
| fixed: LEECH TEST | 45% -12.5% -6.05 (-7.04) n97 mom/3/120/2 | 36% -13.8% -2.48 (-3.02) n36 mom/3/120/2 | 41% -14.1% -5.13 (-6.94) n73 mom/10/120/2 |
| momentum_share: TEST | 41% -10.7% -3.62 (-4.62) n68 | 33% -11.7% -1.58 (-2.00) n27 | 46% -9.1% -2.36 (-3.10) n52 |
| momentum_share: walk-forward | 49% -6.0% -2.20 (-3.20) n73 | 38% -12.9% -2.20 (-2.69) n34 | 47% -8.1% -2.35 (-3.14) n58 |
| momentum_share: LEECH TEST | 41% -9.9% -4.94 (-5.93) n100 mom/3/30/2 | 42% -7.3% -1.38 (-1.89) n38 mom/10/30/2 | 47% -10.1% -3.82 (-4.57) n76 mom/10/120/2 |
| momentum_flow: TEST | 37% -6.6% -2.24 (-3.42) n68 | 30% -11.7% -1.58 (-2.00) n27 | 42% -9.6% -2.48 (-3.24) n52 |
| momentum_flow: walk-forward | 37% -9.6% -3.50 (-4.26) n73 | 24% -15.7% -2.66 (-3.14) n34 | 38% -8.8% -2.57 (-3.27) n58 |
| momentum_flow: LEECH TEST | 32% -8.1% -4.02 (-5.21) n99 dip/10/120/2 | 37% -7.8% -1.49 (-1.99) n38 mom/10/30/2 | 42% -8.8% -3.48 (-4.24) n79 mom/10/30/2 |
| volume_dryup: TEST | 43% -9.8% -3.31 (-4.12) n68 | 33% -11.6% -1.56 (-1.99) n27 | 54% -12.5% -3.24 (-4.00) n52 |
| volume_dryup: walk-forward | 47% -7.7% -2.83 (-3.59) n73 | 35% -12.7% -2.17 (-2.66) n34 | 47% -11.2% -3.23 (-3.97) n58 |
| volume_dryup: LEECH TEST | 39% -10.3% -4.73 (-5.54) n92 mom/10/120/2 | 40% -9.2% -1.75 (-2.26) n38 mom/10/30/2 | 57% -8.2% -3.22 (-4.02) n79 mom/3/30/2 |
| structure: TEST | 41% -12.4% -4.22 (-5.21) n68 | 37% -11.1% -1.50 (-1.94) n27 | 42% -9.5% -2.48 (-3.24) n52 |
| structure: walk-forward | 47% -7.8% -2.86 (-3.85) n73 | 41% -16.0% -2.73 (-3.22) n34 | 47% -7.5% -2.18 (-2.91) n58 |
| structure: LEECH TEST | 39% -12.6% -5.86 (-6.85) n93 mom/10/30/2 | 42% -7.1% -1.35 (-1.86) n38 mom/3/30/2 | 42% -8.6% -3.40 (-4.20) n79 mom/10/30/2 |
| atr_trail: TEST | 43% -11.9% -4.06 (-5.05) n68 | 52% -14.7% -1.98 (-2.52) n27 | 56% -10.3% -2.69 (-3.44) n52 |
| atr_trail: walk-forward | 52% -8.7% -3.17 (-4.16) n73 | 50% -13.8% -2.35 (-2.89) n34 | 62% -7.9% -2.30 (-3.05) n58 |
| atr_trail: LEECH TEST | 42% -11.5% -5.59 (-6.58) n97 mom/3/120/2 | 47% -16.1% -2.91 (-3.45) n36 mom/3/120/2 | 54% -11.7% -4.58 (-5.32) n78 mom/10/30/2 |
| lock: TEST | 44% -11.7% -3.99 (-4.91) n68 | 44% -11.2% -1.51 (-1.96) n27 | 56% -11.4% -2.98 (-3.72) n52 |
| lock: walk-forward | 51% -8.6% -3.15 (-4.15) n73 | 41% -7.4% -1.26 (-1.74) n34 | 53% -10.4% -3.01 (-3.76) n58 |
| lock: LEECH TEST | 40% -12.1% -5.97 (-6.89) n99 mom/3/30/2 | 39% -14.6% -2.63 (-3.10) n36 mom/3/120/2 | 55% -12.3% -4.80 (-5.54) n78 mom/10/30/2 |
| rug: TEST | 46% -13.1% -4.44 (-5.44) n68 | 56% -14.1% -1.90 (-2.76) n27 | 46% -10.2% -2.65 (-4.46) n52 |
| rug: walk-forward | 60% -6.0% -2.20 (-2.96) n73 | 47% -11.8% -2.01 (-2.55) n34 | 48% -12.1% -3.52 (-4.25) n58 |
| rug: LEECH TEST | 45% -12.5% -6.05 (-7.04) n97 mom/3/120/2 | 47% -21.2% -3.82 (-4.68) n36 mom/3/120/2 | 40% -14.7% -5.38 (-7.19) n73 mom/10/120/2 |
| partial: TEST | 53% -4.4% -1.50 (-2.17) n68 | 41% -6.3% -0.86 (-1.37) n27 | 46% -10.9% -2.84 (-4.05) n52 |
| partial: walk-forward | 49% -6.2% -2.27 (-2.93) n73 | 41% -6.4% -1.08 (-1.62) n34 | 55% -9.1% -2.65 (-3.50) n58 |
| partial: LEECH TEST | 48% -6.7% -3.05 (-3.71) n91 mom/10/120/2 | 35% -6.7% -1.24 (-1.89) n37 mom/3/120/2 | 41% -13.1% -4.78 (-6.00) n73 mom/10/120/2 |
| combo: TEST | 41% -10.7% -3.62 (-4.62) n68 | 44% -11.2% -1.51 (-1.96) n27 | 42% -9.5% -2.48 (-3.24) n52 |
| combo: walk-forward | 49% -7.7% -2.83 (-3.82) n73 | 50% -14.8% -2.51 (-3.00) n34 | 47% -7.4% -2.15 (-2.88) n58 |
| combo: LEECH TEST | 41% -9.9% -4.94 (-5.93) n100 mom/3/30/2 | 39% -14.7% -2.65 (-3.10) n36 mom/3/120/2 | 42% -8.6% -3.40 (-4.20) n79 mom/10/30/2 |
| ALL: TEST | 41% -10.7% -3.62 (-4.62) n68 | 44% -11.2% -1.51 (-1.96) n27 | 46% -10.2% -2.65 (-4.46) n52 |
| ALL: walk-forward | 49% -7.7% -2.83 (-3.82) n73 | 50% -14.8% -2.51 (-3.00) n34 | 48% -6.9% -2.00 (-2.73) n58 |
| ALL: LEECH TEST | 41% -9.9% -4.94 (-5.93) n100 mom/3/30/2 | 39% -14.6% -2.63 (-3.10) n36 mom/3/120/2 | 40% -14.7% -5.38 (-7.19) n73 mom/10/120/2 |

| leech diagnostic, ALL data, frozen exit, floor 3 SOL, cooldown 30 s, up to 5 | entry #1 | #2 | #3+ |
|---|---|---|---|
| final_stretch dip | 68% -5.2% -3.71 (-4.71) n142 | 59% -14.1% -4.43 (-5.03) n63 | 58% -14.4% -5.92 (-6.70) n82 |
| final_stretch mom | 68% -5.2% -3.71 (-4.71) n142 | 65% -10.2% -3.31 (-3.97) n65 | 49% -19.3% -6.86 (-7.20) n71 |
| final_stretch hl | 68% -5.2% -3.71 (-4.71) n142 | 52% -20.2% -8.18 (-8.75) n81 | 52% -21.1% -10.33 (-10.89) n98 |
| final_stretch any | 68% -5.2% -3.71 (-4.71) n142 | 54% -17.2% -6.96 (-7.74) n81 | 59% -16.4% -9.02 (-10.03) n110 |
| crowd_dip_safe dip | 70% -0.4% -0.17 (-1.29) n89 | 69% -13.3% -2.59 (-3.00) n39 | 51% -18.8% -4.79 (-5.14) n51 |
| crowd_dip_safe mom | 70% -0.4% -0.17 (-1.29) n89 | 63% -2.6% -0.35 (-0.74) n27 | 61% -14.2% -2.20 (-2.48) n31 |
| crowd_dip_safe hl | 70% -0.4% -0.17 (-1.29) n89 | 71% -9.1% -1.73 (-2.19) n38 | 53% -19.9% -4.67 (-5.04) n47 |
| crowd_dip_safe any | 70% -0.4% -0.17 (-1.29) n89 | 70% -10.6% -2.12 (-2.53) n40 | 56% -17.1% -4.70 (-5.15) n55 |
| crowd_dip_safe own | 70% -0.4% -0.17 (-1.29) n89 | 53% -24.0% -4.08 (-4.45) n34 | 58% -16.4% -1.96 (-2.46) n24 |
| smart_pb_dev dip | 70% +0.5% +0.36 (-2.29) n142 | 54% -8.4% -3.97 (-5.89) n94 | 58% -7.3% -5.21 (-6.40) n142 |
| smart_pb_dev mom | 70% +0.5% +0.36 (-2.29) n142 | 65% -6.7% -2.66 (-3.58) n79 | 53% -11.1% -6.32 (-7.01) n114 |
| smart_pb_dev hl | 70% +0.5% +0.36 (-2.29) n142 | 61% -9.0% -4.73 (-6.76) n105 | 56% -9.9% -7.69 (-9.36) n156 |
| smart_pb_dev any | 70% +0.5% +0.36 (-2.29) n142 | 58% -9.3% -5.09 (-7.09) n110 | 57% -9.6% -8.60 (-10.28) n180 |
| crowd_dip_morning dip | 67% +6.2% +1.71 (+0.86) n55 | 46% -11.1% -1.34 (-1.75) n24 | 48% -11.3% -3.04 (-3.46) n54 |
| crowd_dip_morning mom | 67% +6.2% +1.71 (+0.86) n55 | 53% -2.3% -0.20 (-0.47) n17 | 50% -12.3% -1.73 (-2.04) n28 |
| crowd_dip_morning hl | 67% +6.2% +1.71 (+0.86) n55 | 44% -11.5% -1.32 (-1.76) n23 | 49% -12.7% -2.98 (-3.33) n47 |
| crowd_dip_morning any | 67% +6.2% +1.71 (+0.86) n55 | 44% -11.9% -1.49 (-1.91) n25 | 50% -9.9% -2.87 (-3.30) n58 |
| crowd_dip_morning own | 67% +6.2% +1.71 (+0.86) n55 | 41% -11.4% -1.26 (-1.70) n22 | 55% -7.5% -0.83 (-1.16) n22 |
| brain_q0.01 dip | 62% -13.8% -6.94 (-8.96) n101 | 68% -5.3% -0.83 (-1.27) n31 | 65% -13.8% -2.55 (-2.90) n37 |
| brain_q0.01 mom | 62% -13.8% -6.94 (-8.96) n101 | 70% -7.1% -1.42 (-1.89) n40 | 62% -11.7% -2.92 (-3.46) n50 |
| brain_q0.01 hl | 62% -13.8% -6.94 (-8.96) n101 | 67% -6.7% -1.70 (-2.37) n51 | 67% -14.7% -4.71 (-5.18) n64 |
| brain_q0.01 any | 62% -13.8% -6.94 (-8.96) n101 | 67% -5.2% -1.34 (-2.04) n52 | 64% -15.7% -5.98 (-6.52) n76 |

- final_stretch: hindsight best TEST cell of 28544 variants with 60%+ wins: tp0.25+time300+atr1.5 66% +1.4% +0.48 (-0.23) n68 (its train 49% -5.5% -2.03 (-2.80) n74)
- crowd_dip_safe: hindsight best TEST cell of 28544 variants with 60%+ wins: none
- crowd_dip_morning: hindsight best TEST cell of 28544 variants with 60%+ wins: none
- smart_pb_dev: hindsight best TEST cell of 28544 variants with 60%+ wins: tp0.15+time300+atr4 64% -6.3% -1.65 (-2.39) n52 (its train 68% +5.1% +2.31 (-0.34) n90)
- brain_q0.002: hindsight best TEST cell of 28544 variants with 60%+ wins: none
- brain_q0.01: hindsight best TEST cell of 28544 variants with 60%+ wins: tp0.15+time1800+lock0.12+dev 60% -11.6% -4.82 (-6.84) n83 (its train 61% -17.8% -1.60 (-2.15) n18)

## Forensic review of every live paper trade, 25-26 Nov 2026 (Alex: "look why you made money and why you lost, mistakes on the time or on the entry")
Data: 1,070 tournament-2 trades (4 runs, 25 Nov 09:41 UTC to 26 Nov 00:30 UTC, re-made with tourney.py on their own feeds: 786 of 788 matched the journal to 0.2 pts), 701 night-book trades (main/loose/wide, 296 matched print-for-print to the recorder), 621 snipe closes. Chain time from getBlockTime on the public node (7,055 slots, slot = 0.2152 s on 25 Nov). Scripts: scratchpad fz/ (t2replay.py, an1/an2.py, feat.py, bins.py).

**Bugs found and fixed (26 Nov, commit "forensic review"):**
1. **Fills priced at the wrong moment (tourney.py, engine.py).** Every line's time is when OUR process got it: behind the chain a median 0.9-4.3 s, p90 5-9 s, up to 12 s, growing through the day (feed of 21:54 UTC: median 4.25 s; night engine: median 1.6 s, p90 6.4 s). "First print received >= signal + 9 s" was the chain state d s BEFORE a real order sent at the signal lands. Now: stream.SlotClock learns each slot's chain time from the feed itself (checked vs getBlockTime on 59,873 prints: p1 -1.2 s, p50 +0.5, p99 +1.7..3.7), and a fill is the last print whose chain time is at or before signal/decision + lag.
2. **Quiet coins filled late at someone else's price (tourney.py).** Entry lag was p90 16.9 s, p99 141 s (28 of 1,070 over 60 s; lowcap_pump 32 of its 105 over 30 s), exits p99 918 s, priced AFTER the next trader's print. Now the price in effect at signal + 9 s, and time exits decide at their deadline, not at the next print. Entries within 1% of the block-time price: 413/1,047 before, 787/1,047 after.
3. **Night books paid no slippage (engine.py).** 0.5 SOL was booked at the bare stream price; now the tournament's impact model (matches the exact curve formula: ratio 1.02 on 918 entries), median 0.55% a side, more on drained pools. Journal field `paper_slip`.
   Frozen systems' RULES are untouched; they suffered bugs 1-2 and get the fixed fills. Re-made with the fixed code: final_stretch 61% -> 50% win, final_stretch_rug 58% -> 47%, final_stretch_sl 45% -> 35%, kol_15_sl5 54% -> 31%; crowd_dip 51% -> 52%, smart_pb unchanged. Their earlier edge was partly the delay: they fire in fast moves, when the feed is most behind.
- Not bugs, still true: Athens time is right everywhere (journal +2 h, crowd_dip_morning uses Europe/Athens). Feed holes > 5 s around an entry: 2 of 1,070. The tournament feed misses prints the recorder has: median 0% on the curve (158 windows > 20%), **median 17% on PumpSwap** (public node). snipe.py's Position has the same receive-time fill (not changed here).

**Exits (the 9 s lag, as designed, but it is the money):** TP +15%: 201 of 422 TP fills came in BELOW the price that triggered them, p10 15.8 pts under the level; 18% of TP exits were net losers after 6%. Stops filled a median 5-11 pts past the level, p10 24-62 pts (sl -25%: median -11 pts).

**Winners vs losers (1,069 trades, win = net > 0 after 6%; same picture inside each family):**
1. **Stale signal = loser.** Feed delay at the signal print < 2 s: n534, 42% win, mean +2.1%; >= 4 s: n415, 35%, -15.4%. crowd_dip* 65% vs 41%, kol* 35% vs 25%. Median delay winners 1.6 s, losers 2.6 s (crowd_dip* 1.8 vs 5.0 s). A gate "no entry when the feed is > 4 s behind" is now measurable (SlotClock) and needs its own replay before use.
2. **The first 30 s tell.** Buys >= 55% of the SOL in the 30 s after entry: n336, 62% win; < 40%: n334, 18%. Trades < 20 prints in those 30 s: 18% win. Down >= 10% with buys < 45% inside 30 s flagged 259 of 659 losers and 49 of 410 winners: an early-exit candidate, not tested yet.
3. **Volume against the cap.** 5-min SOL volume >= 1.4x the cap: n287, 46% win; 0.5-1.0x: n269, 32%. crowd_dip* 64% vs 43%; final_stretch* at 1.0-1.4x 12 of 12 won, under 0.5x 46%.
- Also: dev sold out 33% win (n276) vs 40% (smart_pb* 31% vs 63%). final_stretch* coin >= 240 s old 17/22 won, younger 14/35. crowd_dip* with the 60 s before up 0-15%: 83% (n30), any other run-in 44-49% (a falling or already-flying coin loses). Hour (Athens) 12-16: 41% win, 08-12: 31% (weak). Curve %, holders, top-10 share: no real difference.

## Is smart_pb_dev real? 26 Nov 2026 (08:15-08:45 Athens): NO. Walk-forward rebuild fails too; no smart_pb_wf, tourney2 untouched
Question: tourney2 since 25 Nov 23:54 Athens (fixed chain-clock fills, 0.8 SOL) gave smart_pb_dev 19 trades, 84% win, +0.87 SOL; its list was built on part of the data.
Scripts: degen/research/smartwf/ (load.py = every recording merged, 4.58M trades, 24 Nov 08:44 - 26 Nov 08:09 Athens; follow.py; lists.py; replay.py = the REAL
tourney.py with today's fills, 0.8 SOL / 6% / 9 s / --dumpgate; ev.py; result-26nov.txt). The in-file copy of the rule matched smart_pb_dev row for row (154/154).
- **The list (smartwallets.json, 552 wallets) was built from:** rec1 (24 Nov 08:44-11:03), rec2-outside (24 Nov 17:29-18:08), tourney-feed (25 Nov 02:35-06:05),
  rec-1125-0838 first half (25 Nov 10:38-11:39:39). Rule fol4: wallets whose FIRST buy, copied 9 s late (TP 50 / SL 30 / 30 min, 6%), averaged > +5% over >= 4 coins,
  >= 50% wins, both halves > 0. Everything after 25 Nov 11:39:39 Athens is out of sample.
- **Frozen smart_pb_dev, fixed fills, AFTER the list only: n110, 66% win, -2.24 SOL, -7.37 without the best 3** (one +5.45x coin carries it). 25 Nov n83 67% -0.83;
  26 Nov n27 63% -1.40. By Athens hour: only 12-16 positive (n38 74% +3.37, -1.64 w/o best 3); 16-20 63% -2.10, 20-24 60% -1.59, 00-04 64% -1.16.
  In-list days for contrast: n44 73% +1.61 (24 Nov n19 84%). A win pays ~+15%, a loss ~-52% (TP +15 / SL -50 plus fill slippage): break-even needs ~78% wins.
- **Tonight's 84% is the feed, not the rule.** Same hours on the full merged tape: 28 trades, 64% win, -1.21 SOL. 18 of the 19 live coins match (16 same sign); the
  10 extra coins (the live tournament feed missed their prints/smart buys) hold 3 stops at -91% and one at -57%.
- **Walk-forward rebuild (honest version):** list rebuilt from copies whose exit filled before each cut (24 Nov only -> 25 Nov 00:00; 11:39; 16:00; 20:00; 26 Nov
  00:00; 04:00), tested on the next window: 57% -1.64 / 72% +2.04 / 59% -1.30 / 48% -4.07 / 61% -1.28 / 86% +0.48 (n7). **Pooled after 25 Nov 11:39: n130, 63% win,
  -4.14 SOL, -10.76 without best 3.** Daily version (24 Nov list -> 25 Nov, 25 Nov list -> 26 Nov): 65% -3.29 / 59% -2.07. Lists churn fast: 552 -> 780 -> 2,049
  wallets as data grows, and only 192 of the original 552 still qualify by 26 Nov 04:00. FAILS the bar (60%+ AND positive with and without best 3). Not frozen.
- **Winners vs losers at entry (frozen rule, after-list n110; win %):** smart wallets 2 = 58%, 3 = 71%, 4-5 = 62%, 6+ = 79%. Dev still holds all he bought 71%,
  dev never bought 65%, dev sold part 50-60% (sold-out is gated). Feed delay at signal < 2 s 73%, 2-4 s 68%, >= 4 s 53%. 5-min vol/cap 0.5-1.0x 95% (n19), < 0.5x 54%,
  1.0-1.4x 62%. Cap 60-100 SOL 80%, 100-200 56%. Pullback > 60 s after the signal 46%. Buys 30 s BEFORE the signal: no edge (52-74%, not monotonic).
  **Buys 30 s AFTER entry is the real split** (same as the forensic review): < 40% of SOL = 37% win (16 of 27 big losers), >= 55% = 83%. It is known only after
  the fill: an early-exit idea for a future pre-registered test, not an entry filter. None of the entry cuts above was tested out of sample (all found by looking).
- Verdict: smart_pb_dev's edge was the in-sample list plus one +5x coin. Rules unchanged, it stays in tourney2 as a forward test; no restart needed.

## x30 early exit (buyer share after entry): 26 Nov 2026, REJECTED on all six entries. Nothing frozen, tourney2 untouched
Rule tested: at entry + C s (C 20/30/45), sell at once (decision then, fill at the price in effect 9 s later, measured slippage, 6%) when buyers were < X of the SOL
since entry (X .30-.55) or net SOL flow < Y (Y -3..+1); else the entry's normal exit. 36 variants per trade, as shadow copies inside the REAL tourney.py (fixed
chain-clock fills, 0.8 SOL, --dumpgate, min age 60 s) on the merged tape (24 Nov 08:44 - 26 Nov 08:09 Athens). smart_pb* on the WALK-FORWARD list (smartwf/lists.json),
never smartwallets.json. Pick = best TRAIN net (first 60% of each entry's trades), judged on the last 40% and a 3-fold walk-forward (4 blocks). Scripts:
degen/research/x30/ (replay.py, eval.py, result-26nov.txt). Format: n, win %, net SOL at 0.8 (net without best 3).
| entry | base TEST | x30 pick TEST | WF3 base | WF3 early |
|---|---|---|---|---|
| smart_pb_dev (wf list) | n61 57% -4.98 (-6.48) | 45/flow/-3: 54% -5.34 (-6.85) | n114 62% -7.00 | 44% -5.40 (-7.97) |
| smart_pb (wf list) | n93 48% -13.53 | 30/share/.55: 30% -10.54 | n174 52% -20.22 | 36% -14.49 |
| crowd_dip_safe | n38 63% -2.39 (-3.73) | 45/share/.40: 63% -2.03 (-3.36) | n72 69% -1.02 | 65% -0.93 (-2.38) |
| crowd_dip | n118 53% -9.79 | 45/flow/-.5: 42% -11.50 | n222 56% -16.10 | 45% -16.97 |
| final_stretch | n61 66% -3.60 (-4.57) | 20/share/.50: 41% -5.31 | n114 63% -6.48 | 52% -5.57 |
| older_dip | n32 53% -2.71 | 45/share/.35: 47% -2.86 | n60 57% -4.08 | 43% -4.91 |
- **Why it fails:** the split is real (share30 < 40% wins 27-42%, >= 55% wins 52-71%) but cutting early only turns a later, sometimes-recovering loss into a
  certain one: every early exit pays the 6% + slippage + the 9 s slide, so the win rate DROPS (each cut trade is booked as a loser) and net moves by cents.
  Even the >= 55% bucket alone is negative net for every entry. Best variant on the TEST part with hindsight is still negative for all six.
- **Bigger finding:** with today's fixed fills and the full tape, NO base entry is net positive out of sample (crowd_dip_safe closest: 63%, -2.39 SOL test).
  The money problem is the payoff shape (TP +15% vs fills that slip 10-50% on the downside), not the exit timing. Don't retest x30 variants; next lever is
  the entry price itself (feed delay < 2 s gate) or a bigger TP than the 6% + slide.

- Alex 26 Nov 09:45 Athens: "Keep Hyperliquid for Nasdaq." No meme-perp scalping research or trading on Hyperliquid. (The paper-only perp_paper.py job was left running; ask before removing it.)

## THE EQUATION, 26 Nov 2026 12:00 Athens (Alex: "look at it as a mathematical equation, find the gaps, use muscle memory"): NO system flips, nothing frozen, tourney2 untouched
EV per trade = p·W − (1−p)·L (W, L net of cost) = E[I] − C, with I = the ideal move (last print at the signal -> price when the exit was decided)
and C = fee 6% − (entry lag drift + exit lag drift + own impact). Exactly additive per trade. Scripts: degen/research/eq/ (replay.py = the merged
tape, 5.12M trades, 24 Nov 08:44 - 26 Nov 11:44 Athens, through the REAL tourney.py, EVERY system, today's chain-clock fills, 0.8 SOL / 6% /
--dumpgate, EQ_LAG = 9 or 2 s with every decision re-made; eq.py = the tables; mm.py = muscle memory). Results: result-9s-26nov.txt, result-2s-26nov.txt.
Three trades with gross > +1000% (non-SOL pool prices) dropped. smart_pb/_dev use smartwallets.json (in-sample before 25 Nov 11:39).

| 9 s, fee 6% | n | p | W | L | EV/trade | break-even p | E[I] | lag drift (in+out) | impact | rug-crash drag | kills it | EV w/o best 3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| crowd_dip_safe | 106 | 70% | +18.4% | -43.9% | -0.4% | 71% | +7.8% | +0.3% | -2.5% | -12.2% | rug crashes | -2.5% |
| smart_pb_dev | 169 | 66% | +21.8% | -45.0% | -0.7% | 67% | +6.0% | +1.8% | -2.5% | -14.3% | rug crashes | -5.5% |
| final_stretch | 163 | 64% | +17.7% | -51.7% | -7.4% | 74% | +17.4% | -17.0% | -1.8% | -16.9% | lag drift + rugs | -9.1% |
| crowd_dip_morning | 68 | 63% | +18.7% | -32.1% | +0.0% | 63% | +11.0% | -2.4% | -2.6% | -8.0% | fee/rugs | -2.6% |
| final_stretch_rug | 164 | 62% | +17.8% | -50.0% | -7.8% | 74% | +21.3% | -21.2% | -1.8% | -17.4% | lag drift + rugs | -9.6% |
| crowd_dip | 319 | 58% | +17.4% | -39.4% | -6.6% | 69% | -4.6% | +6.5% | -2.5% | -14.7% | rug crashes | -7.5% |
| smart_pb | 261 | 57% | +20.5% | -43.6% | -6.8% | 68% | +1.0% | +0.7% | -2.5% | -16.9% | rug crashes | -9.9% |
| older_dip | 86 | 57% | +21.6% | -45.4% | -7.2% | 68% | +6.6% | -6.2% | -1.6% | -12.4% | rug crashes | -10.3% |
| final_stretch_sl | 166 | 54% | +17.7% | -41.4% | -9.4% | 70% | +21.9% | -23.5% | -1.8% | -12.5% | lag drift | -11.1% |
| snipe | 38 | 39% | +59.1% | -51.2% | -7.6% | 46% | +0.6% | 0 (ladder) | -2.2% | -2.4% | fee | -18.8% |
| r4 / breakout / second_leg* / kol* / cupsey / crt / lowcap_pump / xscalper / migration / dip / *_half | 210-1,113 each | 15-39% | | | -7..-23% | 38-59% | -6..+10% | | -2..-19% | -4..-30% | fee (kol*, lowcap, xscalper), rugs (the rest), impact (dip) | -9..-24% |
Pattern: the high-p systems carry W ~+18% (TP +15% plus some gap) against L ~-45..-52%, so break-even p is 68-74%; they sit 1-11 pts under it.
The low-p systems have E[I] of only +2..+5% (or negative) against a C of 11-17%: the fee kills them before L does.

**Live tourney2 since 08:00 Athens 26 Nov (journal, 160 trades, n is tiny):** older_dip 4 75% +37.1%/trade, final_stretch 7 71% +19.9%,
final_stretch_sl 8 62% +14.4%, smart_pb_dev 10 60% +3.3%, crowd_dip 17 53% +1.2%, crowd_dip_safe 8 38% -0.5%, smart_pb 17 53% -3.0%, migration 10
-0.7%, lowcap_pump 20 30% -6.0%, kol_15 22 27% -10.2%, kol_cluster 20 25% -20.7%, crowd_dip_morning 10 20% -20.6%. C measured 7.6-9.4% (6% + impact).
The same hours inside the replay: final_stretch 26 Nov n49 57% -12.1%; this morning's +19.9% is 7 trades.

**The gaps (L and W split, 9 s, all data):**
- final_stretch: rug crashes (a 10 s drop >= 30% or a -50% low or a rug end) 21% of trades at -80.8% each = -27.5 of the -30.5 stake units lost (90% of L);
  "TP decided, the 9 s lag ate it" 11% at -9.2%; slow bleeds 4%. Wins: 104 TP at +17.7%. The entry lag is real: entry fills a median +3% but p90 +76%
  over the signal print (the coin at 70% curve runs for graduation inside the 9 s).
- older_dip: rug crashes 19% at -66.7% (-10.7 units), stop hits 15% at -42.5% (the -35% stop books -48.6% gross), tp-but-lost 5%. Wins 53% TP +22.2%.
- crowd_dip_safe: rug crashes 18% at -68.1% (-12.9 of -14.0 units = 92% of L), tp-but-lost 10% at -6.8%. Wins 70% TP +18.4%.
- One term alone that flips EV: final_stretch p 64 -> 74% or L -52 -> -31% or C -7.4 pts; older_dip p 57 -> 68% or L -45 -> -29%;
  crowd_dip_safe p +1 pt or C -0.4 pt. Achievable moves, measured:
  - **Speed 9 s -> 2 s (real replay, every decision re-made):** final_stretch -7.4 -> -5.2%, crowd_dip_safe -0.4 -> +0.3% (w/o best 3 -1.5%), older_dip
    -7.2 -> -8.1%. Speed buys +0.7..+2.2 pts, not more (the "zero drift" bound of +9.6% on final_stretch is not reachable: the TP is anchored on the fill).
  - **Fee 6% -> 3.6% (PumpPortal Local) / 2.6% (own signer, the curve floor):** +2.4 / +3.4 pts. final_stretch stays -2.8 / -1.8% even at 2 s.
  - **A perfect rug filter** (never buy the rug crashes): final_stretch +11.9%, older_dip +6.4%, crowd_dip_safe +14.3% (all positive w/o best 3).
    THIS is the term. But it is not seeable at entry: by feature tercile (top-10 share, dev share, dev sold, feed delay, 5-min vol/cap, age, holders,
    holder growth, buy share, run-in, cap, buyers, impact) the rug rate is 14-28% everywhere (pooled 355 trades, 69 rugs).
  - Best realistic stack, crowd_dip_safe at 2 s and 3.6%: +2.7%/trade over all data, but by day 24 Nov +13.1%, 25 Nov +6.3%, **26 Nov (fresh) -10.6%**
    (n28, w/o best 3 -20.8%). The rule was picked on 24-25 Nov; the fresh day fails it. Not a recipe.

**Muscle memory (memory.py's kNN, k 15, rebuilt from honest-fill replay trades only; walk-forward by Athens day: memory from earlier days, judged
on 25 + 26 Nov; SKIP when the 15 nearest lost on average):**
| out of sample | no filter | NET (all systems' memory) | NET + extra features | SELF (own system) | RUG kNN, thr picked on 25 Nov, read on 26 Nov |
|---|---|---|---|---|---|
| final_stretch | n137 65% -6.7% (wo3 -8.8%) | n34 65% -3.1% | n27 81% +3.0% (wo3 -0.8%) | n12 58% -8.1% | 26 Nov n34 56% -9.3% vs -12.1% unfiltered |
| older_dip | n72 56% -6.9% | n29 41% -16.6% | n28 57% -8.6% | n49 49% -11.5% | 26 Nov n19 68% +2.8% (wo3 -8.9%) vs +2.6% |
| crowd_dip_safe | n91 70% -0.8% | n33 64% -1.1% | n27 56% -10.0% | n71 70% -0.8% | 26 Nov n26 50% -15.9% vs -9.8% |
The rug kNN cannot see rugs: at thr 0.25 it skipped 10 of 28 final_stretch rug crashes and 36 of 109 other trades (36% vs 33%), crowd_dip_safe 3 of 17
vs 27 of 74. The only positive cell (final_stretch NET_X) has 27 trades and is negative without its best 3: fails step 4 (30+ OOS AND > 0 w/o best 3).
**Nothing frozen as <system>_mm, up.sh and tourney.py unchanged, tourney2 needs no restart.**

**Verdict: the term that kills us is L's tail: one-slot bundle dumps, ~1 trade in 5 at -65..-80%, ~-12..-17% per trade on the three best systems,
bigger than the whole 6% fee.** Speed (+1-2 pts) and the fee floor (+2.4-3.4 pts) together are about half of it, and no entry feature or memory sees
the dumps coming. The one untested lever left is the bundle itself: wallets that bought in the same slot(s) near launch and still hold (needs the
creation-slot buyers per coin from the feed; the tape has slot per trade, so it can be built). Rerun: cd <tape dir> && python3 research/smartwf/load.py .
&& EQ_LAG=9 python3 research/eq/replay.py && python3 research/eq/eq.py eq-9.pkl && python3 research/eq/mm.py eq-9.pkl

## BUNDLE HOLDERS AT ENTRY, 26 Nov 2026 12:40 Athens (the last untested lever from THE EQUATION): FAILS, nothing frozen, tourney2 untouched
Script degen/research/eq/bundle.py (reads eq-9.pkl from replay.py + the merged tape), result research/eq/result-bundle-26nov.txt. Tape rebuilt
to 26 Nov 12:19 Athens (5.30M trades, 23,224 creates), replayed through the real tourney.py at 9 s / 6% / 0.8 SOL / --dumpgate (10,075 trades).
Per trade, the coin's tape up to the signal: launch bundle = wallets (not the dev) whose first buy is in the creation slot or the next 2 slots;
cluster = >= 3 wallets buying in ONE slot with the same size (+-5%), any time; features n still holding, share of supply they hold now, share
they already sold, any sold yet, share of supply bought in the creation slot (cs_share), dev share. Label = eq.py's rug crash (21% of trades;
76% of them have >= 3 wallets selling in one slot while we hold, but so do 71% of the others: the "bundle dump" is just how these coins trade).
- **Blind on the three systems.** AUC for the dump 0.46-0.58 on every feature (0.5 = coin flip); dump rate 15-27% in every tercile.
- **The bundle idea is real, but only on young coins, and it points the other way from the three systems:** all systems pooled, a launch bundle
  that has NOT sold yet means dumps 43% (<= 2 min old, n703) vs 21%; 36% at 2-5 min. The three systems enter older coins where the bundle has
  almost always sold already (26 of 366 trades unsold), so the filter has nothing to bite on there; skipped trades even dumped less.
- Skip filter, threshold tuned on the first 60% of time (to 25 Nov 15:42 Athens), judged on the last 40% and a 3-fold walk-forward (quarters):
  | system | rule picked on train | TEST no filter | TEST filtered | dumps / winners removed | walk-forward no filter -> filtered |
  |---|---|---|---|---|---|
  | final_stretch | lb_share < 0.098 | n92 63% W+18.9 L-51.2 EV -7.0% (wo3 -9.2) | n69 59% EV -11.9% | 21% / 29% | n140 -7.3% -> n85 -8.3% |
  | older_dip | cl_sold < 0.57 | n57 58% W+23.2 L-39.9 EV -3.4% | n22 64% EV -1.6% | 62% / 58% | n75 -6.8% -> n32 -7.6% |
  | crowd_dip_safe | cs_share < 0.273 | n47 64% W+19.2 L-47.3 EV -4.8% (wo3 -9.2) | n28 82% W+20.3 L-39.9 EV +9.5% (wo3 +3.6) | 75% / 23% | n96 -1.0% -> n72 +2.4% (wo3 -0.1%) |
  | three pooled | n_cl > 5 | n196 62% EV -5.4% | n119 65% EV -4.2% | 46% / 36% | n311 -5.2% -> n124 -7.6% |
- The only near miss is crowd_dip_safe skipping coins with a SMALL creation-slot buy (< 27% of supply): kept EV by Athens day +8.7 / +12.9 /
  +4.1% (n11 / 36 / 18) vs +1.6 / +3.7 / -9.1% unfiltered, and the same direction on crowd_dip. It FAILS step 4: 28 test trades (< 30) and the
  walk-forward is -0.1% without its best 3; it is the opposite of the bundle hypothesis and has no mechanism yet. Watch it, do not trade it:
  re-judge with tomorrow's tape (rerun bundle.py; it needs no code change in tourney.py to test).
**Nothing frozen as <system>_nobundle; tourney.py and up.sh unchanged; tourney2 needs no restart.** The dump term L is still unseen at entry by
every feature tried (tercile table, kNN memory, bundle holders). Rerun: cd <tape dir> && python3 research/smartwf/load.py . && EQ_LAG=9 python3
research/eq/replay.py && python3 research/eq/bundle.py eq-9.pkl
