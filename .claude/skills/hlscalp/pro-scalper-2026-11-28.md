# The pro scalper's playbook for Hyperliquid, and what a $39 bot can use (28 Nov 2026, Athens)

Written by the scalper on the 3-person team (edge analyst backtests, ops analyst maps the bot). Every number below was read live
from the Hyperliquid info API (read-only, 28 Nov 14:52 Athens) or computed from the cached Binance BTCUSDT 1m candles that the
hlscalp backtests use (`tools/supercomputer/hlscalp/data`, 1,128,960 bars, 1 Oct 2024 to 23 Nov 2026, 225,792 five-minute windows).
No order was placed. /tmp/hl-stop is present and untouched.

## 0. The account right now (read at 14:52 Athens, address in x/settings.json)
- Equity **$39.08** (unified USDC). Fee tier: **base**. `userCrossRate` (taker) **0.045%**, `userAddRate` (maker) **0.015%**. No
  referral discount, no staking discount, maker volume 0. 14-day volume is a few thousand dollars; VIP 1 starts at $5,000,000.
- **Open: BTC SHORT 0.01284 (~$760 notional) from 59,192, 20x cross, liquidation 61,465 (+3.8%). No open orders at all: no stop,
  no take-profit on the exchange.** That is 19.4x the account in notional, against reborn check 6 (max 3x) and check 7 (TP and SL on
  the order). Not touched by this study; the coordinator must tell Alex.
- Max leverage: BTC 40x, ETH 25x, SOL 20x. Maintenance margin = half the initial margin at max leverage: BTC 1.25%, ETH 2%, SOL 2.5%.
  So "40x on everything" exists only on BTC.

## 1. Where professional scalpers' edge actually comes from, and what $39 at base tier can use
| Edge source | How pros earn it | Usable by us? | Why (numbers) |
|---|---|---|---|
| **Maker rebate / fee tier** | Market makers post both sides and get paid to fill: HL's top maker tier is **-0.003%** (rebate) once they are >3% of exchange maker volume; VIP 4+ pays 0% maker, 0.028% taker. A 0.03% round trip for us is 0.00% to -0.006% for them. This is most of the "87% maker, 74% winners, 12-minute hold" whale edge in SKILL.md. | **No** | Rebate needs >0.5% of all HL maker volume (exchange did $4.2-7.0B a day this week). Our $39 at 40x is $1,560 a fill. We pay 0.015% maker / 0.045% taker forever. |
| **Queue position** | Being first at a price: you get filled on the bounce, not only when price runs through you. | **No** | A browser cursor posts in 1-2 s; MM bots re-quote in milliseconds. Our maker fills come mostly when price trades *through* us (adverse selection: the maker-at-retest variant filled 15% and those fills lost -0.20R, edge-lab §3). |
| **Order-book imbalance** | Lean on the side with 3-5x more size in the top levels for a few ticks. | **No** | It predicts the next 1-30 s and a few bp. Our round trip is 3-9 bp before slippage; the cursor's latency eats the horizon. |
| **Liquidation cascades** | Provide liquidity into forced selling, or ride the first leg. | **No** | Tested: fade -0.36R (HL 17 days, n 974) and -0.20R (Binance 180 days, n 14,388); follow rejected in the learn loop. |
| **Funding** | Carry: long spot / short perp when funding is rich. | **Yes, as parking only** | Rule D proven (+1.26% of notional a trade) but ~4-6% a year at 1x: $2 a year on $39. Today funding is 0.00125%/h BTC: nothing to harvest. |
| **Session opens** | The 16:30 Athens New York open and the 15:30 US data carry the volume and the range. | **Yes** | 15:00-19:00 + 22:00-01:00 Athens weekdays: 47.5% of 5m windows touch 0.158% vs 18.7% in 06:00-09:00 and 13.9% on weekends (table §2). The only intraday edge positive after costs in three tests (edge-lab A, F, orb5_dir). |
| **Levels** (prior day high/low, opening range, round numbers) | Clear invalidation point = a stop that is structural, not arbitrary. | **Yes, as the stop** | Levels give the stop; they do not give the edge alone (sweeps alone -0.11R). |
| **Trend alignment** | Scalp only in the direction of the higher timeframe. | **Yes** | With 4h+daily: 61% win, +0.32R; against: 37%, -0.21R (mtf_trend.py). With 1h+4h, orb5_dir +0.22R; without it -0.067R. |

What is left for a $39 base-tier account: **time of day + trend + a structural stop wide enough that the 0.03-0.09% fee is small
against it**. Not speed, not rebates, not the book.

## 2. The exact math of "$1 every 5 minutes" at $39 equity
$1 per 5 min = $12/hour = **$288 a day = 7.4x the account every day**. Compounded (x8.4 a day) for 7 days, $39 would become ~$116
million. No fund on earth does 1% a day for long; the request is 740% a day.

