---
name: btc-whales
description: Everything measured about how Bitcoin trades (6 years of 5m/15m candles: when people trade, when the day's high and low form, what big candles and volume spikes do next) and about the whales (Hyperliquid named whales and the leaderboard's biggest winners, their BTC flow around the big dips and lifts of the last 6 months, who holds what now). Load before any BTC call, whale read, or "when do people trade".
---
# Bitcoin and its whales — measured, not guessed (Alex, 23 Nov 2026: "run a calculation and see when people actually trade
# Bitcoin, pattern and volume on 5 and 15 minute candles over 6 years … learn everything about Bitcoin and whales … dig deeper
# on whales and current whales, their trades on the big dips and lifts the past 6 months")

Scripts (rerun any time, live data): `hours6y.py` (Binance BTCUSDT 5m, Nov 2020 – Oct 2026, 630,725 candles) and
`whales6m.py` (Hyperliquid fills, leaderboard, positions).

## When people actually trade BTC (Athens time, 6 years)
| Athens | volume share | avg 5m range | what happens |
|---|---|---|---|
| **15:00–19:00** | **29% of all volume in 4 hours** (17:00 alone 6.8%) | 0.24–0.30% | US data 15:30, US open 16:30. The day's high or low is made here ~21% of days |
| 22:00–00:59 | 11% | 0.22–0.24% | US close / Asia open: ~27% of the day's highs and lows land 22:00–00:59 (part of that is the midnight day line) |
| 03:00 | 4.0% | 0.23% | Asia session bump |
| **06:00–09:00** | ~3.1% per hour, quietest | 0.17% | dead zone: moves too small for fees |
- Weekdays 16% of weekly volume each, **Saturday and Sunday 9.6% each** (40% less): weekend breakouts are thin.
- No hour has a direction bias worth trading (every hour's average return is within ±0.04%).
- **Big 15m candles (top 2%, body ≥ 0.92%) reverse a little more than they continue: 53% vs 47%**, avg −0.06% the next hour.
  Chasing a big candle is wrong more often than right.
- **5m volume spikes (5× the 24h average) do not follow through:** 47% continue, avg −0.01%. A spike is a fight, not a signal.

## Whales (Hyperliquid, last 6 months)
Limit of the data: Hyperliquid's fill history only goes back about 10,000 fills per wallet, so for very active wallets (Ninja)
the record covers recent weeks, not 6 months. Everything below is what the API returned, nothing filled in.
- 19 big moves in 6 months (day ±4% or 4h ±3%). BTC went from ~77K to ~61K.
- **Ninja was positioned on the wrong side before big moves 4 of 5 times** (net buying $17–163M into the Nov drops, e.g. +$163M
  in the 24h before the −4.9% day on 20 Nov). Ninja is a scalper who gets run over on the big moves; do not copy his side into a big move.
- **The leaderboard's big winners are SHORT now (23 Nov 2026, 02:40 Athens):**
  - LB "181M" `0x7fdafde5…` SHORT 877 BTC ($53.6M) from 62,693, +$1.35M
  - LB "101M" `0x45d26f28…` SHORT 436 BTC ($26.7M) from **77,001** (shorted the top), +$6.9M
  - Tier S #2 `0xecb63caa…` SHORT 168 BTC ($10.3M) from 61,299
  - Tier A #10 `0xfc667adb…` SHORT 306 BTC ($18.7M) from 59,163, −$0.6M
  - only LB "71M" `0x8af700ba…` is LONG 204 BTC ($12.5M) from 64,777, −$0.7M
- So the whale side right now is **short**, and the wallet that called the 77K top is still holding.

## How this is used
1. Real trades only inside 15:00–19:00 Athens (or the 22:00–01:00 turn) where the moves pay for the fees.
2. Never chase a big 15m candle or a volume spike; wait for the retest.
3. Whale side = the big winners' open positions (LB 181M, LB 101M, Tier S #2), not Ninja's latest burst.
4. Rerun whales6m.py before a call; positions change.

## Consolidations and breakouts (ranges6y.py, 6 years)
994 times BTC sat 12 hours inside a 1.5% range:
- It broke up 53% and down 47% of the time; the break went with the 7-day trend only 51%. With the 7-day trend down 5%+, down 55%.
- **54% of first breaks were fake:** back inside the range 12 hours later.
- Real breaks ran a median **2.2%** in the next 24h (top quarter 2.2%+ for all breaks).
- Rule: in a range, never trade the first poke out. Trade the break that **holds a retest** of the range edge, with the whales'
  side, and aim for about 2%. That is the clear call. (Alex, 23 Nov: "now it's not time for us to enter and force a trade.")

## Meme whales and insiders (23 Nov 2026)
GMGN's Smart / KOL / Monitor lists do not render in a background tab (0 rows read). The per-coin numbers DO (Insiders,
Snipers, Dev, Top 10, Phishing on the token page) and memetrade.py checks them. Wallet-level meme whale tracking and X
narrative need the GMGN tab in front or Grok (Alex: "we need Grok for that").

