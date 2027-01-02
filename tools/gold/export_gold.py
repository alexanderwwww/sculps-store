# Export the 30-min gold candles (Jun 2025 -> Dec 2026) and the current version's trades for the gold dashboard.
import sys, json; sys.argv=['x']
exec(open('sim13.py').read().split('if __name__=="__main__":')[0])
src=open('four.py').read(); exec(src[src.index("BYT="):src.index("P={")])
t0=int(dt.datetime(2025,6,1,tzinfo=ATH).timestamp()*1000)
cand=[[int(c[0]),round(float(c[1]),2),round(float(c[2]),2),round(float(c[3]),2),round(float(c[4]),2)] for c in C if c[0]>=t0]
B=dict(KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True,WAIT=(15,23),SPIKE=20,NADD=1)
LOG={}; R,tr=sim("2025-06-12","2026-12-11",LOG=LOG,**B)
trades=[]
for d,(legs,K) in LOG.items():
    first={}
    for p,e,x,et,xt in legs:
        kind="add" if (et in first.values() and False) else "move"
        trades.append(dict(day=d,side=int(p),size=4,entry=round(float(e),2),exit=round(float(x),2),t_in=int(et),t_out=int(xt),usd=round(2*((x-e)*p*20-10.2),2),kind="5 moves"))
F=run("2025-06-12","2026-12-11","c4",(5,0))
for d,u in F.items():
    day=dt.date.fromisoformat(d); c4=BYT[T(day,4,0)]; side=1 if c4[4]>c4[1] else -1; e=c4[4]
    x=round(e+u/20/side+10.2/20/side,2) if False else None
    trades.append(dict(day=d,side=side,size=4,entry=round(float(e),2),exit=round(float(e+(u+10.2)/20*side),2),t_in=T(day,4,30),t_out=T(day,5,0),usd=round(2*u,2),kind="04:00"))
json.dump(dict(candles=cand,trades=trades),open('/tmp/claude-0/s/243845055370/scratchpad/gold_export.json','w'))
print(len(cand),"candles",len(trades),"trades", round(sum(t['usd'] for t in trades)))
