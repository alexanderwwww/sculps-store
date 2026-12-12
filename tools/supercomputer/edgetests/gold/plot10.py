import sys; sys.argv=['x']
exec(open('sim10.py').read().split('if __name__=="__main__":')[0])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
LOG={}; R,tr=sim("2026-11-11","2026-12-11",KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True,WAIT=(15,23),SPIKE=20,LOG=LOG)
bad=sorted([d for d in R if R[d]<0], key=lambda d:R[d])[:4]
fig,axs=plt.subplots(len(bad),1,figsize=(15,6.4*len(bad)),dpi=110)
f=lambda t: dt.datetime.fromtimestamp(t/1000,ATH)
for ax,d in zip(axs,bad):
    legs,K=LOG[d]
    for i,(tm,o,h,l,c) in enumerate(K):
        col="#1a9e6b" if c>=o else "#d8344a"; ax.plot([i,i],[l,h],color=col,lw=1); ax.add_patch(plt.Rectangle((i-0.33,min(o,c)),0.66,max(abs(c-o),0.3),color=col))
    idx=lambda t: min(range(len(K)),key=lambda j:abs(K[j][0]-t))
    lo=min(k[3] for k in K); hi=max(k[2] for k in K); pad=(hi-lo)*0.12
    for n,(p,e,x,et,xt) in enumerate(legs):
        usd=2*((x-e)*p*20-10.2); i0,i1=idx(et),idx(xt); side="LONG" if p>0 else "SHORT"; col="#0a7d4f" if p>0 else "#c21f37"
        ax.plot([i0,i1],[e,x],color="#222",lw=1.4,ls="--")
        ax.annotate(f"#{n+1} {side} HERE\n{f(et):%H:%M} @{e:.0f}",(i0,e),xytext=(i0-1,e+(-pad if p>0 else pad)*(1+0.5*(n%2))),ha="center",fontsize=11,fontweight="bold",color=col,arrowprops=dict(arrowstyle="->",lw=2,color=col))
        ax.annotate(f"#{n+1} OUT {f(xt):%H:%M} @{x:.0f}\n{'WON' if usd>0 else 'LOST'} {abs(usd):,.0f} USD",(i1,x),xytext=(i1+1.2,x+(pad*0.7 if usd<0 else -pad*0.7)*(1+0.6*(n%2))),fontsize=10.5,fontweight="bold",color="#0a7d4f" if usd>0 else "#c21f37",bbox=dict(boxstyle="round",fc="white",ec="#999"))
        print(d, f"#{n+1}", side, f(et).strftime("%d %H:%M"), round(e,1), "->", f(xt).strftime("%d %H:%M"), round(x,1), round(usd))
    t23=idx(dt.datetime.combine(f(K[0][0]).date(),dt.time(23,0),ATH).timestamp()*1000); ax.axvline(t23,color="#7a5af8",lw=1.2,ls=":"); ax.text(t23+0.3,hi+pad*0.5,"23:00 New York close",color="#7a5af8",fontsize=10)
    ticks=list(range(0,len(K),4)); ax.set_xticks(ticks); ax.set_xticklabels([f(K[j][0]).strftime("%H:%M") for j in ticks])
    ax.set_ylim(lo-pad*2,hi+pad*2); ax.set_xlim(-2,len(K)+7); ax.grid(alpha=.2)
    ax.set_title(f"{d}  ({f(K[0][0]):%d %b %H:%M} -> {f(K[-1][0]):%d %b %H:%M} Athens)   day {2*R[d]:+,.0f} USD on 4 micro gold",fontsize=13,loc="left")
fig.tight_layout(); fig.savefig("/tmp/claude-0/s/243845055370/scratchpad/gold-current-losing-days.png"); print("saved")