## Alex's break-and-retest rule tested (retest6y.py, 6 years BTC 15m, 3,628 setups)
- Mechanical version (12h range ≤ 3%, 15m close out, retest within 6h holds): before fees **+0.02R**, i.e. a coin flip with a
  tiny edge. With taker fees (0.12% round trip) and a tight stop: −0.30R. The fee is the killer when the stop is tight.
- Stop on the far side of the range (wide) + **limit orders (maker 0.04% round trip)**: −0.02R; in the **15:00–19:00 Athens
  window +0.006R, 58% wins**. Breakeven, not a profit machine by itself.
- So the rule is the entry FORM (it keeps every trade at a clear level with a clear stop), and the edge has to come from the
  other checks on top: whale side, the price machine, the busy window. Use limit orders, not market, wherever possible.
- paperloop.py trades exactly this on paper (break-retest + machine agreeing) and grades every call into
  `.claude/skills/drifting/paper-calls.json` before anything goes to Kraken.

## Whale tiers by long-term proof (tiers.py, rerun before a call; snapshot 23 Nov 2026 ~03:15 Athens)
413 Hyperliquid whales ($1M+ accounts) made money all-time AND this month AND this week. Tier S = $50M+ all-time profit,
A = $10M+, B = $2M+. The top 20 (tiers.json) on BTC right now: **SHORT $247M vs LONG $16.5M** (15 to 1). ETH also heavily short.
Copy candidate if it keeps proving itself: **Tier S #2 `0xecb63caa…`** ($232M all-time, +$27M month, +$5.6M week, $85M account,
short BTC/ETH/SOL/HYPE now) — the one already flagged as the wallet that sells tops. Copy only on Hyperliquid, after its
forward record holds; on Kraken Prop whales give the side only.

## Who is copyable (proven.py, research worker, 23 Nov 2026 ~05:40 Athens; proven.json)
- **14 of the 19 top wallets are market makers / HFT (4,000–180,000 fills a day): NOT copyable.** Their "position" is quoting
  inventory. That includes Tier S #2 `0xecb63caa…`, which we had been copying. Its "shorts" were market-making stock.
- Directional, copyable: `0x15a4f009…` (A: 1 losing month in 10, 61% wins over 46 trades, ~28 h hold; ETH short $52M from
  2,002), `0x8e096995…` (S: $61M all-time, swing, BTC short 294 BTC from 64,360), `0x418aa6bf…` (A, borderline: 99.6% maker
  fills but 373 h holds), `0x807a2e2e…`, `0x45d26f28…` (S, $100M but a $39M drawdown), `0x6859da14…` (holds for weeks).
- No wallet is smooth: positive weeks 48–66%, losing months 30–45%. Copy the side and the patience, never blindly.
- whalecopy.py now follows `0x15a4f009` + `0x8e096995` (out of a coin when they disagree).

## Weekend test (18 Dec 2026, Bitstamp 1h since Aug 2011, 798 weekends; script tools/supercomputer/edgetests/btc/weekend.py)
Window = CME closed: Friday 17:00 NY (00:00 Athens Sat) to Sunday 18:00 NY (01:00 Athens Mon).
- 2024-2026: ends UP 59%, but average only +0.06%; median end move 0.9%, median biggest swing inside 1.9%; a 3%+ weekend only 13% of the time (7 up / 13 down); 5%+ only 5%.
- 2026: 50 weekends, 60% up, 7 big ones of which 6 DOWN (30 Jan -8.3%, 13 Nov -4.6% (low -9.3%), 4 Dec -4.6% (low -15%), 23 Jan, 20 Mar, 17 Apr). Big down weekends came in weeks already falling hard.
- Week direction does not predict the weekend (2024-26: 47% follow).
- Monday after a 3%+ DOWN weekend bounces more often than not (continues only 39%, 2018+).
- Older years (2013-2021) moved 2x more (median swing 4-6%).

