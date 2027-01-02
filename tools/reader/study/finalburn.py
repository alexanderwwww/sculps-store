# Alex 26 Dec 2026: "find how to spot the final burn live". Live rules only (nothing from the future):
# London (02:00-08:00 NY) burns the Asia high (-> short) or low (-> long). Wait for CONFIRMATION that the burn is done:
#   a candle of the confirm timeframe (1m / 5m / 15m) CLOSES back inside the Asia range.
# Enter at that close, stop = the extreme of the burn so far + buffer (the burn high IS the limit), hold to 16:00 NY.
# If stopped (price makes a new extreme = it was not the final burn), re-arm and take the next confirmation, up to R tries,
# only until a deadline. Filters known live: burn size vs Asia range, burn also took the prior-day level, burn candle volume.
# Choose on 2020-2024, then show 2025 and 2026 untouched. MNQ $2/pt per micro, cost 0.5 pt.
import sys, itertools; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); h,l,c,v=[x.astype(float) for x in (B.h,B.l,B.c,B.v)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
D=[]; prevH=prevL=np.nan
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b); A=ix[(t>=18*60)|(t<120)]; X=ix[(t>=15*60+59)&(t<=16*60)]
    dH,dL=h[a:b].max(),l[a:b].min()
    if len(A)>=300 and len(X):
        D.append(dict(a=a,b=b,aH=h[A].max(),aL=l[A].min(),x=X[-1],pH=prevH,pL=prevL,yr=int(str(days[k])[:4])))
    prevH,prevL=dH,dL
avgv=np.convolve(v,np.ones(60)/60)[:len(v)]
def run(ctf,R,buf,deadline,minsz,needprev,volx):
    out=[]
    for d in D:
        a,b,aH,aL,x=d['a'],d['b'],d['aH'],d['aL'],d['x']; rng=aH-aL
        if rng<=0: continue
        t=tod[a:b]; idx=np.arange(a,b); W=idx[(t>=120)&(t<deadline)]
        if len(W)==0: continue
        side=0; ext=None; tries=0; pnl=0.0; armed=False; burnv=0
        i_list=W
        j=0
        while j<len(i_list):
            i=i_list[j]
            if side==0:
                if h[i]>aH: side=-1; ext=h[i]; armed=True; burnv=v[i]/max(avgv[i],1e-9)
                elif l[i]<aL: side=1; ext=l[i]; armed=True; burnv=v[i]/max(avgv[i],1e-9)
                j+=1; continue
            ext=max(ext,h[i]) if side==-1 else min(ext,l[i])
            if side==-1: burnv=max(burnv,v[i]/max(avgv[i],1e-9)) if h[i]>=ext else burnv
            else: burnv=max(burnv,v[i]/max(avgv[i],1e-9)) if l[i]<=ext else burnv
            endc=(tod[i]%ctf)==(ctf-1)
            back=(side==-1 and c[i]<aH) or (side==1 and c[i]>aL)
            size=(ext-aH if side==-1 else aL-ext)/rng
            prevok=(not needprev) or (side==-1 and not np.isnan(d['pH']) and ext>d['pH']) or (side==1 and not np.isnan(d['pL']) and ext<d['pL'])
            if armed and endc and back and size>=minsz and prevok and burnv>=volx and tries<R:
                e=c[i]; st=ext+buf*(-side); tries+=1; res=None
                for q in range(i+1,x+1):
                    if (side==-1 and h[q]>=st) or (side==1 and l[q]<=st): res=(st-e)*side-0.5; nxt=q; break
                if res is None: pnl+=(c[x]-e)*side-0.5; break
                pnl+=res
                # stopped: new extreme -> keep watching from the stop bar
                j=np.searchsorted(i_list,nxt); 
                if j>=len(i_list): break
                continue
            j+=1
        if tries: out.append((d['yr'],pnl,tries))
    return out
rows=[]
for ctf,R,buf,dl,minsz,needprev,volx in itertools.product((1,5,15),(1,2,3),(2,10),(8*60,10*60+30),(0.0,0.1,0.25),(False,True),(0.0,2.0)):
    o=run(ctf,R,buf,dl,minsz,needprev,volx)
    if len(o)<80: continue
    Y=np.array([z[0] for z in o]); P=np.array([z[1] for z in o])
    ins=P[Y<=2024]; rows.append((ins.sum()/max(len(ins),1),(ctf,R,buf,dl,minsz,needprev,volx),len(P),
        [(y,(P[Y==y]>0).mean()*100,P[Y==y].sum(),(Y==y).sum()) for y in range(2020,2027)],ins.sum(),P[Y==2025].sum(),P[Y==2026].sum(),(P>0).mean()*100,P.min()))
rows.sort(key=lambda r:-r[0])
print(len(rows),'versions; top 10 chosen on 2020-2024 (pts per traded day)')
for r in rows[:10]:
    ctf,R,buf,dl,minsz,np_,vx=r[1]
    print(f"confirm {ctf}m close back inside | tries {R} | stop {buf}pt past extreme | until {dl//60}:{dl%60:02d} NY | burn>={minsz} Asia range | prev-day level {np_} | burn vol>={vx}x")
    print(f"   2020-24 {r[4]:+.0f}pts | 2025 {r[5]:+.0f} | 2026 {r[6]:+.0f} | win {r[7]:.0f}% | worst day {r[8]:+.0f}pts | trades {r[2]}")
    print("   "+"  ".join(f"{y}:{w:.0f}% {p:+.0f}pts n{n}" for y,w,p,n in r[3]))
both=[r for r in rows if r[4]>0 and r[5]>0 and r[6]>0]; print('positive 2020-24 AND 2025 AND 2026:',len(both),'of',len(rows))
for r in sorted(both,key=lambda r:-(r[5]+r[6]))[:5]: print('  ',r[1],f"2020-24 {r[4]:+.0f} 2025 {r[5]:+.0f} 2026 {r[6]:+.0f} win {r[7]:.0f}% n{r[2]}")
