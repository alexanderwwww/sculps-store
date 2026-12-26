# ΑΠΟΛΛΩΝ
# Run: python3 -I .claude/skills/sweep-fvg/backtest.py   (Hyperliquid candles, taker fees both ways + slippage)
# Sweep + FVG retest (the AlgoVistra reel), tested on Hyperliquid candles with real costs.
import json, sys, time, urllib.request, random
def post(b):
    r=urllib.request.Request("https://api.hyperliquid.xyz/info",data=json.dumps(b).encode(),headers={"content-type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=30))
def candles(coin, iv, days):
    ms={"5m":3e5,"15m":9e5,"1h":3.6e6}[iv]; end=int(time.time()*1000); out=[]; start=end-int(days*864e5)
    while start<end:
        c=post({"type":"candleSnapshot","req":{"coin":coin,"interval":iv,"startTime":start,"endTime":end}})
        if not c: break
        out+= [x for x in c if not out or x["t"]>out[-1]["t"]]; nxt=c[-1]["t"]+int(ms)
        if nxt<=start or len(c)<10: break
        start=nxt
    return [(x["t"],float(x["o"]),float(x["h"]),float(x["l"]),float(x["c"])) for x in out]
COST=0.00045*2+0.0002   # taker in and out + slippage, as a fraction of price
def run(C, N=20, K=5, M=30, side_filter=None, minrisk=0.0):
    trades=[]; i=N
    while i < len(C)-3:
        t,o,h,l,c=C[i]; lows=[x[3] for x in C[i-N:i]]; highs=[x[2] for x in C[i-N:i]]
        for side in ("long","short"):
            if side_filter and side!=side_filter: continue
            if side=="long": swept = l < min(lows) and c > min(lows); ext=l; target=max(highs)
            else: swept = h > max(highs) and c < max(highs); ext=h; target=min(lows)
            if not swept: continue
            # the impulse leaves a 3-candle FVG within K candles after the sweep
            gap=None
            for j in range(i+1, min(i+1+K, len(C)-1)):
                a,b=C[j-1],C[j+1]
                if side=="long" and b[3] > a[2]: gap=(a[2], b[3], j+1); break     # bottom, top
                if side=="short" and b[2] < a[3]: gap=(b[2], a[3], j+1); break    # bottom, top
            if not gap: continue
            bot,top,k0=gap; found=None
            for k in range(k0+1, min(k0+1+M, len(C))):
                tk,ok,hk,lk,ck=C[k]
                if side=="long":
                    if ck < bot: break                      # closed through the gap: setup off
                    if lk <= top and ck >= bot: found=(k,ck); break
                else:
                    if ck > top: break
                    if hk >= bot and ck <= top: found=(k,ck); break
            if not found: continue
            k,entry=found; stop=ext; tgt=target
            if (side=="long" and not (stop<entry<tgt)) or (side=="short" and not (tgt<entry<stop)): continue
            risk=abs(entry-stop)
            if risk/entry < minrisk: continue
            res=None
            for m in range(k+1, len(C)):
                _,_,hm,lm,_=C[m]
                if side=="long":
                    if lm<=stop: res=-1; break
                    if hm>=tgt: res=(tgt-entry)/risk; break
                else:
                    if hm>=stop: res=-1; break
                    if lm<=tgt: res=(entry-tgt)/risk; break
            if res is None: continue
            trades.append((side, res - COST*entry/risk, abs(tgt-entry)/risk, C[k][0], res, risk/entry))
            i=k; break
        i+=1
    return trades
def stats(tr):
    if not tr: return "0 trades"
    r=[x[1] for x in tr]; w=sum(1 for x in r if x>0)
    g=[x[4] for x in tr]; rp=sorted(x[5] for x in tr)
    return f"gross {sum(g)/len(g):+.2f}R, median stop {rp[len(rp)//2]*100:.2f}% | {len(tr)} trades, win {w/len(tr):.0%}, avg {sum(r)/len(r):+.2f}R net, total {sum(r):+.1f}R, avg planned R:R {sum(x[2] for x in tr)/len(tr):.1f}"
def baseline(C, tr, seed=7):
    # same count, same R:R and same stop distance in %, random entry times and random side: the bar to beat
    random.seed(seed); out=[]
    for side,_,rr,_,_,_ in tr:
        for _ in range(20):
            k=random.randrange(50,len(C)-50); e=C[k][4]; risk=e*0.004; s=random.choice((1,-1))
            stop=e-s*risk; tgt=e+s*rr*risk; res=None
            for m in range(k+1,len(C)):
                hm,lm=C[m][2],C[m][3]
                if (s==1 and lm<=stop) or (s==-1 and hm>=stop): res=-1; break
                if (s==1 and hm>=tgt) or (s==-1 and lm<=tgt): res=rr; break
            if res is not None: out.append(res-COST*e/risk); break
    return sum(out)/len(out) if out else 0
for coin in ["BTC","ETH","SOL"]:
    for iv,days in [("5m",17),("15m",50),("1h",200)]:
        C=candles(coin,iv,days)
        for mr in (0.0, 0.004):
            tr=run(C, minrisk=mr)
            print(f"{coin} {iv} {days}d stop>={mr*100:.1f}%: {stats(tr)}")
