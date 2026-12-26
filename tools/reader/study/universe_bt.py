# "universe" (Alex 26 Dec 2026): fib tube levels + 12 gates + live FVG + trend -> BUY/SELL only when they line up. 5m chart.
# BUY: 5m candle dips to a tube fib level (0 / .236 / .382 [/ .5]), closes back above it and green; main gates (15m-4h) mostly up.
# Stop 2 pts under the candle low. Target: a fib level higher up in the tube (or R multiple). Out after 2h. Cost 0.5 pt.
exec(open('ladder.py').read().split('score=ST.sum(0)')[0])
import itertools
k5=dayid*1000+mins//5
s=np.r_[0,np.flatnonzero(np.diff(k5))+1]; e=np.r_[s[1:]-1,N-1]
O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]; M=len(C)
Y=yrs[e]; T=tod[e]
def sma(x,n):
    cs=np.cumsum(np.r_[0,x]); r=np.full(len(x),np.nan); r[n-1:]=(cs[n:]-cs[:-n])/n; return r
bas=sma(C,20); sd=np.sqrt(np.maximum(sma(C*C,20)-bas**2,0)); UP=bas+2*sd; DN=bas-2*sd; W=UP-DN
G=ST[:,e].astype(int)       # gates at the 5m close
mainUp=(G[4:10]==1).sum(0); mainDn=(G[4:10]==-1).sum(0); chk=G[0:4].sum(0)
# most recent open FVG each side (5m), as of the bar close
fu_t=np.full(M,np.nan); fu_b=np.full(M,np.nan); fd_t=np.full(M,np.nan); fd_b=np.full(M,np.nan)
ut=ub=dt_=db=np.nan
for i in range(2,M):
    if not np.isnan(ub) and L[i]<=ub: ut=ub=np.nan
    if not np.isnan(dt_) and H[i]>=dt_: dt_=db=np.nan
    if L[i]>H[i-2]: ut,ub=L[i],H[i-2]
    if H[i]<L[i-2]: dt_,db=L[i-2],H[i]
    fu_t[i],fu_b[i],fd_t[i],fd_b[i]=ut,ub,dt_,db
FIB=np.array([0,.236,.382,.5,.618,.786,1.0])
def run(minMain,deep,needF,tgt,needChk):
    P=[];YY=[];pos=0
    i=21
    while i<M-25:
        if np.isnan(W[i]) or W[i]<=0: i+=1; continue
        lv=DN[i]+FIB*W[i]; tol=0.08*W[i]
        sig=0
        if mainUp[i]>=minMain and C[i]>O[i] and (not needChk or chk[i]>=2):
            for k in range(deep+1):
                if L[i]<=lv[k]+tol and C[i]>lv[k] and (not needF or (not np.isnan(fu_t[i]) and fu_b[i]<=lv[k]+tol and fu_t[i]>=lv[k]-tol)):
                    sig=1; stp=L[i]-2; lvl=k; break
        if not sig and mainDn[i]>=minMain and C[i]<O[i] and (not needChk or chk[i]<=-2):
            for k in range(deep+1):
                j=6-k
                if H[i]>=lv[j]-tol and C[i]<lv[j] and (not needF or (not np.isnan(fd_t[i]) and fd_t[i]>=lv[j]-tol and fd_b[i]<=lv[j]+tol)):
                    sig=-1; stp=H[i]+2; lvl=j; break
        if not sig: i+=1; continue
        ent=C[i]; risk=abs(ent-stp)
        if risk<2 or risk>60: i+=1; continue
        if tgt=='mid': tp=lv[3]
        elif tgt=='far': tp=lv[5] if sig==1 else lv[1]
        else: tp=ent+sig*float(tgt)*risk
        if (tp-ent)*sig<=risk*0.8: i+=1; continue
        out=None
        for j in range(i+1,min(i+25,M)):
            if (L[j]<=stp if sig==1 else H[j]>=stp): out=stp; break
            if (H[j]>=tp if sig==1 else L[j]<=tp): out=tp; break
        if out is None: out=C[j]
        P.append(sig*(out-ent)-0.5); YY.append(Y[i]); i=j+1
    return np.array(P),np.array(YY)
rows=[]
for mm,dp,nf,tg,nc in itertools.product((4,5,6),(2,3),(False,True),('mid','far',1.5,2.0),(False,True)):
    P,YY=run(mm,dp,nf,tg,nc)
    if len(P)<50: continue
    a=P[YY<=2024].sum(); b=P[YY==2025].sum(); c26=P[YY==2026].sum()
    rows.append((a,b,c26,mm,dp,nf,tg,nc,len(P),100*(P>0).mean(),[round(P[YY==y].sum()) for y in range(2020,2027)]))
rows.sort(key=lambda r:-r[0])
print("ranked by 2020-24 (learn); 2025 and 2026 are the check. pts on 1 MNQ ($2/pt)")
for r in rows[:15]:
    print(f"main>={r[3]} deep<={r[4]} fvg={r[5]!s:5} tgt={r[6]!s:4} chk={r[7]!s:5} | n{r[8]} win{r[9]:.0f}% | 20-24 {r[0]:+.0f} | 2025 {r[1]:+.0f} | 2026 {r[2]:+.0f} | {r[10]}")
print("positive in all three:",sum(1 for r in rows if r[0]>0 and r[1]>0 and r[2]>0),"of",len(rows))
