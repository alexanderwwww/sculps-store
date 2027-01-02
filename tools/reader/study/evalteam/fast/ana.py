import pickle,csv,collections,numpy as np
X=pickle.load(open('feat.pkl','rb')); d=X['d']
dp=collections.defaultdict(float); nt=collections.Counter()
for r in csv.DictReader(open('../trades_noise.csv')): dp[r['date']]+=float(r['pnl_pts']); nt[r['date']]+=1
P=np.array([dp.get(x,0.0) for x in d]); IS=(d<'2025')&~np.isnan(X['atr'])
print('IS days',IS.sum(),'noise mean/day',P[IS].mean().round(2))
feats=['wd','on_x','onv_x','gap','agap','prev_x','r30_x','v30_x','r30_atr','drv30','clv30','r60_x','v60_x','o_vs_ph','o_vs_pl','c30_out','o_in_on']
adrv=np.abs(X['drv30']); X['adrv30']=adrv; feats.append('adrv30')
X['adrv60']=np.abs(X['drv60']); feats.append('adrv60')
for f in feats:
    x=X[f][IS]; p=P[IS]; t=X['Y_trend'][IS]; ok=~np.isnan(x)
    if f in('wd','c30_out','o_in_on'):
        qs=sorted(set(x[ok].tolist())); lab=[(q,x==q) for q in qs]
    else:
        e=np.nanquantile(x,[0,.2,.4,.6,.8,1]); lab=[(f'q{i}',(x>=e[i])&(x<=e[i+1])) for i in range(5)]
    print(f"{f:9s}"," | ".join(f"{q}: pnl {p[m].mean():+5.1f} tr {t[m].mean():.2f}" for q,m in lab))