| | 20x | 40x (BTC only) |
|---|---|---|
| Notional at $39.08 | **$782** | **$1,563** |
| Round trip, taker in + taker out (0.09%) | $0.70 | $1.41 |
| Round trip, maker in + maker out (0.03%) | $0.23 | $0.47 |
| Maker in + taker stop + 0.02% slip (0.08%) | $0.63 | $1.25 |
| BTC move to NET +$1, taker both sides | **0.218%** | **0.154%** |
| BTC move to NET +$1, maker both sides | **0.158%** | **0.094%** |
| Distance to liquidation (whole account as margin) | **3.75%** (BTC ~ +/-2,220 at 59,190) | **1.25%** (BTC ~ +/-740) |
| Fees as % of equity per round trip, taker | 1.8% | 3.6% |

How often BTC actually moves that much in a 5-minute window (225,792 windows, 2 years):
| Needed move | all hours: close-to-close | touches it either way | long: target first / stop first (stop = same distance) | busy hours Mon-Fri: touches either way | busy: target first / stop first | 06-09 dead: touches | weekend: touches |
|---|---|---|---|---|---|---|---|
| 0.094% (40x maker) | 32.4% | 55.2% | 27.0% / 28.2% | 74.4% | 35.7% / 38.7% | 43.5% | 33.1% |
| 0.154% (40x taker) | 16.3% | 30.2% | 14.9% / 15.3% | 48.9% | 24.0% / 24.9% | 19.6% | 14.7% |
| 0.158% (20x maker) | 15.6% | 29.0% | 14.3% / 14.7% | 47.5% | 23.4% / 24.2% | 18.7% | 13.9% |
| 0.218% (20x taker) | 8.5% | 16.7% | 8.3% / 8.4% | 30.7% | 15.1% / 15.6% | 9.1% | 7.1% |
| 0.300% | 4.2% | 8.5% | 4.2% / 4.3% | 17.3% | 8.5% / 8.9% | 4.1% | 3.4% |
Median 5m move close-to-close 0.058%, p75 0.116%, p90 0.201%. Median 5m high-low range 0.132%.

Read it:
- The move to net $1 happens in a minority of windows, and **the direction is a coin flip**: target-first and stop-first are equal in
  every row (the stop-first side is slightly bigger: fees and the same-bar rule).
- With a symmetric bracket the payoff is not symmetric because fees are paid both ways. 40x, maker entry + maker TP, taker stop:
  win = +$1.00, loss = -$1.47 move - $1.25 fees = **-$2.72**. Break-even win rate **73%**. Observed in the best hours: 35.7 / (35.7 +
  38.7) = **48%**. Expected value **-$0.93 per trade**. Taker both sides at 40x: loss -$3.81, break-even **79%**, EV **-$1.45 a trade**.
- 10 such trades = -$9 to -$15 = **-24% to -37% of the account**. Fifteen consecutive coin-flip losers at 40x empty it.
- Liquidation at 40x is 1.25% away. BTC moved 1.25% from the open inside 1 hour in 5.9% of hours, inside 4 hours 26.5%, inside a day
  82%. A 40x position that is "held until it comes back" is liquidated about once a day. At 20x, 3.75% away: inside a day 21%.
- The 24-month dipscalp test already ran the honest version of this request (24/7, 1m/5m, 1-2R, trend, maker in, live HL fees):
  **all 12 variants lose, best -0.158R IS / -0.203R OOS, and compounded it empties the account in each half.**

**Verdict: "$1 per 5 minutes" is not easy, it is impossible at $39 on base fees; the edge is negative before leverage and leverage
only makes it lose faster.** $1 a DAY (2.6%) is an aggressive but real target for a good day, not a floor.

## 3. Sizing, leverage, daily stop, cooldown, when not to trade (what a pro does with a small account)
- **Risk per trade, not leverage, is the dial.** Pros risk 0.5-1% of the account per stop; aggressive small accounts 2%. Reborn caps
  real money at 5%; for an always-on scalper use **1.5% = $0.59 per stop** (council and SKILL.md: Kelly for orb5 ~2.3%, half-Kelly
  1.2%). Notional = risk $ / stop %. Leverage is just the result.
  - Example: stop 0.40% on BTC -> notional $0.59 / 0.004 = $147 = **3.8x**. Stop 0.25% -> $236 = 6x (over reborn's 5x / 3x-notional
    cap, so the stop must be >= 0.5% to stay at 3x: $117 notional). Leverage on the order is set to 10x isolated so margin is ~$12 and
    a liquidation is 8.75% away, far behind the stop.
