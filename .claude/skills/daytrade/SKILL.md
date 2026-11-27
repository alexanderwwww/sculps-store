---
name: daytrade
description: The PAPER Nasdaq footprint day-trader (tools/supercomputer/daytrade, job "daytrade" in degen/up.sh) built 27 Nov 2026 for the FundedNext MNQ evaluation. Order flow from Hyperliquid xyz:XYZ100 public trades, 1m/5m footprint candles, seven frozen scalp systems each with its own paper book, and the TradingView paper mirror. Load before touching the daytrade bot, its rules, its journal or status, or anything "footprint", "order flow", "delta", "imbalance", "absorption".
---
# daytrade (27 Nov 2026, Athens)

Alex watched the TradingView Volume footprint reel (trading-lab/reels/DgOCr--qtYd.md) and asked for a bot that paper day-trades
Nasdaq with it, one day as a test, then "paper trade ALL the standard footprint setups ... each as its own named system ... fast
scalps". PAPER ONLY: no exchange order, no signing, /tmp/hl-stop untouched.

## Where to look
- Status (2 s): `/tmp/daytrade-status.json` — session times (Athens), per-system and total P&L (pts, $ at 1 and 2 MNQ, R), open
  positions, last 1m/5m footprint candles, session high/low/cumulative delta, feed age, basis, TradingView mirror state.
- Journal: `.claude/skills/trading-why/daytrade-journal.jsonl` — `session`, `entry`, `exit` (why in, why out, pts, usd_1, usd_2, R,
  the signal candle's full footprint), `skip`, `day`, `tv_*`. Log `/tmp/daytrade.log`.
- Raw prints: `/home/user/degen-rec/xyz100-trades-YYYYMMDD.jsonl` ([t, px, sz, side, tid]); `python3 bot.py --replay FILE` reruns a day.
- Off: `touch /tmp/daytrade-off` then kill it. Tests: `python3 -m unittest discover -s tools/supercomputer/daytrade/test`.

## Data (read from the code, then checked live)
- Hyperliquid websocket `{"type": "trades", "coin": "xyz:XYZ100"}` (SDK websocket_manager.py / utils/types.py). Side "B" = taker
  bought: 23 of 23 "B" prints sat at/above the best ask on 27 Nov 09:50. XYZ100 prints in whole points (5 significant figures), so
  the footprint bucket is 1 pt (NQ's own tick is 0.25). Prices are used as MNQ points 1:1.
- Basis: Yahoo NQ=F vs our XYZ100 close on the same minute, every 5 min. 27 Nov morning Yahoo NQ=F was stale (26,389 vs XYZ100
  26,670) so the status says "no common minute" instead of a number. The TradingView MNQZ2026 quote (10 min delayed) ran ~30-50
  pts above XYZ100 the same morning (futures carry + delay). Points-based stops/targets do not depend on it.
- **No backtest of the footprint is possible here**: Hyperliquid serves candles only (5000 x 1m = 3.5 days) and `recentTrades`
  returns only the last few prints; there is no public trade archive for xyz:XYZ100. The rules are forward-tested from 27 Nov; the
  recorder keeps every print so later days can be replayed.

## The seven systems — FROZEN_AT 2026-11-27 10:05 Athens (before the 16:30 open), code `systems.py`
All on the closed 1m footprint candle. Entry = the next print + 0.25 pt against us. Stop beyond the extreme (+/-1 pt); risk must be
2-15 pts else skipped; target 1.5R (traded through); out at market after 10 min; stops fill 1 tick worse (or at the print on a gap).
2 MNQ (risk <= $150 incl. $1.80/contract round trip), one position per system, per-system day stop -$500 / take +$900.
No entries from the 16:30 candle (US open spike), entries 16:31 until close-30 min, everything flat at close-5 min.
| system | idea |
|---|---|
| absorb | new session / 15-min-opening-range extreme, delta >= 25% of volume INTO it, volume >= 20-bar avg, closes back inside -> fade |
| stacked | 3+ stacked imbalances (one side >= 3x the other at consecutive prices), candle and delta the same way, close beyond the stack -> with it |
| diverge | new session extreme with session cumulative delta weaker than at the previous extreme (5+ min earlier), close in the far half -> fade |
| exhaust | pokes past the last-15-min high/low on <= 10% of the busiest level's volume at the tip, closes in the far 40% -> fade |
| initiative | closes beyond the last-15-min range, delta >= 30% of volume, volume >= 1.5x average -> with it |
| crt_delta | sweeps a session / opening-range / last-15 low (high), closes back inside with the candle and delta turned -> reversal |
| sweep_stack | a low (high) swept and reclaimed in the last 10 min, then a stacked buy (sell) imbalance candle -> with it |
A changed rule is a NEW system name with a new FROZEN_AT, never an edit, so the record stays honest. None of these is a reborn
break + retest (check 2): paper research only, never real money until a rule earns it (edge-lab: both halves positive, 40+ trades).

## 27 Nov 2026 is a half day
CME's 2026 Thanksgiving settlement-times file lists Friday 27 Nov (equity settlement 12:00 CT): equity futures close 13:15 New York
= **20:15 Athens**. Session today: entries 16:31-19:45, flat 20:10. Thin volume: expect few trades and noisy delta.

## TradingView paper mirror (tvpaper.py, `--tv`)
- One system's trade at a time as 1 MNQZ2026 market with TP and SL on the ticket, on Alex's TradingView Paper Trading account
  (getsculps) through Supercomputer X's cursor line, every command under /tmp/tv.lock, read back from the Positions table.
- Never touches CME_MINI:MNQH2027 (Alex's 3 long). Refuses to place if ANY MNQZ2026 row exists; closes a row ONLY if it is exactly
  the one it placed (side, 1 contract, same average fill). Never navigates his chart.
- Ticket controls read on his page 27 Nov 09:55 (data-qa-id): side-control-buy/sell, Market tab, quantity-dropdown-types ->
  quantity-type-units, input[aria-label=Units], order-ticket-take-profit/stop-loss-checkbox-bracket switches and -input boxes,
  place-and-modify-button ("Buy 1 MNQZ2026 MARKET"). Positions table columns: Symbol, Side, Quantity, Avg fill price, Take profit, Stop loss, Last price...
- **First test FAILED, 27 Nov 09:59 Athens**: the ticket read back right (Buy 1 MNQZ2026 MARKET, TP 26,709, SL 26,629, both switches
  on), place was clicked, no order appeared in Order history -> NOT CONFIRMED -> `/tmp/daytrade-tv-halt`. Minutes later the ticket
  showed Sell and a 10-lot MNQZ2026 short with no TP/SL was open: Alex trading the same symbol by hand. Why the cursor's click on
  place did not submit is NOT known yet (papertrade.py's same click worked on NAS100 on 23 Nov). The mirror stays halted until the
  coordinator/Alex clears it (`rm /tmp/daytrade-tv-halt`); while Alex holds any MNQZ2026 it refuses anyway. The chart there is 10 min
  delayed (no real-time CME on his plan), so TradingView fills are delayed prices; tv_entry rows log fill_gap_pts vs the HL fill.

## Results log (fill in daily from the journal's `day` row)
| date | trades | win | pts | $ 2 MNQ | R | best system | note |
|---|---|---|---|---|---|---|---|
