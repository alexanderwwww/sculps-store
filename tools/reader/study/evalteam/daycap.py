# Day-capped version: stop trading for the day once the day reaches +TP or -SL (in $). 50K eval rules as evalsim.
import csv,sys,collections,numpy as np
f,S,TP,SL,MAXD=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),int(sys.argv[5])
PT=2*S
days=collections.OrderedDict()
for r in sorted(csv.DictReader(open(f)),key=lambda r:r['date']): days.setdefault(r['date'],[]).append((float(r['pnl_pts']),float(r.get('mae_pts',0) or 0)))
alld=[l.strip() for l in open('days.txt')]
def run(st):
    bal=0;peak=0;best=0;n=0
    for d in alld[alld.index(st):alld.index(st)+MAXD]:
        n+=1; day=0
        for p,mae in days.get(d,[]):
            if day>=TP or day<=-SL: break
            if bal+day+min(0,-abs(mae))*PT<=peak-2000: return 'fail',n
            day+=p*PT
        bal+=day; best=max(best,day); peak=min(max(peak,bal),0) if False else max(peak,bal); peak=min(peak,0) if peak<0 else min(peak,0)+0 if False else peak
        if bal<=max(peak,0)-2000 if max(peak,0)<2000 else bal<=0: return 'fail',n
        if bal>=3000 and best<=0.5*bal: return 'pass',n
    return 'open',n
for lab,lo,hi in (('2023-24','2023','2025'),('2025','2025','2026'),('2026','2026','2027')):
    st=[d for d in alld if lo<=d<hi and alld.index(d)+5<len(alld)]
    R=[run(d) for d in st]; p=[n for r,n in R if r=='pass']
    print(f"  {lab}: pass {100*len(p)/len(st):4.0f}%  fail {100*sum(r=='fail' for r,_ in R)/len(st):4.0f}%  median days {int(np.median(p)) if p else '-'}")
