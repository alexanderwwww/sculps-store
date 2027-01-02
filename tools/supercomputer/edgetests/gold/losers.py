DET={}
# Alex 12 Dec: same swing-flip rule (35 pts), but if a trade is down $STOP, close it; re-enter the same side when a 30-min
# candle closes back past the entry price (or flip if the opposite validation comes first). 2 MGC.
import sys
exec(open('flip30.py').read().split("SW=0\n")[0])
SW=35
def run2(d0,d1,stop_usd,BIG=None,TP_BIG=False,NYMIN=None,MAXT=None,FIRSTX=1,SWP=None,STP=None):
    SP=0; res={}; trades=[]
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        t0=dt.datetime.combine(prev,dt.time(16,30),ATH).timestamp()*1000; t1=dt.datetime.combine(day,dt.time(16,0),ATH).timestamp()*1000
        K=[c for c in C if t0<=c[0]<t1]
        if len(K)<10: continue
        t23=dt.datetime.combine(prev,dt.time(23,0),ATH).timestamp()*1000; nyup=nydn=False
        pos=0; side=0; e=None; ref=None; hi=K[0]; lo=K[0]; legs=[]; ETS=[]; et=None; nt=0; mult={}
        SW=SWP*K[0][1]/100 if SWP else 35
        SP=(STP*K[0][1]/100 if STP else (stop_usd/20.0 if stop_usd else 10**6))
        for c in K[1:]:
            tm,o,h,l,cl=c
            if NYMIN is not None and tm>=t23 and not (nyup or nydn) and tm-1800000<t23:
                mv=[x for x in K if x[0]<t23][-1][4]-K[0][1]; nyup=mv>=NYMIN; nydn=mv<=-NYMIN
            if nyup and pos>0: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl)); pos=0; ref=None
            if nydn and pos<0: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl)); pos=0; ref=None
            if pos and ((pos>0 and l<=e-SP) or (pos<0 and h>=e+SP)):
                ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,e-SP if pos>0 else e+SP)); ref=e; pos=0
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            bigdn = BIG and (o-cl)>=BIG
            bigup = BIG and (cl-o)>=BIG
            if TP_BIG and pos>0 and bigup: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl)); pos=0; ref=None
            elif TP_BIG and pos<0 and bigdn: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl)); pos=0; ref=None
            if side>=0 and hi is not c and cl<hi[3] and hi[2]-cl>=SW and not bigdn:
                if pos>0: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl))
                side=-1; lo=c; hi=c; ref=None; nt+=1
                if nydn or (MAXT and nt>MAXT): pos=0; continue
                pos=-1; e=cl; et=tm; continue
            if side<=0 and lo is not c and cl>lo[2] and cl-lo[3]>=SW and not bigup:
                if pos<0: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,cl))
                side=1; hi=c; lo=c; ref=None; nt+=1
                if nyup or (MAXT and nt>MAXT): pos=0; continue
                pos=1; e=cl; et=tm; continue
            if pos==0 and side and ref is not None and not (MAXT and nt>MAXT) and ((side>0 and cl>ref and not bigup) or (side<0 and cl<ref and not bigdn)):
                pos=side; e=cl; et=tm
        if pos: ETS.append((et,tm)); legs.append((pos*(FIRSTX if nt==1 else 1),e,K[-1][4]))
        u=[(x-en)*p*20-10.2 for p,en,x in legs]; trades+=u; res[str(day)]=sum(u); DET[str(day)]=(legs,ETS,K)
    return res,trades

import numpy as np, json
P={"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11"),"older6":("2025-06-12","2025-12-11")}

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R,tr=run2("2026-11-11","2026-12-11",None,20,False,15,MAXT=2,SWP=1.2,STP=None)
bad=sorted([d for d in R if R[d]<0], key=lambda d:R[d])[:4]
fig,axs=plt.subplots(len(bad),1,figsize=(15,6.2*len(bad)),dpi=110)
for ax,d in zip(axs,bad):
    legs,ets,K=DET[d]; f=lambda t: dt.datetime.fromtimestamp(t/1000,ATH)
    for i,(tm,o,h,l,c) in enumerate(K):
        col="#1a9e6b" if c>=o else "#d8344a"; ax.plot([i,i],[l,h],color=col,lw=1); ax.add_patch(plt.Rectangle((i-0.33,min(o,c)),0.66,max(abs(c-o),0.3),color=col))
    idx=lambda t: min(range(len(K)),key=lambda j:abs(K[j][0]-t))
    lo=min(k[3] for k in K); hi=max(k[2] for k in K); pad=(hi-lo)*0.12
    for n,((p,e,x),(et,xt)) in enumerate(zip(legs,ets)):
        usd=2*((x-e)*p*20-10.2); i0,i1=idx(et),idx(xt); side="LONG" if p>0 else "SHORT"
        ax.plot([i0,i1],[e,x],color="#222",lw=1.4,ls="--")
        ax.annotate(f"#{n+1} {side} HERE\n{f(et):%H:%M} @{e:.0f}",(i0,e),xytext=(i0,e+(-pad if p>0 else pad)),ha="center",fontsize=11,fontweight="bold",color="#0a7d4f" if p>0 else "#c21f37",arrowprops=dict(arrowstyle="->",lw=2,color="#0a7d4f" if p>0 else "#c21f37"))
        ax.annotate(f"OUT {f(xt):%H:%M} @{x:.0f}\n{'WON' if usd>0 else 'LOST'} {abs(usd):,.0f} USD",(i1,x),xytext=(i1+1.5,x+(pad*0.6 if usd<0 else -pad*0.6)),fontsize=10.5,fontweight="bold",color="#0a7d4f" if usd>0 else "#c21f37",bbox=dict(boxstyle="round",fc="white",ec="#999"))
    t23=idx(dt.datetime.combine(f(K[0][0]).date(),dt.time(23,0),ATH).timestamp()*1000); ax.axvline(t23,color="#7a5af8",lw=1.2,ls=":"); ax.text(t23+0.3,hi+pad*0.5,"23:00 New York close",color="#7a5af8",fontsize=10)
    ticks=list(range(0,len(K),4)); ax.set_xticks(ticks); ax.set_xticklabels([f(K[j][0]).strftime("%H:%M") for j in ticks])
    ax.set_ylim(lo-pad*1.6,hi+pad*1.6); ax.set_xlim(-1,len(K)+6); ax.grid(alpha=.2)
    ax.set_title(f"{d}  (window {f(K[0][0]):%d %b %H:%M} -> {f(K[-1][0]):%d %b %H:%M} Athens)   day result {2*R[d]:+,.0f} USD on 4 micro gold",fontsize=13,loc="left")
    print(d, round(2*R[d]), [(("LONG" if p>0 else "SHORT"), f(et).strftime("%d %H:%M"), round(e,1), f(xt).strftime("%d %H:%M"), round(x,1), round(2*((x-e)*p*20-10.2))) for (p,e,x),(et,xt) in zip(legs,ets)])
fig.tight_layout(); fig.savefig("/tmp/claude-0/s/243845055370/scratchpad/gold-lastmonth-losing-days.png")
