# Is the flip tradeable live? The moment a session burns the SECOND side of the previous session, enter in that direction,
# exit at the session close. Also the 1-day hold (to 16:00 NY next day for London/NY). MNQ $2/pt/micro, cost 0.5 pt.
exec(open('flipsess.py').read().split('R=[]')[0])
T=[]
for p,s in zip(S[:-1],S[1:]):
    j=s['j']; ih=np.flatnonzero(h[j]>p['H']); il=np.flatnonzero(l[j]<p['L'])
    if not len(ih) or not len(il): continue
    if ih[0]<il[0]: q=il[0]; d=-1; e=p['L']      # high first, then low burned -> short at the low break
    else: q=ih[0]; d=1; e=p['H']                  # low first, then high burned -> long at the high break
    T.append((s['n'],s['yr'],d*(c[j[-1]]-e)-0.5))
for nm in ('LONDON','NEW YORK','ALL'):
    X=[t for t in T if nm=='ALL' or t[0]==nm]
    for lab,f in (("2020-26",lambda y:True),("2025-26",lambda y:y>=2025)):
        P=np.array([t[2] for t in X if f(t[1])])
        if len(P): print(f"{nm:9s} {lab}: {len(P):4d} trades | win {100*(P>0).mean():3.0f}% | total {P.sum():+7.0f} pts = ${2*P.sum():+,.0f} on 1 micro | avg {P.mean():+5.1f} pts | worst {P.min():+.0f}")
