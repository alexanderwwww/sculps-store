# Moon-phase NQ test (hedgeorsink TikTok): 8 phases x 7 choices (day L/S, first hour L/S, last hour L/S, flat).
# Pick the best choice per phase on 2021-23 (= the best of 823,543 combos, as he did), then trade it blind 2024, 2025, 2026.
import sys, datetime as dt, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','15m'); tod=B.hour.astype(int)*60+B.minute.astype(int)
days={}
for i in range(len(B.c)):
    d=B.ny_date[i]; days.setdefault(d,{})[int(tod[i])]=(float(B.o[i]),float(B.c[i]))
REF=dt.datetime(2000,1,6,18,14); SYN=29.530588853
rows=[]
for d,m in days.items():
    if 570 not in m or 945 not in m or 615 not in m or 900 not in m: continue
    o=m[570][0]; c10=m[615][1]; o15=m[900][0]; c=m[945][1]
    dd=dt.datetime.strptime(str(d)[:10],'%Y-%m-%d')+dt.timedelta(hours=14)
    age=((dd-REF).total_seconds()/86400)%SYN; ph=int((age/SYN*8+0.5)%8)
    r={'dayL':c-o,'dayS':o-c,'fhL':c10-o,'fhS':o-c10,'lhL':c-o15,'lhS':o15-c,'flat':0.0}
    rows.append((str(d)[:10],ph,r))
names=['new','wax cres','first q','wax gib','full','wan gib','last q','wan cres']
COST=0.5
def pnl(sel,lo,hi):
    tot=0;n=0
    for d,ph,r in rows:
        if lo<=d<hi and sel[ph]!='flat': tot+=r[sel[ph]]-COST; n+=1
    return tot,n
best={}
for ph in range(8):
    sc={k:sum(r[k]-(COST if k!='flat' else 0) for d,p,r in rows if p==ph and '2021'<=d<'2024') for k in rows[0][2]}
    best[ph]=max(sc,key=sc.get)
print('picked on 2021-23:',{names[p]:best[p] for p in range(8)})
for lab,lo,hi in (('2021-23 (picked)','2021','2024'),('2024 blind','2024','2025'),('2025 blind','2025','2026'),('2026 blind','2026','2027')):
    t,n=pnl(best,lo,hi); bh=sum(r['dayL']-COST for d,p,r in rows if lo<=d<hi)
    print(f"{lab:18s} moon {t:+8.0f} pts = ${t*20:+10,.0f} per NQ ({n} trades) | always long same days {bh:+8.0f} pts")
# also the 3 phases shown in the video
vid={0:'lhL',2:'lhS',5:'dayS'}
for lab,lo,hi in (('2026 video rules','2026','2027'),):
    t=sum(r[vid[p]]-COST for d,p,r in rows if lo<=d<hi and p in vid); print(lab,round(t),'pts')
