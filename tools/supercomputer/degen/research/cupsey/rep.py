import json,statistics as S,sys
from ana import load
def med(a): a=[v for v in a if v is not None]; return S.median(a) if a else float('nan')
def mean(a): a=[v for v in a if v is not None]; return S.mean(a) if a else float('nan')
F=['mc','age','r15','r60','r300','under_hi5','pos5','v60','vratio','buyshare60','buyers60','sellers60','kol_before','kol_after','max_up','max_dn','hold','sol','nb','ns']
for name in sys.argv[1:]:
    r=[x for x in load(f'trips_{name}.json',f'enr_{name}.jsonl') if x['sol']>0.05]
    json.dump(r,open(f'feat_{name}.json','w'))
    w=[x for x in r if x['ret']>0]; l=[x for x in r if x['ret']<=0]
    print(f'== {name}: n={len(r)} wins={len(w)} ({100*len(w)/len(r):.0f}%)')
    print('%-11s %10s %10s %10s'%('feature','all','winners','losers'))
    for k in F:
        print('%-11s %10.3g %10.3g %10.3g'%(k,med([x[k] for x in r]),med([x[k] for x in w]),med([x[k] for x in l])))
    print('migrated share %.0f%%'%(100*sum(x['migrated'] for x in r)/len(r)), 'age known',sum(x['age'] is not None for x in r))
    for lab,cond in [('mc<10K',lambda x:x['mc']<1e4),('10-30K',lambda x:1e4<=x['mc']<3e4),('30-100K',lambda x:3e4<=x['mc']<1e5),('>=100K',lambda x:x['mc']>=1e5),
                     ('age<60s',lambda x:x['age'] is not None and x['age']<60),('age 1-10m',lambda x:x['age'] is not None and 60<=x['age']<600),('age 10m-2h',lambda x:x['age'] is not None and 600<=x['age']<7200),('age>2h',lambda x:x['age'] is not None and x['age']>=7200),
                     ('r60>+20%',lambda x:x['r60']>0.2),('r60 0..20',lambda x:0<=x['r60']<=0.2),('r60<0',lambda x:x['r60']<0),
                     ('pos5>0.8 top',lambda x:x['pos5']>0.8),('pos5<0.4 dip',lambda x:x['pos5']<0.4),('kol_before>=1',lambda x:x['kol_before']>=1),('kol_before=0',lambda x:x['kol_before']==0),
                     ('last15s>=50%vol',lambda x:(x['vratio'] or 0)>=0.5),('last15s<25%vol',lambda x:(x['vratio'] or 0)<0.25),('buyers60>=60',lambda x:x['buyers60']>=60),('buyers60<30',lambda x:x['buyers60']<30),('hold<=15s',lambda x:x['hold']<=15),('hold>120s',lambda x:x['hold']>120),('size>=3SOL',lambda x:x['sol']>=3),('size<1.5',lambda x:x['sol']<1.5),('1 buy',lambda x:x['nb']==1),('3+ buys',lambda x:x['nb']>=3),('migrated',lambda x:x['migrated']),('curve',lambda x:not x['migrated'])]:
        s=[x for x in r if cond(x)]
        if not s: continue
        print('  %-13s n %4d  share %3.0f%%  win %3.0f%%  his med %+6.1f%%  his mean %+6.1f%%  SOL %+7.1f | us@9s+7%% mean %+6.1f%% med %+6.1f%%'%(lab,len(s),100*len(s)/len(r),100*sum(x['ret']>0 for x in s)/len(s),100*med([x['ret'] for x in s]),100*mean([x['ret'] for x in s]),sum(x['pnl'] for x in s),100*mean([x['rep9'] for x in s]),100*med([x['rep9'] for x in s])))
    for k in ['rep0','rep9_0c','rep9','rep11']:
        a=[x[k] for x in r if x[k] is not None]
        print('copy %-8s n %d mean %+.1f%% med %+.1f%% win %.0f%%'%(k,len(a),100*mean(a),100*med(a),100*sum(v>0 for v in a)/len(a)))
