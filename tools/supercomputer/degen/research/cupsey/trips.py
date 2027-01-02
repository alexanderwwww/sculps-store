import json,collections,sys
rows=[json.loads(l) for l in open(sys.argv[1] if len(sys.argv)>1 else 'gm.jsonl')]
seen=set(); R=[]
for r in rows:
    if r[0] in seen: continue
    seen.add(r[0]); R.append(r)
R.sort(key=lambda r:r[1])
by=collections.defaultdict(list)
for r in R: by[r[3]].append(r)
trips=[]
for tok,rs in by.items():
    cur=None
    for r in rs:
        q=float(r[6] or 0); amt=float(r[5] or 0); qs=r[9]
        if r[2]=='buy':
            if cur is None: cur=dict(token=tok,sym=r[4],quote=qs,platform=r[11],entry=r[1],buys=[],sells=[],bought=0,sold=0)
            cur['buys'].append((r[1],q,amt,float(r[8] or 0))); cur['bought']+=amt
        elif cur:
            cur['sells'].append((r[1],q,amt,float(r[8] or 0))); cur['sold']+=amt
            if cur['sold']>=0.97*cur['bought']:
                trips.append(cur); cur=None
    if cur and cur['sells']: cur['open']=True; trips.append(cur)
for t in trips:
    t['buy_q']=sum(b[1] for b in t['buys']); t['sell_q']=sum(s[1] for s in t['sells'])
    t['exit']=t['sells'][-1][0]; t['hold']=t['exit']-t['entry']
    t['ret']=t['sell_q']/t['buy_q']-1 if t['buy_q'] else None
    t['n_sells']=len(t['sells']); t['n_buys']=len(t['buys'])
    t['entry_px']=t['buys'][0][3]
json.dump(trips,open(sys.argv[2] if len(sys.argv)>2 else 'trips.json','w'))
if __name__=='__main__':
    print('rows',len(R),'tokens',len(by),'trips',len(trips))
    print(collections.Counter(t['quote'] for t in trips).most_common(6))
