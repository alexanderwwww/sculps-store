# Tempus reel test: premarket 08:00-09:30 ET, 1:4 bracket, max 2 losses/day, flat 16:00 ET. Several direction rules.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
inst=sys.argv[1]; ST=float(sys.argv[2]); TG=4*ST; COST=float(sys.argv[3]); USD=float(sys.argv[4]); LAB=sys.argv[5]
B=bars.load(inst,'1m')
m=B.hour.astype(np.int32)*60+B.minute.astype(np.int32)
days=np.unique(B.ny_date)
D=[]
for d in days:
    idx=np.where(B.ny_date==d)[0]
    if len(idx)<500: continue
    D.append(idx)
prevc=None
def sim(rule):
    res={}; pc=None
    for idx in D:
        mm=m[idx]; pre=idx[(mm>=480)&(mm<570)]
        cl=B.c[idx[-1]]
        if len(pre)<60: pc=cl; continue
        s=None; i0=pre[0]
        if rule=='london':
            a=idx[mm==180]; b=idx[mm==479]
            if len(a) and len(b): s=1 if B.c[b[0]]>B.o[a[0]] else -1
        elif rule=='asia':
            a=idx[0]; b=idx[mm==180]
            if len(b): s=1 if B.c[b[0]]>B.o[a] else -1
        elif rule=='prevday' and pc is not None:
            s=1 if B.c[pre[0]-1]>pc else -1
        elif rule=='fade_london':
            a=idx[mm==180]; b=idx[mm==479]
            if len(a) and len(b): s=-1 if B.c[b[0]]>B.o[a[0]] else 1
        elif rule=='break15':
            r=idx[(mm>=480)&(mm<495)]; H,L=B.h[r].max(),B.l[r].min()
            for i in pre[15:]:
                if B.c[i]>H: s,i0=1,i;break
                if B.c[i]<L: s,i0=-1,i;break
        pc=cl
        if s is None: continue
        losses=0; pnl=0; i=i0
        while losses<2:
            e=B.c[i]; st=e-s*ST; tg=e+s*TG; out=None
            for j in range(i+1,idx[-1]+1):
                if m[j]>=960 and m[j]<1080: out=(B.c[j]-e)*s;break
                if s==1:
                    if B.l[j]<=st: out=-ST;break
                    if B.h[j]>=tg: out=TG;break
                else:
                    if B.h[j]>=st: out=-ST;break
                    if B.l[j]<=tg: out=TG;break
            if out is None: break
            out-=COST; pnl+=out
            if out<0:
                losses+=1
                if losses<2 and 480<=m[j]<570: i=j; continue
            break
        y=str(B.ny_date[idx[0]])[:4]; res.setdefault(y,[]).append(pnl)
    return res
print(LAB, f"stop {ST} target {TG}")
for rule in ('london','fade_london','asia','prevday','break15'):
    r=sim(rule); row=[]; pos=0
    for y in sorted(r):
        t=USD*np.sum(r[y]); row.append(f"{y} {t:+,.0f}"); pos+=t>0
    print(f"  {rule:12s} "+" | ".join(row)+f"  -> {pos}/{len(r)} years up")
