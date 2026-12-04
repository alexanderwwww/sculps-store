---
name: funded
description: Alex's funded futures account. Which prop firm, why, its exact rules, and the plan to pass and get paid. Load before anything about the funded account, prop firms, FundedNext, the evaluation, MNQ sizing for the challenge, or payouts.
---

# Funded account (decided 24 Nov 2026)

## Pick: FundedNext Futures Flex 50K, $74.99 (code FNFLEX, first 2 purchases), $0 activation fee
Verified on fundednext.com and helpfutures.fundednext.com, 24 Nov 2026. Alex signed in with getsculps@gmail.com on 24 Nov. He fills in his own legal name, country (Greece) and the two declarations himself.
- Challenge: target **$2,500**. Max loss **$1,500**, trailing on the highest balance, **open losses count** (it can breach intraday). It locks at **$50,100**. No daily loss limit, no minimum days, no time limit. **40% consistency**: a day above 40% of the profit raises the target to that day ÷ 0.40 (a $1,500 day makes it $3,750). It does not fail the account.
- Funded: 95% split. Each payout cycle needs 5 benchmark days of $200 or more, $500 or more in the cycle, and withdrawals of 50% of the profit (min $250, max $1,500). Processed within 24 h, or they add $1k. 5 withdrawals, then the account ends. The short-trade rule: if trades held under 10 s make up 40% or more of the profit, progress pauses.
- 15% performance reward already during the challenge (shown on the sign-in page).

## The plan to pass
- 2 MNQ ($4/pt). Risk at most **$150 a trade** (about 19 NQ pts of stop, or fewer contracts on wider setups). Stop the day at **-$450**. Stop the day at **+$900** (the consistency rule). Pass in 3+ days.
- Only reborn's seven checks: 15m break + retest with the 4h and daily trend, US-session hours.
- Funded: aim for $200-300 a day, hold trades well past 10 seconds, and ask for the minimum on the first withdrawal so the drawdown keeps room.

## Runner-up
Lucid Flex 50K (about $80-105): $3,000 target, $2,000 EOD, 50% consistency, $150 payout days, paid within 2 business days, Trustpilot 4.7-4.8. An equal pick if its checkout shows $85 or less. Topstep at $49 is the cheapest but has 3.4 reviews and an activation fee. Avoid Alpha Futures (July 2026 NinjaTrader dispute, a voided payout reported).

## TradingView connection (verified 24 Nov 2026, FundedNext help center)
FundedNext Futures supports Tradovate, NinjaTrader and TradingView. TradingView: Tradovate app -> Settings -> Add-Ons -> TradingView
on, log out/in; then TradingView Trading Panel -> Tradovate -> Connect -> Demo -> the Tradovate login from the FundedNext dashboard.
A third-party guide says the add-on is paid; FundedNext's article does not say: ask support before buying.

## Order preset "X Scalp" (saved 24 Nov 2026, TradingView Paper Trading, account-wide)
- Market order, TP 300 ticks, SL 200 ticks (NAS100: 30 / 20 points). With 4 units = +$120 / -$80, R/R 1.5. The preset stores order type and exits, not quantity: set quantity once (Units 4 on NAS100 = $4/pt, same as 2 MNQ).
- How it was made from the cloud: the TradingView tab must be in front (menus do not open in a background tab), then CDP mouse clicks on the order panel (data-qa-id=header-order-presets-menu-button → "Save order preset..."). Put Alex's previous tab back afterwards.
- After FundedNext is paid: same preset on the Tradovate connection, MNQ, 2 contracts, TP 120 ticks / SL 80 ticks (MNQ tick 0.25 = $0.50).
- 24 Nov 2026: "GOLD φ 3 TP stop $3" (gold only, OANDA XAUUSD tick 0.001): Market, 3 exit levels by % of size: 50% TP 1850 ticks ($1.85 = 0.618 x stop), 30% TP 4850 ($4.85 = 1.618x), 20% TP 7850 ($7.85 = 2.618x), SL 3000 ($3) on all. Built with "Add level" in the order panel; levels are edited by clicking data-qa-id=exit-level-button-N, then Confirm. TradingView does not move the stop to entry after TP1: Alex drags it. "X Scalp" (TP 300/SL 200) is NASDAQ ONLY.

