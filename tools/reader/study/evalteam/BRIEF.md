# Eval team brief (shared by every agent)
Goal: find a Nasdaq (MNQ) day-trading system that PASSES a 50K futures evaluation: +$3,000 target, $2,000 max loss trailing on
end-of-day balance (an intraday touch incl. open loss fails), best day <= 50% of profit, no overnight (flat by 16:00 New York),
no stop-loss requirement. Alex trades MNQ on TradingView. Rules he set: Nasdaq day stop -$2,000 (we use -$1,000 in the sim).
Data: python, `sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars; B=bars.load('nq', tf)`
 tf in {'1m','15m','30m','1h','2h','4h','8h','12h','1d'} (NO 5m: build it from 1m if needed). Arrays: B.t,B.o,B.h,B.l,B.c,B.v (if present),
 B.hour, B.minute (New York time, uint8: CAST to int32 before *60), B.ny_date (trading day; the day starts 18:00 NY). 2020-01-02 .. 2026-12-18.
 Run python with -I. Cost 0.5 pt per round trip. MNQ = $2 per point per micro.
Existing scripts to reuse/read: /home/user/sculps-store/tools/reader/study/*.py and .claude/skills/{reader,edge-lab,crt-945,sweep-fvg}/SKILL.md.
NO LOOKAHEAD: decisions only from closed bars; fills at next bar open or at the signal close; stop checked before target inside a bar.
OVERFITTING GUARD: pick parameters on 2020-2024 ONLY. Report 2025 and 2026 untouched. Few versions (<= 30), say how many you tried.
OUTPUT: write /tmp/claude-0/s/243845055370/scratchpad/evalteam/trades_<name>.csv with header date,pnl_pts,mae_pts
 (date = YYYY-MM-DD NY trading day; pnl_pts = net points per 1 contract after 0.5 cost; mae_pts = worst open loss in points, >= 0).
Then run: python3 -I /tmp/claude-0/s/243845055370/scratchpad/evalteam/evalsim.py <csv> <micros>  for micros in 5,10,15,20,30
Return (short, numbers only): exact rule, versions tried, per-year points, and the evalsim table for each size. Don't touch git.
