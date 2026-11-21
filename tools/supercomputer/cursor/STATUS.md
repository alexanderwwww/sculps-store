# supercomputer autopilot cursor · STATUS (build 1, 2026-11-21)

## The answer first
Built and tested: a Chrome extension that, when switched on, moves its own drawn glass cursor on Kraken, fills Kraken's own order form for the CHIEF's trade, checks every money limit, and presses Kraken's own Long/Short button. Esc stops it at once. Zip: `dist/supercomputer-autopilot-build-1.zip`.

**The first real click on Alex's signed-in Prop account is NOT proven.** No agent can sign in to his account. Signed out, Kraken shows "Sign up to trade" where the Long/Short button goes, so nothing was ever submitted on the real site. The first real order needs Alex watching, with Esc ready.

## What is proven, and where
**On the REAL pro.kraken.com, signed out** (`test/real-probe.mjs`, 12 checks, evidence in `proof/`). This used the cursor's own reader and hands, bundled exactly as shipped:
- It found the order form by Kraken's real `data-testid`s (`buy-tab`, `sell-tab`, `market-order-tab`, `limit-order-tab`, `quantity-label`, `quantity-input`), the `TP/SL` checkbox, `attachedOrders.0.price` "Take profit at" and `attachedOrders.1.price` "Stop loss at".
- `element.click()` switches Kraken's Market, Buy and Sell tabs, the TP/SL checkbox and the TP/SL mode list ("Simple" / "Advanced"). Kraken's buttons are react-aria pressables.
- Typed values stick in Kraken's state, and Kraken computes its own "Estimated P&L" from them. For example, 0.001 BTC with SL 600 below gave −$0.60, and Total USD was recomputed.
- **Found live:** a bare value setter puts the quantity in the box, but Kraken keeps pricing the old quantity. This is because Kraken recomputes the quantity from "Total USD" on every tick until the quantity field gets keystrokes. The hands now type key by key, and that was proven on the real page. The guard also refuses any order where Kraken's shown loss does not match the quantity on screen.
- The bottom "Positions" tab is a flexlayout tab. It switches on pointer down/up, not on a click. This was proven by pressing it.
- The futures form at `/app/trade/futures-…` uses Long/Short tabs with the same testids. Saved in `proof/real-futures-long-short-tpsl.form.html`.
- The release zip, unzipped, starts on the real page. The widget appears with no errors (`dist/shots/10-real-pro-kraken-signed-out.png`).