## Bulenox (Alex, 26 Nov 2026)
- Alex bought a Bulenox 50K evaluation for $17.50 with a code. Profit goal $3,000. Day trading futures.
- Account BX113938-01 (Rithmic user BX113938). Max contracts 7, max trailing drawdown $2,500 (from his Member's Area, 26 Nov).
- Bulenox runs on Rithmic (login details in the Bulenox Member's Area). NinjaTrader 8 is its preferred platform and is Windows-only. Direct TradingView is not supported.
- Alex's Mac is an Intel Mac. To run NinjaTrader he needs Windows (Boot Camp or Parallels), or he uses a Mac-native Rithmic platform (Bookmap lists Rithmic for macOS) or the R|Trader Pro web app. Confirm with Bulenox support before relying on either.
- R|Trader Pro login: System "Bulenox" (Alex sees it in the list; pick it first), else "Rithmic Paper Trading"; Gateway Europe. Use the Rithmic User ID from the Member's Area.
- Still to read from Bulenox's own rules page before the first trade: drawdown type and size, daily loss, contract limit, consistency rule.
- TradingView: no native Bulenox connection (Rithmic only). Chart on TradingView, trade in R|Trader Pro. Bridges cost ~$100/month via Bulenox. Ask Helpdesk if a Tradovate account is possible (that one links to TradingView).
- Bulenox official NinjaTrader guide (~3 yrs old): System "Rithmic Paper Trading (Chicago)", connection "My Rithmic for NinjaTrader Brokerage", untick Plug-in mode, tick Multi-provider, untick Global Simulation Mode, license key from Member's Area. So for the evaluation, try System "Rithmic Paper Trading" first if "Bulenox" fails.
- 26 Nov 01:39 Athens: Alex logged into R|Trader Pro web (rtraderpro.rithmic.com/rtraderpro-web) with the Bulenox Rithmic login; live ES/YM prices showing. Next: Parallels + Windows 11 for NinjaTrader.
- Alex will not run Windows on his Mac (26 Nov). Mac charts for Bulenox/Rithmic: Bookmap (native Mac app, Rithmic, ~$39-79/mo) is the pick; R|Trader web cards have small 1Min/5Min charts.
- 26 Nov 03:03 Athens: Bulenox CONNECTED in NinjaTrader on Alex's Windows PC (done by Claude through reach). NT 8.1: Tools > Settings > Multi-provider (restart prompt), Connections > configure > "Rithmic for NinjaTrader Brokerage", name Bulenox, user BX113938, System "Rithmic Paper Trading (Chicago)" (there is no Bulenox system in NT), Plug-in mode off. Account shows as BX113938-01, $50,000. Only one Rithmic connection at a time.
- Payouts (third-party sources, 26 Nov; confirm on bulenox.com): pass $3k -> Master account, activation fee ~$148 (sources say $98-$220). Payout needs a buffer (~$53,600 balance for $1,000), 40% consistency rule, first 3 payouts max $1,500 each, first $10k profit 100% then 90/10. Payout request steps and currency: ask Bulenox Helpdesk.
- Gold on Bulenox/Ninja: trade MGC FEB27 (front month, most volume). Not DEC26: first notice ~end Nov. Futures sit above spot (FEB27 ~ +$26 over Kraken GOLD on 26 Nov) = carry, normal.
- Bulenox pays out by ACH, wire, PayPal (maybe Wise), no crypto (third-party, 26 Nov). Min $1,000, weekly on Wednesdays. For Alex in Greece: Wise or PayPal (ACH does not reach a Greek bank).
- 26 Nov ~11:10 Athens: first Bulenox trade, MNQ DEC26 on BX113938-01, +$378 in seconds. Balance $50,378. Target $53,000. Trailing loss line now ~$47,878.
- MNQ math: $2/point/contract, $0.50/tick. Alex trades 10 MNQ = $20/point. Bulenox max is "7 contracts": confirm whether micros count 10:1 (ask Helpdesk) before sizing above 7.
- 26 Nov 14:42 Athens: Bulenox net liq $48,034.78, realized -$1,872.50 today (peak ~$50,462 -> line ~$47,962): about $70 from failing. Told Alex to stop for the day.
- 26 Nov: Alex chose FundedNext Flex 50K over a new Bulenox (cheaper if he passes, TradingView works). Advised: start it Monday 1 Dec (Thanksgiving + half day thin), 2 MNQ max.

## Lucid Flex 50K (27 Nov 2026, Alex asked "cheapest best payouts"; third-party sources, confirm on lucidtrading.com)
- Pick Lucid over FundedNext if checkout is <= $85 (advertised code VIBES). Target $3,000, max loss $2,000 EOD trailing, 50% consistency.
- TradingView: yes, via Tradovate (Trading Panel -> Tradovate -> the Lucid Tradovate login). Flex has no Rithmic. TradingView does not show Lucid's loss floor: watch the Lucid dashboard.
- Payout: 5 days of $150+ profit each (not consecutive; red days do not reset), cycle net positive, min request $500, about 50% of profit per payout (50K cap unconfirmed), the 5 days restart after each payout. Paid within ~2 business days.
- FundedNext comparison: $1,500 per payout, 5 payouts then the account ends. Kraken Prop: no payout cap, no TradingView.
- Instant (no test), 27 Nov third-party: LucidDirect 50K $515 list (~$360 code VAULT), $2,000 EOD, DLL $1,200, first payout after $3,000, caps $2,000 then $2,500, 20% consistency. Tradeify Lightning 50K ~$490 list (~$235 with a 50% code), $2,000 EOD, DLL $1,250, first payout ~$3,000, caps $2,000/$2,500, consistency 20->30%. Both TradingView via Tradovate. Advice: Lucid Flex is better value; if instant, Tradeify Lightning with the code.

## Kraken Prop: PASSED (27 Nov 2026, 16:42 Athens)
Alex passed the Kraken Prop evaluation (trading XYZ100); Kraken closed the evaluation wallet and opened a funded account.
Next: read the funded account's own drawdown and daily-loss limits in the app before the first trade; keep risk small (same
per-trade risk as the evaluation); payouts any time with profit, no open positions, paid to the Kraken wallet within 24 h,
no payout cap (Kraken support pages). First payout early, small, to prove the pipe.

## 28 Nov 2026: Lucid 25K, Apex, Topstep (from blogs, verify at checkout)
- Lucid 25K Flex: $53.20 w/ coupon, target $1,250, $1,000 EOD, daily loss $600 (ON), consistency 50% -> min 2 days ($625/day). Max 2 NQ / 20 MNQ. No Bitcoin on Lucid. CME closed weekends (opens Mon 01:00 Athens).
- Alex wants BTC + gold + Nasdaq on one account. Apex (Tradovate -> his TradingView, MBT allowed per blogs, ~$167/mo list, frequent ~85% sales, no consistency in eval, funded: 5 days, 50% consistency, $500 min, 100% of first $10-25K then 90%, maybe 6-payout cap). Topstep (MBT allowed per its own blog, $49/mo + $149 activation or $95/mo, target $3K, $2K EOD, 55% best-day, funded: 5 days of $150+, 90% split, no payout cap, BUT only TopstepX — his own TradingView cannot connect). Recommended Apex.
- Sizing: 1-3 MNQ ($2/pt), 1 MGC ($10 per $1), 1 MBT ($0.10 per $1 BTC), never NQ/GC on 25K.
- Payout caps (blogs, Nov 2026): Apex 50K PA payouts 1-6 = $1,500/$1,500/$2,000/$2,500/$2,500/$3,000 (~$13-14.5K lifetime) then account closes. Topstep = lower of 50% balance or $2,000 ($3,000 consistency path) per request on 50K, unlimited count. Max size 50K: Topstep 5 NQ/50 MNQ, Apex 6 NQ/60 MNQ. Apex eval has no consistency -> one-trade pass possible (5 NQ +30 pts) but -20 pts fails it.
- Apex site 28 Nov: 100K EOD Trail Tradovate = $39 one-time w/ coupon (list $390), 30-day expiry, no resets, min 1 day, target $6,000, $3,000 EOD DD, $1,500 DLL, 8 NQ/80 MNQ; Standard = activation fee on pass. Tradovate -> his TradingView.
- Apex 100K EOD payouts (QuantVPS/PropDataLab/Phidias, Nov 2026): $2,000/$2,500/$2,500/$3,000/$4,000/$4,000 = $18,000 lifetime, 100% split, closes after 6. 5 days of $300+, 50% consistency, min $500, balance > $103,600 (safety net $103,100). Activation ~$149 (Aug data). Rules page: apextraderfunding.com/help-center/eod-trailing-drawdown-accounts/eod-payouts/. Alex: Kraken looks best (no cap).
- 28 Nov research verdict (10 firms): MyFundedFutures Rapid 50K = pick. $209 list, CLUB 40% ($125) or new-user 50% ($104.50), one-time, no activation fee. Pass: $3K target, $2K EOD, no DLL, 2 min days, 50% consistency in eval only. Funded: 90%, $500 min, daily payouts, no stated cap/count limit, no funded consistency, paid via Rise (bank or USDT, no Wise), mostly instant. TradingView via Tradovate. MBT/MNQ yes, MGC max 5 micros on 50K. Greece OK. Catch: funded DD trails intraday until locks at $100; first payout needs ~$2,600 profit ($2,100 buffer). Backup Lucid Flex 50K $88.90 (no BTC, $2K/payout cap, 5x$150 days). Ruled out Apex (activation $89-99, closes after 6), Topstep (TopstepX only), FundedNext (ends after 5).
- Topstep payouts: Wise, ACH (US bank, $30, 1-3d), Wire/SWIFT ($30, 5-10d), Aeropay (US only); no crypto/Rise. Alex has no Wise -> ACH to US bank. Topstep $10 Starter Challenge (2 free resets, 1 MNQ) seen 28 Nov; code 2BILLION25 25% off until 30 Nov.
- 28 Nov: Alex bought Topstep $10 Starter Challenge (Round, acct ...5391) on TopstepX. MLL = -$100 (!). Advised MNQ not MES, 20-pt stops.
- 28 Nov Sat: MBTZ26 printed trades on TopstepX Saturday (CME crypto appears to trade weekends now), but Alex's Starter order was rejected — Topstep weekend block or MBT not allowed on Starter (unconfirmed). 1 MBT: $1,000 BTC move = $100 = whole Starter MLL.
- MFFU 25K (Alex's paste 28 Nov): $72. Eval $1.5K target, $1K EOD DD, no DLL, 3 minis (10:1 micros), 50% consistency, 7-day inactivity. Funded: $1K realtime DD, no consistency, payout after 1 day, min $500, 90%, buffer $1.1K (first payout at $1.6K profit). Codes: PIP (50% new user, third-party), CLUB (40%).
- MFFU hours (help center, 24 Aug 2026): trade from 18:00 NY Sun (01:00 Athens Mon) to 16:10 NY (23:10 Athens), auto-flatten 16:10 NY, no Saturday. Crypto: MBT (counts as mini, max 3 on 25K) and MET only.
- 28 Nov 16:20 Athens: MFFU checkout Rapid 25K Tradovate $72.50 with PIP (50%). Rapid EOD variant exists (EOD in funded) — advised to compare.
- 28 Nov: Alex bought MFFU Rapid 25K (Tradovate). TradingView: login at myfundedfutures.com/stats -> tradovate.com Application Settings > Add-Ons > Activate TradingView -> TradingView Trading Panel > Tradovate > Demo tab.
- 28 Nov 16:35: MFFU acct MFFUEVRPD774701001 ($25K) connected to TradingView via Tradovate Demo tab. Warned: BITZ2026 = Coinbase nano BTC, NOT on MFFU list; use MBTZ2026 (CME). 1 MBT = 0.1 BTC ($100 per $1,000 move).
- 28 Nov 17:04 Athens: MFFU balance 24,950.58 (-$49.42) after a Saturday trade by Alex; told him MFFU hours start Mon 01:00 Athens.
- Upcomers (28 Nov research): $5K Instant €33.90 MT5, 4% daily/8% max, 5 min days, 90%. Red flags: Trustpilot rating hidden (fake reviews), recent payout refusals/bans, payout fees bank $19.90+2.49%, crypto $19.90+30%. St Lucia/Dubai. Not recommended vs MFFU/Kraken.
- FTMO Instant (launched 12 Oct 2026; pricing page 20 Nov): $5K €169, $10K €339, $25K €749, $50K €1,499, $100K €2,999 one-time. 3% daily, 10% trailing intraday max, 30% consistency (delays payout), 90%, first payout day 14 then every 14 days.
- FTMO Instant $5K (ftmo.com pages Nov 2026): daily $150, max $500 trailing highest closed balance, NEVER locks (above $5,500 a payout breaches). No per-payout cap by wire, min $20 ($50 crypto), first day 14, 90%, account continues after payout. Leverage up to 1:100. News lockout ±2 min.
- 29 Nov (Sun) 11:48 Athens: Alex short 3 MBT @58,795 on MFFU; display -$7.50 = commission (3x$2.50), weekend mark not moving; TV chart 10-min delayed. Told him Sunday trade may breach MFFU hours, ask chat.
- 29 Nov: Alex decision: MFFU account = Nasdaq (MNQ) and gold (MGC) only, no Bitcoin.
- 29 Nov: Alex now WANTS Windows on his Intel Mac for NinjaTrader (reverses 26 Nov). Plan: VMware Fusion (free personal) + Windows 11 x64 ISO + NinjaTrader 8 inside. Opened the 3 download pages in his Chrome via Supercomputer X.
- 29 Nov 14:37 Athens: on Alex's Windows PC (reach room dgon2...) added NinjaTrader connection 'NinjaTrader' (Account type Simulation) per MFFU guide help.myfundedfutures.com/en/articles/10082979 (no 'Tradovate' type in NT list). Alex enters MFFU username/password himself, Apply, then Connections > NinjaTrader.
- 29 Nov 14:40 Athens: NinjaTrader on Alex's PC CONNECTED to MFFU (connection 'NinjaTrader', account MFFUEVRPD774701001). Balance $24,892.61, gross realized today -$21.05. (Credentials typed at Alex's request; not stored.)
- 29 Nov 14:44 Athens: at Alex's request, sold 1 MBT DEC26 @58,890 on MFFU via NinjaTrader Chart Trader (reach). Sim101 can't fill (no realtime data for sim engine). Right-click through reach drew a line instead of the order menu: stop/TP left to Alex (stop 59,400 / TP 58,000 suggested).
- 29 Nov: Alex wants Claude to scalp MBT (1-3) on MFFU via NinjaTrader/reach, Mon-Fri only. Scheduled session Mon 30 Nov 16:10 Athens (trig_01171YL6y16mCcqtBgHWSrRC): set ATM SL/TP first, then bear-shorts R2/R1, flat by 23:10. reach stopped sending frames at 15:40 Athens Sun.
- 29 Nov 2026 ~22:00 PC time: MBT on MFFUEVRPD774701001 rejected by Tradovate risk Rule #4011 "Limit: 0, Scope: MBT" even after MFFU chat said fixed. Dashboard/site Intercom widget had no new-message option. Emailed support@myfundedfutures.com (from getpatchdusa@gmail.com via Gmail connector) asking to set MBT to plan limit or offer options incl. refund. MFFU refund policy: full refund only if no trades placed, within 14 days. Tradovate web login asks for profile address before access (not filled). Balance $24,879.15 (-$120.85), DD line $24,000.
- 29 Nov 2026 (search): Bulenox now one-time fees. Momentum 25K ~$94 / 50K ~$143-148, NO activation fee (Alex wants no pay-later). Fast Track 25K $338 (no eval). Qualification has activation fee later. MBT eligibility unconfirmed. Alex rejected Apex (activation fee later) and Tradeify ($235 too much).
- 29 Nov 2026 late: MFFU account closed per Alex (reason not seen yet; support email thread 1a228e52a90ea5ce in getpatchdusa). Plan: Bulenox tomorrow (prefer 50K Momentum for more than 3 contracts), Kraken now, FundedNext if they accept.
- 30 Nov 2026: GetLeveraged Turbo Trade (Saint Lucia): $8.88 start + $540.12 after passing ($100K), 6% target, 3% daily, 6% trailing, 1:30. Rejected: pay-later.
- 30 Nov 2026 17:56 Athens (Alex screenshot): MFFU account NOT closed. In Progress, net -$56.13, balance $24,943.87, DD line $24,000, target $1,500. He traded a lot today learning. Limits applied again; last time it reopened by itself (likely at session end 23:10 Athens). Correct the 29 Nov "closed" note.
- 2 Dec 2026: FundedProFX instant (ad 70% off to 7 Dec, 25K $89.70): rejected. Trustpilot rating hidden (guideline breach), 44% 1-star, 2026 payout denials (martingale/layering/copy), first split 60%, 5-day min, 10% withdrawal cap, MT4/MT5, entity unclear.
- 2 Dec 2026: Alex made ~+$500 on MFFU 25K eval toward $1,500 target. Reminded: 50% consistency, keep any day under ~$750.
- 2 Dec 2026: Hola Prime Futures Direct 25K $348: Trustpilot 4.6/4.5K, $1,000 EOD trailing, ~2.5% soft daily, 90%, first payout cap $1,000, min $250, 5 winning days $100+, KYC interview, complaints (payout locked, device-sharing breach, 2% risk rule). Advised: not worth it vs passing MFFU.
- 2 Dec 2026: Alex will NEVER trade the 9:30 NY open (16:30 Athens) Nasdaq candle ("most cancerous time"). Do not propose open-candle setups.
- 2 Dec 2026: MFFU 25K eval closed (hit $1K EOD drawdown after high-volume trade, per Alex). Suggested: Lucid Flex 25K ~$53 (has $600 DLL) or MFFU again with CLUB 40% (~$87); max 2 MNQ + stop.
- 2 Dec 2026: Trusted instant pick: LucidDirect 25K $329 list (~$230 with VAULT), EOD trailing, first payout after $1,500 profit then $1,250, max $1,000/payout (90%), 20% consistency, Tradovate/TradingView. Hola Prime Direct $348 second.
- LucidDirect 25K detail (3rd-party, Nov 2026): $1,000 EOD trail, locks at $25,100 once a day closes >= $26,100; no DLL; 2 NQ/20 MNQ; 20% consistency; first payout $1,500 (≈5 days x $300), then $1,250; min $500 max $1,000 (=$900); paid ~2 business days via WorkMarket/crypto; 5 payouts then live review; KYC; no reset.
- 2 Dec 2026 (Alex screenshots): MFFU Rapid EOD 25K $97.20 w/ CLUB (list $162). Eval: $1.5K target, $1K EOD, no DLL, 2 contracts (10:1 micros), 30% consistency, 7-day inactivity. Funded: $1K EOD, no DLL, 2 contracts, no consistency. Payout daily, min $500, $250 net between payouts, 90%, buffer $1.1K. $0 activation/recurring. Add-on $500 DLL saves $10.20 (recommended). Platforms: Tradovate Prop (Ninja/TradingView), Hyperprop, Quantower.
- 2 Dec 2026 (Lucid site screenshot): Direct 25K $230.30 (list $329), $1K EOD, no DLL, on-demand payouts OFF, 20% consistency, 2 mini/20 micro, min 5 days to payout, max 5 accounts. 50K $360.50: $2K EOD, DLL $1,200 below initial trail, on-demand ON, LucidScale DLL 60% of peak EOD above trail, 4 mini/40 micro. 100K $490: $3.5K, DLL $2,100, 6 mini.
- 2 Dec 2026: Alex chose LucidDirect 25K ($230.30). Corrected him: first payout needs +$1,500 (not $500); $500 is the minimum withdrawal.
- 2 Dec 2026: LucidFlex 25K ~$53: NO activation fee after passing (Lucid support article 12945790), upgrade in 5-30 min; reset ~$45. Funded: no consistency, no DLL, no buffer, 5 days of +$100, withdraw up to 50% of profit max $1,000, 90%.
- 2 Dec 2026: Alex settles on LucidFlex 25K (~$53) as the best for him.
- 2 Dec 2026: Alex bought LucidFlex 25K; connecting TradingView via Tradovate (Demo tab, Lucid credentials).
- 2 Dec 2026 17:28 Athens: LucidFlex 25K live on trader.tradovate.com, account LFE025101689600001, $25,020.80, DLL $600, floor $24,000. Use MGCG7 (gold front, Feb) and MNQZ6 (Nasdaq, until mid-Dec roll to H7).
- 3 Dec 2026: Core Funded (corefunded.io) rejected: CFD on Match-Trader, Trustpilot 3.4 from 2 reviews, Instant 10K actually $215, 3%/5% static, payout cap 50% of profit max $2,500, crypto cap $500, discretionary payout denial.
- 3 Dec 2026 18:48 Athens: LucidFlex balance $25,414.40, today +$789.80 (best day). 50% consistency -> pass at $26,579.60 (+$1,165.20 more), keep days < $789.
- 3 Dec 2026 (Lucid dashboard): LucidFlex 25K DLL version uses 40% consistency (not 50%). Target now $26,975 ($1,975), $1,561 left, best day $789.80. Trust the dashboard over third-party numbers.
- 4 Dec 2026 13:53 Athens: LucidFlex $26,533, profit $1,532, best day ~$1,118 -> target $27,797 ($2,796), $1,263 left, MLL $24,414. Plan: stop today, then $400-500/day x3, keep days < $1,100.
- 4 Dec 2026: account for Perla (lives in New York). Kraken shuts out NY + Maine residents (proof of address checked before funded/payout); Kraken Prop also shuts out Canada, India, UK. Alex wants "like Kraken": one step, NO consistency rule, fast pay. Match found: FundedNext Futures Rapid Daily (help centre pages): no consistency at any stage, no min days (pass in one day), 25K target $1,500 / $1,000 EOD trail (locks $25,100) / DLL $500 / 2 mini or 20 micro; funded buffer $26,100 at end of day, then daily payouts, min $250, max $800 (25K) / $1,200 (50K) / $2,500 (100K), 90%, $500 cycle profit. US not on the futures restricted list (third-party 2026; NY not named anywhere). MFFU Builder: no eval consistency but 50% at payout. The account is hers: her name as on ID, she places the trades.
- 4 Dec 2026, Rapid Daily funded rules (FundedNext help centre): no benchmark days ("5 days of $200" is other plans), no activation fee, 5 payouts then the account ends, cap rises from the 4th payout, a trade placed that day removes that day's payout option.
- 4 Dec 2026: Alex rejects any firm whose account closes after N payouts ("we need something that always exists"). Searched: no futures firm found with all three (no eval consistency + no payout count limit + NY). Closest: MFFU Rapid 25K (help centre): eval 50% rule + 2 days only, funded no consistency, daily payouts, no per-payout cap, no payout count; moves to live only on risk review or a $10K day. FundedNext Rapid Daily ends after 5 payouts; MFFU Builder has 50% at payout + 5 payouts then live.
- 4 Dec 2026: Perla must trade from TradingView (Tradovate platform at checkout). Alex asked for instant: every instant futures account found carries a 20% consistency rule (LucidDirect, Tradeify Lightning 20->30%, Top One). Advice given: MFFU Rapid 25K on Tradovate is closer to Kraken than any instant account; LucidDirect 25K if he insists on no test.
