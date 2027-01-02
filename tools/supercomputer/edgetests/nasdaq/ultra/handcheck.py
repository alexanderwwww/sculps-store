# Hand check of IS trades: recompute range / trend / stop / take / exit independently from raw 1-min data.
import sys, datetime as dt, numpy as np; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
import ny_orb
from harness_any import Data, backtest, PERIODS, PT, SIDE_COST
D = Data(); LOG = []
r = backtest(ny_orb.make(**ny_orb.BEST, SIZE=1, LOG=LOG), data=D, room=1e12, max_micro=1000)
IS = PERIODS['IS (tune here) Jul25-Jun26']
info = {x[0] + 1: x for x in LOG}
trips = [t for t in r['trips'] if IS[0] <= D.tday[t['entry']] < IS[1]]
bad = 0
for t in trips:
    i = t['entry'] - 1; k = D.dayidx[i]; d = D.days[k]
    j930 = next(j for j in range(D.day_first[k], D.day_last[k] + 1) if D.hr[j] == 9 and D.mn[j] == 30)
    a = np.load(f"/tmp/claude-0/s/243845055370/scratchpad/nq/m1/{dt.datetime.fromtimestamp(D.t[j930], dt.timezone.utc).date()}.npy")
    ny = [dt.datetime.fromtimestamp(x / 1000, ny_orb.NY if hasattr(ny_orb, 'NY') else dt.timezone.utc) for x in a[:, 0]]
    from zoneinfo import ZoneInfo; NYZ = ZoneInfo('America/New_York')
    m = np.array([(lambda z: z.hour == 9 and 30 <= z.minute < 45)(dt.datetime.fromtimestamp(x / 1000, NYZ)) for x in a[:, 0]])
    hi, lo = a[m, 2].max(), a[m, 3].min()
    adr = np.mean([D.dH[x] - D.dL[x] for x in range(k - 14, k)])
    trend = 1 if D.dC[k - 1] > D.dC[k - 6] else -1
    c = D.c[i]; side = t['side']
    ok_sig = (side == 1 and c > hi and trend == 1) or (side == -1 and c < lo and trend == -1)
    stop = c - side * 0.2 * adr; take = c + side * 0.4 * adr; fill = D.o[i + 1]
    # independent exit walk on 1-min bars after the fill (stop first if both in the same minute)
    ex = None
    for row in a:
        tt = dt.datetime.fromtimestamp(row[0] / 1000, NYZ)
        if row[0] / 1000 < D.t[i + 1]: continue
        if tt.hour * 60 + tt.minute >= 16 * 60: ex = ('flat', row[1], tt); break
        if (side == 1 and row[3] <= stop) or (side == -1 and row[2] >= stop): ex = ('stop', stop, tt); break
        if (side == 1 and row[2] >= take) or (side == -1 and row[3] <= take): ex = ('take', take, tt); break
    pnl_m1 = side * (ex[1] - fill) * PT - 2 * SIDE_COST
    agree = {'stop': 'stop', 'take': 'take', 'flat': 'signal'}[ex[0]] == t['why']
    bad += (not ok_sig)
    if trips.index(t) < 8 or not agree:
        print(f"{d} {'LONG ' if side > 0 else 'SHORT'} OR {lo:.1f}-{hi:.1f} trend {'up' if trend > 0 else 'down'} signal close {D.ny(i).strftime('%H:%M')}+30 {c:.1f} fill {fill:.1f} stop {stop:.1f} take {take:.1f} | harness: {t['why']:6} ${t['pnl']:+.0f} | 1-min walk: {ex[0]} {ex[2].strftime('%H:%M')} ${pnl_m1:+.0f} {'' if agree else '<- differs'}")
print('IS trades', len(trips), '| signal rule violations', bad)
agree_n = 0