**On a local stand-in for the signed-in Prop page** (`test/prop-page.jsx`, a React page built from the real DOM above plus Alex's screenshots; `test/e2e.mjs`, 45 checks). The test drives the built extension and the office stand-in running the real amethystus `Link`:
- It starts STOPPED and ignores decisions. The widget's ▶ starts it and tells the office RUNNING.
- A full CHIEF order runs end to end. The cursor opens Positions and picks Long, then Market. It types the quantity and turns TP/SL on, switching Risk-Reward to Simple. It types TP and SL, re-reads the form, checks the guard, presses "Long (buy) GOLD" and confirms Kraken's dialog. It then reads the fill from the Positions table. The office gets `fill` (fee 0.04%), then `closed`. The widget shows net profit after fees, and the card shows Gross / Kraken fees / Net.
- With a position open, it refuses a second order. While paused, it ignores decisions.
- Esc in the middle of typing pauses within milliseconds. Nothing more is typed or pressed. The office gets PAUSED by esc. Esc again resumes.
- These refusals were run through the real form: loss over $15, Kraken's loss not matching the quantity, margin over "Available to trade", a stop under $4,880, a stale order, a confirmation dialog naming another market (it presses Cancel), and an order without a stop (rejected by the contract before the cursor sees it).
- For an order on another market, it opens that market once on the same Prop account and finishes the order there.
- Stop leaves the position open. "Stop and close" flattens it with Kraken's own Close button and its confirmation. The cursor refuses to press Withdraw or Settings, and it does nothing on pages that are not trade pages.
- Every message the office received passed the contract's `validate()`.

**Unit** (`node --test test/unit.test.mjs`, 53 tests): every guard refusal (38 cases), Kraken's number and button formats, the Positions table, page URLs, Alex's sizing rule ($15 ÷ stop distance passes, 1% more fails), the contract both ways, the ledger, and the pilot as a full engine executor (`assertExecutor`).

## The guard: checked right before every press of Long/Short
It reads what the form shows, not what was typed. It refuses unless all of these hold:
- The autopilot is RUNNING. The order is valid by the contract (stop and target required), under 20 s old, and the only one in flight.
- No position is open, and the Positions table is readable.
- The page is the order's market. Side, Market type, TP/SL on, quantity, TP and SL all equal the CHIEF's order.
- The price has moved less than 0.5%, and the stop and target are still on the right sides.
- The button reads as this side and this market, and it is enabled.
- Kraken shows a loss, and it agrees with the quantity.
- The loss at the stop is **≤ $15 including fees**. This is the larger of Kraken's shown loss and our own calculation.
- Equity at the stop is ≥ $4,880.
- Kraken's daily loss ($150 from the day-start balance) is not broken, and the office day stop (−$50) is not hit.
- Notional is ≤ the market's leverage × equity. Leverage is read from the page or taken from the setting (BTC 10x, ETH 5x, GOLD 5x, others 2x), whichever is lower.
- Margin is ≤ Kraken's shown "Available to trade".

Settings can never loosen these limits.

Alex's sizing (2026-11-21): big leverage, with the stop capping the loss at $15. The office's CHIEF (`tools/amethystus/src/brain.js`) now defaults to $15 risk per trade. Its size is $15 ÷ stop distance, capped by leverage and by "Available to trade" when the cursor reads it. Office tests: 32 pass.

## NOT proven: only his signed-in page can show these
- **Whether the guard finds equity, "Available to trade" and the day-start balance on the Prop page.** It looks for labels like "Equity" and "Available to trade". If it cannot read them, it refuses every order. That is safe, but then it will never trade until the labels are matched to his page.
- **The real Long/Short button, any confirmation dialog, the Positions table columns and the row's Close button.** These are written from his screenshots and the futures form, not from his live page.
- Whether "Quantity" on Prop is in GOLD, contracts or USD. Coin and USD are handled; contracts are refused. Where the "GOLD 5x" leverage text sits.
- **P&L on close is an estimate.** It uses the TP or SL price when the market is at or past it, otherwise the price at that moment, and fees at 0.04%. It is not read from Kraken's closed-trades row.
- **The "Withdraw on Kraken" address.** On Prop it opens `/prop/account/<id>`; on spot, `/app/portfolio`. Neither address was opened signed in.
- **Kraken Prop rules forbid copying third-party trade ideas and signals** (kraken.com/legal/program-rules). Alex should read that clause before letting an automated office trade his Prop account.

## Self-update (rule 35), as far as Chrome allows
The build number shows on the widget card and in the toolbar title. When `CU_UPDATE_URL` (a `version.json`) is set at build time, the background checks it every 6 h. When the published build differs in either direction, the bar shows "Update ready · build N", and one click downloads the zip. Chrome does not let an unpacked extension replace itself. **The update address is not set in build 1**, because nothing was deployed.

## Files
- `src/kraken.js`: the page side (widget, Esc, routing).
- `src/page/pilot.js`: the executor and the order flow.
- `src/page/read.js`: reads the page.
- `src/page/hands.js`: types and presses.
- `src/page/overlay.js`: the glass cursor and the widget.
- `src/lib/guard.js`, `src/lib/parse.js`: pure logic.
- `src/background.js`: the switchboard and the ledger.
- `src/office.js`: the office relay.

Build and prove everything: `./pack.sh` (`REAL=1` also re-runs the real-site proof).
