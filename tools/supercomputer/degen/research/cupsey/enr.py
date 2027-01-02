import json,sys,time,os
from ev import ev
JS='''(async()=>{const q=window.__q;const tok="%s",e=%d,x=%d;
const res={};
async function J(u){for(let i=0;i<3;i++){try{const r=await fetch(u+(u.includes("?")?"&":"?")+q);if(r.status==200)return await r.json();}catch(err){} await new Promise(s=>setTimeout(s,800));}return null}
const k=[];let f=e-600;const end=x+180;
while(f<end){const j=await J(`/api/v1/token_mcap_candles/sol/${tok}?resolution=1s&from=${f*1000}&to=${Math.min(end,f+900)*1000}&limit=1000`);const l=(j&&j.data&&j.data.list)||[];for(const c of l)k.push([c.time/1000|0,+c.open,+c.high,+c.low,+c.close,+c.volume]);f+=900;}
res.k=k;
const tr=[];let to=e+3;
for(let p=0;p<10;p++){const j=await J(`/vas/api/v1/token_trades/sol/${tok}?limit=50&from=${e-300}&to=${to}`);const h=(j&&j.data&&j.data.history)||[];for(const t of h)tr.push([t.timestamp,t.event,t.maker,+t.amount_usd,(t.maker_tags||[]).join("|"),(t.maker_token_tags||[]).join("|")]);if(h.length<50)break;to=h[h.length-1].timestamp; if(to<=e-300)break;}
res.t=tr;
const tr2=[];let to2=x+3;
for(let p=0;p<8;p++){const j=await J(`/vas/api/v1/token_trades/sol/${tok}?limit=50&from=${e+1}&to=${to2}`);const h=(j&&j.data&&j.data.history)||[];for(const t of h)tr2.push([t.timestamp,t.event,t.maker,+t.amount_usd,(t.maker_tags||[]).join("|"),(t.maker_token_tags||[]).join("|")]);if(h.length<50)break;to2=h[h.length-1].timestamp;if(to2<=e+1)break;}
res.t2=tr2;
return JSON.stringify(res)})()'''
def one(t):
    r=ev(JS%(t['token'],t['entry'],t['exit']))
    return json.loads(r['result']['value'])
if __name__=='__main__':
    trips=json.load(open(sys.argv[1])); out=sys.argv[2]
    done=set()
    if os.path.exists(out): done={json.loads(l)['key'] for l in open(out)}
    f=open(out,'a')
    for t in trips:
        if t['quote']!='SOL': continue
        key=f"{t['token']}:{t['entry']}"
        if key in done: continue
        t0=time.time()
        try: d=one(t)
        except Exception as ex: print('err',key,ex,flush=True); continue
        d['key']=key; f.write(json.dumps(d)+'\n'); f.flush()
        print(t['sym'],len(d['k']),len(d['t']),len(d['t2']),round(time.time()-t0,1),flush=True)
