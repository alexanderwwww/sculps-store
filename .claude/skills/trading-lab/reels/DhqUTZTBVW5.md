# dexfy.app: CPI straddle "pass your eval" (reel DhqUTZTBVW5, sent 1 Jan 2027)
- At 08:29 ET before CPI: buy stop +30 pts, sell stop -30 pts on NQ; first fill cancels the other; TP "+$2,400" (hypothetical).
  Next CPI: Wed 13 Jan 2027, 08:30 ET (15:30 Athens). Caption admits slippage / both-side fills / firm rules can ruin it.
- TESTED (cpistraddle.py, 81 CPI releases Feb 2020 - Dec 2026, NQ 1m, worst-case intrabar, 0.5 pt cost):
  stop 30 (tight): loses every way. Stop 60 (= the other side of the straddle):
  TP60/SL60: +1,534 pts no slip, +1,079 @5 slip, +437 @10, +57 @15. TP120/SL60: +2,235 / +1,735 / +1,200 / +551.
  2023 negative in all; edge shrinks fast with slippage; CPI fills often slip 10+ pts. One trade a month.
- BLOCKERS: MFFU bans trading 2 min around Tier-1 news (CPI) -> not allowed there. One CPI win can't pass alone (50% best-day rule).
- CPI dates: BLS archive via web-fetch agent (cpi_dates.txt). Oct 2025 CPI not published (shutdown).
