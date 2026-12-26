# Rolling-start wallet test on IS only: start the account on the first trading day of every month Jul25..May26,
# run to the IS end; report burns, frozen periods, deepest drop below the EOD peak and profit/week (worst and median).
import sys, json, datetime as dt, statistics as st; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
from tsw_wal import worst_intraday, MAXQ
D = Data()
ISa, ISb = ISP['IS (tune here) Jul25-Jun26']
def roll(base, room, risk, fixed=None):
    p = {k: (tuple(v) if isinstance(v, list) and k != 'SETS' else v) for k, v in base.items()}
    if 'SETS' in p: p['SETS'] = tuple(p['SETS'])
    if fixed is None: p.update(RISK=risk, MAXQ=MAXQ[int(room)])
    else: p.update(SIZE=fixed, RISK=None, MAXQ=MAXQ[int(room)])
    rows = []
    for m in range(11):
        y, mo = (2025, 7 + m) if m < 6 else (2026, m - 5)
        sd = dt.date(y, mo, 1)
        r = backtest(make(**p), data=D, room=room, max_micro=MAXQ[int(room)], start_day=sd)
        per = {'x': (sd, ISb)}
        s = stats(r, per)['x']
        # frozen: longest run of trading days with no trade open/entered while room < 1 micro stop... approximated as longest gap between trades
        ent = sorted(D.tday[t['entry']] for t in r['trips'] if sd <= D.tday[t['entry']] < ISb)
        gaps = [(b - a).days for a, b in zip([sd] + ent, ent + [ISb])]
        rows.append((sd, s['profit'], s['per_week'], s['burns'], worst_intraday(r, sd, ISb), max(gaps), s['worst_day']))
    return rows
if __name__ == '__main__':
    base = json.loads(sys.argv[1])
    for room in map(float, sys.argv[2].split(',')):
        for rk in sys.argv[3].split(','):
            fixed = int(rk[1:]) if rk.startswith('q') else None
            if rk.startswith('k') or rk.startswith('a'):
                b2 = dict(base); b2['KUSD' if rk[0] == 'k' else 'KADR'] = float(rk[1:]); rows = roll(b2, room, None, 1)
            else:
                rows = roll(base, room, None if fixed else float(rk), fixed)
            print(f"room {room:.0f} {'SIZE '+str(fixed) if fixed and rk[0]=='q' else 'RISK '+rk}: burns {sum(r[3] for r in rows)} | worst $/wk {min(r[2] for r in rows):+} median $/wk {st.median(r[2] for r in rows):+} | deepest max ${max(r[4] for r in rows):,.0f} ({100*max(r[4] for r in rows)/room:.0f}% of room) | longest no-trade gap {max(r[5] for r in rows)} days | worst day ${min(r[6] for r in rows):+,}")
