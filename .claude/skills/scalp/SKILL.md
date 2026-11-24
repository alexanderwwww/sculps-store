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
