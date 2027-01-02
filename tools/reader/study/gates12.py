# Alex: "12 doors - all timeframes from 1 min to 12 hours are 12 gates. Rate them according to that."
# For every S/A pattern signal (tier list), count how many of the 12 gates (1,3,5,10,15,30,45m,1,2,4,8,12h) agree with the
# pattern's direction at the moment it closes (gate = that timeframe's last finished candle broke the previous high/low
# that way). Rate by gates open. Same trade (stop past pattern, 2R, max 8 bars of the pattern's timeframe).
exec(open('cascade.py').read().split('SMALL=')[0])
import re
TIER=[]
for ln in open('tier_out.txt'):
    m=re.match(r"([SA]) (\S+)\s+(.+?)\s+(BULL|BEAR) \|",ln)
    if m: TIER.append((m.group(1),m.group(2),m.group(3).strip(),m.group(4)))
TFMAP={'1m':1,'3m':3,'5m':5,'10m':10,'15m':15,'30m':30,'45m':45,'1h':60,'2h':120,'4h':240,'8h':480,'12h':720}
REC=[]  # (tier, tfname, pattern, side, gates, year, pts)
cache={}
for tier,tfn,pn,side in TIER:
    tf=TFMAP[tfn]
    if tf not in cache:
        key=dayid*10000+mins//tf; s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
        O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]; cache[tf]=(O,H,L,C,yrs[s],e,patterns(O,H,L,C))
    O,H,L,C,Y,e,P=cache[tf]
    bu,be,nb=P[pn]; mask=bu if side=='BULL' else be; idx=np.flatnonzero(mask); idx=idx[(idx>=3)&(idx<len(O)-9)]
    sd=np.full(len(idx),1 if side=='BULL' else -1); r=trade_res(O,H,L,C,idx,sd,nb)
    g=(ST[:,e[idx]]==sd).sum(0)
    for gi,yy,pp in zip(g,Y[idx],r): REC.append((tier,tfn,pn,side,int(gi),int(yy),float(pp)))
G=np.array([x[4] for x in REC]); Yr=np.array([x[5] for x in REC]); Pt=np.array([x[6] for x in REC]); TFn=np.array([x[1] for x in REC])
print(f"All S/A pattern signals: {len(REC)}. Rated by how many of the 12 gates are open in the trade's direction:")
print(" gates | n      | win  | pts/trade 2020-24 | 2025  | 2026  | 2026 $ 1 micro")
for lo_,hi_ in ((12,12),(11,11),(10,10),(9,9),(8,8),(7,7),(6,6),(5,5),(4,4),(0,3)):
    m=(G>=lo_)&(G<=hi_)
    if m.sum()==0: continue
    a=Pt[m&(Yr<=2024)]; b=Pt[m&(Yr==2025)]; z=Pt[m&(Yr==2026)]
    print(f" {lo_:2d}{'' if lo_==hi_ else '-'+str(hi_):3s} | {m.sum():6d} | {100*(Pt[m]>0).mean():3.0f}% | {a.mean() if len(a) else 0:+6.1f}            | {b.mean() if len(b) else 0:+5.1f} | {z.mean() if len(z) else 0:+5.1f} | ${2*z.sum():+8,.0f}")
print("\nBy the pattern's own timeframe, gates 9-12 open vs 0-6 open (pts/trade, 2020-26):")
for tfn in ('10m','15m','30m','45m','1h','2h','4h'):
    m=TFn==tfn
    if m.sum()==0: continue
    hi=Pt[m&(G>=9)]; lo=Pt[m&(G<=6)]
    print(f"  {tfn:4s}: 9-12 gates n{len(hi):5d} {hi.mean() if len(hi) else 0:+6.1f} pts | 0-6 gates n{len(lo):5d} {lo.mean() if len(lo) else 0:+6.1f} pts")
