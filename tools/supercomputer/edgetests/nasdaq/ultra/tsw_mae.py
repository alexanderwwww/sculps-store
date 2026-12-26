import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
D = Data()
p = {k: (tuple(v) if isinstance(v, list) else v) for k, v in json.loads(sys.argv[1]).items()}
r = backtest(make(**p), data=D, room=1e12)
a, b = ISP['IS (tune here) Jul25-Jun26']
rows = []
for t in r['trips']:
    if not (a <= D.tday[t['entry']] < b): continue
    e = t['entry']; x = t['exit']; s = t['side']; px = D.o[e]; A = adr(D, D.dayidx[e])
    mae = max(s * (px - (D.l[j] if s > 0 else D.h[j])) for j in range(e, x + 1))
    mfe = max(s * ((D.h[j] if s > 0 else D.l[j]) - px) for j in range(e, x + 1))
    # path of close at each half hour after entry
    rows.append((t['pnl'], mae / A, mfe / A, mae, mfe, A, D.ny(e).strftime('%Y-%m-%d %H:%M'), s))
rows.sort(key=lambda r: r[0])
import statistics as st
print('n', len(rows), 'avg ADR', round(st.mean(r[5] for r in rows)))
for q in (0.1, 0.25, 0.35, 0.5, 0.75, 1.0):
    w = [r for r in rows if r[0] > 0]; l = [r for r in rows if r[0] <= 0]
    print(f"MAE <= {q} ADR: winners {sum(r[1] <= q for r in w)}/{len(w)}  losers {sum(r[1] <= q for r in l)}/{len(l)}")
print('worst 12 trades: pnl, mae/ADR, mfe/ADR, entry')
for r in rows[:12]: print(f"  ${r[0]:+.0f} mae {r[1]:.2f} mfe {r[2]:.2f} ({r[3]:.0f}/{r[4]:.0f} pts) {r[6]} side {r[7]}")
print('best 8:')
for r in rows[-8:]: print(f"  ${r[0]:+.0f} mae {r[1]:.2f} mfe {r[2]:.2f} ({r[3]:.0f}/{r[4]:.0f} pts) {r[6]} side {r[7]}")
