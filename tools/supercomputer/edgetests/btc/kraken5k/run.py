import sys, json, itertools, datetime as dt
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/btceval')
from eng import load, simulate, summary
import strats as S
t,o,h,l,c=load(sys.argv[1]); X=S.ctx(t,o,h,l,c)
ts=lambda y,m,d: int(dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp())
P25=(ts(2025,1,1),ts(2026,1,1)); P26=(ts(2026,1,1),ts(2027,1,1))
fams={
 'pdhl':[dict(sm=sm,tf=tf) for sm in (0.5,1.0,1.5) for tf in ('none','4h')],
 'orb_ny':[dict(start=(9,30),mins=m,until=(12,0),stopmode=sp,tf=tf) for m in (15,30,60) for sp in ('range','mid') for tf in ('none','4h')],
 'orb_asia':[dict(start=(19,0),mins=m,until=(23,59),stopmode=sp,tf=tf) for m in (60,) for sp in ('range','mid') for tf in ('none','4h')],
 'orb_london':[dict(start=(3,0),mins=m,until=(8,0),stopmode=sp,tf=tf) for m in (30,60) for sp in ('range','mid') for tf in ('none','4h')],
 'pullback':[dict(sm=sm,tf='4h') for sm in (0.5,1.0,1.5)],
 'wkbreak':[dict(sm=sm,tf=tf,look=lk) for sm in (0.5,1.0) for tf in ('none','4h') for lk in (3,7)],
}
fn={'pdhl':S.pdhl,'orb_ny':S.orb,'orb_asia':S.orb,'orb_london':S.orb,'pullback':S.pullback,'wkbreak':S.wkbreak}
exits=[dict(tp_r=r,trail_r=None) for r in (1.5,2,3,5)]+[dict(tp_r=None,trail_r=tr) for tr in (1.0,2.0)]
rows=[]
for fam,plist in fams.items():
    for p in plist:
        sig=fn[fam](t,o,h,l,c,X,**p)
        for ex in exits:
            for risk in (30,50):
                tr=simulate(t,h,l,c,sig,risk,**ex)
                a=summary(tr,*P25); b=summary(tr,*P26)
                rows.append(dict(fam=fam,p=p,ex=ex,risk=risk,y25=a,y26=b))
    print(fam,'done',len(rows),flush=True)
json.dump(rows,open('/tmp/claude-0/s/243845055370/scratchpad/btceval/grid.json','w'),default=str)
def score(r): return (r['y25']['passrate'], r['y25']['net'])
best=sorted(rows,key=lambda r:(-r['y25']['passrate']*(r['y25']['passes']+r['y25']['fails']>=3), -r['y25']['net']))[:15]
print("\nTOP 15 by 2025 pass rate -> how they did in 2026")
for r in best: print(r['fam'],r['p'],r['ex'],'risk',r['risk'],'| 2025',r['y25'],'| 2026',r['y26'])
print("\nBest per family (by 2025)")
for fam in fams:
    z=[r for r in rows if r['fam']==fam]; r=max(z,key=lambda r:(r['y25']['passrate']*(r['y25']['passes']+r['y25']['fails']>=3),r['y25']['net']))
    print(fam,r['p'],r['ex'],'risk',r['risk'],'| 2025',r['y25'],'| 2026',r['y26'])
