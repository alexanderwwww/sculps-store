# 2h Nasdaq week, sessions only (Asia / London / New York), bars aligned to the futures day (18:00 NY open), like TradingView.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int)
days=np.unique(B.ny_date)[-5:]; W=np.flatnonzero(np.isin(B.ny_date,days)); W=W[(tod[W]>=18*60)|(tod[W]<16*60)]
mins=(tod[W]-18*60)%(24*60)                      # minutes since the 18:00 open
key=np.array([np.where(days==d)[0][0] for d in B.ny_date[W]])*100+mins//15
s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,len(W)-1]
O=B.o[W[s]].astype(float); C=B.c[W[e]].astype(float); H=np.maximum.reduceat(B.h[W],s).astype(float); L=np.minimum.reduceat(B.l[W],s).astype(float)
bm=mins[s]; bd=B.ny_date[W[s]]
sess=np.where(bm<480,'ASIA',np.where(bm<840,'LONDON','NEW YORK'))   # Asia 18:00-02:00, London 02:00-08:00, NY 08:00-16:00 (NY time)
col={'ASIA':'#fff4d6','LONDON':'#e3f2fd','NEW YORK':'#f3e5f5'}; tc={'ASIA':'#b07800','LONDON':'#1565c0','NEW YORK':'#7b1fa2'}
fig,ax=plt.subplots(figsize=(30,11),facecolor='white'); ax.set_facecolor('white')
top=H.max()+60; bot=L.min()-40
k=0
while k<len(s):
    j=k
    while j+1<len(s) and sess[j+1]==sess[k] and bd[j+1]==bd[k]: j+=1
    ax.axvspan(k-0.5,j+0.5,color=col[sess[k]],zorder=0)
    ax.text((k+j)/2,top-15,sess[k],ha='center',va='top',fontsize=8,color=tc[sess[k]],fontweight='bold')
    k=j+1
for k in range(len(s)):
    c_='#089981' if C[k]>=O[k] else '#f23645'
    ax.vlines(k,L[k],H[k],color=c_,lw=0.6); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),1),color=c_))
names=['Mon','Tue','Wed','Thu','Fri']
for n,d in enumerate(days):
    ks=np.flatnonzero(bd==d); a=ks[sess[ks]=='ASIA']; rest=ks[sess[ks]!='ASIA']
    aH,aL=H[a].max(),L[a].min(); x0,x1=a[0]-0.5,a[-1]+0.5
    ax.add_patch(plt.Rectangle((x0,aL),x1-x0,aH-aL,fill=False,edgecolor='#e69500',lw=2.4,zorder=3))
    ax.text(x0+0.3,aH,f'Asia high {aH:.0f}',color='#e69500',fontsize=9,va='bottom',fontweight='bold')
    ax.text(x0+0.3,aL,f'Asia low {aL:.0f}',color='#e69500',fontsize=9,va='top',fontweight='bold')
    lo=ks[sess[ks]=='LONDON']
    if len(lo):
        lH,lL=H[lo].max(),L[lo].min(); y0,y1=lo[0]-0.5,lo[-1]+0.5
        ax.add_patch(plt.Rectangle((y0,lL),y1-y0,lH-lL,fill=False,edgecolor='#1565c0',lw=2.4,zorder=3))
        ax.text(y0+0.3,lH,f'London high {lH:.0f}',color='#1565c0',fontsize=9,va='bottom',fontweight='bold')
        ax.text(y0+0.3,lL,f'London low {lL:.0f}',color='#1565c0',fontsize=9,va='top',fontweight='bold')
    ny=ks[sess[ks]=='NEW YORK']
    if len(ny):
        nH,nL=H[ny].max(),L[ny].min(); z0,z1=ny[0]-0.5,ny[-1]+0.5
        ax.add_patch(plt.Rectangle((z0,nL),z1-z0,nH-nL,fill=False,edgecolor='#7b1fa2',lw=2.4,zorder=3))
        ax.text(z0+0.3,nH,f'NY high {nH:.0f}',color='#7b1fa2',fontsize=9,va='bottom',fontweight='bold')
        ax.text(z0+0.3,nL,f'NY low {nL:.0f}',color='#7b1fa2',fontsize=9,va='top',fontweight='bold')
    ax.text(ks[0]-0.3,top-45,names[n],ha='left',fontsize=13,fontweight='bold',color='#333')
ax.set_xticks([]); ax.grid(axis='y',color='#eee'); ax.set_xlim(-1,len(s)); ax.yaxis.tick_right(); ax.set_ylim(bot,top)
ax.set_title(f"Nasdaq 15m · {days[0]} to {days[-1]} · gold box = Asia high/low (stops when Asia closes) · blue box = London high/low · purple box = New York high/low",fontsize=13,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/asia-london-15m-week.png',dpi=110); print('ok')
