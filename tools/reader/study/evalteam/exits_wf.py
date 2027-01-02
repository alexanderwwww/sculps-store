import os,sys,pickle,collections
os.chdir('/tmp/claude-0/s/243845055370/scratchpad/evalteam')
exec(open('exits.py').read().split("if __name__")[0])
b,R=pickle.load(open('exits_res.pkl','rb'))
def nm(v):
    k,lk,cap,LE,X=v
    return f"stop{'none' if k is None else k} lock{'BE' if lk else '-'} cap{cap or 'none'} last{LE//60}:{LE%60:02d} exit{X//60}:00"
for v,r in R:
    t,dd,wd=daystats(r); print(f"{nm(v):52s} {t:+7.0f} / {dd:6.0f} / {wd:5.0f}  ratio {t/abs(dd):.2f} n{len(r)}")
t,dd,wd=daystats(b); print('BASE',round(t),round(dd),round(wd))
win=collections.Counter(); tot=0; btot=0
for Y in range(2022,2027):
    lo=f'{Y}-01-01';hi=f'{Y+1}-01-01'
    best=max(R,key=lambda x:(lambda s:s[0]/abs(s[1]) if s[1] else 0)(daystats(x[1],None,lo)))
    ty=daystats(best[1],lo,hi); by=daystats(b,lo,hi)
    win[nm(best[0])]+=1; tot+=ty[0]; btot+=by[0]
    print(Y,nm(best[0]),f"test {ty[0]:+.0f} dd {ty[1]:.0f} | base {by[0]:+.0f} dd {by[1]:.0f}")
print('WF',round(tot),'base',round(btot),win.most_common(3))
# WF equity DD
print('per-year (not WF, for reference):')
for v,r in [(None,b)]+[x for x in R if x[0][0]==0.5 and x[0][2]==0 and x[0][3]==930]:
    print(nm(v) if v else 'BASE', {Y:(round(daystats(r,f'{Y}-01-01',f'{Y+1}-01-01')[0]),round(daystats(r,f'{Y}-01-01',f'{Y+1}-01-01')[1])) for Y in range(2020,2027)})
