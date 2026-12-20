# Reel DhLSHkGvIVG (algo.jan, 20 Dec 2026): Bollinger Band squeeze
Claim: wait for BB to squeeze (volatility tight), trade the break direction. Backtested on RoboQuant since 2022: 529 trades, 79.6% win, profit factor 1.49, max DD -16.3%, +$27,908 (+279%), avg R:R 0.38 (small wins, bigger losses). Market and timeframe not shown. Untested by us.
Built: tools/bbsqueeze/bbsqueeze.pine (BB 20/2 inside Keltner 20/1.5 = squeeze shading; LONG/SHORT arrow when price closes outside the band within 4 bars of release after >= 6 squeeze bars; alerts). Compiles 0 errors.
