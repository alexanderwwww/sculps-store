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

# Desk 25 Nov: the old reader waited for the bubble COUNT to grow by 2. grok.com keeps only ~9 bubbles in the page (a long chat
# is virtualized: the live tab showed 9), so after the first hour the count never grew, every MEME timed out at 150 s and the
# empty answer was saved as "wait" (63 of 63 "wait" verdicts had no text). Now: find OUR question in the page and read the
# bubble after it, once the text is stable and the stop button is gone. An empty read is never saved as a verdict.
READ = ("(()=>{const m=[...document.querySelectorAll('.message-bubble')].map(x=>x.innerText);const q=%s;"
        "for(let i=m.length-2;i>=0;i--){const s=m[i].replace(/^You\\s*/,'').trim();if(s===q||(q.length>80&&s.startsWith(q.slice(0,80))))return m[i+1]||''}return ''})()")

# 25 Nov 22:15 UTC: since ~06:30 UTC 95% of MEME answers were saved as "wait" with the text "Grok": the bubble after our question
# held only Grok's name label, no answer. The page said why: "You've hit your weekly limit. Resets November 30". The reader took
# the empty bubble as a stable answer, called it "wait" and marked the coin done for good. Now an answer with no body is no answer,
# and the limit banner stops the asking (status in degen-grok-status.json) instead of filling the veto file with fake waits.
STATUS = os.path.join(TMP, "degen-grok-status.json")
LIMIT_JS = ("(()=>{const m=document.body.innerText.match(/You.ve hit your[^\\n]{0,40}limit[\\s\\S]{0,120}/i);"
            "return m?m[0].replace(/\\s+/g,' ').slice(0,160):''})()")
class GrokLimit(Exception): pass

def body(txt):
    """The answer without Grok's name label and the "Thought for 3s" line; '' when Grok wrote nothing."""
    t = re.sub(r"^\s*Grok\s*", "", txt or "")
    return re.sub(r"^\s*Thought for[^\n]*\n?", "", t).strip()

def limit(T):
    m = ev(T, LIMIT_JS) or ""
    if m: raise GrokLimit(m)

def status(state, why=""):
    try: json.dump({"state": state, "why": why, "at": time.time()}, open(STATUS + ".tmp", "w")); os.replace(STATUS + ".tmp", STATUS)
    except OSError: pass

def ask(T, text, wait=150):
    limit(T)  # a capped Grok answers nothing: do not send
    before = ev(T, READ % json.dumps(text)) or ""  # an older answer to the same command (HOT, FRESH) must not count as new
    js = ("(()=>{const e=document.querySelector('.ProseMirror');if(!e)return 'no editor';e.focus();document.execCommand('selectAll');"
          "document.execCommand('insertText',false,%s);return e.innerText.length})()" % json.dumps(text))
    if ev(T, js) == "no editor": raise RuntimeError("Grok editor not found (signed out?)")
    time.sleep(1.5)
    if ev(T, "(()=>{const b=document.querySelector('button[type=submit],button[aria-label=Submit],button[aria-label=Send]');if(!b)return 0;b.click();return 1})()") != 1:
        raise RuntimeError("Grok send button not found")
    t0, last = time.time(), ""
    while time.time() - t0 < wait:
        time.sleep(4)
        txt = ev(T, READ % json.dumps(text)) or ""
        if not body(txt) or txt == before:
            if not body(txt): limit(T)
            continue
        streaming = ev(T, "!!document.querySelector('button[aria-label=Stop],button[aria-label*=stop i]')")
        if txt == last and not streaming: return txt
        last = txt
    return last if last != before and body(last) else ""

def verdict(txt):
    m = re.search(r"VERDICT\W*\s*(play|wait|avoid)", txt, re.I)
    return m.group(1).lower() if m else None

def save(mint, v, why):
    try: V = json.load(open(VETO))
    except (OSError, ValueError): V = {}
    V[mint] = {"verdict": v, "at": time.time(), "why": why[:300]}
    json.dump(V, open(VETO + ".tmp", "w")); os.replace(VETO + ".tmp", VETO)

PLAY = os.path.join(TMP, "degen-grok-play.json")
CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "degen", "settings.json")

def grok_cfg():
    """settings.json "grok" block (desk 25 Nov): fresh_every_s (0 = off), hot_every_s, meme_per_loop."""
    try: return {"fresh_every_s": 300, "hot_every_s": 900, "meme_per_loop": 3, **json.load(open(CFG)).get("grok", {})}
    except (OSError, ValueError): return {"fresh_every_s": 300, "hot_every_s": 900, "meme_per_loop": 3}

def save_play(mint, line, cmd):
    """Grok's active picks, time-stamped, for the GROK book's forward test (joined to recordings / GeckoTerminal later).
    The engine does NOT trade them: no play list has passed the proof gate yet."""
    try: P = json.load(open(PLAY))
    except (OSError, ValueError): P = {}
    P.setdefault(mint, []).append({"at": time.time(), "cmd": cmd, "line": line[:300]})
    json.dump(P, open(PLAY + ".tmp", "w")); os.replace(PLAY + ".tmp", PLAY)

def picks(txt, cmd):
    n = 0
    for line in txt.splitlines():
        c = CA.search(line)
        if not c: continue
        v = re.search(r"VERDICT\W*\s*(play|avoid)", line, re.I)
        if v and v.group(1).lower() == "play": save_play(c.group(0), line, cmd); n += 1
        elif re.search(r"rug|scam|honeypot|drain|dev (sold|dump)|bundl|serial", line, re.I): save(c.group(0), "avoid", line)
    return n

def main():
    done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
    while True:
        try: T = tab(); break
        except Exception as e: log(f"no Grok tab yet: {e}"); time.sleep(15)
    last_hot = last_fresh = 0
    log(f"grok worker: tab {T}")
    while True:
        G = grok_cfg()
        try:
            q = [m for m in (open(ASK).read().split() if os.path.exists(ASK) else []) if m not in done]
            for mint in q[:G["meme_per_loop"]]:
                txt = ask(T, f"MEME {mint}")
                if not txt: log(f"MEME {mint[:8]}: no answer read, asked again later"); continue  # never a fake "wait"
                v = verdict(txt) or "wait"
                if v == "avoid" and re.search(r"NOTHING FOUND|no (x )?(posts|mentions|callers)", txt, re.I) and not re.search(r"rug|scam|bundl|dev sold|honeypot|phish|botted|drain", txt, re.I):
                    v = "wait"  # audit 24 Nov: "nothing on X" is normal for a fresh $20-100K coin, not a reason to veto
                save(mint, v, txt); done.add(mint); open(DONE, "a").write(mint + "\n")
                if v == "play": save_play(mint, txt, "MEME")
                log(f"MEME {mint[:8]}: {v}")
            if G["fresh_every_s"] and time.time() - last_fresh > G["fresh_every_s"]:
                txt = ask(T, "FRESH", 180); last_fresh = time.time()
                log(f"FRESH: {picks(txt, 'FRESH') if txt else 'no answer read'} play")
            if G["hot_every_s"] and time.time() - last_hot > G["hot_every_s"]:
                txt = ask(T, "HOT", 180); last_hot = time.time()
                log(f"HOT: {picks(txt, 'HOT') if txt else 'no answer read'} play")
            status("ok")
        except GrokLimit as e:
            log(f"Grok is capped, nothing asked: {e}"); status("limit", str(e)); time.sleep(900); continue
        except Exception as e:
            log(f"error: {e}"); time.sleep(20)
            try: T = tab()
            except Exception: pass
        time.sleep(10)

if __name__ == "__main__": main()
