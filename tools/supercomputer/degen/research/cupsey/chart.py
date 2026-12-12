import json,sys,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
def draw(t,d,f,out,bar=10):
    e,x=t['entry'],t['exit']; lo,hi=e-240,x+120
    k=[c for c in sorted(d['k']) if lo<=c[0]<=hi]
    B={}
    for c in k:
        b=(c[0]//bar)*bar
        if b not in B: B[b]=[c[1],c[2],c[3],c[4],0]
        else: B[b][1]=max(B[b][1],c[2]); B[b][2]=min(B[b][2],c[3]); B[b][3]=c[4]
    vol={}
    for c in k:
        b=(c[0]//bar)*bar; vol[b]=vol.get(b,0)+c[5]
    fig,(a1,a2)=plt.subplots(2,1,figsize=(11,6.2),sharex=True,gridspec_kw={'height_ratios':[3,1]})
    fig.patch.set_facecolor('white')
    for b,(o,h,l,c,_) in B.items():
        col='#16a34a' if c>=o else '#dc2626'; xx=(b-e)
        a1.plot([xx+bar/2,xx+bar/2],[l/1e3,h/1e3],color=col,lw=1)
        a1.add_patch(Rectangle((xx+1,min(o,c)/1e3),bar-2,max(abs(c-o),h*0.002)/1e3,color=col))
    for b,v in vol.items():
        o,h,l,c,_=B[b]; a2.bar(b-e+bar/2,v/1e3,width=bar*0.8,color='#16a34a' if c>=o else '#dc2626',alpha=.8)
    for tt,lab,col in [(0,'Cupsey buy','#2563eb'),(x-e,'Cupsey sell','#9333ea')]:
        a1.axvline(tt,color=col,ls='--',lw=1.4); a2.axvline(tt,color=col,ls='--',lw=1.4)
        a1.text(tt+3,a1.get_ylim()[1]*0.98 if False else None or 0,'',)
    ymax=max(v[1] for v in B.values())/1e3; ymin=min(v[2] for v in B.values())/1e3
    a1.set_ylim(ymin*0.95,ymax*1.08)
    a1.text(3,ymax*1.04,'BUY',color='#2563eb',fontsize=10,weight='bold'); a1.text(x-e+3,ymax*1.04,'SELL',color='#9333ea',fontsize=10,weight='bold')
    for s in t['sells']:
        a1.scatter([s[0]-e],[s[3]*1e9/1e3],color='#9333ea',s=40,zorder=5,edgecolor='white')
    for b_ in t['buys']:
        a1.scatter([b_[0]-e],[b_[3]*1e9/1e3],color='#2563eb',s=40,zorder=5,edgecolor='white')
    a1.set_ylabel('market cap ($K)'); a1.text(0.99,0.02,'dots = his actual fills (blue buys, purple sells)',transform=a1.transAxes,ha='right',fontsize=8,color='#555'); a2.set_ylabel('volume per 10 s ($K)'); a2.set_xlabel('seconds from Cupsey\'s buy')
    age=f"{f['age']:.0f}s old" if f.get('age') is not None else 'age ?'
    a1.set_title('10-second candles. '+f"Cupsey on {t['sym']}  |  in at ${f['mc']/1e3:.1f}K, {age}, {'PumpSwap' if f['migrated'] else 'bonding curve'}, 60s before: {f['r60']*100:+.0f}%, {f['buyers60']} buyers/60s  |  "
                 f"{t['buy_q']:.2f} SOL, held {t['exit']-e}s, {t['ret']*100:+.0f}%",fontsize=9.5)
    for a in (a1,a2): a.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(out,dpi=110); plt.close(fig)
