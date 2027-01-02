# Eval simulator. Input: trades CSV (date YYYY-MM-DD NY trading day, pnl_pts net per 1 contract-point, mae_pts >=0 worst open loss pts).
# Rules modelled on a 50K futures eval (Topstep/MFFU style): target +$3,000; max loss $2,000 trailing on end-of-day balance
# (intraday touch incl. open loss fails), trail stops at the start balance; best day must be <= 50% of total profit at pass
# (else keep trading); personal day stop -$1,000 (strategy sees no more trades after). Start a new eval on every trading day.
import sys,csv,collections,datetime as dt
f=sys.argv[1]; S=int(sys.argv[2]); PT=2.0*S   # MNQ $2/pt per micro
rows=list(csv.DictReader(open(f)))
days=collections.OrderedDict()
for r in sorted(rows,key=lambda r:r['date']): days.setdefault(r['date'],[]).append((float(r['pnl_pts']),float(r.get('mae_pts',0) or 0)))
# all trading days (from bars) so idle days count toward time
alld=[l.strip() for l in open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/days.txt')]
MAXD=int(sys.argv[3]) if len(sys.argv)>3 else 90
def run(start, maxdays=None):
    maxdays=maxdays or MAXD
    bal=0; hwm=0; best=0; n=0
    for d in alld[alld.index(start):alld.index(start)+maxdays]:
        n+=1; day=0; worst=0
        for p,mae in days.get(d,[]):
            worst=min(worst,day-mae*PT); day+=p*PT
            if day<=-1000: break
        floor=min(hwm-2000,0) if hwm<2000 else 0
        if bal+worst<=floor or bal+day<=floor: return 'fail',n
        bal+=day; best=max(best,day); hwm=max(hwm,bal)
        if bal>=3000 and best<=0.5*bal: return 'pass',n
    return 'open',n
def summary(lo,hi,label):
    st=[d for d in alld if lo<=d<=hi]
    res=[run(d) for d in st]
    p=[n for r,n in res if r=='pass']; fl=sum(r=='fail' for r,_ in res); op=sum(r=='open' for r,_ in res)
    med=sorted(p)[len(p)//2] if p else None
    print(f"  {label:22s} starts {len(st):4d}  PASS {100*len(p)/max(1,len(st)):5.1f}%  fail {100*fl/max(1,len(st)):5.1f}%  still open {100*op/max(1,len(st)):4.1f}%  median days to pass {med}")
print(f"{f.split('/')[-1]}  size {S} MNQ  trades {len(rows)}  total ${sum(float(r['pnl_pts']) for r in rows)*PT:+,.0f}")
summary('2020-01-01','2022-12-31','2020-22')
summary('2023-01-01','2024-12-31','2023-24')
summary('2025-01-01','2025-12-31','2025')
summary('2026-01-01','2026-09-18','2026 to Sep')
summary('2026-09-18','2026-12-18','LAST 3 MONTHS starts')
