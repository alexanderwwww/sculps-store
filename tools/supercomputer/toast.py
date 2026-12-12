#!/usr/bin/env python3
"""Small GTA-style money toasts on the right side of whatever Alex watches (Alex 25 Nov 12:30: "1,000 trades = 1,000
notifications on my screen; make the notification smaller and on the side, like the timer, like you earn money on GTA").
A stack on the right edge, newest on top, each one 6 s, silent (sound off by Alex; window.__toastSound = 1 brings it back). Follows full screen.
  from toast import toast; toast("+0.024 SOL · +$1.70", "#5fd35f", "PAID · BONK · r4 · total +0.31")
  python3 toast.py "+0.01 SOL" green "TEST"
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gtapop

JS = r"""((t,col,sub)=>{const H=()=>document.fullscreenElement||document.body;
let S=document.getElementById('__toastStack');
if(!S){S=document.createElement('div');S.id='__toastStack';S.style.cssText='position:fixed;right:18px;top:50%;transform:translateY(-50%);z-index:2147483647;display:flex;flex-direction:column;gap:10px;align-items:flex-end;pointer-events:none';
 if(!window.__toastFS){window.__toastFS=1;document.addEventListener('fullscreenchange',()=>{const x=document.getElementById('__toastStack');if(x)H().appendChild(x)})}}
if(S.parentNode!==H())H().appendChild(S);
const d=document.createElement('div');d.style.cssText='background:rgba(0,0,0,.78);border-left:8px solid '+col+';border-radius:20px;padding:14px 24px;min-width:380px;max-width:560px;box-shadow:0 6px 22px rgba(0,0,0,.45);opacity:0;transform:translateX(40px);transition:all .25s ease-out';
const a=document.createElement('div');a.textContent=t;a.style.cssText="font:400 52px/1.05 Pricedown,Impact,sans-serif;color:"+col+";letter-spacing:.5px;text-shadow:0 2px 0 #000";
const b=document.createElement('div');b.textContent=sub;b.style.cssText='font:800 20px/1.3 -apple-system,Segoe UI,sans-serif;color:#eee;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis';
d.appendChild(a);d.appendChild(b);S.insertBefore(d,S.firstChild);
while(S.children.length>4)S.removeChild(S.lastChild);
requestAnimationFrame(()=>{d.style.opacity=1;d.style.transform='none'});
setTimeout(()=>{d.style.opacity=0;d.style.transform='translateX(40px)';setTimeout(()=>d.remove(),300)},6000);
if(window.__toastSound)try{const A=window.__scAC||(window.__scAC=new (window.AudioContext||window.webkitAudioContext)());A.resume();const win=col!=='#ff4d5e';
 const N=win?[[988,0],[1319,.09],[1976,.18]]:[[330,0],[220,.18],[147,.36]];for(const [f,dl] of N){const o=A.createOscillator(),g=A.createGain();o.type='square';o.frequency.value=f;
 g.gain.setValueAtTime(.0001,A.currentTime+dl);g.gain.exponentialRampToValueAtTime(.7,A.currentTime+dl+.02);g.gain.exponentialRampToValueAtTime(.0001,A.currentTime+dl+.45);o.connect(g).connect(A.destination);o.start(A.currentTime+dl);o.stop(A.currentTime+dl+.5)}}catch(e){}
return window.__scFont?'toast':'toast nofont'})(__ARGS__)"""

def toast(text, color="#5fd35f", sub=""):
    try:
        r = gtapop.cmd({"type": "eval", "tab": "active", "js": JS.replace("__ARGS__", ", ".join(json.dumps(x) for x in (text, color, sub)))})
        v = (r.get("result") or {}).get("value", r.get("result"))
        # inspector round 9: the Pricedown font was only ever loaded by gtapop.pop, so after a page reload (YouTube) every toast
        # fell back to Impact. The toast says when the page has no font; it is loaded then (once per page) and swaps in live.
        if v == "toast nofont" and os.path.exists(gtapop.FONT):
            import base64
            b64 = base64.b64encode(open(gtapop.FONT, "rb").read()).decode()
            gtapop.cmd({"type": "eval", "tab": "active", "js": "(async()=>{if(window.__scFont)return 1;const b=Uint8Array.from(atob('" + b64 + "'),c=>c.charCodeAt(0));const f=new FontFace('Pricedown',b.buffer);await f.load();document.fonts.add(f);window.__scFont=1;return 1})()"})
            v = "toast"
        return v
    except Exception as e: return f"toast failed: {e}"

if __name__ == "__main__":
    col = {"green": "#5fd35f", "red": "#ff4d5e", "blue": "#4da3ff"}.get(sys.argv[2] if len(sys.argv) > 2 else "green", "#5fd35f")
    print(toast(sys.argv[1] if len(sys.argv) > 1 else "+0.01 SOL", col, sys.argv[3] if len(sys.argv) > 3 else "TEST"))
