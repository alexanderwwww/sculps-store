import json,sys,time,os
from ev import ev
from enr import JS as ONE
body=ONE.strip()[len('(async()=>{'):-len('})()')]
FN='async function one(tok,e,x){const q=window.__q;'+body.split('const q=window.__q;const tok="%s",e=%d,x=%d;',1)[1]+'}'
FN=FN.replace('return JSON.stringify(res)','return res')
trips=[t for t in json.load(open(sys.argv[1])) if t['quote']=='SOL']; out=sys.argv[2]
done=set()
if os.path.exists(out): done={json.loads(l)['key'] for l in open(out)}
todo=[t for t in trips if f"{t['token']}:{t['entry']}" not in done]
f=open(out,'a'); B=6
for i in range(0,len(todo),B):
    ch=todo[i:i+B]; t0=time.time()
    js='(async()=>{'+FN+';const L='+json.dumps([[t['token'],t['entry'],t['exit']] for t in ch])+';const R=await Promise.all(L.map(a=>one(a[0],a[1],a[2])));return JSON.stringify(R)})()'
    try: R=json.loads(ev(js)['result']['value'])
    except Exception as ex: print('err',ex,flush=True); continue
    for t,d in zip(ch,R):
        d['key']=f"{t['token']}:{t['entry']}"; f.write(json.dumps(d)+'\n')
    f.flush(); print(i+len(ch),len(todo),round(time.time()-t0,1),flush=True)
