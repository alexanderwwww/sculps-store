# Preview / simulation of the 12 gates indicator on the last 2 weeks of Nasdaq (15m chart), same rules as gates12.pine.
exec(open('cascade.py').read().split('SMALL=')[0])
import datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; plt.rcParams['text.parse_math']=False
NY=ZoneInfo('America/New_York')
t0=int(dt.datetime(2026,12,6,18,0,tzinfo=NY).timestamp()); T=B.t.astype(np.int64)
NAMES={1:'wick + swallow',2:'outside bar',3:'3 soldiers/crows',4:'star',5:'tweezer',6:'sweep + close back',7:'engulfing'}
def pat_codes(O,H,L,C):
    n=len(O); sig=np.zeros(n,int); code=np.zeros(n,int); body=np.abs(C-O); rng=np.maximum(H-L,0.25); lw=np.minimum(O,C)-L; uw=H-np.maximum(O,C); up=C>O; dn=C<O
    for i in range(2,n):
        b,b1,b2=body[i],body[i-1],body[i-2]; r1,r2,r=rng[i-1],rng[i-2],rng[i]
        conds=[(1,1,dn[i-1] and lw[i-1]>=2*max(b1,.25) and up[i] and C[i]>O[i-1]),(1,2,H[i]>H[i-1] and L[i]<L[i-1] and C[i]>H[i-1]),
          (1,3,up[i-2] and up[i-1] and up[i] and C[i-1]>C[i-2] and C[i]>C[i-1] and b2>.5*r2 and b1>.5*r1 and b>.5*r),
          (1,4,dn[i-2] and b2>.6*r2 and b1<.3*r1 and up[i] and C[i]>(O[i-2]+C[i-2])/2),(1,5,dn[i-1] and up[i] and abs(L[i]-L[i-1])<=.05*r1),
          (1,6,L[i-1]<min(L[i-2],L[i]) and up[i] and C[i]>H[i-1]),(1,7,dn[i-1] and up[i] and C[i]>=O[i-1] and O[i]<=C[i-1] and b>b1),
          (-1,1,up[i-1] and uw[i-1]>=2*max(b1,.25) and dn[i] and C[i]<O[i-1]),(-1,2,H[i]>H[i-1] and L[i]<L[i-1] and C[i]<L[i-1]),
          (-1,3,dn[i-2] and dn[i-1] and dn[i] and C[i-1]<C[i-2] and C[i]<C[i-1] and b2>.5*r2 and b1>.5*r1 and b>.5*r),
          (-1,4,up[i-2] and b2>.6*r2 and b1<.3*r1 and dn[i] and C[i]<(O[i-2]+C[i-2])/2),(-1,5,up[i-1] and dn[i] and abs(H[i]-H[i-1])<=.05*r1),
          (-1,6,H[i-1]>max(H[i-2],H[i]) and dn[i] and C[i]<L[i-1]),(-1,7,up[i-1] and dn[i] and C[i]<=O[i-1] and O[i]>=C[i-1] and b>b1)]
        for sg,cd,ok in conds:
            if ok: sig[i]=sg; code[i]=cd; break
    return sig,code
SIG=[]
for tf,tfn in ((15,'15m'),(30,'30m'),(45,'45m'),(60,'1h'),(120,'2h'),(240,'4h')):
    key=dayid*10000+mins//tf; s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
    O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]
    sg,cd=pat_codes(O,H,L,C)
    for k in np.flatnonzero(sg!=0):
        if T[e[k]]<t0 or k<3: continue
        i=e[k]; d=sg[k]; g=int((ST[:,i]==d).sum()); v=int((ST[:4,i]==d).sum())
        stp=(L[k-2:k+1].min()-0.25) if d==1 else (H[k-2:k+1].max()+0.25)
        SIG.append(dict(i=i,d=d,tf=tfn,code=cd[k],g=g,v=v,stp=stp,ok=(g>=9 and v>=3)))
