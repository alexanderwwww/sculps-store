# Alex: "what do you mean the burn is not the final one? Find the final one." For every entry of the final-burn rule
# (looser version for a bigger sample: no prior-day / volume filter, 2 tries, until 10:30 NY), record what was KNOWN at
# entry and whether the burn held (never stopped) or not. Then find what separates the final burns, on 2020-24, check 2025-26.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
src=open('finalburn.py').read().split('rows=[]')[0]
TR=[]
src=src.replace("                e=c[i]; st=ext+buf*(-side); tries+=1; res=None","                e=c[i]; st=ext+buf*(-side); tries+=1; res=None; TR.append(dict(d=d,i=i,e=e,side=side,ext=ext,bv=burnv,try_=tries,aH=aH,aL=aL))")
src=src.replace("                if res is None: pnl+=(c[x]-e)*side-0.5; break","                if res is None: pnl+=(c[x]-e)*side-0.5; TR[-1].update(held=1,pts=(c[x]-e)*side-0.5); break")
src=src.replace("                pnl+=res\n","                pnl+=res; TR[-1].update(held=0,pts=res)\n")
exec(src)
run(15,2,10,10*60+30,0.0,False,0.0)
o_=B.o.astype(float)
rows=[]
for t in TR:
    if 'held' not in t: continue
    d=t['d']; i=t['i']; s=t['side']; rng=t['aH']-t['aL']; a=d['a']
    # features known at entry
    f={}
    f['entry hour NY']=tod[i]//60
    f['burn size / Asia range']=(t['ext']-t['aH'] if s==-1 else t['aL']-t['ext'])/rng
    f['how deep back inside (0=at level,1=other side)']=((t['aH']-t['e']) if s==-1 else (t['e']-t['aL']))/rng
    f['took prior-day level']=int((s==-1 and not np.isnan(d['pH']) and t['ext']>d['pH']) or (s==1 and not np.isnan(d['pL']) and t['ext']<d['pL']))
    f['burn volume x']=t['bv']
    f['try number']=t['try_']
    f['Asia range pts']=rng
    j0=max(a,i-14); f['entry 15m candle body / Asia range']=abs(c[i]-o_[j0])/rng*(1 if (c[i]-o_[j0])*s>0 else -1)
    pc=c[a-1] if a>0 else np.nan
    f['entry vs prior close (trade side, pts)']=(c[i]-pc)*s if not np.isnan(pc) else np.nan
    f['minutes from burn extreme to entry']=0
    rows.append((d['yr'],t['held'],t['pts'],f))
Y=np.array([r[0] for r in rows]); H=np.array([r[1] for r in rows]); P=np.array([r[2] for r in rows])
print(f"entries {len(rows)}, burn held (final) {100*H.mean():.0f}% , pts total {P.sum():+.0f}")
for k in rows[0][3]:
    x=np.array([r[3][k] for r in rows],float); m=~np.isnan(x); ins=(Y<=2024)&m; oos=(Y>=2025)&m
    qs=np.unique(np.nanquantile(x[ins],[0,.25,.5,.75,1]))
    if len(qs)<3: qs=np.unique(x[m])
    print(f"\n-- {k}")
    for lo,hi in zip(qs[:-1],qs[1:]):
        bi=ins&(x>=lo)&(x<=hi); bo=oos&(x>=lo)&(x<=hi)
        if bi.sum()<15: continue
        print(f"   {lo:8.2f}..{hi:8.2f} | 2020-24: held {100*H[bi].mean():3.0f}% avg {P[bi].mean():+6.1f}pts n{bi.sum():4d} | 2025-26: held {100*H[bo].mean() if bo.sum() else 0:3.0f}% avg {P[bo].mean() if bo.sum() else 0:+6.1f}pts n{bo.sum()}")

print("\n===== COMBINATIONS (held = the burn was the final one)")
F=lambda k: np.array([r[3][k] for r in rows],float)
body=F('entry 15m candle body / Asia range'); size=F('burn size / Asia range'); vol=F('burn volume x'); hr=F('entry hour NY'); deep=F('how deep back inside (0=at level,1=other side)')
def show(name,m):
    for lab,sel in (("2020-24",Y<=2024),("2025",Y==2025),("2026",Y==2026)):
        b=m&sel
        print(f"   {lab}: held {100*H[b].mean() if b.sum() else 0:3.0f}% | win {100*(P[b]>0).mean() if b.sum() else 0:3.0f}% | {P[b].sum():+6.0f} pts | n{b.sum()}",end='')
    print(f"   <- {name}")
show("all entries",np.ones(len(rows),bool))
show("strong rejection candle (body >= 0.3 Asia range)",body>=0.3)
show("big burn (>= 0.5 Asia range)",size>=0.5)
show("volume >= 2x",vol>=2)
show("strong candle + big burn",(body>=0.3)&(size>=0.5))
show("strong candle + volume>=2x",(body>=0.3)&(vol>=2))
show("strong candle + big burn + volume>=2x",(body>=0.3)&(size>=0.5)&(vol>=2))
show("strong candle + deep back inside (>=0.2)",(body>=0.3)&(deep>=0.2))
show("big burn + volume>=2x",(size>=0.5)&(vol>=2))
