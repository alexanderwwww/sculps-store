# Noise-area "train it" brief (Alex 31 Dec: make it more perfect, the plan that makes the most money, 144 simulations)
Base system (untuned original, the one to beat): /tmp/claude-0/s/243845055370/scratchpad/evalteam/noise_opt.py, function run(step=30, mult=1.0, vw=True, start=600)
 (exec the file's top part up to 'res=[]' to get bars, `pre` per-day data, run(), write(), stats()). Rules: NQ RTH, every 30 min from 10:00 NY
 long if close > max(upper band, VWAP), short if < min(lower band, VWAP); exit when back through, flat 16:00 NY. Cost 0.5 pt.
 Base per year (pts, 1 contract): 2020 +573, 2021 +1725, 2022 +2514, 2023 +1958, 2024 +1893, 2025 +1424, 2026 +2928; worst day -352; max DD -1989.
Goal: more money per unit of pain. Main weakness: ~2,000 pt losing streaks. Alex trades 2 MNQ ($2/pt each), day stop -$2,000.
YOUR FAMILY: build exactly 48 variants (you will be told which family). Keep the base entry logic; change only your family's lever.
TRAINING PROTOCOL (mandatory, no peeking): walk-forward. For each test year Y in 2022,2023,2024,2025,2026: choose the variant with the best
 (total pts / |max drawdown|) using ONLY days before Jan 1 of Y; record that variant's result in year Y. Sum the 5 test years = WALK-FORWARD result.
 Also report the base system on the same 5 years, and the single variant that won most often.
Report (numbers only, short): the 48 variants list in one line each with full-period pts / maxDD / worst day; walk-forward per year vs base; final
 recommendation (or "nothing beats base"). Write the recommended variant's trades to evalteam/trades_<family>_best.csv (date,pnl_pts,mae_pts; for
 sizing variants pnl in points per 1 MNQ-equivalent). python -I, no git.
