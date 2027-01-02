---
name: never-again
description: Every sloppy mistake made on Alex's work, and the rule that stops each one. LOAD BEFORE building, shipping, sending a zip, answering about a running app, or touching money/checkout. Trigger on any build, app, zip, deploy, "it's fixed", or when Alex is angry.
---
# Never again (Alex, 2026-11-13: "Save all this bullshit you have done since the day you met me. Make a skill not to do them again.")

## RULE 1 (Alex, 24 Nov 2026): "You assume, you make your own assumptions, and you always choose to do something that will fatally destroy, or do slop."
The 24 Nov audit (bottom of this file) confirmed it: every one of the day's mistakes rests on ONE assumption nobody checked.
**Before any action that touches money, his laptop, or a live system, write the assumption in one line
("this stop is many times the spread on THIS symbol", "this replay is positive at the cost live trades paid",
"a restart opens no tab", "this page loads in a real browser"), then prove it with evidence from the real thing
(the live page, the journal, the venue's own candle, the tab list). No evidence = no action. Not "probably". Not later.**
Enforced in code so far: `degen/proof.py` (no `--live` without a positive replay ≥30 trades, both halves, current settings,
cost ≥ what live trades measured), `daytrader/test/pad-load.mjs` (served pages load with zero errors after a deploy),
`degen/gmgn.py` (never a second GMGN tab). Where code can't check it, the one-line assumption + evidence goes in the reply.

## The pattern behind all of it
I copy code without reading what it does, guess instead of checking, test a piece instead of the whole thing, and then say "done". Every rule below is a version of: **read it, run it end to end like Alex will, then speak.**

## Building apps
1. **Never copy an app to make a "new" one.** Copied code carries its old behavior with it. ultracursor → "Clipper" kept a GMGN start URL, a connect-time jump to GMGN, a trading flag in the cloud and a self-update that pulled the old app back. Three builds opened GMGN after Alex said no trading. If he says new, write it new (Cursor Clipper).
2. **Before shipping, grep the WHOLE bundle for every word Alex banned** (gmgn, trade, wallet, depop, research…) and read each hit. The launcher, start URL, cloud flags and runtime manifests count, not just the source.
3. **Prove the first launch from the zip itself.** Unzip it, run the real launcher, real install, real Chrome, and see the app report back. Unit tests passing is not "it works". (Clipper build 1 passed tests and failed at second 1.)
4. **No self-update unless it can only ever fetch that app's own files.** A shared runtime turned one app into another.
5. **A heartbeat must never share a loop with work that can wait.** A card waiting for Alex made the app look disconnected.
6. **Tests are fixed by fixing the test only when the test is wrong** (e.g. a ref format). Never weaken a check to get green; remove only tests of features Alex had removed.
7. **Look at every logo/design before sending it.** The first Clipper logo read as a "blocked video" sign.
8. Build number on screen and in the heartbeat, always; the bundle is the truth.

## Talking to Alex
9. **Lead with the answer, one step, no essays, no hedging.** He is not a developer; no terminal steps, ever.
10. **Don't send him to debug.** "Send a screenshot" after he said remake it = handing work back.
11. **When he says it's broken, he is right.** Find the evidence (logs, status, the live page) and fix exactly that.
12. **Answer the exact question asked.** Read his words before answering (money forms, "can you update it").
13. **Never claim connected/fixed/live without reading it live** (ultra_status, the R2 object, the page).
14. **Don't guess names, links, prices or shops.** If search did not return it, say so in one line and give the search to run; never invent a store or a link. (Skroutz: give .gr links when he is in Greece.)
15. **Act when he says do it; build only when he says build.** Don't ask "say go".
16. **Customer copy: confident, no apologies, no logistics.** Show customer emails before sending.

## Money and accounts
17. No live test charges, no fake cards, no checkout change without evidence (AGENTS rules 18, 20, 22, 25).
18. Never re-introduce a coupon or code he did not give (REAPER20).
19. Never hold or ask for seed phrases, private keys, passwords. Payout, bank, ID pages are his.

## Known incidents (for reference)
- ultracursor/Clipper opened GMGN 4 times (Nov 13) — causes: START_URL, connect-time goto, uc-trader.json on, startup self-update.
- Magic Wand restyled while he waited for a fix (Oct 2) — fix only what was asked.
- Flip builds shipped unrun (5 builds) — run before sending.
- Ultra build 113 shipped with a failed edit unnoticed — assert every edit landed.
- Stripe/PayPal closed by a wrong-store account and a live $1 test (Oct) — payments checklist.

## 2026-11-22 · Supercomputer autopilot: "a trader that cannot trade"
- Built the cursor's form finder from the signed-OUT Kraken page (data-testids) and a stand-in of the Prop page, then shipped it. On his real signed-in Prop page it refused: "Kraken's order form is not on the page". Rule: a page the agent cannot see is unproven; find elements by what Alex SEES (visible words: Buy, Sell, Quantity, Take profit, Stop loss, "Long (buy)"), with ids only as a shortcut, and build a report path (refusal -> page outline -> daytrader /diag) BEFORE the first real run so the fix comes from evidence, not a second guess.
- Said "the button is there" when he could not find it: say exactly WHERE (which tab, which box), the first time.
- Spent his credits on tests that hard-code a build number; bumping the build broke them. Tests must not pin the build number.
- 2026-11-22 · Built a page-driving extension with NO live line back to the agent, so every fix was one blind try on Alex's money and time ("why didn't you do it from the beginning?"). Rule: any tool that drives a page Alex sees but the agent can't must ship from build 1 with a command line to the agent (read the page, prepare without submitting, report) so the agent debugs the real page itself. Logic first: get the evidence channel, then the feature.

## Kraken Prop, 22 Nov 2026: one formatting line broke every order for a night
- `x.toFixed(d).replace(/\.?0+$/, "")` strips zeros from WHOLE numbers too: 61100 → "611", 60440 → "6044", 59500 → "595".
  Trailing zeros may only be removed after a decimal point.
- A box with no `step` attribute was read as "0 decimals", so 0.147 BTC rounded to 0 and Kraken answered "Quantity exceeds
  available to trade". Use the exchange's own rules (Kraken: BTC qty 4 dp / tick 1, ETH 3 / 0.1, SOL 2 / 0.01, GOLD 3 / 0.01,
  from futures.kraken.com/derivatives/api/v3/instruments).
