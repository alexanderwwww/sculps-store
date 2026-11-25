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
if __name__ == "__main__":
    r = gtapop.cmd({"type": "eval", "tab": "active", "js": JS})
    print((r.get("result") or {}).get("value", r))
