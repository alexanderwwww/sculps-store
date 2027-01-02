import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/og/holy_grail'); import run, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
for inst,tf in (('nq','30m'),('gold','1h')):
    tr,m=run.gen_trades(inst,tf,'A')
    sel=[t for t in tr if str(m.ny_date[t['g0']])>='2026-11-01'][:6]
    for t in sel:
        f=lambda g: dt.datetime.fromtimestamp(int(m.t[g]),NY).strftime('%m-%d %H:%M')
        print(inst,f(t['g0']),f(t['g1']),'side',t['side'],'px',t['px'],'stop0',round(t['stop0'],2),'legs',[(f(g),round(p,2),fr) for g,p,fr in t['legs']],'pts',round(t['pts'],2),'re',t['reused'])
    # invariants
    bad=[t for t in tr if t['g1']<t['g0'] or m.ny_date[t['g0']]!=m.ny_date[t['g1']]]
    print(inst,'trades',len(tr),'bad',len(bad),'reentries',sum(t['reused'] for t in tr))
