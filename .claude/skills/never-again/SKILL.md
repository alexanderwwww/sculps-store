---
name: never-again
description: Every sloppy mistake made on Alex's work, and the rule that stops each one. LOAD BEFORE building, shipping, sending a zip, answering about a running app, or touching money/checkout. Trigger on any build, app, zip, deploy, "it's fixed", or when Alex is angry.
---
# Never again (Alex, 2026-11-13: "Save all this bullshit you have done since the day you met me. Make a skill not to do them again.")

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
