import sys; sys.argv=['x']
exec(open('sim13.py').read().split('if __name__=="__main__":')[0])
src=open('four.py').read(); exec(src[src.index("BYT="):src.index("P={")])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
B=dict(KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True,WAIT=(15,23),SPIKE=20,NADD=2)
a,b="2026-11-11","2026-12-11"; LOG={}; R,tr=sim(a,b,LOG=LOG,**B)
f=lambda t: dt.datetime.fromtimestamp(t/1000,ATH)
# the 04:00 trade, same rule as four.py (follow the 04:00 candle, 10-pt stop, out 05:00)
def four(day):
    c4=BYT.get(T(day,4,0))
    if not c4: return None
    side=1 if c4[4]>c4[1] else -1; e=c4[4]; x=None; xt=None
    for c in C:
        if c[0]<T(day,4,30): continue
        if c[0]>=T(day,5,0): break
        if side>0 and c[3]<=e-10: x=e-10; xt=c[0]; break
        if side<0 and c[2]>=e+10: x=e+10; xt=c[0]; break
        x=c[4]; xt=c[0]
    return (side,e,x,T(day,4,30),xt) if x is not None else None
def trades(d):
    L=list(LOG[d][0]); fz=four(dt.date.fromisoformat(d))
    if fz: L.append(fz)
    return L
pick=max(LOG, key=lambda d:(len(trades(d)), sum(1 for p,e,x,_,_ in trades(d) if (x-e)*p<0)))
L=trades(pick); K=LOG[pick][1]
fig,ax=plt.subplots(figsize=(17,8.5),dpi=110)
for i,(tm,o,h,l,c) in enumerate(K):
    col="#1a9e6b" if c>=o else "#d8344a"; ax.plot([i,i],[l,h],color=col,lw=1); ax.add_patch(plt.Rectangle((i-0.33,min(o,c)),0.66,max(abs(c-o),0.3),color=col))
idx=lambda t: min(range(len(K)),key=lambda j:abs(K[j][0]-t))
lo=min(k[3] for k in K); hi=max(k[2] for k in K); pad=(hi-lo)*0.12; tot=0
for n,(p,e,x,et,xt) in enumerate(sorted(L,key=lambda r:r[3])):
    usd=2*((x-e)*p*20-10.2); tot+=usd; i0,i1=idx(et),idx(xt); side="LONG" if p>0 else "SHORT"; col="#0a7d4f" if p>0 else "#c21f37"
    ax.plot([i0,i1],[e,x],color="#222",lw=1.4,ls="--")
    ax.annotate(f"#{n+1} {side} HERE\n{f(et):%H:%M} @{e:.0f}",(i0,e),xytext=(i0-1,e+(-pad if p>0 else pad)*(1+0.6*(n%3))),ha="center",fontsize=11,fontweight="bold",color=col,arrowprops=dict(arrowstyle="->",lw=2,color=col))
    ax.annotate(f"#{n+1} OUT {f(xt):%H:%M} @{x:.0f}\n{'WON' if usd>0 else 'LOST'} {abs(usd):,.0f} USD",(i1,x),xytext=(i1+1,x+(pad*0.7 if usd<0 else -pad*0.7)*(1+0.6*(n%3))),fontsize=10.5,fontweight="bold",color="#0a7d4f" if usd>0 else "#c21f37",bbox=dict(boxstyle="round",fc="white",ec="#999"))
    print(f"#{n+1}",side,f(et).strftime("%d %H:%M"),round(e),"->",f(xt).strftime("%d %H:%M"),round(x),round(usd))
t23=idx(dt.datetime.combine(f(K[0][0]).date(),dt.time(23,0),ATH).timestamp()*1000); ax.axvline(t23,color="#7a5af8",lw=1.2,ls=":"); ax.text(t23+0.3,hi+pad*0.5,"23:00 New York close",color="#7a5af8",fontsize=10)
ticks=list(range(0,len(K),2)); ax.set_xticks(ticks); ax.set_xticklabels([f(K[j][0]).strftime("%H:%M") for j in ticks],rotation=45)
ax.set_ylim(lo-pad*2.6,hi+pad*2.6); ax.set_xlim(-2,len(K)+7); ax.grid(alpha=.2)
ax.set_title(f"{pick}: full day {f(K[0][0]):%d %b %H:%M} -> {f(K[-1][0]):%d %b %H:%M} Athens   day {tot:+,.0f} USD on 4 micro gold (5 moves + 04:00 trade)",fontsize=13,loc="left")
fig.tight_layout(); fig.savefig("/tmp/claude-0/s/243845055370/scratchpad/gold-full-day.png"); print("saved",pick,round(tot))
