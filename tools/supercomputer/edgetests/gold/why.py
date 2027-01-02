import sys; sys.argv=['x']
exec(open('sim8.py').read().split('if __name__=="__main__":')[0])
from collections import defaultdict
cfg=dict(KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True)
f=lambda t: dt.datetime.fromtimestamp(t/1000,ATH)
L=[]
for a_,b_ in (("2025-06-12","2025-12-11"),("2025-12-12","2026-06-11"),("2026-06-12","2026-12-11")):
    LOG={}; R,tr=sim(a_,b_,LOG=LOG,**cfg)
    for d,(legs,K) in LOG.items():
        op=K[0][1]; t23=dt.datetime.combine(f(K[0][0]).date(),dt.time(23,0),ATH).timestamp()*1000
        pre=[x for x in K if x[0]<t23]; ny=(pre[-1][4]-op) if pre else 0
        for n,(p,e,x,et,xt) in enumerate(legs):
            u=(x-e)*p*20-10.2
            L.append(dict(day=d,n=n,side="L" if p>0 else "S",eh=f(et).hour,dur=(xt-et)/3.6e6,u=u,ny=ny,withny=(p>0)==(ny>0),add=(n>0 and legs[n-1][3]!=et and legs[n-1][2]==x)))
tot=sum(r['u'] for r in L); print("legs",len(L),"total",round(tot))
def grp(key):
    g=defaultdict(list)
    for r in L: g[key(r)].append(r['u'])
    for k in sorted(g): v=g[k]; print(f"  {k}: n {len(v)} total {round(sum(v))} win {round(100*sum(1 for x in v if x>0)/len(v))}% losses {round(sum(x for x in v if x<0))}")
print("by entry hour (Athens):"); grp(lambda r:r['eh'])
print("by side:"); grp(lambda r:r['side'])
print("with/against NY move:"); grp(lambda r:("with NY" if r['withny'] else "against NY"))
print("first trade vs later:"); grp(lambda r:"first" if r['n']==0 else "later")
print("hold time:"); grp(lambda r:"<2h" if r['dur']<2 else ("2-8h" if r['dur']<8 else ">8h"))
