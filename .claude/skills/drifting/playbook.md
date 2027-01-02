# The playbook: one strategy, four places (22 Nov 2026, Alex: "build strategy and trade on all")

## Read first, every time (2 minutes, no tokens wasted)
1. Side: the 7-day trend (down since early Nov: BTC −28% in 50 days) and where Ninja / Tier S sit (whale-playbook).
2. Levels: last swing highs above (resistance), last sweep lows below (support), the whale entries. Draw them; the
   size comes from the distance to the stop level (size = risk ÷ distance).
3. Only trade AT a level: short into resistance in a downtrend, long a sweep of support that snaps back (sweep-fvg),
   never in the middle of the range.
4. Exits are on the exchange the moment the order fills (TP and SL), read back from the position row.

## Per place
| Place | Money | Risk per trade | Size | When |
|---|---|---|---|---|
| Kraken Prop eval ($5,000) | real eval: dies at $4,850 total | $50-70 | ~$10-12K notional, stop past the level | only the best level of the day; armed orders fire at the level; confirmed from Positions |
| Hyperliquid (~$65) | real, his scalping mode | ~$10 | full margin, 40x | both sides, quick ~0.8% target, ~0.4% stop inside liquidation |
| TradingView paper | paper | ~$300-500 | 5-40% balance | training: every idea first, logged with its lesson |
| GMGN (0.5-1 SOL) | real, memes | part of 0.5 SOL | Instant Trade presets | chart play: momentum after a held dip, sell half at +30%, rest on the first sharp drop, hard exit under the bounce low; holders/dev checked first |

## Levels on 22 Nov 2026, 22:20 Athens (BTC ~60,700)
- Resistance 60,915-61,250 (Ninja's 500 BTC short at 60,914; the 19:00 drop started at 61,244).
- Support 60,450 (20:05 sweep low, Tier S #2 bought 205 BTC there), then 59,500, then 58,739 (12h low).
- Armed: Kraken short 0.2 BTC at 61,150, stop 61,450, target 60,450 (cancel if 60,300 comes first).
- Open: HL short 0.0422 @60,692 (TP 60,200 / SL 60,930); paper BTC/SOL/ETH/XRP/DOGE shorts.

## GMGN memes, Alex's rules (22 Nov 2026, 22:35 Athens): "I'll give you 1 SOL … progressive learning, risk-reward, so we don't lose it … trade mindfully … we're trying to scalp"
- Bankroll 1 SOL. Progressive: start with the smallest Instant preset (~0.05-0.1 SOL a trade), size up only after a
  green streak (3 wins → next step), step back after 2 losses. Never more than 0.25 SOL in one coin, never below 0.6 SOL
  total without telling Alex.
- Scalps only: buy a coin that is already moving with a dip that held; sell half at +20-30%, the rest on the first
  sharp red candle; hard exit at −15% or under the bounce low. No holding bags.
- Filters before a buy: not a copied ticker, top-10 holders < ~30%, dev not dumping, liquidity real, age > 15 min.
- Every trade logged in scalp-log.md (GMGN section) with the lesson.

## Alex 22 Nov 23:40: "Kraken is the most important … only good positions, don't risk a lot because we already risk with the size; when you move you must be sure … gather more whales and observe more … GMGN: scalp, make money slowly, it's online all the time so it's worth it."
- Kraken: the size is the risk, so the stop is tight and the setup is A+ (level + confirming candle + whale on the same side).
- Whales: keep adding wallets to the radar (Tier list, insiders) and logging habits in whale-playbook; the learner scores them.
- GMGN: small, steady scalps; the edge is being online all the time, not size.

## GMGN cost math (22 Nov 23:10, Alex: "you are a calculator, calculate the fees, go from coin to coin, small profits each time")
- Round trip cost on a meme ≈ GMGN fee ~1% in + ~1% out + token tax (MCAT 1%/1%) + priority/MEV fees ≈ 4-5% of the size.
- So a scalp only pays above ~+6%: target +10% (≈ +5% net), stop −8% (≈ −12% net). Sell 100% at the target, then move
  to the next coin that is moving; no bags, no averaging down.

## Alex's top signal (22 Nov 23:45): "when we see the top of BTC, we're gonna see a long red candle"
- The short only comes after a long red 5m candle at the high: body ≥ 2.5x the last hour's average (≥ $120 on BTC), close in
  its lower third, made within $40 of the 1h high. Stop above that candle's high; take profit in steps.

### Top-candle test (22 Nov 2026, Hyperliquid 5m history, fees in)
Long red 5m candle at the 1h high, short with the stop above the candle high:
BTC 13 trades −0.55R (1.5R target) / −0.31R (2.5R); ETH 16 trades −0.23R / −0.16R; SOL 13 trades −0.24R / −0.01R.
Verdict: not an edge on its own. Used only as the confirming candle inside a level + whale setup.
The learner cron now forward-tests it (and the sweep-long) on every new 5m candle of BTC/ETH/SOL, scored on /learn.
