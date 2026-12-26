# Alex 26 Dec 2026: "London burns the Asia high and then also the low. New York burns the London high and also the low.
# Asia burns the low then the top... It's always flipped." Test on all Nasdaq 1m data:
# For each session (Asia 18-02, London 02-08, New York 08-16 NY time) vs the PREVIOUS session's high/low:
#  1) how often it burns BOTH sides, one side, or none
#  2) when it burns both: does it end in the direction of the SECOND burn (the flip)?
#  3) does the next session keep going that way?
#  4) given only the FIRST burn (what you know live), how often the other side gets burned too
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); h,l,c,o=[x.astype(float) for x in (B.h,B.l,B.c,B.o)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
S=[]  # sessions in time order
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b)
    for name,m in (('ASIA',(t>=18*60)|(t<120)),('LONDON',(t>=120)&(t<480)),('NEW YORK',(t>=480)&(t<960))):
        j=ix[m]
        if len(j)>=200: S.append(dict(n=name,j=j,H=h[j].max(),L=l[j].min(),O=o[j[0]],C=c[j[-1]],yr=int(str(days[k])[:4]),day=days[k]))
R=[]
for p,s in zip(S[:-1],S[1:]):
    j=s['j']; ih=np.flatnonzero(h[j]>p['H']); il=np.flatnonzero(l[j]<p['L'])
    fh=ih[0] if len(ih) else None; fl=il[0] if len(il) else None
    r=dict(n=s['n'],yr=s['yr'],both=fh is not None and fl is not None,hi=fh is not None,lo=fl is not None,C=s['C'],O=s['O'],H=s['H'],L=s['L'])
    if r['both']: r['first']='HIGH' if fh<fl else 'LOW'
    elif r['hi']: r['first']='HIGH'
    elif r['lo']: r['first']='LOW'
    else: r['first']=None
    R.append(r)
for i in range(len(R)-1): R[i]['next']=R[i+1]
def rep(title,sel):
    X=[r for r in R if sel(r)]
    if not X: return
    n=len(X); both=[r for r in X if r['both']]; one=[r for r in X if r['first'] and not r['both']]; none=[r for r in X if not r['first']]
    # flip: ends in direction of the 2nd burn (high first then low -> closes below open; low first then high -> closes above open)
    fl=[ (r['C']<r['O']) if r['first']=='HIGH' else (r['C']>r['O']) for r in both]
    # stronger flip: closes beyond the middle of the session range toward the 2nd burn
    nxt=[r for r in both if 'next' in r]
    cont=[ (r['next']['C']<r['next']['O']) if r['first']=='HIGH' else (r['next']['C']>r['next']['O']) for r in nxt]
    # live: after the first burn, how often the other side also burns
    firsts=[r for r in X if r['first']]
    print(f"{title:34s} n{n:5d} | burns BOTH {100*len(both)/n:3.0f}% | one side {100*len(one)/n:3.0f}% | none {100*len(none)/n:3.0f}% | "
          f"after 1st burn, other side burned too {100*len(both)/max(len(firsts),1):3.0f}% | "
          f"both -> ends toward 2nd burn {100*np.mean(fl) if fl else 0:3.0f}% | next session keeps that way {100*np.mean(cont) if cont else 0:3.0f}%")
for per,sel in (("2020-2026",lambda r:True),("last 2 years (2025-26)",lambda r:r['yr']>=2025)):
    print(f"\n===== {per}")
    for nm in ('ASIA','LONDON','NEW YORK'):
        rep(f"{nm} vs previous session",lambda r,nm=nm: r['n']==nm and sel(r))
    rep("ALL sessions",sel)
# chain: how often each of the three sessions in a row burns both sides of the one before
print("\n===== the full chain Alex described (London both -> NY both -> Asia both), 2025-26")
ch=0; tot=0
for i in range(len(R)-2):
    if R[i]['n']=='LONDON' and R[i]['yr']>=2025:
        tot+=1; ch+= R[i]['both'] and R[i+1]['both'] and R[i+2]['both']
print(f"London, New York AND next Asia all burn both sides: {ch} of {tot} days ({100*ch/max(tot,1):.0f}%)")
