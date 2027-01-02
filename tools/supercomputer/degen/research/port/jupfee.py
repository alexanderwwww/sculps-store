import json, time, urllib.request, urllib.error
SOL="So11111111111111111111111111111111111111112"
def q(i,o,amt,dex=None):
    u=f"https://lite-api.jup.ag/swap/v1/quote?inputMint={i}&outputMint={o}&amount={amt}&slippageBps=500&onlyDirectRoutes=true"+(f"&dexes={urllib.parse.quote(dex)}" if dex else "")
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-client/1.0"}),timeout=20))
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(3*(k+1)); continue
            return {"err":e.code, "body": e.read()[:200].decode(errors="ignore")}
        except Exception as e: time.sleep(2)
import urllib.parse
out=[]
for m,mcs in json.load(open("ammmints.json")):
    a=q(SOL,m,100_000_000); time.sleep(1.6)
    if not a or "outAmount" not in a: print(m[:6], a and str(a)[:150]); continue
    labels=[r["swapInfo"]["label"] for r in a["routePlan"]]
    fee_in=[(r["swapInfo"].get("feeAmount"), r["swapInfo"].get("feeMint")) for r in a["routePlan"]]
    b=q(m,SOL,a["outAmount"]); time.sleep(1.6)
    if not b or "outAmount" not in b: continue
    rt=1-int(b["outAmount"])/1e8
    tok=int(a["outAmount"]); 
    print(m[:6], labels, "rt %.3f%%"%(rt*100), "impact", a.get("priceImpactPct"), "fee", fee_in, "mc_sol@rec", mcs, flush=True)
    out.append(dict(m=m,labels=labels,rt=rt,impact=a.get("priceImpactPct"),mc_sol_now=0.1/(tok/1e6)*1e9))
json.dump(out,open("jupfee.json","w"))
