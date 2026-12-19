---
name: trading-why
description: The trading "why" journal. Every trade, call or market move observed gets one entry - what happened, WHY it happened (with the evidence), and what changes because of it (a rule, a script, a skill). Load before any trade and after every exit; add an entry each time.
---
# Why it happened (Alex, 23 Nov 2026: "keep learning. Everything you learn and observe, you will ask why it happened. Then you
# will build skills and answers inside it. Whatever works for you. Always save in your memory and on the repo your intelligence.")

## How to write an entry
`date · market · what happened · WHY (evidence: numbers, candles, wallets) · what changes (rule / script / skill, with the path)`
An entry without a "why" backed by data is not allowed. A "why" that changes nothing is still written, as "confirmed".

## Entries
- **2026-11-22 23:58 · HL BTC long, stopped −$6.** WHY: entered on a touch of the range low with no green 5m close, against a
  7-day downtrend and with the proven whales short. CHANGE: break + retest + confirming close is the only entry (drifting SKILL).
- **2026-11-22 · Kraken orders sized 0 / digits cut.** WHY: the price boxes reformatted while typed and the stand-in test page
  had step attributes the real page lacks, so tests hid it. CHANGE: whole-value set first, Kraken instrument precision, stand-in fixed.
- **2026-11-22 · Alex's top-candle short lost on BTC/ETH/SOL.** WHY: a long red candle at the high is as often a flush before
  continuation; alone it carries no edge. CHANGE: used only as the confirming candle (playbook), learner forward-tests it.
- **2026-11-23 · CRT 9:45 on crypto lost (−0.22R, 1,267 trades).** WHY: the 9:45 New York open drives index futures, not
  24h crypto; even before fees −0.02R. CHANGE: CRT stays for index day trading only (crt-945).
- **2026-11-23 · Break + retest alone ≈ breakeven over 3,628 BTC setups.** WHY: 54% of first breaks are fake and taker fees eat
  tight stops. CHANGE: limit orders, wide stop beyond the range, busy window, whales + machine on top (btc-whales).
- **2026-11-23 · Ninja wrong before 4 of 5 big moves.** WHY: he scalps size against the move and gets run over; the long-term
  winners (Tier S) were short. CHANGE: whale side = tiers.py proven winners, not the loudest burst.
- **2026-11-23 · Memes: PRIVI, Hippos (−98% rug), CrimeCat, PCRY, cCAT refused.** WHY: no real X/site, thin liquidity, phishing
  wallets, minutes old. CHANGE: research gate in memetrade.py; watcher wakes only on coins with liquidity and socials.
- **2026-11-23 03:49 · Hedge: right coin, −0.005 SOL.** WHY: +34% was reached, but the Sell click expected the button's old live
  $ value and missed twice; the watcher also navigated the GMGN tab away mid-trade; fees/tax ~5% round trip. CHANGE: clicks retry
  with the page's exact current text, trade lock file stops the watcher, half sold at the first target.
