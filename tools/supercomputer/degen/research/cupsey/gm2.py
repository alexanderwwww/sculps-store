import json,time,sys
from ev import ev
JS='''(async()=>{let cur=%s;const rows=[];let code=0;
for(let i=0;i<%d;i++){let u=window.__u.replace(/type=buy.*?&device_id/,"type=buy&type=sell&device_id");
if(cur) u+="&cursor="+encodeURIComponent(cur);
let j=null;for(let k=0;k<3&&!j;k++){try{const r=await fetch(u);if(r.status==200)j=await r.json();}catch(e){}}
if(!j||!j.data)break;const a=j.data.activities||[];
for(const x of a)rows.push([x.tx_hash,x.timestamp,x.event_type,x.token.address,x.token.symbol,x.token_amount,x.quote_amount,x.cost_usd,x.price_usd,x.quote_token&&x.quote_token.symbol,x.launchpad,x.launchpad_platform,x.priority_fee,x.tip_fee,x.dex_native]);
cur=j.data.next; if(!cur||!a.length||a[a.length-1].timestamp<%d)break;}
return JSON.stringify({next:cur,rows})})()'''
cur,cut,outf,tag=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]
out=open(outf,'a')
while True:
    v=json.loads(ev(JS%(json.dumps(cur),12,cut))['result']['value'])
    for r in v['rows']: out.write(json.dumps(r)+'\n')
    out.flush(); last=v['rows'][-1][1] if v['rows'] else 0
    print(len(v['rows']),time.strftime('%m-%d %H:%M',time.gmtime(last)),v['next'],flush=True)
    open(tag+'.cur','w').write(str(v['next'])); cur=v['next']
    if not cur or not v['rows'] or last<cut: break
