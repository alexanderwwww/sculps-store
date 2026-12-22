# Reel ideas index (trading). Status: hype / worth a test / already have it / tested
| Reel | Author | Idea | Status |
|---|---|---|---|
| DfCZEuORN1A | mariodecentralized | Grok Bot "trading desk": 6 bots in one group chat (Scout, News, Charts, Skeptic...). Prompt only via DM funnel. | already have the idea (Desk roles in trading-lab); no results shown |
| Dfb63WTjys7 | msbintel | HyperGrok: free open-source 7-agent desk for Hyperliquid, only one agent can trade. Repo: galleonlabs/hypergrok-trading-desk (MIT). | worth a read: process is good; it ships NO strategy (its own FAQ) |
| Dfxbu9zTkhr | tatelalk | "Claude + live market data", comment "bot" and follow for the platform. No method shown. | hype (pure funnel) |
| iclosegreen reel (screenshots 2026-11-16) | iclosegreen | Open-source trading projects list: Hummingbot (market making/execution, Apache-2.0), NautilusTrader (Rust backtest/live engine), skfolio (portfolio optimization), Freqtrade (crypto bot with backtesting), Kronos (financial foundation model). "Comment GIT for the list". | evaluated 2026-11-16 (trading-lab section 6): Freqtrade USE first (R2), skfolio USE (sizing), Nautilus + Hummingbot maybe later, Kronos skip. Tools are real; none ships a strategy or profit record |
| DfkhxoEMtmX | taloslabs.ai | Game-dev skills; "comment GAME" for the guide. | done: gamedev skills installed |
| Liquid leaderboard screenshot | tradeplug21 | Copy-trading leaderboard (Liquid app: Trade/Predict/Leaderboard/Co-Invest). | untested; check what Liquid is |
- 2026-11-16 batch: bunjiai, nickafischer, ECC, OpenBB, Paperclip: see 2026-11-16-batch.md
- Dd28Al4Oz9n · Erick Jablonski · 15m two-candle open range, opposite-side stop, 1:1, exit if entry candle closes back inside · untested
- orb-retest-1to3 · pasted transcript · NY 15m opening range, break, 1m retest + rejection, stop 20-25 NQ points, 1:3 · untested, backtest queued 2026-11-22
- 2026-11-22 algovistra-sweep-fvg.md — sweep + FVG retest. Tested with fees: not an edge alone; timing tool only (skill sweep-fvg).
- fomo-family.md — fomo.family trading app reel: referral funnel, login-walled data, no auto copy; not adopted
- setuprush-tap-trading.md: tap-the-grid 'scalping' = binary-option gambling, hype; took the big on-chart money pop-up idea
- DfzvCycviZ_.md: VWAP + 9 EMA (RoboQuant ad) = loses on crypto and NQ/ES, hype
- DgI6OW-S4oR · bennnytrades · TradeX ORB Sniper v3.6 (NQ 15m, V1-V4 ORB modes, comment-'orb' funnel) · tested 24 Nov: pre-market range 1:1 breakout +0.11R on 25 unseen trades (CRT same days -0.08R); 96%-win scalp -0.03R out of sample = hype. orb-sniper/orb.py
- 2026-11-27 DgOCr--qtYd trademello: TradingView Volume footprint (buy/sell per price, delta). Real feature, hype title, untested as an edge.
- 2026-11-27 DgNE988KyeK Level Radar (good bad bitcoin): % chance NQ touches PDH/PDL, overnight H/L, opening range before close; calibrated over 16y per creator. Worth a test as a target/bias.
- DgS6nSgxq_u: 9 EMA x VWAP 3m (FiFi Trades) — tested, loses on BTC and Nasdaq; Pine at tools/tradingview/ema9-vwap.pine
- DgmgQpeMCpi (6 Dec 2026): affiliate ad for MyFundedPerps $5K Elite at $36, crypto-perps prop firm, new, payout record unverified. Untested.
- DgscQVNOt1- (9 Dec 2026): Smart Money Concepts map on MNQ 5m (liquidity, order block, BOS, CHOCH, FVG; wait for the close). Educational, illustrative chart, untested on MNQ; see sweep-fvg for the crypto test.
- DaN2apuMzTA (12 Dec 2026): algo.jan tests bard.fx "Asian session gold glitch" (Asia sweeps the NY final-hours high/low, fade it, TP the other side, "90% win"). Tested: literal rule LOSES (real gold Aug-Dec 88 trades 12.5% win -0.42R; 2y proxy -0.26R); full-NY + close-back-inside version positive Aug-Dec only (2025 proxy negative). Paper only.
- Dg3h5KJubBO: Claim: FVG alone no; FVG + liquidity sweep close; FVG + liquidity sweep + break of structure WITH the trend = the trade.
- Dg0oE2ZvU5v: Five chart patterns, one rule "wait for the break": double top (close below neckline = short), double bottom (close abov
- DhHIjr-Ih7T (19 Dec 2026): dr1bex/absorbed.gg: QQQ round strikes and NDX round levels converted onto NQ act as walls (big options). Free indicator built: tools/qqqlevels/qqq-levels.pine (compiles). Edge untested.
- DhLSHkGvIVG: algo.jan BB squeeze, 79.6% win claim, R:R 0.38; indicator built tools/bbsqueeze (untested)
- 21 Dec 2026 zones + FVG indicator (tools/zones/zones.pine) entry-rule test, Nasdaq, 840 versions, learn 2025 / check 2026, 1 pt cost (script tools/supercomputer/edgetests/patterns/zonetest.py). Original rule (15m/1h, confirm, stop 0.1 ATR, 2R) LOSES. Best on both years: 2h, wait for a candle to CLOSE back out of the zone (first 2 touches), stop 0.1 ATR past the zone, target 2R: 2026 55 trades 47% win +4,611 pts (1 micro = +$9,222), risk ~209 pts/trade (~$420 per micro), max drawdown 1,749 pts. Stop 0.5 ATR: 2026 69 tr 41% +3,698 pts. 30m: edge limit + trend (EMA50 rising) + above EMA200, stop 0.5 ATR, 2R: 2026 60 tr 45% +1,898 pts, risk ~85 pts. 190 of 840 versions were profitable in both years, so the best is partly picked by luck; few trades (~5/month).
- 22 Dec 2026 "does MNQ reverse at the daily reopen (01:00 Athens) and then follow?" (Dukascopy NQ 15m, day = 16:30-23:15 Athens, Mon-Thu, script breakflip.py): 2026 191 days: first hour after reopen goes AGAINST the day 46% (continues 54%), first 2 h against 43%, overnight to 10:00 Athens against 53%. After a reopen reversal the next day followed the old direction 47%; after no reversal 60%. Big days (150+ pts) same: 46% / 51%. Sep-Dec 2026: 43% reverse. Median reopen first-hour move ~41-49 pts vs day ~172. Verdict: no reliable reopen flip; slight lean to continuation.
