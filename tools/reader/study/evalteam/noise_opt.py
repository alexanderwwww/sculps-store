# Noise-area optimisation (Alex 31 Dec: "test the best one and make the most money"). Params chosen on 2020-24 only.
import sys, itertools, numpy as np
sys.argv=['x']; exec(open('fe_sys.py').read().split("if __name__")[0])
dl=list(days.keys())
# precompute per day: idx list, vwap, open, prev close, and per-minute sigma (14-day mean |C/O-1| at same minute)
pre={}
for k in range(15,len(dl)):
    d=dl[k]; mm=days[d]; idx=[mm[m] for m in range(570,960) if m in mm]
    tp=(H[idx]+L[idx]+C[idx])/3; vv=V[idx]; cv=np.cumsum(tp*vv)/np.maximum(np.cumsum(vv),1e-12)
    P=[days[dl[q]] for q in range(k-14,k)]
    sig={}
    for m in range(585,960,15):
        bi=m-1
        if bi in mm: sig[bi]=np.mean([abs(C[q[bi]]/O[q[570]]-1) for q in P if bi in q])
    pre[d]=(mm,idx,cv,O[mm[570]],C[days[dl[k-1]][959]],sig)
def run(step,mult,vw,start):
    out=[]
    for d,(mm,idx,cv,o,pc,sig) in pre.items():
        pos=0;e=None;mae=0.0;last=None
        for T in list(range(start,960,step))+[960]:
            bi=T-1
            if bi not in mm or (bi not in sig and T!=960): continue
            j=mm[bi];p=C[j];pi=idx.index(j)
            s=sig.get(bi,0)*mult
            UB,LB=max(o,pc)*(1+s),min(o,pc)*(1-s);v=cv[pi]
            up=max(UB,v) if vw else UB; dn=min(LB,v) if vw else LB
            if pos:
                seg=idx[last+1:pi+1]
                if seg: mae=max(mae,(e-L[seg].min()) if pos>0 else (H[seg].max()-e))
            ex=T==960 or (pos>0 and p<up) or (pos<0 and p>dn)
            if pos and ex: out.append((d,(p-e)*pos-COST,max(mae,0)));pos=0
            if T==960: break
            if not pos:
                if p>up: pos=1
                elif p<dn: pos=-1
                if pos: e=p;mae=0.0
            last=pi
    return out
def stats(rows):
    y={}
    for d,p,m in rows: y[d[:4]]=y.get(d[:4],0)+p
    dd=0;pk=0;eq=0;worstday={}
    for d,p,m in rows: worstday[d]=worstday.get(d,0)+p
    for d in sorted(worstday): eq+=worstday[d]; pk=max(pk,eq); dd=min(dd,eq-pk)
    return y,dd,min(worstday.values())
res=[]
for step,mult,vw,start in itertools.product((15,30,60),(0.75,1.0,1.25,1.5),(True,False),(600,630)):
    r=run(step,mult,vw,start); y,dd,wd=stats(r)
    isr=sum(v for k,v in y.items() if k<'2025')
    res.append((isr,step,mult,vw,start,y,dd,wd,r))
    print(f"step{step} x{mult} vwap{int(vw)} start{start}: IS {isr:+.0f} | 2025 {y.get('2025',0):+.0f} 2026 {y.get('2026',0):+.0f} | maxDD {dd:.0f} worstday {wd:.0f} n{len(r)}",flush=True)
res.sort(key=lambda x:-x[0])
print("TOP by 2020-24:")
for t in res[:5]: print(t[:5],{k:round(v) for k,v in sorted(t[5].items())},round(t[6]),round(t[7]))
best=res[0]; write('noise_best',best[8])
