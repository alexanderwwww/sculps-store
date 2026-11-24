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
