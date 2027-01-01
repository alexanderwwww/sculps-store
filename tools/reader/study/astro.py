# Alex 1 Jan 2027: "see the movements of the moon and compare to Nasdaq, then astrology (zodiac signs positive/negative)".
# Each NY session 2020-2026 (09:30-16:00): return (close-open) and range (high-low), in % of open.
# Groups: moon phase (8), moon sign (12, at 12:00 NY), sun sign (12), Mercury retrograde yes/no, full/new moon +-1 day.
# Stats: Kruskal-Wallis test across groups; then walk-forward: pick good (long) / bad (short) groups on 2020-23, trade 2024-26 blind.
import sys, datetime as dt, numpy as np, ephem
from scipy import stats
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','15m'); tod=B.hour.astype(int)*60+B.minute.astype(int)
S={}
for i in range(len(B.c)):
    t=int(tod[i])
    if 570<=t<960:
        d=str(B.ny_date[i])[:10]; x=S.setdefault(d,[float(B.o[i]),float(B.c[i]),float(B.h[i]),float(B.l[i])])
        x[1]=float(B.c[i]); x[2]=max(x[2],float(B.h[i])); x[3]=min(x[3],float(B.l[i]))
SIGNS=['Aries','Taurus','Gemini','Cancer','Leo','Virgo','Libra','Scorpio','Sagittarius','Capricorn','Aquarius','Pisces']
PH=['new','waxing crescent','first quarter','waxing gibbous','full','waning gibbous','last quarter','waning crescent']
def lon(body,when): b=body(when); return float(ephem.Ecliptic(b).lon)*180/np.pi
rows=[]
for d,(o,c,h,l) in sorted(S.items()):
    when=ephem.Date(d.replace('-','/')+' 17:00')      # 12:00 New York = 17:00 UTC (approx)
    ml=lon(ephem.Moon,when); sl=lon(ephem.Sun,when); el=(ml-sl)%360
    mer1=lon(ephem.Mercury,ephem.Date(when-1)); mer2=lon(ephem.Mercury,ephem.Date(when+1)); retro=((mer2-mer1+540)%360-180)<0
    rows.append(dict(d=d,yr=d[:4],ret=100*(c-o)/o,rng=100*(h-l)/o,phase=PH[int(((el+22.5)%360)//45)],msign=SIGNS[int(ml//30)],
                     ssign=SIGNS[int(sl//30)],retro='Mercury retrograde' if retro else 'Mercury direct',
                     fn='full/new moon +-1 day' if min(el%360,abs(el-180),360-el)<=13.2 else 'other days'))
print('sessions',len(rows),rows[0]['d'],'->',rows[-1]['d'])
for g in ('phase','msign','ssign','retro','fn'):
    keys=sorted(set(r[g] for r in rows))
    R=[[r['ret'] for r in rows if r[g]==k] for k in keys]; V=[[r['rng'] for r in rows if r[g]==k] for k in keys]
    p1=stats.kruskal(*R).pvalue; p2=stats.kruskal(*V).pvalue
    print(f"\n== {g}: return differs? p={p1:.3f} | range (volatility) differs? p={p2:.3f}   (p<0.05 = real difference)")
    for k,r_,v_ in zip(keys,R,V): print(f"   {k:24s} n{len(r_):4d} avg day {np.mean(r_):+.3f}%  up days {100*np.mean(np.array(r_)>0):4.0f}%  avg range {np.mean(v_):.2f}%")
    # walk-forward: pick top/bottom 3 groups on 2020-23, long top, short bottom, trade 2024-26
    tr={k:np.mean([r['ret'] for r in rows if r[g]==k and r['yr']<'2024']) for k in keys}
    ks=sorted(keys,key=tr.get); n=3 if len(keys)>=8 else 1; bad=ks[:n]; good=ks[-n:]
    for y in ('2024','2025','2026'):
        p=sum(r['ret'] for r in rows if r['yr']==y and r[g] in good)-sum(r['ret'] for r in rows if r['yr']==y and r[g] in bad)
        print(f"   blind {y}: long {good}, short {bad} -> {p:+.1f}%")
