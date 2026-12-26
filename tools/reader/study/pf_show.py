exec(open('pitchfork_al.py').read().split('rows=[]')[0])
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math']=False
z,cut=0.5,1320
loss=[]
for a,b in zip(starts,ends):
    if YR[D[a]]!=2026: continue
    mn=MN[a:b]; hh=H[a:b]; ll=L[a:b]; cc=C[a:b]; oo=O[a:b]
    asia=mn<480; lon=(mn>=480)&(mn<840); ny=(mn>=840)&(mn<1320)
    if asia.sum()<50 or lon.sum()<40 or ny.sum()<40: continue
    cands=[]
    for side in (1,-1):
        ia=np.flatnonzero(asia); iA=ia[np.argmin(ll[ia])] if side==1 else ia[np.argmax(hh[ia])]
        rng=np.arange(iA+1,np.flatnonzero(lon)[-1]+1)
        if len(rng)<3: continue
        iB=rng[np.argmax(hh[rng])] if side==1 else rng[np.argmin(ll[rng])]
        r2=np.arange(iB+1,np.flatnonzero(lon)[-1]+1)
        if len(r2)<2: continue
        iC=r2[np.argmin(ll[r2])] if side==1 else r2[np.argmax(hh[r2])]
        pA=ll[iA] if side==1 else hh[iA]; pB=hh[iB] if side==1 else ll[iB]; pC=ll[iC] if side==1 else hh[iC]
        if (pC-pA)*side<=0 or (pB-pC)*side<=0: continue
        zt=pB; zb=pB-side*z*(pB-pC); choch=None; ent=None
        for i in np.flatnonzero(ny):
            if choch is None:
                if (cc[i]-pB)*side>0: choch=i
            else:
                if (cc[i]-zb)*side<0: break
                if (ll[i]<=zt if side==1 else hh[i]>=zt) and (cc[i]-zt)*side>0 and (cc[i]-oo[i])*side>0: ent=i; break
        if ent is None: continue
        cands.append((ent,side,iA,iB,iC,pA,pB,pC,choch,zb-side*2,zb))
    if not cands: continue
    ent,side,iA,iB,iC,pA,pB,pC,ch,stp,zb=min(cands,key=lambda x:x[0])
    pe=cc[ent]; risk=(pe-stp)*side
    if risk<2 or risk>66: continue
    tp=pe+side*3*risk; res=None; jx=None
    for j in range(ent+1,len(mn)):
        if (ll[j]<=stp if side==1 else hh[j]>=stp): res=stp; jx=j; break
        if (hh[j]>=tp if side==1 else ll[j]<=tp): res=tp; jx=j; break
        if mn[j]>=1315: res=cc[j]; jx=j; break
    pnl=side*(res-pe)-0.5
    loss.append((pnl,a,b,ent,side,iA,iB,iC,pA,pB,pC,ch,stp,zb,tp,jx,res,days[D[a]]))
L_=[x for x in loss if x[0]<0]
print(len(loss),'trades 2026,',len(L_),'losers')
pick=[x for x in L_ if x[0]<-30][-2:]
fig,axs=plt.subplots(2,1,figsize=(15,12),facecolor='#0e1117')
for ax,(pnl,a,b,ent,side,iA,iB,iC,pA,pB,pC,ch,stp,zb,tp,jx,res,day) in zip(axs,pick):
    ax.set_facecolor('#0e1117'); mn=MN[a:b]; x0=0; x1=min(len(mn)-1,jx+12)
    for i in range(x0,x1+1):
        col='#ffb000' if C[a+i]>=O[a+i] else '#00e5ff'
        ax.plot([i,i],[L[a+i],H[a+i]],color=col,lw=0.7); ax.add_patch(plt.Rectangle((i-0.35,min(O[a+i],C[a+i])),0.7,max(abs(C[a+i]-O[a+i]),0.25),color=col))
    for lo,hi_,nm,cl in ((0,480,'ASIA','#ffb000'),(480,840,'LONDON','#2196f3'),(840,1320,'NEW YORK','#ab47bc')):
        ii=np.flatnonzero((mn>=lo)&(mn<hi_)); ii=ii[ii<=x1]
        if len(ii): ax.axvspan(ii[0],ii[-1],color=cl,alpha=0.06); ax.text(ii[0]+1,ax.get_ylim()[1] if False else max(H[a:a+x1+1]),nm,color=cl,fontsize=9,va='top')
    tM=(iB+iC)/2; pM=(pB+pC)/2; sl=(pM-pA)/(tM-iA); xs=np.array([iA,x1])
    ax.plot(xs,pA+sl*(xs-iA),color='#e6edf3',lw=1.2,label='median')
    ax.plot([iB,x1],[pB,pB+sl*(x1-iB)],color='#7fe0ff',lw=1); ax.plot([iC,x1],[pC,pC+sl*(x1-iC)],color='#7fe0ff',lw=1)
    ax.plot([iA,iB,iC],[pA,pB,pC],color='#ff7ad9',lw=1,ls='--')
    for idx,p,t in ((iA,pA,'A Asia'),(iB,pB,'B London'),(iC,pC,'C')): ax.annotate(t,(idx,p),color='#ff7ad9',fontsize=10,fontweight='bold',xytext=(0,-14 if p==min(pA,pB,pC) else 8),textcoords='offset points',ha='center')
    ax.hlines(pB,iB,x1,color='#888',ls=':',lw=1); ax.annotate('CHoCH',(ch,C[a+ch]),color='#e6edf3',fontsize=9,xytext=(0,12),textcoords='offset points')
    ax.add_patch(plt.Rectangle((ch,min(pB,zb)),x1-ch,abs(pB-zb),color='#9c7dff',alpha=0.18))
    ax.scatter([ent],[C[a+ent]],color='white',s=40,zorder=5)
    ax.hlines([stp],ent,jx,color='#ff5252',lw=1.5); ax.hlines([tp],ent,jx,color='#ffb000',lw=1.5,ls='--')
    ax.annotate(f"{'LONG' if side==1 else 'SHORT'} {C[a+ent]:.0f}",(ent,C[a+ent]),color='white',fontsize=10,xytext=(-60,0),textcoords='offset points')
    ax.annotate(f"STOP hit {res:.0f}",(jx,res),color='#ff5252',fontsize=10,xytext=(8,0),textcoords='offset points')
    ax.text(ent+1,tp,f"target 3R {tp:.0f}",color='#ffb000',fontsize=9,va='bottom')
    ax.set_title(f"{day}  pitchfork Asia {'low' if side==1 else 'high'} -> London {'high' if side==1 else 'low'}   lost {pnl:.0f} pts = ${30*pnl:,.0f} on 15 micro",color='#e6edf3',fontsize=12)
    lab=[(i,f"{(18*60+mn[i])//60%24:02d}:{mn[i]%60:02d}") for i in range(0,x1+1,24)]
    ax.set_xticks([i for i,_ in lab]); ax.set_xticklabels([t+' NY' if k==0 else t for k,(i,t) in enumerate(lab)],color='#888',fontsize=8); ax.tick_params(colors='#888')
    for sp in ax.spines.values(): sp.set_color('#333')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/pitchfork-losses-2026.png',dpi=100,facecolor='#0e1117'); print('ok',[ (str(x[17]),round(x[0])) for x in pick])
