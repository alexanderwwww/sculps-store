# One-time cursor step: put the X Scalper indicator (tools/supercomputer/pine/x-scalper.pine) on Alex's TradingView chart and
# keep it there: open the Pine Editor, paste the script, save it as "X Scalper", add it to the chart, read the editor's own
# error lines (reported back word for word, never guessed around), check the chart legend shows it, save the layout.
# TO VERIFY ON THE FIRST LIVE RUN (built 24 Nov from the words a person sees, proven only on the simulation's stand-in):
#   the "Pine Editor" tab, the editor box (Monaco: window.monaco model first, the editor's textarea second), the "Save" button
#   and its name dialog, "Add to chart", the error lines (.pine-console / [class*=console] / role=log), the legend text,
#   the layout save (Ctrl+S). Run `python3 x/run.py --probe` first: it reports what it finds for each of these without clicking.
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core
from core import CursorError
NAME = "X Scalper"
SET_JS = r"""((src) => { try { const m = window.monaco && window.monaco.editor && window.monaco.editor.getModels && window.monaco.editor.getModels();
  if (m && m.length) { m[m.length - 1].setValue(src); return 'monaco'; } } catch (e) {}
 const ta = [...document.querySelectorAll('textarea')].find(t => t.offsetParent && /pine|editor|inputarea/i.test((t.className || '') + (t.closest('[class*=editor],[data-name*=editor]') ? ' editor' : '')));
 if (ta) { const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set; set.call(ta, src); ta.dispatchEvent(new Event('input', { bubbles: true })); return 'textarea'; }
 return null; })(__SRC__)"""
ERR_JS = r"""JSON.stringify([...document.querySelectorAll('[class*=console] *,[role=log] *,[class*=error-line]')].filter(e => e.offsetParent && !e.children.length && /error|cannot|undeclared|mismatched|syntax/i.test(e.textContent)).map(e => e.textContent.trim()).slice(0, 10))"""

def main(host=None):
    host = host or os.environ.get("X_TV_HOST") or core.settings()["accounts"]["tvpaper"]["host"]
    src = open(os.path.join(core.SC, "pine", "x-scalper.pine")).read()
    do = lambda c, what, w=20: core.must(core.line({"host": host, **c}, w), what)
    J = lambda ev, **kw: core.journal("pine", ev, **kw)
    try:
        with core.Lock("tvpaper"):
            t = do({"type": "read", "selector": "body", "max": 30000}, "read TradingView").get("text", "")
            if NAME in t and "Pine Editor" in t and do({"type": "eval", "js": "!!document.querySelector('[data-name=legend] , [class*=legend]') && /X Scalper/.test((document.querySelector('[data-name=legend]')||document.querySelector('[class*=legend]')).innerText)"}, "legend").get("value"):
                J("already_on"); print("X Scalper is already on the chart"); return 0
            do({"type": "click", "text": "Pine Editor"}, "open the Pine Editor"); time.sleep(2)
            how = do({"type": "eval", "js": SET_JS.replace("__SRC__", json.dumps(src))}, "paste the script").get("value")
            if not how: raise CursorError("no Pine editor box found (neither monaco nor its textarea)")
            time.sleep(1); do({"type": "click", "text": "Save"}, "save the script"); time.sleep(1.5)
            body = do({"type": "read", "selector": "body", "max": 30000}, "read").get("text", "")
            if "Script name" in body or "Save script" in body:
                do({"type": "fill", "selector": "[role=dialog] input", "value": NAME}, "name the script")
                do({"type": "click", "text": "Save", "within": "[role=dialog]"}, "confirm the name"); time.sleep(1.5)
            do({"type": "click", "text": "Add to chart"}, "add to chart"); time.sleep(3)
            errs = json.loads(do({"type": "eval", "js": ERR_JS}, "read compile errors").get("value") or "[]")
            if errs: J("compile_errors", errors=errs); print("COMPILE ERRORS (from TradingView):", *errs, sep="\n  "); return 2
            on = do({"type": "eval", "js": "(()=>{const l=document.querySelector('[data-name=legend]')||document.querySelector('[class*=legend]');return !!l&&/X Scalper/.test(l.innerText)})()"}, "legend").get("value")
            if not on: J("not_on_chart"); print("NOT CONFIRMED: X Scalper is not in the chart legend"); return 3
            do({"type": "key", "keys": ["Control", "s"]}, "save the layout"); time.sleep(1.5)
            J("installed", how=how); print("X Scalper is on the chart and the layout is saved"); return 0
    except (CursorError, core.Busy) as e: J("failed", error=str(e)); print("STOPPED:", e); return 1

if __name__ == "__main__": sys.exit(main())
