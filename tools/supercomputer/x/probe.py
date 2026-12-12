# python3 x/run.py --probe : READ-ONLY first look at every venue page through the cursor (no click, no front), so the selectors
# marked "to verify" are checked on Alex's real pages before anything presses a button. Prints one line per check and journals it.
import json, os
import core

FIND = r"""JSON.stringify((() => { const T = (e) => (e.innerText || '').replace(/\s+/g, ' ').trim(); const leaf = [...document.querySelectorAll('button,[role=button],[role=tab],div,span,a,label')].filter(e => e.offsetParent && e.children.length === 0);
 const has = (w) => leaf.some(e => T(e) === w); const r = {}; for (const w of __W__) r[w] = has(w);
 r.url = location.pathname; r.editor = !!(window.monaco && window.monaco.editor) || !!document.querySelector('textarea[class*=inputarea]'); return r; })())"""
CHECKS = {
    "hyperliquid": ["Buy / Long", "Sell / Short", "Market", "Limit", "GTC", "ALO", "Take Profit / Stop Loss", "Place Order", "Open Orders", "Positions", "Cancel", "Reduce Only"],
    "tvpaper": ["Trade", "Positions", "Pine Editor", "Save", "Add to chart", "Close"],
}
def main():
    S = core.settings(); out = []
    for v, words in CHECKS.items():
        host = (os.environ.get("X_HL_HOST") if v == "hyperliquid" else os.environ.get("X_TV_HOST")) or S["accounts"][v]["host"]
        r = core.line({"type": "eval", "host": host, "js": FIND.replace("__W__", json.dumps(words))}, 20)
        try: got = json.loads(r.get("value") or "null")
        except Exception: got = None
        out.append(f"{v}: " + ("NO ANSWER " + json.dumps(r)[:160] if not got else " ".join(f"{k}={'yes' if x else 'NO'}" for k, x in got.items() if k != "url") + f" (on {got.get('url')})"))
    # Kraken through the generic cursor (the served page agent), like any venue: the captions it reads and the page_words it finds
    import pagecursor
    W = pagecursor.words(S, "kraken"); pg = pagecursor.Page(os.environ.get("X_KR_HOST") or S["accounts"]["kraken"]["host"])
    try:
        a = pg.account(W); ctl = [x.get("text") or "" for x in pg.raw({"type": "controls"}).get("controls", [])]
        found = " ".join(f"{k}={'yes' if any(__import__('re').search(W[k], t, 2) for t in ctl) else 'NO'}" for k in ("long", "short", "market", "limit", "tpsl", "submit", "positions_tab", "orders_tab"))
        out.append(f"kraken: equity {a.get('equity')} available {a.get('available')} {found}")
    except core.CursorError as e: out.append(f"kraken: NO ANSWER {e}")
    for l in out: print(l)
    core.journal("probe", "report", lines=out); return out