- **2026-11-23 · Whale-copy shorts (Tier S #2) +$1,105 paper within the hour.** WHY: following the proven winner's side in a
  downtrend; 15:1 proven whales short. CHANGE: none yet, keep counting toward the 20-call bar.
- **2026-11-23 04:25 · Alex's read: "a short candle is coming, ~1% from now, but we are mid range, it might come back."** To grade at 08:25 Athens against the 15m candles (did BTC touch −1%? did it come back?).
- **2026-11-23 05:04 · Whale copier doubled the paper shorts on restart.** WHY: ours() looked for "Short" on the same text line as the symbol, but the positions table puts the symbol on its own line, so it saw nothing and copied BTC/ETH/SOL again (paper size now 2x). Also his BTC was cut 151→70 BTC while the copier was off (gap 05:04 restart), so the 'he halved it, we close' rule never fired. CHANGE: ours() reads the symbol anywhere in the table; check-ins restart the copier with no gap.
- **2026-11-23 05:27 · FLY bought on Alex's "trade fly" at 0.0002974, no proven retest (an emotional entry).** WHY: FLY broke 0.000304 at 05:20 and retested, but the buy missed (GMGN shows 0.1618 as "0.162" on the button); when Alex pushed, I entered on a dip below the level instead of waiting for the next proven retest. CHANGE: button matching fixed; an order from Alex to trade still waits for the rule's entry.
- **FLY after the exit:** Alex sold by hand; minutes later FLY was far lower. Never trade emotional (Alex: "I was right, it is hella down now, never trade emotional").
- **2026-11-23 ~05:45 · News (Alex sent it):** Trump post via @insiderwave: market down $6T since 3 Nov, NASDAQ −20%, "it will only get worse" unless Democrats change. Risk-off, same side as the proven whales (short BTC/ETH). Treated as side confirmation, not an entry: entries still need break + retest. Claimed numbers not verified.
- **2026-11-23 06:20 · No meme trades for ~1 hour.** WHY (inspector, with evidence): (1) trenches.py read only <a> links, but GMGN Trenches cards are <div href>, so it saw the 15–19 tiny sidebar coins, never the columns (now 43–44 coins); (2) memeauto took the pool id from DexScreener's lowercased url, so GeckoTerminal returned 404 on every pool and a bare except hid it for 15 minutes each time; (3) a gate timeout could leave the trade lock and freeze the watcher an hour; (4) a failed Sell click exited and left the coin held. CHANGE: all four fixed, errors now logged, sells retry for 5 minutes.
- **2026-11-23 06:50 · Symbiote rebuilt on every pump.fun launch.** WHY: the watcher saw only GMGN's ~43 Trenches coins (Alex: "you have Symbiote, he trades all coins"). CHANGE: symbiote.py streams every launch (PumpPortal, ~5–10/min) + Trenches, prices all through DexScreener, paper-tracks them, and queues movers for memeauto. The repairer also found a line in memeauto.py swallowed by a comment (t1/bought unset): the first coin to pass the gate would have crashed the loop. Fixed, restarted.
- **2026-11-23 06:52 · A BTC whale-copy ticket was filled on Nasdaq** (TP 59,927 / SL 62,068 on NAS100USD, Alex caught it on screen; it did not become a position). WHY: four jobs shared one TradingView tab; the copier set its BTC ticket while the Nasdaq watcher had switched the chart. CHANGE: /tmp/tv.lock, one TradingView job at a time; papertrade.py refuses unless the ticket button names the right symbol.
- **2026-11-23 06:00 · nq15 recorded a fake Nasdaq price (25,200).** WHY (hourly inspector): tvpx() read the chart legend's C value, which shows the candle under the mouse, not the live price; one fake bar widened the 4h range past 1% and blocked every break signal for hours. CHANGE: tvpx reads the middle of the live SELL/BUY quote and rejects readings >1% off the recent candles; nq15 restarted.
- **2026-11-23 · Nasdaq 10-unit short won +$737.** WHY: shorted under the 25,880 range top after the 05:29 sweep wick, same side as the proven whales and the risk-off news; target = range low 25,780. CHANGE: none, this is the template trade (funded size, box drawn, take profit at the range low).
- **2026-11-23 07:00 · hltrade.py could report a fill that never happened.** WHY (hourly inspector): its check looked only for '0.0… ' in the position text, so a missing panel or an old position read as FILLED and a 10 SOL fill read as NOT FILLED. CHANGE: reads the signed position before and after the order; FILLED only when it moved by half the size or more; no readable position = no order.

## 23 Nov 07:46 Athens: the PnL feeder froze itself and the Nasdaq trader
- What: pnlfeed.py took /tmp/tv.lock to draw the TradingView widget, but a later edit put `L.close()` behind a `#` comment. The lock was never released; the next loop blocked on its own lock, and nq15.py (same lock) stopped reading prices from 07:45.
- Why: an edit appended a comment to the end of a line that still had code after it.
- Rule: any line that takes tv.lock releases it on the same line or in a `finally`. After every edit to a lock line, check /proc/locks while the job runs.

## 23 Nov 09:20 Athens: paperloop skipped minutes on Hyperliquid 429s
- What: Hyperliquid answered 429 (too many requests) twice. Each one threw away the whole minute's grading and retest checks, so a retest candle could be missed.
- Fix: hl() in paperloop.py now retries up to 5 times on a 429, the same way whalecopy.py does. Commit 94af6ba9, and paperloop was restarted on it.

## 23 Nov 10:45 Athens: first self-run Hyperliquid trade, TRUMP long
- Why in: TRUMP closed above its 12h range (0.8989), then the 10:45 15m candle came back to the line and closed green above it (break + retest). No whale was against it. Entry 0.90674, 295.1 TRUMP (about $267, 4.8x on $55.37).
- Risk: stop 0.8877, so -$5.62 (10% of the account). Target 0.93828, so +$9.31. Both are on the exchange as trigger orders, checked through the API right after the fill.
- Result: closed by hand at 13:31 Athens at 0.89985 for -$2.03 (Alex: "get off Trump, there is the whole world to trade"). It never reached the stop; it drifted for 2h45 with no follow-through. Why it failed: TRUMP's break was small (0.4% over the edge) and the whole market was flat while whales stayed short. Lesson: a break with no volume behind it on a meme-like perp is weak. TRUMP is now skipped, and risk per trade is raised to 20% of the account at the stop (Alex: "go size on the correct call").

## 23 Nov 10:58 Athens: inspector findings
- pnlfeed: the TradingView pop-up and box update had no error handling. One line() hiccup would have killed the feeder and frozen the TV boxes. Fixed in 518a0a9a; the feeder was restarted on it.
- hlauto: the TP and SL go in as two separate orders. When one fires, the other can stay open and later cut a new trade on the same coin. hlauto now skips any coin that still has an open order. The running copy picks this up at its next restart, which happens once TRUMP closes, so it cannot break the open trade.

## 23 Nov 11:16 Athens: nq15 tried a 0.02R Nasdaq long
- What: the stop and target came from the range edge, but the entry was the live price. A long at 26,040.7 had only 4.8 points to the target and 199 to the stop, a 0.02R trade. It was stopped only because the paper ticket was broken: the trading panel is closed, so "ticket []".
- Fix (73aadcfa): skip a trade when price is already past the stop or less than half the risk is left to the target. The 11:31 short (2.3R) still passes. nq15 was restarted on the fix, and paperloop was restarted for 12 h.
- Still open: TradingView's Paper Trading panel must be connected on the Windows laptop, or no paper ticket can be placed.

## 23 Nov 13:45 Athens: "only go when you are sure, learn to earn" (Alex)
Tested on Hyperliquid's 25 busiest perps, 3 weeks of 15m data, 596 break+retest signals graded by whether target or stop came first (tools/supercomputer/hlbacktest.py):
| filter | trades | win | avg R after fees |
|---|---|---|---|
| retest alone | 596 | 45% | -0.01 |
| trend against (24h avg) | 20 | 15% | -0.72 |
| outside 15-19 / 22-01 Athens | 371 | 40% | -0.09 |
| inside those hours | 225 | 52% | +0.11 |
| trend + volume push + busy hours ("sure") | 127 | 58% | +0.16 |
Rule now in hlauto: it trades only "sure" signals (all three checks plus no whale against). That gives about 6 trades a day across 25 coins. Every live signal, taken or skipped, is written to trading-why/hl-journal.jsonl and graded by itself 30 min later, so the rule keeps learning from live results.

## 23 Nov 14:00 Athens: inspector fixes before the first full-size window
- TP/SL prices: px() kept 5 significant figures but ignored Hyperliquid's max of 6 minus szDecimals decimals, so ACE and FARTCOIN orders would have been rejected. Fixed.
- The journal wrote the same signal again after a restart or a second retest, which counted grades twice. It now checks the file before writing.
- `hltrade --dry` still changed leverage on the account. Dry now only reports it.
- hlauto restarted on 479ea75a.

## 23 Nov: edge-lab (research + backtests, `.claude/skills/edge-lab/SKILL.md`)
- Headline: busy hours 15-19 / 22-01 Athens are the only intraday crypto edge positive after fees in both halves in three tests (+0.08 to +0.10R); with maker entries +0.13R (n 258). The famous intraday papers, candle patterns, ICT, funding and cascade fades lost on crypto.

## 23 Nov 16:00 Athens: Nasdaq break+retest long hit its target (+2R)
- Why in: the 15m close broke above the 4h range at 25,788 and the retest held (nq15), with entry at 25,879.2, stop 25,784.7, target 26,067.0.
- Result: target hit when Nasdaq ran from about 25,900 to 26,834 (+3.6%) in about 30 min before the US open. +187.8 pts = +2.0R. On the funded size (5 MNQ, $10/pt) that is about +$1,878.
- Shown on TradingView as a drawn box only: the paper ticket failed because TradingView Paper Trading is not connected on the Windows laptop.
- Lesson: the break + retest on the index caught the start of a news-sized move. The fixed target left most of it on the table (target 26,067 vs the high near 26,840). A trail after +1R would have kept more; test it in edge-lab before using it.

## 23 Nov 16:57 Athens: trend day, the 9:45 has no call, Hyperliquid took nothing
- 9:45 CRT: NQ closed 26,599 against a 4H high of 26,102, ES 7,212 against 7,142. Price never came back inside the range, so no call. CRT is a reversal setup, and on a +3% trend day it correctly stays out.
- Hyperliquid: the rally (BTC 61k to 63k, SOL 72.7 to 76.8, ETH 1,732 to 1,798) never came back to retest, so break + retest had no entry. The one SOL long it saw at 15:30 was vetoed by whales ($33M short) and then hit its target. That's one whale veto that cost a winner; keep grading it in the journal before changing the veto.
- Open question for edge-lab: on news-size trend days, a "break and go" entry (no retest) would have caught the move. Test it before it is ever used.

## 23 Nov 17:00 Athens: inspector finds a missed 16:00 scan
- hlauto started at 15:59:51 and a scan takes about 37 s, so it finished after 16:00. The wake-up timer then jumped to 16:15, and the 16:00 close was never scanned. Fix (d44789f2): if a close passes during a scan, scan again at once. retest() also now refuses an entry that is already past its target. Coin read errors are printed instead of swallowed.
- Nothing was lost: the only 16:00 signal was a broken ZEC long (entry already past target, whales $20M against).
- nq15 had stopped at its 4 h limit. It was restarted together with hlauto on the fixed code.

## 23 Nov 17:20 Athens: the whales covered into the rally
- Proven directional whales' net shorts, 14:20 to 17:20 Athens: ETH -79M to -15M, SOL -33M to -10M, BTC -203M to -160M, HYPE -66M to -47M. They bought back into the +3% rally, a short squeeze. Since 11:20 ETH has gone from -124M to -15M.
- Effect on our rules: fewer whale vetoes on longs now (SOL and ETH are under or near the $1M veto line soon). Kraken still needs whales WITH us at $5M or more, and none are long.

## 23 Nov 20:20 Athens: the whales reloaded their shorts after the rally
- Net shorts of the proven directional whales, 17:20 to 20:20: ETH -15M to -132M, BTC -160M to -209M, SOL -10M to -29M, HYPE -47M to -53M. They covered into the squeeze and then shorted the top again, harder than in the morning.
- Effect: hlauto's whale veto blocks every alt long (NEAR, AAVE, ETH and BNB were all skipped this evening). A short break + retest is what our rules would take now.

## 23 Nov 22:00 Athens: Hyperliquid WLD long (first trade on the edge-lab rule, full size)
- Why in: WLD broke above its 12h range at 0.23916 and the 22:00 15m candle retested and held. Busy window (22-01), no whale against it ($0), trend up, volume 1.8x.
- Order: 1,547.7 WLD at 0.24059 (about $372, 10x = WLD's max, 70% of the $53 account as margin). TP 0.2478 (+3.0%, about +$11.1), SL 0.23484 (-2.4%, about -$8.9). Liquidation is at 0.2172, below the stop. Both triggers were checked live on the exchange.
- Result: STOPPED at 00:43 Athens at 0.2345 (the stop was 0.23484 and it filled 0.3% lower on the stop-market). -$9.43 plus $0.33 fees = -$9.76, about -18% of the account. Account now $43.37 USDC. The pop-up fired (screen-hold touched 00:44).
- Why it lost: the breakout had no follow-through in the late window. The whole market was being shorted hard by the proven whales (BTC -225M, ETH -125M), and WLD has no whale position of its own, so the veto couldn't see that. Idea to grade (not a rule yet): veto alt longs when the proven whales are net short more than $100M on BTC. Log it in the journal and test it in edge-lab before using it.
- Sizing note: at 70% margin x max leverage, one stop costs about 18% of the account. That is Alex's chosen size. Tell him the number in the morning report.

## 24 Nov 01:15 Athens: Nasdaq paper long closed +$9,194 (Alex: "take profit")
- Position: 10.1 units OANDA:NAS100USD long from 25,812.4, opened on the paper account. Closed at market at about 26,722 on Alex's order. Paper balance went from $94,267 to $103,461 (account P&L +$3,461 since the $100K start).
- Why it worked: it was long from the 25,800 area, the same break + retest zone as the 15:00 call, and the 16:00 trend-day rally (+3.6%) carried it 900+ pts.
- Alex's points, kept for good: (1) all day the setups came and the bot took none of the winners. The morning longs (07:00-13:30) hit their targets but sat outside the "busy hours" rule. (2) The one trade it took was WLD: a coin with no reason to pick it, bought after a long up-candle and a dip, against the daily downtrend, while BTC printed the same candle. BTC was excluded only because of the 09:40 "no Bitcoin" instruction. (3) Rule from now on: trade the leaders (BTC, ETH, SOL) first. Never take an alt whose chart just copies BTC's move. Never enter after an extended candle. Never trade against the 4h + daily trend.

## 24 Nov 02:05 Athens: inspector fixes on the new bots
- hlauto: tv.lock was opened but never locked, so a paper trade could pull the screen away during the 60 s why-box or the order. It's now held from when the Hyperliquid tab comes to the front until the order is done. The why-box showed 5% risk even when the 3x cap made it smaller; it now shows the real risk. The stop-width check still used the old full-leverage limit (0.6/maxlev, 1.5% on BTC) and rejected good setups; it now uses the leverage actually traded (5x).
- papertrade: a missing side button crashed the price shift; it now exits with nothing placed. tvevery: one bad read banned a market for 24 h; now it takes 2. nq15: tv.lock was held through the 30 s retry sleep; now released.

## 27 Nov 17:07 Athens: daytrade (PAPER Nasdaq footprint) blind 16:42:36-16:50:15, fixed
- What: no prints for 7.6 min in the first US-session quarter hour. Log: "Connection to remote host was lost. - goodbye" after 16:41, next line 16:50:25 from a NEW process.
- Why (evidence): the VM itself restarted. `btime` = 16:50:19 Athens, the new bot's age equals the VM uptime, and /tmp/up-hook.log (16:50:24) shows the Claude Code SessionStart hook in .claude/settings.json ran degen/up.sh, which started daytrade. So the old process died with the container, and only the next session brought it back. Separately, in-process drops (10:59, 11:02, 11:15) took ~70-80 s each: the SDK's WebsocketManager is run_forever() with no reconnect, and bot.py only noticed after 90 s with no trade.
- Change (tools/supercomputer/daytrade/bot.py, footprint.CandleBar): a supervisor thread treats a dead socket, or 65 s without any frame (pongs count), as a drop. It reconnects after 1/2/4/8 s and resubscribes xyz:XYZ100 trades. Missed minutes, after a drop AND after a restart, are backfilled from candleSnapshot as candle-only bars (no footprint, delta 0, no signal on them), journaled as `feed_gap`, and saved to degen-rec/xyz100-gapcandles-*.jsonl for warm. Open paper positions are walked through each candle: open, then the extreme against, then the extreme for (stop first), with the normal stop, target, time and flat rules. Exits are tagged `backfill`, and a pending entry is dropped. Tests (test/test_feed_gap.py, real local websocket + SDK): back 1.05 s after a killed socket, 3 times in a row; backoff 1/2/4/8 proven with the server down. On today's real 16:42 gap with live candleSnapshot: 7 candles filled, and test positions were managed on them. The container going down can't be fixed inside the bot. It is back as soon as a session starts.
