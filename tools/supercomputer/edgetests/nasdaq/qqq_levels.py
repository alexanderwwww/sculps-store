# Does NQ react at QQQ strikes / NDX round levels (converted live) more than at in-between control levels?
import json, sys, math, datetime as dt
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
def load(f):
    d=json.load(open(f))['chart']['result'][0]; q=d['indicators']['quote'][0]
    out={}
    for i,t in enumerate(d['timestamp']):
        o,h,l,c=q['open'][i],q['high'][i],q['low'][i],q['close'][i]
        if None in (o,h,l,c): continue
        out[t]=(o,h,l,c)
    return out
IV=sys.argv[1] if len(sys.argv)>1 else '5m'
NQ=load(f'NQ%3DF_{IV}.json'); QQ=load(f'QQQ_{IV}.json'); ND=load(f'%5ENDX_{IV}.json')
ts=sorted(NQ)
# ratio per bar: only regular session 09:30-16:00 NY where QQQ and NDX printed the same bar
rows=[]
for t in ts:
    d=dt.datetime.fromtimestamp(t,NY)
    if not (d.weekday()<5 and (d.hour,d.minute)>=(9,30) and d.hour<16): continue
    if t not in QQ or t not in ND: continue
    o,h,l,c=NQ[t]; rq=c/QQ[t][3]; rn=c/ND[t][3]
    rows.append((t,o,h,l,c,rq,rn,d.date()))
print(IV,'bars with all three',len(rows),'days',len({r[7] for r in rows}))
H=12 if IV=='5m' else 60   # look ahead one hour
def test(kind, step, offset, R):
    # levels in QQQ or NDX units: k = n*step + offset ; converted with this bar's ratio
    ev=rej=thr=0; last={}
    for i in range(1,len(rows)-1):
        t,o,h,l,c,rq,rn,day=rows[i]
        r = rq if kind=='Q' else rn
        pc=rows[i-1][4]
        lo_u=l/r; hi_u=h/r
        n0=math.floor((lo_u-offset)/step); n1=math.floor((hi_u-offset)/step)
        for n in range(n0,n1+2):
            k=n*step+offset
            if not (lo_u<=k<=hi_u): continue
            lvl=k*r
            if pc<lvl: side=1      # came from below -> rejection = down
            elif pc>lvl: side=-1
            else: continue
            key=(k,side)
            if key in last and last[key]==day: continue   # one touch per level per side per day
            last[key]=day
            # outcome over next H bars same day
            res=None
            for j in range(i+1,min(len(rows),i+1+H)):
                if rows[j][7]!=day: break
                hj,lj=rows[j][2],rows[j][3]
                back = (lvl-lj) if side==1 else (hj-lvl)
                thru = (hj-lvl) if side==1 else (lvl-lj)
                if thru>=R and back>=R: res='amb'; break
                if back>=R: res='rej'; break
                if thru>=R: res='thr'; break
            if res in ('rej','thr'):
                ev+=1; rej+=(res=='rej'); thr+=(res=='thr')
    return ev, (100*rej/ev if ev else 0)
for R in (20,40):
    print(f"--- R = {R} NQ points (reject = price moves {R} back before {R} through, within 1 hour)")
    for name,kind,step,off in [
        ("QQQ $5 strikes",'Q',5,0),("control QQQ x2.5",'Q',5,2.5),
        ("QQQ $1 strikes",'Q',1,0),("control QQQ x.50",'Q',1,0.5),
        ("NDX 500s",'N',500,0),("control NDX 250 off",'N',500,250),
        ("NDX 100s",'N',100,0),("control NDX 50 off",'N',100,50)]:
        ev,p=test(kind,step,off,R)
        print(f"  {name:22} touches {ev:4}  reject {p:5.1f}%")