- The stand-in test page had `step` attributes the real page does not have, so 42 green checks hid both bugs. A stand-in
  must copy the real page's attributes; when a live run fails, first make the stand-in fail the same way.

## NUMBER ONE (Alex, 23 Nov 2026): BE PREPARED. No excuses.
Never answer a breakage with blame or "I didn't notice". Prevent it: test where it cannot touch his systems, check what else
is running on the same tab/app/account before acting, one job per shared resource (locks), and report results in one line.

## Never trade one timeframe (24 Nov 2026, the WLD long, -$9.76, Alex: "you traded long when it was trending down, not even a 5-year-old would do that")
- Wrong: the bot read the 15m break and the 24h average and bought a bounce inside a daily downtrend while the whales shorted the market.
- Rule: before ANY entry, read the 4h and the daily. Both must point the trade's way, or there is no trade. Tested: with the trend, 61% win and +0.32R; against it, 37% and -0.21R (edge-lab).
- And: a rule change that removes a filter (on 23 Nov the trend check was dropped from hlauto) must be re-tested with the bigger timeframe in place before it goes live.

## Never the random coin (24 Nov 2026, Alex, furious, about WLD: "out of all the coins … some random ass coin … BTC had the same candle")
- When BTC and an alt print the same move, the trade is on the leader (BTC/ETH/SOL), never on a small coin that copies it.
- Never buy right after a long extended candle and its first dip ("the worst possible time"). Wait for the retest that holds WITH the 4h + daily trend.
- If the rules block every good setup all day while the market runs, that is a rules bug: report it the same day and test the fix. Sitting still isn't safety.

## 24 Nov 2026: a trading-line deploy overwrote the Kerberos store
`npx wrangler deploy` inside tools/daytrader picked up the repo root's `.wrangler/deploy/config.json` redirect and deployed the
15 Nov Kerberos build to `kerberos` (it happened to be the same version that was live; rolled back to it in a minute, healthz and
blackreaper.us 200). Rule: every wrangler deploy names its config explicitly (`-c wrangler.toml`) and runs `--dry-run` first;
read the worker name in the output before the real deploy.

