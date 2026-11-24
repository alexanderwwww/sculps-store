---
name: hlscalp
description: The API scalping engine for Hyperliquid (tools/supercomputer/hlscalp) and the one calculator for every account (Hyperliquid, Kraken Prop, FundedNext). What survived the 24-month after-fee test, how the live readers work, what Alex must do before it trades. Load before any scalp, any change to hlscalp, or any question about fees/size/net R per account.
---
# hlscalp (24 Nov 2026)

Why: trades went through the web UI with a Chrome extension (hltrade.py): seconds per order, touches the TV browser. hlscalp talks to
Hyperliquid's API with an **agent wallet** (trades, can never withdraw), reads prices from the websocket, and keeps the browser out of it.

## The one step before it can go live (Alex)
app.hyperliquid.xyz > More > API > Generate > Authorize API Wallet. Paste the private key it shows into
`tools/supercomputer/hlscalp/.keys.json` (`agent_private_key`, and its address in `agent_address`). Nothing else.
`engine.py --live` then still refuses unless: params.json exists (a rule survived), the key loads, Hyperliquid lists the agent as
approved, AND the rule's family is in `settings.json` hyperliquid.allowed_setups.

## What the test said (backtest.py, 24 months Binance 1m BTC/ETH/SOL Oct 2024 - Nov 2026; Kraken metals Jul-Nov 2026; NQ=F 60 days)
Maker (post-only) entries that fill only when price trades through them, maker TP, taker stop + 0.02% slip, Alex's windows from
schedule.py, 1h+4h trend, one trade at a time, every trade sized by calc at the real account. Variant chosen on the first 2/3 only.
| venue | market | best rule (per family) | n | win | net R | IS | OOS | verdict |
|---|---|---|---|---|---|---|---|---|
| Hyperliquid | BTC/ETH/SOL | **orb5_dir 5m 10R, 1h+4h trend** | 264 | 27% | +0.223 | +0.290 | +0.085 | survives (thin margin) |
| Hyperliquid | BTC/ETH/SOL | orb_retest 5m 3R | 279 | 43% | +0.052 | +0.078 | -0.002 | no |
| Hyperliquid | BTC/ETH/SOL | bnr (break+retest) 15m 1R | 347 | 44% | -0.056 | -0.072 | -0.024 | no |
| Hyperliquid | BTC/ETH/SOL | vwap_ema 15m / sweep 15m / vwap_limit / whale_fade | 294-2309 | 34-48% | -0.11 to -0.23 | all < 0 | all < 0 | no |
| Kraken | PF_XBT/ETH/SOL | orb5_dir 5m 10R, 1h+4h | 264 | 27% | +0.192 | +0.260 | +0.051 | survives (thin) |
| Kraken | PF_XAU/XAG | every family | 13-88 | | -0.19 to -0.55 | | | no |
| FundedNext | MNQ (NQ=F) | vwap_ema 5m 1.5R | 29 | 55% | +0.391 | +0.433 | +0.231 | thin: 60 days only |
- orb5_dir = Zarattini/Aziz opening range: the 5m candle from 16:30 Athens sets the side (green long, red short), stop at its other
  end, target 10R, else out at 18:30. With the 1h+4h trend only (without it: -0.067R). Only 11 of 264 reached 10R; most profit is
  time exits. BTC carries the OOS (+0.33R), ETH OOS -0.84R. **It is not a break + retest (reborn check 2), so it is NOT in
  allowed_setups.** Alex adds "orb5_dir" to settings.json if he wants it live; until then it runs dry/paper.
- Alex's break + retest on 5m/15m with maker entries does NOT survive on 24 months (-0.02 to -0.09R both halves).
- Whales (whales.py, 30 days of proven-wallet fills): the profitable short-term wallets enter 87% maker / exit 80% maker, a median
  0.29% on the cheap side of VWAP, 65% AGAINST the 1h+4h trend, hold ~12 min, 74% winners. Copying that (whale_fade) loses -0.09 to
  -0.18R at our fees: their edge is queue position and fee tier, not the signal.

## Files (tools/supercomputer/hlscalp)
- `settings.json` Alex's limits ONLY (5% risk, 3x notional, 5x lev, $4,850 death line, $150/trade, -$450/+$900 day, refusal
  thresholds, allowed_setups). Edit there, never in code.
- `readers.py` live reads before every trade: Hyperliquid (equity unified/perps, userFees, meta szDecimals/maxLeverage); Kraken
  (public instruments + feeschedules; equity from `/tmp/kraken-account.json` {equity, ts} because Kraken Prop has no public account
  API: something must write it); FundedNext (stub: `/tmp/fundednext-account.json`, missing = refuse). Stale > 120 s = refuse.
- `calc.py` size, $ risk, $ fees, net R; refuses on a missing/stale read, net R at target < 0.5, fees > 20% of target, under the
  venue minimum, death line, day stops. `python3 calc.py hyperliquid BTC long 87000 86700 87450`.
- `strats.py` the 7 rule families; `rules.py` shared signal/fill math; `backtest.py` the test; `whales.py` the wallet study.
- `engine.py` websocket feed, 7 checks in code, WHY to /tmp/hl-why-next.txt then `--delay` s (default 15), /tmp/hl-stop cancels and
  blocks entries, ALO entry + TP + SL in one normalTpsl action, fill and TP/SL read back from the exchange (re-placed once, else
  flatten + halt), maker TP beside it, journal `.claude/skills/trading-why/hlscalp-journal.jsonl`. Dry is the default and signs nothing.
- `broker.py` LiveBroker (official hyperliquid-python-sdk 0.24.0) / PaperBroker. Tests: `python3 -m unittest discover -s tools/supercomputer/hlscalp/test`.

## Not readable live yet
Kraken Prop balance (needs a writer for /tmp/kraken-account.json), FundedNext balance/drawdown/commission (platform not connected;
the MNQ commission used in the test is $1.90 round turn, the highest published third-party figure; FundedNext's page gives no number).
