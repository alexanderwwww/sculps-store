---
name: amethystus
description: amethystus — Alex's pixel-art AI trading office (GBA-era top-down style, original art) that trades his Kraken wallet through the Supercomputer cursor extension. Load when he says amethystus, the office, the mini office, or the AI desk.
---
# amethystus (Alex, 2026-11-21)
- Name given by Alex: "amethystus".
- Look: top-down pixel-art office in the style of GBA-era handheld RPGs ("Pokémon Fire Red style") with ORIGINAL characters and tiles, no copied Pokémon assets. Inspiration: an "AI desk" reel (refs/): desks with monitors, characters each with a job label, a CHIEF desk, a live chart on the wall, ticker strip, LIVE DESK status line.
- A whole mini office trades his Kraken wallet: each worker has a job (whales, news, chart/Fibonacci, risk, sizing, chief who decides). They read news and do all the work without being told twice.
- Page + extension coexist: the office page shows the workers live; the Supercomputer extension on Kraken moves the glass cursor and trades while they work. Pause -> Alex trades by hand. Resume -> the cursor moves autonomously again.
- Uses the whale engine (tools/supercomputer/engine) and the approved cursor/widget designs (tools/supercomputer/design-ref-*.png).

## Strategy from Alex's reel (The Quant Room, instagram.com/reel/DebmXl_oEAd, 2026-11-21): "first candle rule" / 5-min FVG break
1. At 9:30 New York (16:30 Athens; 15:30 Athens when the US is on summer time) take the FIRST 5-minute candle (9:30-9:35). Mark its high and low: the only levels for the day.
2. Drop to the 1-minute chart. Wait for price to break through the high or the low WITH a fair value gap (a gap between candle wicks: candle 1 high < candle 3 low for a break up, or candle 1 low > candle 3 high for a break down). A wick or a close beyond the level is not enough.
3. Wait for price to come back into that gap (retest), then an ENGULFING candle in the break direction. Enter on it.
4. Stop beyond the retest swing; target fixed 3:1 reward to risk.
- Claims ($100K a month) are marketing; the office backtests it on BTC/ETH/SOL/gold around the US open before trusting it. Alex: the office may trade this for him when he is not awake.
- Alex: "he is right… use it as a strategy all day, make better sense of it." Variants under test: every session open (Tokyo, London, New York), the first 5m candle of every hour, first 15m of each session. The one that wins out-of-sample after fees is the one the CHIEF uses.
- Alex: "You can do more trades like 2-3 per day. You are the office so it is up to you." The office decides how many trades; 2-3 a day is fine when the setups are there.
- Alex: "Risk too little; you know the limits that must not be touched on Kraken." Hard limits for his $5K Advanced eval: daily loss $150 (3%, measured from the balance at 00:30 UTC = 02:30 Athens), max drawdown $150 (3%, static from $5,000, so equity must never touch $4,850), fees 0.04% a side. The office keeps a buffer: max risk per trade $10-15 including fees, stops trading for the day at -$50, never opens a trade whose stop could push equity below $4,880.
- Alex: "You can go big sizes but with safety." Big position size is allowed (up to the market's leverage cap) as long as the stop keeps the loss inside the per-trade risk: size = risk / stop distance (tight stop -> big size, same $ risk).
- Alex, 2026-11-21: trade every day: BTC, SOL, ETH, GOLD, plus whatever is hot in the market (found live). The office is a real office with a brain: it reads news, uses all public data. GROK gets a desk in the office: he handles X (posts, calls, sentiment) and the news from X; the office reads the other news. Grok's seat is filled by paste until an xAI key exists.
- Alex, later the same day: "Pokémon Fire Red style office · Super computer". The office shows the title SUPERCOMPUTER (it is the Supercomputer's office; folder stays tools/amethystus).
- Alex approved the office look and sprite sheet he made in ChatGPT: refs/office-approved.png, refs/spritesheet-approved.png (purple/neon Greek-temple office, busts, torches, banners, 7 desks SCAN/VET/WHALES/SIZE/SOCIAL/RISK/GROK + CHIEF). Screens show REAL live charts.
- Backtest result (2026-11-21, 180 days 1m, BTC/ETH/SOL + PF_XAUUSD from Aug): every variant loses after fees out of sample (NY open -0.72R/trade, sessions -1.00R, hourly -1.09R, 15m sessions -0.42R) and is worse than random entries with the same bracket; 1m retest stops are ~0.1% so fees eat 0.3-1.6R a trade. CHIEF's `decide()` (tools/supercomputer/engine/src/strategy/firstCandle.js) returns stand-aside. Details: engine/STATUS.md.
- Opening range breakout (2026-11-21, 180 days 1m, same data and method as the first-candle test): 192 variants (NY 09:30 / London 08:00, range 5/15/30/60m, 5m close beyond, stop mid/far, target 1R/1.5R/2R/range, filter none/1h EMA20/prior day), chosen on the first half, confirmed once on the second. Pick: **london-60m-far-1.5R-priorDay** (London 08:00, first 60 min range, trade only the side of yesterday's UTC close vs open, stop at the other side of the range, 1.5R, flat 22:55 Athens, 1 trade/day/market) on **BTC, ETH, SOL** (gold lost in-sample, excluded). Out of sample +0.10R/trade on 114 trades (BTC +0.14R, ETH +0.24R, SOL +0.12R, gold -0.19R), win 50%, vs random same bracket -0.09R; at $15 risk = +3.4% of $5K, max DD 3.7%. WEAK: t=0.84 (not distinguishable from zero), 9 of the 10 best in-sample variants were flat or negative out of sample, its neighbours lose. Treat as a small-size candidate, not a proven edge. Sizing at $15 risk fees in: max notional $5.9K BTC / $5.3K ETH / $5.2K SOL, never over the leverage cap (BTC 10x, ETH 5x, SOL 2x, GOLD 5x of $5K). CHIEF: `decide()` in tools/supercomputer/engine/src/strategy/orb.js, choice in engine/proof/orb-choice.json, listed in engine/src/strategy/registry.js. Proof: engine/proof/orb-backtest.json.
- LIVE: https://supercomputer-office.gardenbuddystore.workers.dev (worker supercomputer-office; deploy: tools/amethystus/deploy, run build.sh then 'env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml').
- Since build 3 the WHALES desk and CHIEF read the online whale watcher (supercomputer-watcher.gardenbuddystore.workers.dev, see the supercomputer skill), so on-chain whales and wallet scores show online too.
- Alex: use big leverage (up to the market cap), risk $15 per trade via the stop.
- Competitor seen by Alex (2026-11-21): Vembit "AI Desk" (vembit.com/bots/desk), the same pixel-office idea; refs 63bf4d66/bd0d7ff2/b4906f7b. Its setup screen: market (FX, gold, silver, oil, NAS100, SPX500, crypto), timeframe 5m/15m/1h, risk per trade 0.1-5%, leverage 1-1000x, max open positions 1-6, daily loss limit that pauses the desk, stop at 1.5x ATR; side panel per worker (CHIEF writes the plan, SIZE sizes every trade, risk 1%), BALANCE. "We do better": real whales, real Kraken execution, Alex's hard limits. Add the same setup panel (market, timeframe, risk/trade, leverage, max positions, daily loss) to the office.

## Trading mode (Alex, 2026-11-22, Athens night)
- Goal: pass the Kraken Prop eval and get funded. Trading mode on, never stops; the office tab and Kraken tab stay open.
- Risk $25 per trade (fees in), size up to 80% of "Available to trade" (already leveraged), max 3 trades a day (Athens date), day stop -$75, floor $4,880, Kraken daily loss $150. All markets tradable (`trade: "all"`).
- Cursor (build 10): risk checks are NOTES, never refusals; it refuses only when badly positioned (wrong side/market/size, TP/SL not showing the meant prices, one position open). Agent line commands: ping, dump, page, prep, type, click, fill, on, trade.
- First live order from the agent line: Long BTC $492.40 at 60,080, stop 59,479, target 61,282 (1% test).
- Equity header button is still not read (note only); fix through the online map key `headerMoney` once its exact text is seen.

## Research verdict (2026-11-22, Athens morning) — read before adding any rule to the CHIEF
- The CHIEF's 5m/15m model has NO band with an edge after fees (model.json horizons 5 and 15: every band edge=false). So the office stands aside on every market; it has never traded on its own.
- Tested out of sample on 180 days of 1m data, 11 markets, fees in, vs random: copying smart Hyperliquid wallets, liquidity sweeps, fair value gaps, break of structure, funding extremes, open interest, Binance top traders, taker imbalance, large prints, NY opening-range retest 1:3. None beats random. Details: .claude/skills/trading-lab/smart-money-2026-11-22.md.
- Smart wallets rarely move together (15% of opens), and the first-half winners did not stay winners. One wallet kept winning (0x278d…989a) but gives 0.5 signals a day: watch, do not trade.
- "Insider" wallets (the 10 Oct 2025 Hyperliquid whale, the Mar 2025 reserve whale, WLFI, Trump, market makers): their famous trades are real, every other big move they made is noise (0 of 11 wallets with an edge; copying them -0.106R a trade). Watch-list only, never a trigger or a proven veto. Details: .claude/skills/trading-lab/insider-wallets-2026-11-22.md.
- Fees: stops tighter than about 1% pay 0.16-0.36R per trade in fees. Any future rule needs wide stops.
- Account room: ~$70-96 above the $4,850 limit. With no edge, the floor comes before +$250 about 77% of the time. Alex's order: only very sure trades. So nothing trades until a rule passes this test.

## Insider watch (live since 2026-11-22)
- https://daytrader.gardenbuddystore.workers.dev/insiders : every minute the daytrader cron reads the Hyperliquid insider wallets from the office's published proof/insider-wallets.json, plus any wallet the 24/7 watcher saw fill $1M+ that holds $25M+ ("new big wallet", with days since its last deposit). Events: funded again, position change of $5M+.
- The 10 Oct 2025 whale (0xb317) is empty since its ETH long ($222.7M) was liquidated on 31 Jan 2026. Alex: "he changed wallet", so the new-big scanner is how a new one gets caught.
- Information only, never an entry. Read it at every hourly check-in and tell Alex about any event in one line.
- Grok reading X needs an xAI key pasted into the daytrader page (Grok box). Not there yet.

## The BTC short plan (Alex, 2026-11-22, "let's do all together for real, then we long them when it is time")
- Thesis: Alex's read, the 2021-22 double top repeating on BTC (same -52% first leg; 3 candles then 6). Leg 2 started Oct 2026 (2 of 6 red monthly candles done) -> end ~March 2027, low $30Ks. Not a tested edge; his call.
- Kraken Prop $5K eval: armed order btc-short-62k on daytrader /office/orders: short 0.0173 BTC when BTC >= 62,000, stop 67,000, target 32,800 (+$505 passes the eval; stop costs ~$89 of the $96.72 room). Fires only while the office tab, the extension and a Kraken trade tab are open.
- Own money ($500, his broker): sell limit 62,000, isolated 10x, stop 67,000, take profit 32,800 (~ -$400 / +$2,350). Pyramid: second $500 at 10x when BTC breaks 55,000, its stop 61,000; then move the first stop to 62,000.
- Then: $100K Kraken Prop with the first payout, same trade at $3,000 risk.
- Later: the long at the bottom zone ($28-33K, spring 2027), armed the same way when Alex says it is time.

## v2: three rooms, Alex and Perla (Alex, 2026-11-22; build 4, not deployed yet)
- Alex's v2 art is the look (refs/v2, ChatGPT): Chrome Hearts gothic office (eagles, long-haired CHIEF), RADAR room, his purple house at Christmas, ALEX + PERLA sprites. `art/build-art-v2.py` cuts it all into `art/v2/` (rooms at 768x512).
- "Make it full screen": ALL THREE ROOMS AT ONCE, no switcher (Alex changed the switcher idea). Computer: OFFICE big left, RADAR over HOME right, radar board + home panel under the office. Phone: rooms stacked, page scrolls.
- ALEX is the CHIEF and goes everywhere (office desk, radar, home, door to door). PERLA stays at HOME only (Alex, build 5). The 7 workers stay at their desks (and still walk notes to the CHIEF's desk). Chief chair is empty while Alex is away. He smokes at his desk a few seconds every minute or two.
- Free will is a clock-seeded schedule (world.js), so every screen (Alex's, Perla's phone) shows the same thing. No kid, no dog.
- Buttons (Alex changed his mind twice; latest, build 5): KEEP them, SMALL, as one pixel row ON the HOME room, all visible at once on his screen and her phone: CUDDLE, FOOD (in-game courier, never a real order), NAP, SLEEP, KISS, MOVIE; Perla's link `?who=perla` adds MAKEUP, SKIN. A press while Alex is at work makes him walk home first; the other screen gets a toast + chime. Queue: daytrader `POST /house/action`, `GET /house/events?after=` (visual only, never touches trading).
- FOOD is part of their free will: now and then a courier brings a DIFFERENT meal each time (pizza, BBQ, charcuterie, movie snacks, donuts/brownies, hot chocolate/cookies, fries; from refs/v2/house-props-labeled.png), it lands on the coffee table, they eat on the couch, the portrait says "pizza night" etc. The kitchen island has food some of the time.
- RADAR screens = live data drawn in code, no whale icons: daytrader `/bigpositions` (top 100 Hyperliquid accounts by value, 20 read a minute, flows = $2M+ moves) + `/insiders`. The board under the office says it in words.
- Screenshots and what each room does: tools/amethystus/STATUS.md, shots/v2.