ALLOW={('15m',6,1),('30m',3,-1),('30m',1,1),('30m',7,-1),('30m',6,1),('45m',3,1),('45m',6,1),('45m',5,1),('45m',1,1),
       ('1h',3,1),('1h',1,1),('1h',4,1),('1h',4,-1),('1h',6,1),('1h',6,-1),('1h',5,1),('2h',5,1),('2h',3,1),('2h',6,1),('2h',7,1),
       ('4h',2,1),('4h',1,1),('4h',6,1)}
F=[x for x in SIG if (x['tf'],x['code'],x['d']) in ALLOW and x['g']>=11 and x['v']>=3]
F.sort(key=lambda x:x['i']); G2=[]; last=0
for x in F:
    if x['d']!=last: G2.append(x); last=x['d']
F=G2
print('turns only:',len(F))
print('pattern closes on main gates in 2 weeks:',len(SIG),' marked by the indicator (>=9 gates, >=3 validation):',len(F))
# draw 15m chart
m=T>=t0; idx=np.flatnonzero(m); k15=(dayid[idx]*10000+mins[idx]//15); s=np.r_[0,np.flatnonzero(np.diff(k15))+1]; e=np.r_[s[1:]-1,len(idx)-1]
O=o[idx[s]]; C=c[idx[e]]; H=np.maximum.reduceat(h[idx],s); L=np.minimum.reduceat(l[idx],s); END=idx[e]; MN=mins[idx[s]]; DY=dayid[idx[s]]
fig,ax=plt.subplots(figsize=(30,11),facecolor='#131722'); ax.set_facecolor('#131722')
ses=np.where(MN<480,1,np.where(MN<840,2,np.where(MN<1320,3,0)))
colr={1:'#ffb000',2:'#2196f3',3:'#ab47bc'}; nm={1:'ASIA',2:'LONDON',3:'NEW YORK'}
q=0
while q<len(s):
    j=q
    while j+1<len(s) and ses[j+1]==ses[q] and DY[j+1]==DY[q]: j+=1
    if ses[q]:
        hi,lo=H[q:j+1].max(),L[q:j+1].min()
        ax.add_patch(plt.Rectangle((q-0.5,lo),j-q+1,hi-lo,facecolor=colr[ses[q]],alpha=0.10,edgecolor=colr[ses[q]],lw=1.5))
        ax.text(q,hi,nm[ses[q]],color=colr[ses[q]],fontsize=7,va='bottom')
    q=j+1
for k in range(len(s)):
    col='#26a69a' if C[k]>=O[k] else '#ef5350'
    ax.vlines(k,L[k],H[k],color=col,lw=0.6); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),0.5),color=col))
for x in F:
    k=int(np.searchsorted(END,x['i']))
    if k>=len(s): continue
    up=x['d']==1
    ax.annotate(f"{'LONG' if up else 'SHORT'} {x['tf']} {NAMES[x['code']]}\ngates {x['g']}/12 val {x['v']}/4",(k,L[k] if up else H[k]),xytext=(0,-38 if up else 30),textcoords='offset points',ha='center',fontsize=7,color='white',bbox=dict(boxstyle='round',fc='#00c853' if up else '#d50000',ec='none'),arrowprops=dict(arrowstyle='->',color='#ccc'))
NYT=[dt.datetime.fromtimestamp(int(T[idx[a]]),NY) for a in s]
tk=[k for k in range(len(s)) if NYT[k].hour==9 and NYT[k].minute==30]
ax.set_xticks(tk); ax.set_xticklabels([NYT[k].strftime('%a %d') for k in tk],color='#aaa'); ax.tick_params(colors='#aaa'); ax.yaxis.tick_right(); ax.grid(color='#2a2e39')
ax.set_title('12 gates preview · Nasdaq 15m · 7-18 Dec 2026 · Asia / London / New York boxes · TURNS ONLY: LONG/SHORT = tier S/A pattern on a main gate with >=11 of 12 gates and >=3 of 4 validation gates',color='#ddd',loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/gates12-preview.png',dpi=90,facecolor='#131722'); print('ok')
from collections import Counter; print(Counter((x['tf'],NAMES[x['code']],x['d']) for x in F).most_common(8))
