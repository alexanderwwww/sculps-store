# hedgeorsink (TikTok, sent 1 Jan 2027): "I used the Moon to predict NQ. It made $200k"
- Moon phase -> long/short, first/last hour or full day. 610 trades 2021-23: $198k vs long-only $36.8k, t=2.59, p=0.0098.
- The twist: 7 choices per phase x 8 phases = 823,543 possible strategies; he picked the best one. Nominal significance is fake
  after that many tries (multiple-testing / data mining). The video is a lesson in overfitting, not a moon strategy.
- Same lesson as our walk-forward rule: choose on 2020-24, judge only on blind 2025-26; the 144-version noise training lost to the untuned base.
- TESTED (moon.py, NQ 15m, best choice per phase picked on 2021-23 = best of 823,543): 2021-23 +11,497 pts; blind 2024 +158, 2025 -1,579, 2026 +3,885 (242 trades). Blind 3 years +2,464 pts vs ~6,800 pts of pure noise swing expected = luck. Video's 3 rules in 2026: +875 pts.
- ASTRO TEST (astro.py, 1,794 NY sessions 2020-2026, PyEphem, picked on 2020-23, blind 2024-26):
  moon phase p=0.44 (no real difference); blind long full/waning cres/first q, short waxing cres/waning gib/new: -0.3% / +2.2% / +16.7%.
  MOON SIGN p=0.44 overall, but blind long Taurus/Capricorn/Scorpio, short Virgo/Pisces/Aquarius: +23.6% / +1.6% / +8.5% (3 of 3 positive,
  ~1.3 sigma = not proven). Sun sign: returns no difference; volatility p=0.000 but that is seasonality (March/April crashes), not stars.
  Mercury retrograde: returns none, range slightly higher p=0.03 (1 of 10 tests, chance level). Full/new moon +-1 day: nothing.
  Verdict: only the moon-sign split is worth a paper watch; nothing proven.
