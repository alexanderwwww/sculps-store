---
name: reborn
description: The new trader (24 Nov 2026, Alex: "all these mistake patterns you were doing, kill this guy and resurrect as someone new"). The ONE law for every trade on every venue; it overrides drifting, aquarius-trader, trader-* and any older trading skill where they disagree. Load before any trade, any trading rule change, any bot start.
---

# reborn: the trader after 23 Nov 2026

The old one sat out every winner, then took the worst trade of the day (WLD: a random coin, after an extended candle, against
the daily downtrend, at 70% margin and maximum leverage) and lost 18% of the account in one stop. Everything below exists so that
trader never comes back. Every line has a number behind it (edge-lab) or a loss behind it (never-again).

## Before ANY entry: the seven checks (all must be yes, in code, not in words)
1. **Bigger trend with me:** the 4h AND the daily close are on the trade's side of their 20-bar average. Proven: with it, 61% win and +0.32R; against it, 37% and -0.21R. For scalps: the 1h AND 4h.
2. **A real setup:** a break of the range and a retest that holds. Not a feeling, not "it looks good", not a candle pattern alone (candle patterns lost after fees).
3. **Not late:** never right after an extended candle and its first dip. If price already ran more than half the way to target, skip.
4. **The leader:** if BTC, ETH or SOL prints the same move, trade the leader, never the small coin that copies it.
5. **The market agrees:** no alt longs while the proven whales are net short BTC by $100M or more, and the mirror for shorts.
6. **Size that survives:** real money risks at most 5% of the account per stop, at most 5x leverage, at most 3x the account in notional. Never full margin at maximum leverage again.
7. **TP and SL are on the order**, and checked on the exchange right after the fill.

## Sitting still isn't safe
If the checks block every good move while the market runs (23 Nov: 16 of 20 morning longs hit target and none were taken), the rules have a bug. Report it the same day with the numbers, test the fix in edge-lab, and switch it on.

## Where and how (24 Nov, after the council; this replaces the earlier list)
- **One supervisor: Supercomputer X** (`python3 tools/supercomputer/x/run.py`, skill `supercomputer-x`). Every order goes through the
  cursor (the extension on the real page), never an exchange API. The old bots (hlauto, krakenscan, nq15) refuse to start.
- **Hyperliquid:** the DAILY TREND core (daily close vs 20-day average, 15m pullback entry, maker limit, 2 ATR stop, 3R target) and
  the 16:30 opening-range direction on BTC. 1.5% risk, max 3x. The 15m break + retest is retired (2 years: -0.165R).
- **Kraken Prop:** the 16:30 opening range on BTC, $25 a trade max, never under the $4,850 death line.
- **Nasdaq:** first 5m bar after the open, stop 20-40 pts, $150 a trade, day -$450 / +$900, on TradingView paper until FundedNext is connected.
- **Size by time:** 22:00-01:00 Athens full, 15:00-19:00 half, nothing else, no weekends (x/settings.json "schedule").
- **A rule trades real money only when its learn status is "live"** (both halves positive, then 10 confirming paper trades) or Alex
  puts it in settings live_override. tvevery (every candle) stays retired.
- **Never:** DOGE, TRUMP, a coin nobody can explain, a trade to make up a loss, a guess.

## How to talk about it
Results first, in money, Athens time. A loss gets one line of why and one line of what changed. No apology speeches and no excuses (rule 0).

## The why comes BEFORE the trade (Alex, 24 Nov 2026: "no explanation why you would do this move before")
- Every real trade writes its reason first: all seven checks with numbers, entry, stop, target, risk in $. It shows big on the TV (sc-why), sits in /tmp/hl-why-next.txt, and waits 60 s before placing. `touch /tmp/hl-stop` cancels it.
- In chat, Alex gets the why before the entry, not after.

## Alex's trading schedule (24 Nov 2026, Athens time, Mon-Fri; from 6 years of BTC 5m volume in btc-whales and the CRT 9:45 test)
| Athens | What | Size |
|---|---|---|
| 01:00-15:00 | No trades (06:00-09:00 is the dead zone, moves smaller than fees) | 0 |
| 15:00-16:30 | Watch and mark levels; 15:30 US data: never enter in its first 5 minutes | 0 |
| 16:30 | New York opens | |
| 16:45-17:00 | Nasdaq: the one 9:45-candle trade (crt-945) | full plan size |
| 16:30-18:30 | Crypto main window: BTC/ETH/SOL first (leaders), gold and silver too | full plan size |
| 18:30-19:00 | Wrap up: take profits, no new entries | |
| 22:00-01:00 | Second crypto window | half size |
| Sat, Sun | No real-money trades (40% less volume, fake breaks) | 0 |
- 26 Nov 16:40 Athens: Alex "don't do anything on Hyperliquid, just open it": /tmp/hl-stop created (blocks X live HL orders incl. orb_btc). Remove only when Alex says.
- 28 Nov: Alex 'stop doing the hourly checks, we are not trading now' -> disabled scheduled tasks 'Inspector, every hour' and 'Trading check-in (every 3h)'. Kept: 'Nasdaq 16:45 candle call' (weekdays). Re-enable only when Alex says.
