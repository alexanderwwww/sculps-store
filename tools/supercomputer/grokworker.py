#!/usr/bin/env python3
"""Grok worker (24 Nov 2026, Alex: "Grok is on it, right? He's scalping X?").
Feeds Grok Supercomputer (Alex's grok.com chat, background tab, skill grok-supercomputer) the meme engine's questions and writes
his verdicts where the engine reads them:
  - every coin the engine queues in /tmp/degen-grok-ask.txt  -> "MEME <CA>"  -> play / wait / avoid
  - every 15 min "HOT": coins he calls risk high              -> avoid
Verdicts go to /tmp/degen-grok-veto.json {mint: {verdict, at, why}} (engine.py _grok, 6 h cache). Never fronts the tab."""
import json, os, re, time, urllib.request

LINE = "https://daytrader.gardenbuddystore.workers.dev/agent/cmd?wait=%d"
CHAT = "grok.com/c/a7ccf20f-133d-4953-a18a-5702deaf3a66"
TMP = os.environ.get("DEGEN_TMP", "/tmp")
ASK, VETO, DONE = (os.path.join(TMP, f) for f in ("degen-grok-ask.txt", "degen-grok-veto.json", "degen-grok-done.txt"))
CA = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")

def log(m): print(time.strftime("%H:%M:%S"), m, flush=True)

def cmd(c, w=25):
    r = urllib.request.urlopen(urllib.request.Request(LINE % w, json.dumps(c).encode(),
        {"content-type": "application/json", "user-agent": "x"}), timeout=w + 15)
    j = json.load(r); return j.get("result", j) or {}  # an empty answer from the line is {} (crashed the worker once)

def tab():
    for t in cmd({"type": "tabs"}, 15).get("tabs", []):
        if CHAT in t["url"]: return t["id"]
    for t in cmd({"type": "tabs"}, 15).get("tabs", []):
        if "grok.com" in t["url"]: return t["id"]
    # never opens a tab (Alex 24 Nov, never-again): an empty "tabs" answer from the line used to open a new Grok tab on
    # every error retry. No Grok tab -> wait and look again (main() and the error path both retry).
    raise RuntimeError("no grok.com tab open (the worker never opens one)")

def ev(T, js): return cmd({"type": "eval", "tab": T, "js": js}, 20).get("value")

def bubbles(T): return ev(T, "document.querySelectorAll('.message-bubble').length") or 0

def ask(T, text, wait=150):
    n0 = bubbles(T)
    js = ("(()=>{const e=document.querySelector('.ProseMirror');if(!e)return 'no editor';e.focus();document.execCommand('selectAll');"
          "document.execCommand('insertText',false,%s);return e.innerText.length})()" % json.dumps(text))
    if ev(T, js) == "no editor": raise RuntimeError("Grok editor not found (signed out?)")
    time.sleep(1.5)
    if ev(T, "(()=>{const b=document.querySelector('button[type=submit],button[aria-label=Submit],button[aria-label=Send]');if(!b)return 0;b.click();return 1})()") != 1:
        raise RuntimeError("Grok send button not found")
    t0, last = time.time(), ""
    while time.time() - t0 < wait:
        time.sleep(6)
        if bubbles(T) >= n0 + 2:
            txt = ev(T, "(()=>{const m=[...document.querySelectorAll('.message-bubble')];return m[m.length-1].innerText})()") or ""
            streaming = ev(T, "!!document.querySelector('button[aria-label=Stop],button[aria-label*=stop i]')")
            if txt and txt == last and not streaming: return txt
            last = txt
    return last

def verdict(txt):
    m = re.search(r"VERDICT\W*\s*(play|wait|avoid)", txt, re.I)
    return m.group(1).lower() if m else None

def save(mint, v, why):
    try: V = json.load(open(VETO))
    except (OSError, ValueError): V = {}
    V[mint] = {"verdict": v, "at": time.time(), "why": why[:300]}
    json.dump(V, open(VETO + ".tmp", "w")); os.replace(VETO + ".tmp", VETO)

def main():
    done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
    while True:
        try: T = tab(); break
        except Exception as e: log(f"no Grok tab yet: {e}"); time.sleep(15)
    last_hot = 0
    log(f"grok worker: tab {T}")
    while True:
        try:
            q = [m for m in (open(ASK).read().split() if os.path.exists(ASK) else []) if m not in done]
            for mint in q[:3]:
                txt = ask(T, f"MEME {mint}")
                v = verdict(txt) or "wait"
                if v == "avoid" and re.search(r"NOTHING FOUND|no (x )?(posts|mentions|callers)", txt, re.I) and not re.search(r"rug|scam|bundl|dev sold|honeypot|phish|botted|drain", txt, re.I):
                    v = "wait"  # audit 24 Nov: "nothing on X" is normal for a fresh $20-100K coin, not a reason to veto
                save(mint, v, txt); done.add(mint); open(DONE, "a").write(mint + "\n")
                log(f"MEME {mint[:8]}: {v}")
            if time.time() - last_hot > 900:
                txt = ask(T, "HOT", 180); last_hot = time.time(); n = 0
                for line in txt.splitlines():
                    c = CA.search(line)
                    if c and re.search(r"rug|scam|honeypot|drain|dev (sold|dump)|bundl", line, re.I): save(c.group(0), "avoid", line); n += 1  # only named rug signs (audit: "risk high" vetoed everything)
                log(f"HOT: {n} coins marked avoid")
        except Exception as e:
            log(f"error: {e}"); time.sleep(20)
            try: T = tab()
            except Exception: pass
        time.sleep(10)

if __name__ == "__main__": main()
