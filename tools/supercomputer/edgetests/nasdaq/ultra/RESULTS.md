# Nasdaq (MNQ) results: monthly Fibonacci edges and 4 other families

**Result: no system passed verification. None of them goes on a money account, at any size.**
Every candidate made money in-sample (Jul 2025 to Jun 2026) and failed the out-of-sample test (the last 6 months, Jun to Dec 2026). The closest one is Alex's own idea, the monthly Fibonacci edges with a tight stop (`fibx_final.py`). It is the only one that stayed positive out of sample on every wallet at normal costs. It still fails because that profit comes from its best 3 trades. Without them, every wallet loses.

All runs used: `BARS_FILE=.../c_nq.json PT=2 SIDE_COST=1.0 python3 -I`. The four final files were re-run on 13 Dec 2026 and printed exactly the numbers below: fibx, tsw and sd are byte-identical to their saved outputs, and ny_orb matches line for line. Look-ahead check: True on every file.

## Per account: best system, and why it is not tradeable

"Stressed" means double costs ($2 per contract per side) plus 1 point of slippage on every stop. "No best 3" means a full re-run with the best 3 out-of-sample trades removed.

| Account | Nearest system | In-sample $/wk | Win % | Worst day | Burns | OOS last 6 months | OOS stressed | OOS no best 3 | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 50K, room $2,000, daily flat | fibx_final, risk 20%, max 40 | +$303 (+$14,952) | 55% | -$379 IS / -$808 OOS | 0 | +$1,111 (+$43/wk, 30 trades, 50% win) | +$985 | **-$1,343** | FAIL |
| 100K, room $3,500, daily flat | fibx_final, risk 20%, max 60 | +$537 (+$26,519) | 56% | -$643 IS / -$808 OOS | 0 | +$206 (+$8/wk, 31 trades, 52% win) | +$171 | **-$2,504** | FAIL |
| 150K, room $5,000, daily flat | fibx_final, risk 15%, max 100 | +$562 (+$27,795) | 56% | -$733 IS / -$808 OOS | 0 | +$422 (+$16/wk, 32 trades, 53% win) | **-$241** | **-$2,579** | FAIL |
| DayTraders 150K, room $6,000 | fibx_final, daily-flat version, risk 15%, max 240 | +$756 (+$37,388) | 56% | -$881 IS / -$880 OOS | 0 | +$833 (+$32/wk, 32 trades, 53% win) | +$598 | **-$3,501** | FAIL |
| Fixed 1 MNQ (edge per contract) | fibx_final | +$226 (+$11,195) | 56% | -$363 IS / -$808 OOS | 0 | +$2,266 (+$87/wk); t-stat +0.97 | +$2,168 | **-$790** | FAIL |

DayTraders overnight: every overnight version lost out of sample or burned.
- fibx overnight: IS +$849/wk, but OOS -$1,651 and worst day -$2,142.
- Trend/swing overnight: OOS -$634.
- Mon/Wed night (overnight version): 1 burn in-sample.

The $6,000 account gets nothing better than the daily-flat row above, and that row fails too.

## fibx_final rules (Alex's monthly Fibonacci, tight stop): the nearest one, and it failed
1. The month's Fibonacci: the high and low of the last 22 finished trading days. Range = high - low. It updates daily.
2. Edges: bottom = low + 29% of range, top = high - 29% of range.
3. Entry fills 04:00 to 15:30 New York (11:00 to 22:30 Athens), Mon-Fri.
4. Long: a 30-min candle trades at or below the bottom edge and closes back above it, in the top 40% of its own range. Buy the next candle's open. Short is the mirror at the top edge.
5. Stop 3% of the range beyond the edge. Target the opposite edge. After +1R, the stop moves to entry + 0.1R.
6. Max 2 trades a day (1 per side). A side that is stopped out rests 3 days.
7. Flat 16:00 New York (23:00 Athens). On half-days, flat 12:30 New York (19:30 Athens).
8. Size = 20% (or 15%) of (room left - $100), divided by the 1-micro stop loss, capped at the account maximum. If that rounds to 0, it trades 1 micro when that micro risks less than half the room left.

Why it failed:
- The OOS profit is 2 trades, +$1,222 and +$1,182.
- OOS t-stat +0.97, and P(mean <= 0) = 0.17.
- Mean R fell from +0.99 in-sample to +0.19.
- 7 of 35 parameter neighbours lose OOS on the $2,000 wallet.
- The 1-micro floor allowed a -$808 day on the $2,000 wallet (10 Nov 2026).

## Every family, out of sample (last 6 months), daily flat

| System | $2,000 | $3,500 | $5,000 | $6,000 | 1 MNQ | Verifier |
|---|---|---|---|---|---|---|
| fibx_final: monthly Fib, 29% edges, tight stop | +$1,111 | +$206 | +$422 | +$833 | +$2,266 (no best 3: -$790) | fails |
| Wide-stop monthly Fib, `fib_edge.py` best (roll22, 23.6% edges, stop 11.8% beyond), 1 micro | -$1,381, **4 burns** | +$2,477, **1 burn** | +$733, **1 burn** | -$267, **1 burn** | +$1,803 (no wallet limit) | burns every wallet |
| NY 15-min opening-range breakout + 5-day trend (A) | -$1,263 | -$2,622 | -$3,752 | -$1,533 | -$352 | no edge |
| Same, alternative B (stop 0.25 ADR, target 1.5R) | -$1,201 | +$766 | -$76 | not run | +$947 (no best 3: -$1,204) | no edge |
| Trend/swing: 5-day leg 38.2% pullback | -$700 | -$2,178 | -$3,440 | -$4,486 | -$616 | no edge |
| Mon + Wed night long, 18:00 to 09:30 NY | -$1,073 | -$1,883 | -$2,789 | -$1,421 | +$857 (no best 3: -$3,522) | no edge |

The wide-stop row was run on 13 Dec 2026 with `rank_check/wide_fib_rooms.py`: fixed 1 micro, flat at 16:00, look-ahead True. In-sample it made +$288/wk with 64% win. Its stop is about 800 points away, so 1 micro still burns every wallet in the last 6 months, $6,000 included (worst day -$2,245).

## Fixes the verifiers made to the claims
- **Lowest room left, fibx:** including the OOS start months it is 36% at $2,000 and 34% at $3,500, not the 48% / 42% claimed. Burns stay 0 in every check.
- **Trend/swing (tsw):**
  - Zero burns there comes from the account freezing, not from trading well.
  - On the $2,000 wallet, an entry 30 minutes earlier turns in-sample negative (-$1,207).
  - OOS came within $255-$325 of the burn line on every wallet.
  - The stop was hit on 1 trade in 163.
- **Mon/Wed night:**
  - The stop was anchored to the 16:00 close instead of the fill price.
  - Anchored correctly, the $2,000 wallet makes +$207/wk in-sample, not +$359/wk.
  - It takes 0 trades out of sample.
- **ORB:**
  - The real stop is 42-227 points (median 92), not the 50-80 claimed.
  - A plain "trend side at 10:00 every day" baseline beat it OOS: +$729 against -$352.

## Files
- Final strategy files:
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/fibx_final.py`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/ny_orb.py`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/tsw_final.py`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/sd_monwed_night.py`
- Re-run outputs and the wide-stop wallet run: `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/rank_check/`
- Verifier work:
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/verify_fibx/`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/vfy_orb/`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/verify_tsw/`
  - `/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/verify_sdmw/`
- No systems were combined: every part failed out of sample, so no combination was run.
