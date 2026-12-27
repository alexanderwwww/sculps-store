import sys, numpy as np
sys.path.insert(0,'lib'); import bars
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
B=bars.load('nq','15m'); d=np.unique(B.ny_date)[-1]; m=np.where((B.ny_date==d)&(B.hour>=3))[0]
o,h,l,c=B.o[m],B.h[m],B.l[m],B.c[m]; n=len(m)
fig,ax=plt.subplots(figsize=(15,8),facecolor='#131722'); ax.set_facecolor('#131722')
for i in range(n):
    col='#ffb000' if c[i]>=o[i] else '#00e5ff'
    ax.plot([i,i],[l[i],h[i]],color=col,lw=.8); ax.add_patch(Rectangle((i-.35,min(o[i],c[i])),.7,max(abs(c[i]-o[i]),.5),color=col))
lo,hi=l.min(),h.max(); r=hi-lo
# EXAMPLE GEX levels (illustration only, not real options data)
lv=[(hi+0.25*r,'CALL WALL  (biggest call GEX)  $2.1B','#ffb000',2.2),(hi+0.05*r,'call GEX  $0.9B','#ffb000',1),
    (lo+0.55*r,'GAMMA FLIP  (above = calm, below = trend)','#b39ddb',1.6),
    (lo+0.12*r,'put GEX  $1.1B','#00e5ff',1),(lo-0.15*r,'PUT WALL  (biggest put GEX, magnet / support)  $1.8B','#00e5ff',2.2)]
for y,t,col,w in lv:
    ax.axhline(y,color=col,lw=w,alpha=.9); ax.text(n+1,y+0.012*r,f'{t}   {y:,.0f}',color=col,fontsize=9.5,va='bottom')
ax.set_xlim(-2,n+38); ax.set_ylim(lo-0.25*r,hi+0.35*r)
ax.tick_params(colors='#888'); [s.set_color('#2a2e39') for s in ax.spines.values()]; ax.set_xticks([])
# panel
ax.add_patch(FancyBboxPatch((0.012,0.80),0.25,0.17,boxstyle='round,pad=0.01',transform=ax.transAxes,fc='#0b111c',ec='#00e5ff',alpha=.95))
ax.text(0.025,0.94,'◢ GEX · MNQ (from QQQ options)',transform=ax.transAxes,color='#e6edf3',fontsize=10)
ax.text(0.025,0.885,'GAMMA BALANCE  -$5.8B',transform=ax.transAxes,color='#00e5ff',fontsize=13,fontweight='bold')
ax.text(0.025,0.845,'short gamma: moves run, trade the break',transform=ax.transAxes,color='#9aa4b2',fontsize=9)
ax.text(0.025,0.815,'next level up: call GEX 27,891',transform=ax.transAxes,color='#9aa4b2',fontsize=9)
ax.set_title('How the GEX tool would look on your MNQ chart  (EXAMPLE levels for the picture, not real options data)',color='#e6edf3',fontsize=12)
fig.savefig('/tmp/claude-0/s/243845055370/gex-mockup.png',dpi=110,bbox_inches='tight',facecolor='#131722'); print('ok',d)
