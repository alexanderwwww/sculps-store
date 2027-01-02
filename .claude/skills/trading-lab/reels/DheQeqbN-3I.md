# flashdashtrades: "CVD can hide a seller in plain sight" (reel DheQeqbN-3I, sent 31 Dec 2026)
- Idea: CVD = market buys minus market sells. CVD climbing while price stays flat = a patient seller absorbing with limit orders
  ("hidden seller, N contracts absorbed", "buyers stuck"); when the pushing stops price drops through them. Together = push works.
- Example data in the reel is illustrative ("educational only"); CTA = comment CVD for cheat sheet (funnel).
- BUILT: tools/cvdgap/cvd-gap.pine (compiles 0/0). Real delta from TradingView/ta/9 requestUpAndDownVolume on a lower timeframe
  (1S on <=5m charts, else 1m), reset at the NY session, CVD scaled onto price (stdev ratio, 60 bars), gold gap fill, glow line,
  HIDDEN SELLER / HIDDEN BUYER labels + alerts. Untested as a signal. 1S data may need a paid TradingView plan.
