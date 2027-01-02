import sys, numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
def ema(x,n):
    a=2/(n+1); y=np.empty_like(x); y[0]=x[0]
    for i in range(1,len(x)): y[i]=a*x[i]+(1-a)*y[i-1]
    return y
d=bars.load('nq','1d'); b=bars.load('nq','30m')
e20=ema(d.c,20); e50=ema(d.c,50)
print('data',d.ny_date[0],'->',d.ny_date[-1])
NOW=27839
def nyopen(k):
    m=(b.ny_date==d.ny_date[k])&(((b.hour==9)&(b.minute>=30))|((b.hour>=10)&(b.hour<16)))
    return (b.o[m][0],b.c[m][-1]) if m.any() else (np.nan,np.nan)
def test(name,cond):
    R=[]
    for k in range(60,len(d.c)-5):
        if d.weekday[k]!=4 or not cond(k): continue
        m=k+1
        if d.weekday[m]!=0: continue  # Monday holiday -> skip
        mon=(d.c[m]/d.c[k]-1)*100          # Fri close -> Mon close (includes Sunday night)
        gap=(d.o[m]/d.c[k]-1)*100
        o,c=nyopen(m); ny=(c/o-1)*100
        wk=(d.c[min(len(d.c)-1,k+5)]/d.c[k]-1)*100
        R.append((str(d.ny_date[k]),gap,mon,ny,wk))
    if not R: print(name,'none'); return
    A=np.array([r[1:] for r in R])
    f=lambda x: f"up {100*np.mean(x>0):.0f}% avg {np.mean(x):+.2f}% (~{np.mean(x)/100*NOW:+.0f} pts) median {np.median(x):+.2f}%"
    print(f"\n{name}: {len(R)} times")
    print("  Sunday open vs Friday close :",f(A[:,0]))
    print("  Monday close vs Friday close:",f(A[:,1]))
    print("  Monday NY session 16:30-23:00 Athens:",f(A[:,2]))
    print("  next week (Fri->Fri):",f(A[:,3]))
    for r in R[-8:]: print("   ",r[0],f"Sun gap {r[1]:+.2f}% Mon {r[2]:+.2f}% NY {r[3]:+.2f}% week {r[4]:+.2f}%")
r3=lambda k:(d.c[k]/d.c[k-3]-1)*100
test("Friday closes ABOVE both 20 & 50-day averages after +4% or more in 3 days (like now: +8%)", lambda k: d.c[k]>e20[k] and d.c[k]>e50[k] and r3(k)>=4)
test("Same but +3% in 3 days", lambda k: d.c[k]>e20[k] and d.c[k]>e50[k] and r3(k)>=3)
test("Fresh turn: crossed above the 50-day average this week, after being below it", lambda k: d.c[k]>e50[k] and d.c[k-5]<e50[k-5])
test("ALL Fridays (baseline)", lambda k: True)
