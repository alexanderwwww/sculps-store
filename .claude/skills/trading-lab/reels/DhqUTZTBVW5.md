# dexfy.app: CPI straddle "pass your eval" (reel DhqUTZTBVW5, sent 1 Jan 2027)
- At 08:29 ET before CPI: buy stop +30 pts, sell stop -30 pts on NQ; first fill cancels the other; TP "+$2,400" (hypothetical).
  Next CPI: Wed 13 Jan 2027, 08:30 ET (15:30 Athens). Caption admits slippage / both-side fills / firm rules can ruin it.
- TESTED (cpistraddle.py, 81 CPI releases Feb 2020 - Dec 2026, NQ 1m, worst-case intrabar, 0.5 pt cost):
  stop 30 (tight): loses every way. Stop 60 (= the other side of the straddle):
  TP60/SL60: +1,534 pts no slip, +1,079 @5 slip, +437 @10, +57 @15. TP120/SL60: +2,235 / +1,735 / +1,200 / +551.
  2023 negative in all; edge shrinks fast with slippage; CPI fills often slip 10+ pts. One trade a month.
- BLOCKERS: MFFU bans trading 2 min around Tier-1 news (CPI) -> not allowed there. One CPI win can't pass alone (50% best-day rule).
- CPI dates: BLS archive via web-fetch agent (cpi_dates.txt). Oct 2025 CPI not published (shutdown).
- At 1 NQ (=10 MNQ), TP120/SL60, slip 5: 24 full +$2,390 wins, 20 smaller wins (avg +$726), 33 losses (avg -$1,127), 4 no fill of 81. 2026 total ~+$3,770.
- SCALE-OUT (cpiscale.py, 10 MNQ = 3/3/4, stop 60, slip 5): 40/80/120 + stop to breakeven after TP1 = win 67%, +$32,533 over 81 CPIs, avg +$402, worst -$1,310, best +$1,670, 2026 +$6,346; 2020 and 2023 negative in every version. 30/60/120+BE: win 69%, +$28,952. All-at-120: +$34,705 but lower win rate.
- EVERY-DAY straddle (dailystraddle.py, same 3/3/4 40/80/120 BE rules, 10 MNQ): 08:29 NY daily -$48,727 (2026 +$8,544, other years mostly negative); 09:29 NY open daily -$117,619. The edge exists only on CPI days.
- CORRECTION (cpiscale2.py): on 10 of 81 CPI days the 08:29 bar already held the spike, so reference moved to the 08:28 close. Corrected 40/80/120+BE: win 60%, +$25,122 over 81 CPIs, avg +$310, 2026 +$5,139, worst -$1,310. Still positive.
