import re
rows=[]
for ln in open('tierpatterns.log'):
    m=re.match(r"(\S+)\s+(.+?)\s+(BULL|BEAR) \|\s+(\d+)\s+(\d+)%\s+([+-][\d.]+) \|\s+(\d+)\s+(\d+)%\s+([+-][\d.]+) \|\s+(\d+)\s+(\d+)%\s+([+-][\d.]+) \| \$\s*([+-][\d,]+)",ln)
    if not m: continue
    tf,p,sd=m.group(1),m.group(2),m.group(3); a=float(m.group(6)); b=float(m.group(9)); c=float(m.group(12)); n26=int(m.group(10)); d26=int(m.group(13).replace(',',''))
    na=int(m.group(4)); pos=sum(x>0 for x in (a,b,c))
    avg=(a*na+b*int(m.group(7))+c*n26)/max(na+int(m.group(7))+n26,1)
    tier='S' if pos==3 and min(a,b,c)>=3 and n26>=40 else 'A' if pos==3 and n26>=40 else 'B' if pos==3 or (pos==2 and c>0) else 'C'
    rows.append((tier,tf,p,sd,a,b,c,n26,d26,avg))
order={'S':0,'A':1,'B':2,'C':3}
rows.sort(key=lambda r:(order[r[0]],-r[8]))
from collections import Counter
print(Counter(r[0] for r in rows))
for r in rows:
    if r[0] in 'SA': print(f"{r[0]} {r[1]:4s} {r[2]:32s} {r[3]} | pts/trade 2020-24 {r[4]:+5.1f} 2025 {r[5]:+5.1f} 2026 {r[6]:+5.1f} | 2026 n{r[7]} ${r[8]:+,}")
# which timeframes produce S/A most
print(Counter(r[1] for r in rows if r[0] in 'SA'))
print(Counter(r[2] for r in rows if r[0] in 'SA'))
