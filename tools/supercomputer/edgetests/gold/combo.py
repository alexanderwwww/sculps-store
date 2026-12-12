# Last month: the 5 moves all day (current version), and in the 02:00-05:00 window only the 04:00-candle trade. 4 MGC.
import sys; sys.argv=['x']
exec(open('sim12.py').read().split('if __name__=="__main__":')[0])
src=open('four.py').read(); exec(src[src.index("BYT="):src.index("P={")])
B=dict(KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True,WAIT=(15,23),SPIKE=20)
a,b="2026-11-11","2026-12-11"
F=run(a,b,"c4",(5,0))
for lab,extra in (("5 moves + 04:00 trade, 5 moves blocked 00-05",dict(LATE=(0,5))),("5 moves + 04:00 trade, 5 moves blocked 02-05",dict(LATE=(2,5))),("5 moves + 04:00 trade (no block)",{})):
    R,tr=sim(a,b,**dict(B,**extra))
    days=sorted(set(R)|set(F)); tot={d:2*(R.get(d,0)+F.get(d,0)) for d in days}
    v=list(tot.values()); legs=[2*t for t in tr]+[2*x for x in F.values()]
    print(f"{lab}: profit {round(sum(v))} | trade win {round(100*sum(1 for x in legs if x>0)/len(legs))}% ({len(legs)} trades) | win days {sum(1 for x in v if x>0)}/{len(v)} | worst day {round(min(v))} | 5 moves {round(2*sum(tr))} + 04:00 trade {round(2*sum(F.values()))}")
