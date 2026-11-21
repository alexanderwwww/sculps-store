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
- LIVE: https://supercomputer-office.gardenbuddystore.workers.dev (worker supercomputer-office; deploy: tools/amethystus/deploy, run build.sh then 'env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml').
- Since build 3 the WHALES desk and CHIEF read the online whale watcher (supercomputer-watcher.gardenbuddystore.workers.dev, see the supercomputer skill), so on-chain whales and wallet scores show online too.
- Alex: use big leverage (up to the market cap), risk $15 per trade via the stop.
- Competitor seen by Alex (2026-11-21): Vembit "AI Desk" (vembit.com/bots/desk), the same pixel-office idea; refs 63bf4d66/bd0d7ff2/b4906f7b. Its setup screen: market (FX, gold, silver, oil, NAS100, SPX500, crypto), timeframe 5m/15m/1h, risk per trade 0.1-5%, leverage 1-1000x, max open positions 1-6, daily loss limit that pauses the desk, stop at 1.5x ATR; side panel per worker (CHIEF writes the plan, SIZE sizes every trade, risk 1%), BALANCE. "We do better": real whales, real Kraken execution, Alex's hard limits. Add the same setup panel (market, timeframe, risk/trade, leverage, max positions, daily loss) to the office.