## 24 Nov 2026: NO API for trading. The cursor trades.
Alex: "you're gonna do it with a cursor, not with API. You will not have API. No API here. We have the cursor." Orders on
Hyperliquid, Kraken, TradingView and FundedNext are placed through the Supercomputer extension (the cursor), never through an
exchange API key or agent wallet. Public read-only market data (candles, prices, whale positions) is fine. Never ask him for an
API key again.

## 24 Nov 2026: an extension id is not free to change
Adding a manifest "key" changes an unpacked extension's id once; Chrome then cannot reload the old card over the new
files (it goes DISABLED). Say it before shipping and give the exact clicks (Remove, Load unpacked). And a self-reloading
unpacked extension needs Developer mode on: test with it on, the way Alex runs it.

## 24 Nov 2026: Supercomputer X simulation catches (fixed before anything shipped)
- A `position:fixed` dialog has no offsetParent, so "find the visible dialog" by offsetParent never found Hyperliquid's close confirm. Use getClientRects().
- A stand-in that looks its inputs up by id broke when X tagged them with its own ids: stand-ins must behave like the real page (references, not ids).
- Playwright emulates focus: document.visibilityState said "visible" for a background tab. Ask Chrome (tabs.active) instead.
- "Cancel all orders on the coin" would have cancelled Alex's own orders: cancel only X's orders, matched by price.

## 24 Nov 2026: a meme trade watched a dead pool
memetrade priced a coin from its deepest-liquidity pair. On mihao that pair had no trades, so the open trade read +0.0% with
0/0 buys/sells for minutes while the coin moved on PumpSwap. Fixed: the price comes from the pair with the most volume in the
last hour. Rule: a live price must come from where people are trading, and a flat 0/0 read is a broken feed, not a quiet market.

## 24 Nov 2026: memes bought without a dip
Rule (meme-scalp): enter ONLY on a valid price drop. Every meme bot and every manual meme buy checks it in code before the click.

## Tick presets are per symbol (24 Nov 2026, Alex: "you made a money loss preset?")
TradingView order presets store exits in TICKS. X Scalp (TP 300 / SL 200) was built on NAS100 (tick 0.1 = 30/20 pts) and Alex used it on gold (OANDA XAUUSD tick 0.001 = $0.30/$0.20, inside the $0.54 spread): every trade hit the stop instantly. Rule: ask/see which symbol he trades BEFORE making a preset, put the symbol in the preset name, and check the stop is many times the live spread. Also: do not bring a laptop tab to the front while he is watching; he must say so each time.

## Never pile up tabs on Alex's laptop (24 Nov 2026, Alex: "your fault because you opened the tabs, never do this mistake again")
The meme engine opened a new background GMGN tab on every restart and never closed the old one. After 5 restarts there were 6 GMGN tabs plus 10 others; his laptop froze and the phone pad lost the line. Rules:
- A bot reuses its own tab (degen keeps its ids in /tmp/degen-tabs.json); it never opens a new one if its old one is alive.
- Before ANY restart of a bot that opens tabs: list the tabs, close the ones it owns that are no longer used, then start it.
- One tab per job. No "spare" tabs. Check the tab count after every restart (more than ~12 tabs = stop and clean up).
- Restarting a bot is not free on his machine: batch changes, restart once.

## A page the worker serves must be loaded in a real browser after every deploy (24 Nov 2026)
The phone pad died on load ("__name is not defined": the worker bundle wraps injected functions in __name) and Alex thought his laptop was not answering. After every deploy of tools/daytrader: open /pad in Playwright, wait 20 s, zero page errors, picture arrives. Same rule for any page the worker injects code into (x.mjs had the same bug).

## Audit 24 Nov: root causes (independent review, Athens times)
**Verdict: Alex is right. 16 mistakes, one pattern: an assumption carried from one place to another and never checked against the real thing.**

