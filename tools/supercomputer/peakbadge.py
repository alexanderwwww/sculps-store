#!/usr/bin/env python3
"""Countdown badge on top of whatever Alex watches (Alex 25 Nov 09:35: "put on top of my screen on YouTube how many hours
for crypto to start trading for the highest volume"). Highest volume = 15:00-19:00 Athens (btc-whales skill: 29% of all BTC
volume in those 4 hours over 6 years, 17:00 alone 6.8%). Injected into the active tab; follows full screen; re-run to re-add
after a reload (idempotent)."""
import json, sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
import gtapop
JS = r"""(()=>{const ID='__peakBadge';let b=document.getElementById(ID);
if(!b){b=document.createElement('div');b.id=ID;b.style.cssText='position:fixed;top:64px;left:50%;transform:translateX(-50%);z-index:2147483647;padding:6px 14px;border-radius:14px;font:600 15px/1.2 -apple-system,Segoe UI,sans-serif;color:#fff;background:rgba(0,0,0,.72);backdrop-filter:blur(6px);pointer-events:none;letter-spacing:.2px';}
const host=()=>document.fullscreenElement||document.body;if(b.parentNode!==host())host().appendChild(b);
if(!window.__peakT){document.addEventListener('fullscreenchange',()=>{const x=document.getElementById(ID);if(x)host().appendChild(x)});
window.__peakT=setInterval(()=>{const x=document.getElementById(ID);if(!x)return;
const p=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Athens',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).formatToParts(new Date());
const g=k=>+p.find(q=>q.type===k).value;const s=g('hour')*3600+g('minute')*60+g('second');const A=15*3600,B=19*3600;
const f=d=>{const h=Math.floor(d/3600),m=Math.floor(d%3600/60);return (h?h+'h ':'')+m+'m'};
if(s>=A&&s<B){x.textContent='🔥 Crypto peak volume NOW · ends in '+f(B-s);x.style.background='rgba(200,40,40,.8)'}
else{const d=s<A?A-s:A+86400-s;x.textContent='⏱ '+f(d)+' to crypto peak volume (15:00–19:00 Athens)';x.style.background='rgba(0,0,0,.72)'}},1000)}
return 'badge on'})()"""
if __name__ == "__main__":
    r = gtapop.cmd({"type": "eval", "tab": "active", "js": JS})
    print((r.get("result") or {}).get("value", r))