## Kraken Advanced 5K evaluation test (19 Dec 2026; Bitstamp 5m 2025-2026; code tools/supercomputer/edgetests/btc/kraken5k)
Rules simulated: pass +$450, fail -$150 static, fee 0.04%/side, BTC 10x cap, max 2 trades/day, stop after 2 losses/day; back-to-back evals.
Tested 6 families x stops x exits x risk (492 versions), tuned on 2025, checked on 2026. Winner = BOTH opening ranges:
- London range = 10:00-11:00 Athens (03:00-04:00 NY); trade its break until 15:00 Athens.
- New York range = 16:30-17:30 Athens (09:30-10:30 NY); trade its break until 19:00 Athens.
- Only in the 4h trend's direction (4h EMA20 above EMA50 and price above EMA20 for longs; mirror for shorts).
- Enter on a 5m close outside the range; stop = other side of the range; take profit = 3x the risk; risk $50/trade.
Result: 2025 6 of 17 evals passed (35%), +$936; 2026 10 of 22 (45%), +$2,760, win 41%, median 18 days to pass; Oct-Dec 2026 3 of 3, +$1,420.
Losers: Asia-session break (0% in 2026), weekly-range break (22%), previous-day high/low break (25% in 2025).

## Asia vs US session on BTC (19 Dec 2026, tools/supercomputer/edgetests/btc/asia_flip.py, Bitstamp 5m)
US session = 16:30-23:00 Athens, Asia = 01:00-10:00 Athens, weekdays. 2026: Asia ends against the US move 47% (coin flip). BTC DOWN in US -> Asia keeps falling 60% (push $538 vs pullback $366). BTC UP in US -> small fade 53-55%, typical pullback $484. Every night swings ~$400-500 both ways. Deepest counter-move hour (Sep-Dec 2026): 01:00-02:00 (19%) or 09:00-10:00 (21%).

## BTC system search, 26 Dec 2026 (Alex: "trade BTC and find a system"). Bitstamp 5m Jan 2025 -> 26 Dec 2026, $100 risk per trade, 0.10% round-trip cost, pick on 2025, judge on 2026. Scripts tools/reader/study/btc/.
- 324 intraday versions (Asia-range breakout at London/NY, Asia sweep-fade, 15m Donchian, EMA pullback): NONE positive in both years; most lose $1-4K per year. Costs eat intraday BTC.
- Only survivor family: 4h Donchian breakout with ATR trailing stop. Best: 4h, 12-bar break, 3 ATR trail, SHORT only: 2025 n45 +$325, 2026 n50 +$623; all 95 trades +$948, win 37%, avg win $110 / loss $49, worst drawdown -$718. Both directions: +$555, dd -$992. It works because BTC fell 93k -> 46k (short-only = bear-market system; stop using it in an uptrend).
- 26 Dec 10:00 Athens: short system flat; both-sides version is LONG from 50,316 (25 Dec 14:00), trailing stop 47,780.
- LIQUIDITY ONLY (Alex: "just trade liquidity on Bitcoin"), liquidity = untouched swing highs/lows. Fading the level (limit sell at highs / buy at lows, or sweep-and-reclaim): 0 of 162 positive, win 10-34%: BTC runs THROUGH liquidity, it does not bounce.
- Liquidity as the TARGET works on 4h, swings of 10 candles each side: MAGNET (nearest pool less than half as far as the opposite one -> go toward it, stop 2 ATR, target = the pool, reward >= risk): 2025 n69 52% +$940 dd -$624, 2026 n58 45% +$777 dd -$870. RUN (4h close through a pool -> go with it to the next pool, stop 1 ATR back inside): 2025 +$586, 2026 +$1,692. Intraday (15m/1h) magnet fails in 2026.
- 26 Dec 10:00 Athens: price 49,063; liquidity above 51,086 (9 Dec), 61,428, 62,125; below 44,426 (21 Dec), 42,456, 40,782. Magnet says LONG to 51,086, stop ~47,370 (2 ATR).
