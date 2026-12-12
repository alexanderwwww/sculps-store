import json,sys,bisect,statistics as S,datetime,collections
W="2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f"
K=set(json.load(open('/home/user/sculps-store/tools/supercomputer/degen/kols.json')).get('wallets',{}) ) if False else None
kj=json.load(open('/home/user/sculps-store/tools/supercomputer/degen/kols.json'))
KOLS=set()
for v in kj.values():
    if isinstance(v,dict): KOLS|=set(v.keys())
    elif isinstance(v,list): KOLS|=set(x if isinstance(x,str) else x.get('wallet','') for x in v)
KOLS.discard(W)
TI=json.load(open('tinfo.json'))
def iso(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def feats(t,d):
    e,x=t['entry'],t['exit']; k=sorted(d['k'])
    if len(k)<5: return None
    ts=[c[0] for c in k]
    def px(at):  # last close at or before
        i=bisect.bisect_right(ts,at)-1
        return k[i][4] if i>=0 else None
    pre=[c for c in k if e-300<=c[0]<e]; pre60=[c for c in k if e-60<=c[0]<e]
    p0=px(e-1)
    if not p0 or not pre: return None
    hi5=max(c[2] for c in pre); lo5=min(c[3] for c in pre)
    p60=px(e-61) or pre[0][1]; p300=pre[0][1]; p15=px(e-16) or p60
    tr=[r for r in d['t'] if r[2]!=W]
    b60=[r for r in tr if r[0]>=e-60 and r[0]<=e]; b300=[r for r in tr if r[0]<=e]
    def vol(rs): return sum(r[3] for r in rs)
    buyers60=len({r[2] for r in b60 if r[1]=='buy'}); sellers60=len({r[2] for r in b60 if r[1]=='sell'})
    buyers300=len({r[2] for r in b300 if r[1]=='buy'})
    v60=vol(b60); v300=vol(b300); span=max(1,min(300,e-min([r[0] for r in b300],default=e)))
    bv60=sum(r[3] for r in b60 if r[1]=='buy')
    kol_b=len({r[2] for r in b300 if r[1]=='buy' and (r[2] in KOLS or 'kol' in r[4].split('|'))})
    kol_b_after=len({r[2] for r in d['t2'] if r[1]=='buy' and r[2]!=W and (r[2] in KOLS or 'kol' in r[4].split('|'))})
    # coin age, migration
    ti=TI.get(t['token'],{}); born=ti.get('created') or None; mig=ti.get('migrated') or None
    post=[c for c in k if e<=c[0]<=x]
    mx=max([c[2] for c in post],default=p0); mn=min([c[3] for c in post],default=p0)
    def rep(L,Lx,cost=0.07):
        a=px(e+L); b=px(x+Lx)
        return (b/a-1-cost) if a and b else None
    his_in=t['buys'][0][3]*1e9; his_out=t['sells'][-1][3]*1e9
    pa=px(e+1); pb=px(x+1)
    return dict(his_in=his_in,his_out=his_out,after_in=pa,after_out=pb,impact_in=(pa/p0-1) if pa else None,slip_in=his_in/p0-1,mc_exit_before=px(x-1),sym=t['sym'],tok=t['token'],entry=e,hold=x-e,ret=t['ret'],sol=t['buy_q'],pnl=t['sell_q']-t['buy_q'],nb=t['n_buys'],ns=t['n_sells'],
        mc=p0,age=(e-born) if born else None,migrated=(mig is not None and mig<e),
        r15=p0/p15-1,r60=p0/p60-1,r300=p0/p300-1,under_hi5=p0/hi5-1,pos5=(p0-lo5)/(hi5-lo5) if hi5>lo5 else 0.5,
        v60=v60,v300=v300,vratio=(vol([r for r in b60 if r[0]>=e-15])/v60) if v60>0 else None,buyshare60=(bv60/v60) if v60 else None,
        buyers60=buyers60,sellers60=sellers60,buyers300=buyers300,kol_before=kol_b,kol_after=kol_b_after,
        max_up=mx/p0-1,max_dn=mn/p0-1,rep9=rep(9,9),rep11=rep(11,11),rep0=rep(0,0,0.0),rep9_0c=rep(9,9,0.0))
def load(tf,ef):
    trips={f"{t['token']}:{t['entry']}":t for t in json.load(open(tf))}
    out=[];seen=set()
    for l in open(ef):
        d=json.loads(l); t=trips.get(d['key'])
        if not t or d['key'] in seen: continue
        seen.add(d['key'])
        f=feats(t,d)
        if f: out.append(f)
    return out