- **Never cross margin on the whole account** for a scalp (today's open short is cross at 20x: one move of 3.8% takes all $39).
  Isolated, margin = notional / 10.
- **Fee gate on every trade:** round-trip fees <= 10% of the target. At maker in + maker out (0.03%), target >= 0.30%; with a taker
  stop the loss side is stop + 0.08%. In practice: **stop >= 0.30%, target >= 0.60%, both measured from the entry price.**
- **Daily loss stop: -3R = -4.5% = -$1.76.** Hit it -> flat, no entries until the next 16:30 Athens session.
- **Cooldown after a stop: 30 minutes and the next 5m candle must close; after 2 stops in a row, done for the session.** No
  re-entry in the same direction at the same level after a stop (that is the revenge trade). Daily win cap +6R: stop and keep it.
- **Compounding:** size from current equity re-read before every trade (readers.py already does this). Step size up only at the
  start of a day, never inside one. Never add to a loser. Withdraw nothing, add nothing mid-day.
- **When a pro does not trade:** 01:00-15:00 Athens (06:00-09:00 is the dead zone: 18.7% of windows even reach a 0.158% move);
  weekends (13.9%); the first 5 minutes after 15:30 US data; funding minute (HL funds every hour on the hour: no entry 1 min either
  side); when the 1h and 4h disagree; after the daily stop; when the spread on BTC is > 2 ticks or the bot cannot read its own
  position back; when a position is already open (one at a time, all three coins combined).

## 4. The recommended setup: three rules, written to be backtested (edge analyst's numbers are the judge)
Common to all three (the edge analyst must model exactly this):
- Markets BTC, ETH, SOL perps on Hyperliquid. Prices from Binance 1m as the test proxy (as hlscalp). One position at a time across all.
- Costs: entry post-only (ALO) at the stated price, **fills only if a later 1m bar trades through it by >= 1 tick** (no touch fills);
  TP a resting ALO limit, 0.015%; stop a taker trigger, 0.045% + 0.02% slippage; same-1m-bar stop and target = stop.
- Trend = 1h AND 4h close on the trade's side of their 20-bar SMA, read on the last CLOSED bars. Busy = entry time in 16:30-18:30
  or 22:00-00:59 Athens, Mon-Fri, Europe/Athens via zoneinfo (not a fixed offset).
- Size 1.5% of equity at the stop, capped at 3x notional; isolated 10x. Day stop -3R, 30-min cooldown, 2 stops = session over.
- Fee gate: skip if stop < 0.30% or target < 0.60% from entry. Pass = net positive in BOTH the first 2/3 and the last 1/3 with
  >= 40 trades each half, on BTC alone and on all three.

**Rule S1 "orb-maker" (the survivor, made cheaper).** Timeframe 5m. The 5m candle 16:30-16:35 Athens. Green -> long only, red -> short
only, body < 0.05% -> no trade. Trend must agree. Entry: ALO limit at the candle's 50% level (midpoint of high and low), live from
16:35 to 17:30; unfilled -> no trade. Stop: the candle's far extreme (low for long) - 0.02%; if that is < 0.30% from entry, stop =
entry -/+ 0.30%. Target: 3R as ALO. Time exit: 18:30 Athens at market (taker). Second session: the same rule on the 22:00-22:05
candle, entry window to 22:55, time exit 00:55. Compare against orb5_dir as published (market entry at 16:35, 10R, +0.223R n 264):
S1 replaces only the entry price and the target, so the delta is the maker effect.

**Rule S2 "trend pullback, maker".** Timeframe 5m, busy hours only, trend agrees AND the daily close is on the same side of its 20-day
SMA (reborn check 1 + the daily core). Setup: in the last 12 closed 5m bars price made a new 1h high (long; mirror for short) and then
closed at least 0.25% below that high. Entry: ALO limit at EMA20(5m) of the last closed bar, re-posted at the new EMA20 on each 5m
close, cancelled after 3 bars or if price prints a new 1h high first. Stop: the lowest low of the last 12 bars - 0.05%, floor 0.30%,
cap 1.0% (wider -> skip). Target: the 1h high just made (the level) if >= 2R, else 2R; ALO. Time exit 90 min. Max 2 entries per coin
per session.

**Rule S3 "Asia range break-retest at the open".** Timeframe 5m. Range = high/low of 03:00-15:00 Athens (12 h, 144 x 5m), width 0.6-3.0%.
Between 16:30 and 18:30 a 5m bar closes beyond the range edge in the trend's direction (no counter-trend side). Retest: within the next
6 bars a bar's low (long) comes within 0.05% of the edge and the bar closes back beyond it. Entry: ALO at the edge price, live 2 bars.
Stop: back inside the range by 0.35% of price (i.e. edge - 0.35%), or the retest bar's low - 0.02% if that is farther (cap 1.0%).
Target 2R, ALO; time exit 18:30. First break of the day only (btc-whales: 54% of first pokes are fake, so the retest is required).

What the bot can do of this: everything in §3 and §4 is mechanical and lives on 1-5 minute closes, so the cursor's 1-2 s latency
does not matter. What it cannot do: queue priority, rebates, book-imbalance or cascade scalps (§1). If none of S1-S3 passes the
edge analyst's test, the honest live setup is S1-as-published (orb5_dir) on BTC only at 1.5% risk, and no "always-on" scalper.
