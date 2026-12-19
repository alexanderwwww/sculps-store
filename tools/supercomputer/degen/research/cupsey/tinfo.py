import json
from ev import ev
toks=sorted({t['token'] for t in json.load(open('trips_all.json')) if t['quote']=='SOL'})
db={}
for i in range(0,len(toks),60):
    ch=toks[i:i+60]
    js='(async()=>{const L=%s;const C=[];for(let i=0;i<L.length;i+=5)C.push(L.slice(i,i+5));const R=await Promise.all(C.map(async c=>{try{const r=await fetch("/api/v1/mutil_window_token_info?"+window.__q,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({chain:"sol",addresses:c})});const j=await r.json();return (j.data||[]).map(d=>[d.address,d.creation_timestamp,d.open_timestamp,d.migrated_timestamp])}catch(e){return []}}));return JSON.stringify(R.flat())})()'%json.dumps(ch)
    try:
        for a,c,o,m in json.loads(ev(js)['result']['value']): db[a]=dict(created=c,open=o,migrated=m)
    except Exception as e: print('err',e)
    print(i,len(db),flush=True)
json.dump(db,open('tinfo.json','w')); print(len(toks),len(db), sum(1 for v in db.values() if v['migrated']))
