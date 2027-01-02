# GTA money pop-up on WHATEVER tab Alex is looking at, full-screen YouTube included, without switching tabs (Alex 24 Nov: "trade
# in the background, but when I make money still a GTA notification on the screen; I'll watch YouTube full screen").
# Uses pnlfeed's POPUP (Pricedown band, ka-ching) but attaches it inside the full-screen element when there is one.
#   from gtapop import pop; pop("+$4.20", "#5fd35f", "PAID · BLOOM")      python3 gtapop.py "+$1.00" green TEST
import base64, json, os, re, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
SRC = open(os.path.join(HERE, "pnlfeed.py")).read()
POPUP = re.search(r'POPUP = r"""(.*?)"""', SRC, re.S).group(1).replace("document.body.appendChild(band)", "(document.fullscreenElement || document.body).appendChild(band)")
FONT = os.path.join(HERE, "fonts", "pricedown.otf")
def cmd(c, w=20):
    return json.load(urllib.request.urlopen(urllib.request.Request(f"{AG}/cmd?wait={w}", json.dumps(c).encode(), {"content-type": "application/json", "user-agent": "x"}), timeout=w + 15))
def pop(text, color="#5fd35f", sub=""):
    try:
        if os.path.exists(FONT):
            b64 = base64.b64encode(open(FONT, "rb").read()).decode()
            cmd({"type": "eval", "tab": "active", "js": "(async()=>{if(window.__scFont)return 1;const b=Uint8Array.from(atob('" + b64 + "'),c=>c.charCodeAt(0));const f=new FontFace('Pricedown',b.buffer);await f.load();document.fonts.add(f);window.__scFont=1;return 1})()"})
        # Alex 25 Nov: "put a sound, even on loss". Win: three rising notes. Loss: two falling low notes. WebAudio, no file.
        win = color != "#ff4d5e"
        cmd({"type": "eval", "tab": "active", "js": "(()=>{try{const A=window.__scAC||(window.__scAC=new (window.AudioContext||window.webkitAudioContext)());A.resume();"
             "const N=" + ("[[1046,0],[1318,0.12],[1568,0.24]]" if win else "[[330,0],[196,0.22]]") + ",T='" + ("triangle" if win else "sawtooth") + "';"
             "for(const [f,d] of N){const o=A.createOscillator(),g=A.createGain();o.type=T;o.frequency.value=f;g.gain.setValueAtTime(0.0001,A.currentTime+d);"
             "g.gain.exponentialRampToValueAtTime(0.25,A.currentTime+d+0.02);g.gain.exponentialRampToValueAtTime(0.0001,A.currentTime+d+0.35);o.connect(g).connect(A.destination);o.start(A.currentTime+d);o.stop(A.currentTime+d+0.4)}"
             "return A.state}catch(e){return 'sound: '+e}})()"})
        r = cmd({"type": "eval", "tab": "active", "js": POPUP.replace("__ARGS__", ", ".join(json.dumps(x) for x in (text, color, sub)))})
        return (r.get("result") or {}).get("value", r.get("result"))
    except Exception as e: return f"popup failed: {e}"
if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "+$1.00"; col = {"green": "#5fd35f", "red": "#ff4d5e"}.get(sys.argv[2] if len(sys.argv) > 2 else "green", "#5fd35f")
    print(pop(t, col, sys.argv[3] if len(sys.argv) > 3 else "PAID"))
