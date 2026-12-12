---
name: hlscalp
description: The scalping research engine for Hyperliquid (no API orders: the cursor trades, via Supercomputer X) (tools/supercomputer/hlscalp) and the one calculator for every account (Hyperliquid, Kraken Prop, FundedNext). What survived the 24-month after-fee test, how the live readers work, what Alex must do before it trades. Load before any scalp, any change to hlscalp, or any question about fees/size/net R per account.
---
# hlscalp (24 Nov 2026)

Built 24 Nov as an API scalper; the same day Alex ruled the API out for orders. What stays: the rule families, the 24-month test,
calc.py (one calculator for every account), the live readers and the tests. Orders: the cursor, through Supercomputer X.

## No API (Alex, 24 Nov 2026: "No API here. We have the cursor.")
The agent wallet, the SDK signing and `.keys.json` are gone. `broker.CursorBroker` drives Alex's own app.hyperliquid.xyz page
through the cursor (tools/supercomputer/hltrade.py `HLPage`) and reads every result back from the public info API.
`engine.py` is research only (dry/paper); `--live` refuses and points to Supercomputer X (`x/run.py`), which owns real orders.
Limits now live in ONE file: `tools/supercomputer/x/settings.json` (readers.settings() flattens its "accounts").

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
- Limits: `tools/supercomputer/x/settings.json` (council 24 Nov: Hyperliquid 1.5% risk max 3x, Kraken $25/trade + $4,850 death line, MNQ $150/trade, -$450/+$900 day). Edit there, never in code.
- `readers.py` live reads before every trade: Hyperliquid (equity unified/perps, userFees, meta szDecimals/maxLeverage); Kraken
  (public instruments + feeschedules; equity from `/tmp/kraken-account.json` {equity, ts} because Kraken Prop has no public account
  API: something must write it); FundedNext (stub: `/tmp/fundednext-account.json`, missing = refuse). Stale > 120 s = refuse.
- `calc.py` size, $ risk, $ fees, net R; refuses on a missing/stale read, net R at target < 0.5, fees > 20% of target, under the
  venue minimum, death line, day stops. `python3 calc.py hyperliquid BTC long 87000 86700 87450`.
- `strats.py` the 7 rule families; `rules.py` shared signal/fill math; `backtest.py` the test; `whales.py` the wallet study.
- `engine.py` websocket feed, 7 checks in code, WHY to /tmp/hl-why-next.txt then `--delay` s (default 15), /tmp/hl-stop cancels and
  blocks entries, ALO entry + TP + SL in one normalTpsl action, fill and TP/SL read back from the exchange (re-placed once, else
  flatten + halt), maker TP beside it, journal `.claude/skills/trading-why/hlscalp-journal.jsonl`. Dry is the default and signs nothing.
- `broker.py` CursorBroker (the page, read back from the info API) / PaperBroker. Tests: `python3 -m unittest discover -s tools/supercomputer/hlscalp/test`.

## Not readable live yet
Kraken Prop balance (needs a writer for /tmp/kraken-account.json), FundedNext balance/drawdown/commission (platform not connected;
the MNQ commission used in the test is $1.90 round turn, the highest published third-party figure; FundedNext's page gives no number).

## The 24/7 leveraged dip scalp (Alex, 24 Nov 2026 10:40 Athens: "Apply the same rules on Hyperliquid ... You can scalp ... with leverage")
Test first (`hlscalp/dipscalp.py`, report `dipscalp-report.txt`): 24 months Binance 1m BTC/ETH/SOL, live HL fees (maker 0.015%,
taker 0.045%, +0.02% slip on stops), 24/7, the 60 s WHY wait modelled, gate re-checked on the price after it, post-only fill-through,
1h+4h trend, 5x / 1.5% / 3x notional through calc, -6% day floor. 12 variants (dip-ema / dip-pull x 1m / 5m x 1, 1.5, 2R).
**Every variant loses after fees.** Chosen on the first 2/3 only: dip-pull 5m 1R, IS -0.158R (n 6,614), OOS -0.203R (n 2,817),
45% win, ~12 trades a day; compounded it empties the account in each half even with the day floor. Alex had heard the 24-month
verdict and ordered it live anyway: it runs as `hl_scalp` in Supercomputer X (settings.json strategies.hl_scalp, live_override).
Signal = `strats.dip`, place-time checks = `strats.dip_gate` (late, through the stop, target >= 3x round trip): the same functions
in the test and on the live road.

## Footprint day-trader (27 Nov 2026): see the `daytrade` skill
PAPER Nasdaq scalps from xyz:XYZ100 public trade prints (footprint candles, 7 frozen systems), job "daytrade" in degen/up.sh,
status /tmp/daytrade-status.json. It sends no order (hl-stop untouched); its TradingView paper mirror is halted after a failed first test.
