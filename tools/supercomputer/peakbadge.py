#!/usr/bin/env python3
"""Countdown badge on top of whatever Alex watches (Alex 25 Nov 09:35: "put on top of my screen on YouTube how many hours
for crypto to start trading for the highest volume"). Highest volume = 15:00-19:00 Athens (btc-whales skill: 29% of all BTC
volume in those 4 hours over 6 years, 17:00 alone 6.8%). Injected into the active tab; follows full screen; re-run to re-add
after a reload (idempotent)."""
import json, sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
import gtapop
JS = r"""(()=>{const ID='__peakBadge';window.__peakCSS='position:fixed;top:50%;left:24px;transform:translateY(-50%);z-index:2147483647;padding:18px 26px;border-radius:22px;font:800 46px/1.1 -apple-system,Segoe UI,sans-serif;color:#fff;background:rgba(0,0,0,.78);backdrop-filter:blur(8px);pointer-events:none;max-width:360px;white-space:pre-line;text-align:left;box-shadow:0 8px 30px rgba(0,0,0,.5)';let b=document.getElementById(ID);
if(!b){b=document.createElement('div');b.id=ID;}b.style.cssText=window.__peakCSS;
const host=()=>document.fullscreenElement||document.body;if(b.parentNode!==host())host().appendChild(b);
if(!window.__peakFS){window.__peakFS=1;document.addEventListener('fullscreenchange',()=>{const x=document.getElementById(ID);if(x)host().appendChild(x)})}
clearInterval(window.__peakT);{window.__peakT=setInterval(()=>{const x=document.getElementById(ID);if(!x)return;
const p=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Athens',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).formatToParts(new Date());
const g=k=>+p.find(q=>q.type===k).value;const s=g('hour')*3600+g('minute')*60+g('second');const A=15*3600,B=19*3600;
const f=d=>{const h=Math.floor(d/3600),m=Math.floor(d%3600/60);return (h?h+'h ':'')+m+'m'};
if(s>=A&&s<B){x.textContent='🔥 PEAK VOLUME\nNOW\nends in '+f(B-s);x.style.background='rgba(200,40,40,.85)'}
else{const d=s<A?A-s:A+86400-s;x.textContent='⏱ '+f(d)+'\nto crypto\npeak volume\n15:00–19:00';x.style.background='rgba(0,0,0,.78)'}},1000)}
return 'badge on'})()"""
# inspector round 9: the badge lives in the page, so a YouTube reload (or a new tab) wiped it and nothing put it back.
# --watch checks the active tab every 15 s (a read) and injects only when the badge or its clock is gone (up.sh runs it).
CHECK = "(()=>document.getElementById('__peakBadge')&&window.__peakT?'on':'off')()"
# inspector round 10: the watcher evaluated on "active", whatever that tab was: every tab Alex switched to (GMGN, claude.ai,
# TradingView, mail) got the DevTools debugger attached and the 46 px badge injected on its left side. Alex asked for it on
# YouTube. The tab list (a read of URLs, no attach) picks the active YouTube tab(s); only those are read and injected, by tab id,
# so a switch between the list and the eval cannot land it on another tab. Nothing is fronted or clicked.
def yt_active():
    from urllib.parse import urlparse
    T = (gtapop.cmd({"type": "tabs"}, 10).get("result") or {}).get("tabs") or []
    yt = lambda h: h == "youtube.com" or h.endswith(".youtube.com")
    return [t["id"] for t in T if t.get("active") and not t.get("discarded") and yt(urlparse(t.get("url") or "").hostname or "")]
def watch(every=15):
    import time
    err = None
    while True:
        try:
            for tid in yt_active():
                v = (gtapop.cmd({"type": "eval", "tab": tid, "js": CHECK}, 10).get("result") or {}).get("value")
                if v == "off":
                    r = gtapop.cmd({"type": "eval", "tab": tid, "js": JS}, 10)
                    print(time.strftime("%H:%M:%S"), "badge re-added:", (r.get("result") or {}).get("value", r), flush=True)
            err = None
        except Exception as e:
            if str(e)[:60] != err: print(time.strftime("%H:%M:%S"), "badge check failed:", str(e)[:120], flush=True)  # once per new error
            err = str(e)[:60]
        time.sleep(every)
if __name__ == "__main__":
    if "--watch" in sys.argv: watch()
    r = gtapop.cmd({"type": "eval", "tab": "active", "js": JS})
    print((r.get("result") or {}).get("value", r))
