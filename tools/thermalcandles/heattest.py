# Does the thermal heat warn before the move? Signal: smoothed heat crosses UP through a level (gold building) ->
# buy next candle open; crosses DOWN (ice building) -> sell. Measure the next 3/6/12 candles vs all candles. NQ 5m.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); k=B.t//300; s=np.r_[0,np.flatnonzero(np.diff(k))+1]
o=B.o[s]; c=B.c[np.r_[s[1:]-1,len(k)-1]]; v=np.add.reduceat(B.v,s); yr=(B.t[s]//31557600000+1970)
n=len(c); rank=np.full(n,0.5)
from numpy.lib.stride_tricks import sliding_window_view as sw
W=sw(v,100); rank[99:]=(W<v[99:,None]).mean(1)
d=np.sign(c-o); x=d*rank; al=0.5; h=np.zeros(n)
for i in range(1,n): h[i]=al*x[i]+(1-al)*h[i-1]
h=np.clip(h*1.6,-1,1)
for lvl in (0.33,0.5,0.66):
    up=np.flatnonzero((h[1:]>=lvl)&(h[:-1]<lvl))+1; dn=np.flatnonzero((h[1:]<=-lvl)&(h[:-1]>-lvl))+1
    up=up[up<n-13]; dn=dn[dn<n-13]
    for H in (3,6,12):
        ru=c[up+H]-o[up+1]; rd=o[dn+1]-c[dn+H]; base=np.mean(c[H:]-c[:-H])
        print(f"heat {lvl} next {H} candles | BUY when gold builds: n{len(up)} up {100*(ru>0).mean():.0f}% avg {ru.mean():+.1f}pts | SELL when ice builds: n{len(dn)} right {100*(rd>0).mean():.0f}% avg {rd.mean():+.1f}pts | any candle avg {base:+.2f}")
    lvl=0.5; up=np.flatnonzero((h[1:]>=lvl)&(h[:-1]<lvl))+1; up=up[up<n-13]
print('BUY at heat 0.5, next 6 candles, by year (after 0.5pt cost):')
for y in range(2020,2027):
    m=yr[up]==y; r=c[up[m]+6]-o[up[m]+1]-0.5; print(y,len(r),f"{100*(r>0).mean():.0f}%",f"{r.sum():+.0f}pts")
