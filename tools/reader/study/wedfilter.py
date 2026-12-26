# Why did trades #1 and #3 lose, and what LIVE filter (known at Wednesday's close) skips them?
# Candidates: size of the Mon open -> Wed close move (a real turn needs a real move to turn), and Wednesday's own candle
# already turning (Wed candle against the Mon->Wed move). Stop 200, exit next Monday close. Choose on 2023-2025, check 2026.
exec(open('wedstop.py').read().split('for yr in (2026')[0])
def run(yr,minmove,needturn):
    X=[d for d in DD if d[0].year==yr]; first=X[0][0].isocalendar()[1]; P=[]
    for i,(d,a,b) in enumerate(X):
        if d.weekday()!=2 or d.isocalendar()[1]==first: continue
        mon=[x for x in X[:i] if x[0].isocalendar()[1]==d.isocalendar()[1] and x[0].weekday()==0]
        nx=[x for x in X[i+1:] if x[0].weekday()==0 and (x[0]-d).days>=3]
        if not mon or not nx: continue
        mv=c[b-1]-o[mon[0][1]]; side=-np.sign(mv)
        if abs(mv)<minmove: continue
        if needturn and np.sign(c[b-1]-o[a])!=side: continue
        E=c[b-1]; x=nx[0][2]-1; seg=slice(b,x+1); adv=(E-l[seg]) if side==1 else (h[seg]-E)
        P.append(-200.5 if (adv>=200).any() else side*(c[x]-E)-0.5)
    return np.array(P)
print("filter                                   | 2023-25 (choose)              | 2026 (check)")
for mm in (0,100,200,300,400,600):
    for nt in (False,True):
        a=np.concatenate([run(y,mm,nt) for y in (2023,2024,2025)]); z=run(2026,mm,nt)
        print(f"Mon->Wed move >= {mm:3d} pts, Wed candle turned {str(nt):5s} | n{len(a):3d} win {100*(a>0).mean():3.0f}% ${2*a.sum():+7,.0f} 1 micro | n{len(z):2d} win {100*(z>0).mean() if len(z) else 0:3.0f}% ${2*z.sum():+7,.0f} 1 micro ${30*z.sum():+9,.0f} 15 micro")
