# FAST-PASS brief (Alex 31 Dec 2026: "find a way that works fast, hire a team")
Goal: a Nasdaq (MNQ) or gold (MGC) futures system that passes a 50K prop eval FAST: within 10 trading days, as often as possible.
Eval rules (MFFU Rapid 50K, simulate with evalsim.py / daycap.py in this folder):
 - +$3,000 profit target; $2,000 trailing max loss on end-of-day balance, but an intraday touch (incl. open loss via mae) fails;
   the trail stops at the start balance; best single day must be <= 50% of total profit at pass (so >= 2 strong days).
 - Flat before 16:10 New York (no overnight), no trading 2 min around Tier-1 news. MNQ = $2/pt, MGC = $10/pt. Cost 0.5 pt MNQ per round trip.
Data: /tmp/claude-0/s/243845055370/scratchpad/patterns/lib/bars.py  -> bars.load('nq'|'gold', tf) tf in 1m,15m,30m,1h,2h,4h,8h,12h,1d
 fields t,o,h,l,c,v,hour,minute (uint8: cast to int32 before math),ny_date. NQ 2020-01-02 .. 2026-12-18.
 Existing trade CSVs (date,pnl_pts,mae_pts per 1 contract) in evalteam/: trades_noise.csv (noise area, the only system positive every year),
 trades_liqA.csv (NY->Asia burn), trades_noise_liqA.csv, others. evalsim.py usage: python3 -I evalsim.py <csv> <micros> <maxdays>.
Baseline to beat: noise area 2 MNQ passes ~33% in ~26-50 days; at 6 MNQ with day cap +600/-500 only ~5-13% within 15 days, fails 46-98%.
RULES: no lookahead; walk-forward = choose parameters on 2020-2024 only, report 2025 and 2026 blind. Costs included. Do not cherry-pick.
Report: the best rule in words, pass % within 10 trading days and within 20, fail %, median days, for 2020-24 (in-sample), 2025, 2026
(blind), at the micro size you recommend; plus the trade CSV path you wrote. If nothing beats the baseline, say so plainly.
Work in your own subfolder of /tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_<yourname>/. python3 -I. Do not touch git.
