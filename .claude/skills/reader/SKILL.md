---
name: reader
description: Alex's candle-reading project (Dec 2026) - the one simple indicator that reads Nasdaq like a human (where price goes next, when it touches the fair value gap, on every timeframe). His rules, the 1,440+ factor study, the FVG touch study and what each test proved. Load before touching tools/reader, the factor study, or any "read the candles / guess the next move" request.
---
# reader - Alex's rules and the plan (25 Dec 2026)

## Alex's market rules (his words, saved as he said them)
- **New York runs volume.**
- **Asia flips.**
- **London decides direction.**
- When the character changes (a move one way, then one strong opposite candle that swallows the last few), the next move is obvious (his 24 Dec 1m screenshots: 13:11 big green swallowing 3 reds after a drop -> up; 12:22 stall at the top then a big red closing below the little range -> down).
- Price will come back and touch the fair value gap: show WHEN and WHERE.
- They liquidate everything and chop, they break barriers: the read must update constantly as every candle prints and stay flexible (no fixed level is sacred).

## How he wants it built (order matters, do not skip ahead)
1. Gather all day-trading + Nasdaq knowledge (candles, sequences, market-maker moves, sessions, FVG/retests, structure, volume, VWAP, time) as at least 1,440 measured factors on all NQ data (2020 -> now).
2. Connect the dots: a network of questions and answers (which factor, in which session, after which move, leads where).
3. Learn the pattern recognition from that, save it here.
4. Only then make the complex simple: ONE indicator that shows the next moves and the FVG touch (time + place) on every timeframe.
- "Do what I say, not what you imagine." No extra features he did not ask for. Build only after the study.

## Results so far
- tools/reader/reader.pine (all-in-one, live odds): NQ 2026 reads direction 52-54%, trades lose. Not good enough.
- Swallow / character change as a fixed rule (choch_bt.py): 1m loses in every setting; 5m/15m flip between profit and loss by setting and half-year. Not proven alone.
- power.pine: power-volume candles 49% win on 15m/1h 2026, small edge; stop hunts alone lose (20-21%).