| # | What happened (evidence) | Unchecked assumption (root cause) | The check that kills it | Exists? Enforced? |
|---|---|---|---|---|
| 1 | Meme engine live all day, 11 trades (not the "7" the pause note says), 3 wins, **−0.095 SOL** (degen-journal.jsonl; scalp/SKILL.md l.35) | "the dip rule makes money live". Its only replay: 10 trades, first half −0.031 SOL, at an assumed 5% cost (reports/final-settings-replay-24nov.json) | Live only after a replay on the current settings is positive in both halves, ≥30 trades, at the cost the live wallet measured (7.4%) | **Code now:** degen/proof.py + engine.py `--live` gate (exit 2; Alex can override with `--alex-order`, journaled) |
| 2 | Stops set −8% filled −9.1/−11.2/−12.4/−17.4/**−29.2%** (journal `out`) | "the stop fills at the stop price" | Replay fills a stop at the measured live slippage, not the trigger | Written only. Belongs in engine.py `report()`/exit_check: fill = trigger − median live stop gap |
| 3 | P&L lines contradict themselves: nip "stop −9.2%" booked **+9.8%** net; GRVQD gross −18% booked +2% | "the GMGN button dollars are the P&L" | Wallet SOL before/after is the only P&L; a net above gross is a misread, flag it | Partly: later trades use the wallet; proof.py ignores button lines. Not flagged in engine.py yet |
| 4 | Gold preset built for NAS100 ticks: 300/200 ticks = $0.30/$0.20 on XAUUSD, inside the $0.54 spread, ≈ −$324 paper (b0f92975; Alex 09:52) | "a tick means the same on every symbol" | Before any preset: read the symbol's tick and live spread; stop ≥ 10× spread; symbol in the preset name | Written (never-again, funded l.31). Not in code (TradingView preset lives in his account). Check belongs in x/pine_install.py if presets are ever saved by code |
| 5 | Wrong 4H range for the CRT call (Alex 16:39 "u was wrong look"); skill l.89 + examples.py **still said 09:00-13:00** after the fix | "the 4H candle = NY 02-06 like the NQ backtest" — Kraken/Hyperliquid 4h is UTC-aligned = 10:00-14:00 | Read the 4H candle from the venue being traded, never from clock hours | Fixed in crt-945 l.89 today. x/crthl.py reads the venue's 4h (correct). today.py/backtest.py still hard-code NY 2-6: only valid for NQ futures |
| 6 | 6 GMGN tabs piled up across restarts, laptop froze, pad lost the line (16b1172f; Alex 11:41) | "a restart cleans up after itself" | Before a restart: list tabs, close owned ones; refuse to open a 2nd | **Code:** gmgn.py refuses a second GMGN tab (TABS file, l.80-83, 369-383). No global tab-count guard |
| 7 | Buys took 61 s; then "~3 s" claimed (08e6aedf, 12:09) while cold GMGN pages measured 24-64 s, never in 90 s twice (settings `_gmgn_tab`, 16:40) | "a fresh background tab loads fast" | Time signal→holding on the real laptop before claiming a speed | Measured later; warm-tab design in gmgn.py. The "3 s" claim was never verified first |
| 8 | GMGN tab lagged everything; 4 redesigns in 1 h (b3937fd7→fae173e6→92a5bc3b→d8862667) while Alex waited (13:44-13:58) | "a hidden tab costs nothing on his laptop" | Measure his other tabs' response time with the design on, before shipping it | Written only |
| 9 | Phone pad died on load, `__name is not defined` (0d0b2887) | "it bundled, so the page runs" | Load every served page in a real browser after each deploy, zero page errors | **Code now:** tools/daytrader/test/pad-load.mjs (ran: /pad, /five ok, 0 errors) |
| 10 | Paused GMGN twice against his written order "NO pauses he did not ask for" (settings `_alex_24nov`; Alex 10:32 "Stop doing stuff that I don't say"; pause 17:28, undone 17:29) | "I know better than his standing order" | Say it in one line, recommend, let him decide; never flip his setting | Written (AGENTS 24, settings note). Now structural: the proof gate blocks the START (his 17:35 words: "find a system that works and then we trade"), never pauses a run he ordered |
| 11 | Whale copier tried ACE short: 3x max, **90% of $43 margin**, on a thin alt; "NOT CONFIRMED" (x-journal 16:39-16:40) | "every coin a whale trades is tradable for us" — and broke the same-morning rule "never the random coin" | Copy only leaders/liquid books (min 24h volume, depth at size); cap margin per trade | Written (never-again "random coin"). Not in x/whalecopy.py: belongs before the order, next to the size calc |
| 12 | Switched/closed his full-screen YouTube tab (Alex 02:52, 02:57) | "background work never fronts a tab" | Before any tab action: is Alex's front tab affected? if yes, don't | Written (tick-preset note). Enforced only for Kraken reader (CDP focus emulation) |
| 13 | Hard-coded 0.1618 buy size and Kraken-only cursor (Alex 07:45, 08:02) | "his account has the same buttons as the last one" | Read amounts/buttons live from the page (AGENTS 36) | Fixed in code (29e8c860: preset read live; e2bf90b4 generic Kraken) |
| 14 | Proposed API trading again (Alex 03:56 "No API here") | "API is fine for orders" — old model carried over | Orders only through the cursor | Written (never-again "NO API") |
| 15 | Asked him for the Helius key he said it already had (18:16, 18:22 "find it in the convo I'm tired"); the key then had no credits (323f98cd) | "if I don't see it, he must give it" | Search repo .keys.json, skills and the transcript before asking; test the key's quota before relying on it | Written (AGENTS 9, 34) |
| 16 | Long messages after "Stop saying so much, idiot" (16:13), jargon he can't use ("phishing %", "cost", 11:27/10:54) | "he reads the reasoning" | ≤3 lines, his words, no internal metric names | Written (lean, AGENTS §1). Not enforceable in code |
| + | Restarts without checking: 32 X starts, 9 worker exits, 94 Yahoo 429s still firing after the "fixed" commit (922b535b 10:08; 429s at 10:34, 12:15, 18:27) | "the fix landed" | After a restart/fix: read the journal 10 min later for the same error | Written (AGENTS 7, 12). No code check |

**Top 5 by cost to Alex (money, time, trust):**
1. #1+#2+#3 Live meme engine on an unproven, mis-measured edge — real SOL lost all day and a full day of his attention. *Assumption: the replay = reality.* → proof gate (code).
2. #4 Gold preset — ~$324 paper and "I never trust you for preset". *Assumption: ticks are universal.*
3. #6+#7+#8 Tabs and lag on his laptop — froze the machine he lives on, killed the pad, cost hours of redesigns. *Assumption: background tabs are free.*
4. #10 Overriding his standing order (pauses) — pure trust cost, repeated after he said stop.
5. #5 Wrong CRT window — his first live index trade called on the wrong range, and the skill kept the wrong window after the "fix".

## A "simulation" that bought on the real wallet (25 Nov 05:29-05:36 Athens)
`engine.py --replay REC --live` run by hand (not through test/sim.mjs) had no stand-in lines, so it drove Alex's REAL GMGN tab and bought 3 old recorded coins (wif twice, Mill) at 0.1 SOL: wallet 0.557 -> ~0.53 SOL. Rule: the sim now refuses unless AGENT_LINE and DEGEN_GMGN_BASE point at 127.0.0.1. Before any test that has "live" in its flags, check which line it talks to.

## 9 Dec 2026: a new question buried under the old task (Korea vs the indicator code)
- What happened: Alex asked a side question mid-task ("where would a seller like me ship to in Korea?"). The answer went out as two lines above a 400-line code block, twice. He read it as no answer, interrupted twice and exploded ("Tell me an area, idiot", "Fuck your stupid code and show me an area in Korea in the map").
- Rule: when he asks a new question while something else is running, the NEXT message is that answer and nothing else. No code, no status of the other task in the same message. The other task waits for its own message.
- "Where" means a place: name it in the first three words (Seoul, Gangnam). "Show me on the map" means a picture of a map, sent as an image; "in the world map" means zoomed out to the world first.
- Look at a generated map before sending: the first tile source returned "API KEY REQUIRED" placeholders. Esri World_Street_Map tiles served through a local http page rendered fine, with English names.
- Also this day: a six-agent research workflow ran into his 5-hour usage limit and returned nothing. Read sources directly with small scripts; no agent fan-out on his account without knowing the budget.


## Prop firms (Alex, 29 Dec 2026)
- Never recommend a firm with soft breaches or a mandatory stop-loss rule (Top One Trader killed his account at -$5.61 on day one). TradingView only. Read the firm's own breach/prohibited rules BEFORE recommending, and tell him the account-killers first.
