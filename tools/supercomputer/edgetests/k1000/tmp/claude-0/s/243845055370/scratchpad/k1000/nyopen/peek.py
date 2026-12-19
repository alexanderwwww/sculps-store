import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars, numpy as np, time
t0=time.time(); b=bars.load('nq','1m'); print(b, time.time()-t0)
m=b.ny_date>=np.datetime64('2025-01-01'); s=b.sel(m); print(s)
d=np.unique(s.ny_date); print(len(d), d[:3], d[-3:])
i=np.where((s.ny_date==np.datetime64('2026-12-10'))&(s.hour==9)&(s.minute>=29))[0][:3]; print(s.o[i], s.hour[i], s.minute[i])
# daily RTH range 2026
r=[]
for dd in d[-250:]:
  k=(s.ny_date==dd)&(((s.hour==9)&(s.minute>=30))|((s.hour>=10)&(s.hour<16)))
  if k.sum(): r.append(s.h[k].max()-s.l[k].min())
print(np.median(r), np.mean(r))
