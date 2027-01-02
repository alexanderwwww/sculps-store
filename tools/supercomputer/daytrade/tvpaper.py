# TradingView PAPER TRADING orders for the daytrade systems, through Supercomputer X's cursor line (the extension in Alex's
# Chrome on his Windows PC). Account "getsculps" Paper Trading ONLY: the ticket must say MNQZ2026 and the page must show the
# "Paper Trading" broker, else nothing is pressed. Never FundedNext / Bulenox / Kraken / Hyperliquid.
#
# Alex's own position CME_MINI:MNQH2027 (3 long, opened by him) is NEVER touched: every read, close and check works on the exact
# row symbol CME_MINI:MNQZ2026 and refuses anything else.
#
# Every TradingView command runs under /tmp/tv.lock (the lock every TradingView job takes: two jobs on one ticket once put BTC's
# stop on a NAS100 ticket). Each order is read back from the Positions table: the row, its size, its average fill price, its
# take profit and stop loss. Anything missing = NOT CONFIRMED -> flatten our row and halt the TradingView side
# (/tmp/daytrade-tv-halt); the internal paper journal keeps running.
#
# The ticket's controls (read on his real page 27 Nov 2026 09:55 Athens, data-qa-id / data-name attributes):
#   side-control-buy / side-control-sell (text "Buy | 26,655.00"), tabs Market/Limit/Stop, quantity-dropdown-types -> menu
#   quantity-type-units, input[aria-label=Units], order-ticket-take-profit-checkbox-bracket (switch), order-ticket-take-profit-input,
#   order-ticket-stop-loss-checkbox-bracket, order-ticket-stop-loss-input, place-and-modify-button ("Buy | 1 MNQZ2026 @ ... MARKET").
# The chart is 10 MIN DELAYED (no real-time CME on his plan): TradingView's fill is a delayed price; the HL-based paper fill is
# the one the systems are graded on, the TradingView fill is logged beside it.
import fcntl, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ln_helper

HOST = os.environ.get("X_TV_HOST", "www.tradingview.com")
SYM = "MNQZ2026"; ROW = "CME_MINI:MNQZ2026"; CHART = "CME_MINI:MNQ1!"
LOCK = os.path.join(os.environ.get("X_TMP", "/tmp"), "tv.lock")
HALT = "/tmp/daytrade-tv-halt"
TICK = 0.25


class TVError(Exception): pass


def q(x): return round(round(x / TICK) * TICK, 2)
def num(s):
    s = (s or "").replace(",", "").replace("\u2212", "-").strip()
    m = re.search(r"-?\d+(?:\.\d+)?", s); return float(m.group()) if m else None


class TV:
    def __init__(s, line=None, log=print):
        s.ln = line or (lambda c, w=20: ln_helper.line({"host": HOST, **c}, w)); s.log = log; s.L = None

    # ---- the lock around every TradingView command ----
    def __enter__(s):
        s.L = open(LOCK, "w"); end = time.time() + 120
        while True:
            try: fcntl.flock(s.L, fcntl.LOCK_EX | fcntl.LOCK_NB); return s
            except BlockingIOError:
                if time.time() > end: raise TVError("tv.lock busy for 120 s (another TradingView job): nothing done")
                time.sleep(0.5)
    def __exit__(s, *a): fcntl.flock(s.L, fcntl.LOCK_UN); s.L.close(); s.L = None

    def must(s, r, what):
        if not isinstance(r, dict) or r.get("timeout") or r.get("error") or r.get("skipped") or r.get("hung"):
            raise TVError(f"{what}: {json.dumps(r)[:240] if isinstance(r, dict) else r}")
        return r

    def ev(s, js, what="eval"):
        assert s.L, "every TradingView command runs under tv.lock"
        r = s.must(s.ln({"type": "eval", "js": js}), what); v = r.get("value")
        return json.loads(v) if isinstance(v, str) else v

    def center(s, sel):
        return s.ev("JSON.stringify((()=>{const e=document.querySelector(%s);if(!e||!e.getClientRects().length)return null;const q=e.getBoundingClientRect();return [Math.round(q.x+q.width/2),Math.round(q.y+q.height/2)]})())" % json.dumps(sel), f"find {sel}")

    def click_sel(s, sel, what):
        p = s.center(sel)
        if not p: raise TVError(f"{what}: {sel} not on the page")
        r = s.must(s.ln({"type": "click", "point": p, "allowRow": True}), what); return r

    def click_text(s, text, scope="[data-name=order-panel]", what=None):
        js = ("JSON.stringify((()=>{const r=document.querySelector(%s)||document;const e=[...r.querySelectorAll('button,[role=tab],[role=button],div,span')].find(e=>e.getClientRects().length&&e.innerText&&e.innerText.trim()===%s);"
              "if(!e)return null;const q=e.getBoundingClientRect();return [Math.round(q.x+q.width/2),Math.round(q.y+q.height/2)]})())") % (json.dumps(scope), json.dumps(text))
        p = s.ev(js, f"find '{text}'")
        if not p: raise TVError(f"{what or text}: '{text}' not on the page")
        return s.must(s.ln({"type": "click", "point": p}), what or text)

    def fill(s, sel, val, what):
        s.must(s.ln({"type": "fill", "selector": sel, "value": str(val)}), what)

    # ---- reads ----
    def ticket(s):
        return s.ev("""JSON.stringify((()=>{const p=document.querySelector('[data-name=order-panel]');if(!p)return null;
          const g=a=>p.querySelector('[data-qa-id="'+a+'"],[data-name="'+a+'"]');const v=a=>{const e=p.querySelector('input[data-qa-id*="'+a+'"]');return e?e.value:null};
          const sw=a=>{const e=p.querySelector('input[data-qa-id="'+a+'"]');return e?e.checked:null};
          return {button:(g('place-and-modify-button')||{}).innerText||'',qtype:(g('quantity-dropdown-types')||{}).innerText||'',
            units:(p.querySelector('input[aria-label=Units]')||{}).value||null,tp:v('take-profit-input'),sl:v('stop-loss-input'),
            tp_on:sw('order-ticket-take-profit-checkbox-bracket'),sl_on:sw('order-ticket-stop-loss-checkbox-bracket'),
            buy:(g('side-control-buy')||{}).innerText||'',sell:(g('side-control-sell')||{}).innerText||'',
            paper:document.body.innerText.includes('Paper Trading'),title:document.title}})())""", "read the ticket")

    def table(s, tab="Positions"):
        """Rows of the account manager's Positions (or Orders) table as {header: cell}, after selecting that tab."""
        tabs = s.ev("JSON.stringify([...document.querySelectorAll('button,[role=tab],div')].filter(e=>e.getClientRects().length&&e.children.length<=3&&/^%s( \\d+)?$/.test((e.innerText||'').trim())).map(e=>{const q=e.getBoundingClientRect();return [e.innerText.trim(),Math.round(q.x+q.width/2),Math.round(q.y+q.height/2)]}).slice(0,3))" % tab, f"find the {tab} tab")
        if tabs: s.ln({"type": "click", "point": [tabs[0][1], tabs[0][2]]}); time.sleep(0.8)
        rows = s.ev("""JSON.stringify((()=>{const out=[];for(const t of document.querySelectorAll('table')){if(!t.getClientRects().length)continue;
          const h=[...t.querySelectorAll('thead th')].map(x=>x.innerText.trim());if(!h.includes('Symbol'))continue;
          for(const r of t.querySelectorAll('tbody tr')){const c=[...r.cells].map(x=>x.innerText.replace(/\\n/g,' ').trim());if(c.length<3)continue;const o={};h.forEach((k,i)=>o[k]=c[i]);out.push(o)}}return out})())""", f"read the {tab} table")
        return rows or []

    def ours(s):
        """Our MNQZ2026 position row (exact symbol), never Alex's MNQH2027."""
        rows = [r for r in s.table("Positions") if (r.get("Symbol") or "").split(" ")[0] == ROW]
        if len(rows) > 1: raise TVError(f"{len(rows)} {ROW} rows")
        if not rows: return None
        r = rows[0]
        return dict(side=(r.get("Side") or "").lower(), qty=num(r.get("Quantity")), avg=num(r.get("Avg fill price")),
                    tp=num(r.get("Take profit")), sl=num(r.get("Stop loss")), last=num(r.get("Last price")), upnl=num(r.get("Unrealized PnL")), raw=r)

    # ---- actions ----
    def ensure_chart(s):
        """The ticket must already be on MNQZ2026. Never navigate: on 27 Nov 10:01 a navigation reloaded Alex's chart while he was
        trading this symbol by hand. If the chart is elsewhere, nothing is pressed."""
        t = s.ticket()
        if not t or SYM not in (t["button"] or ""): raise TVError(f"the ticket is not on {SYM} ({t and t['button']!r}): nothing pressed, chart left as it is")
        return t

    def place(s, side, qty, tp_off, sl_off):
        """Market order `qty` MNQZ2026 with TP/SL attached at tp_off / sl_off points from TradingView's own price. Returns the
        read-back. Raises TVError when nothing was pressed; returns dict(ok=False, halt=True) when pressed but not confirmed."""
        if os.path.exists(HALT): raise TVError("halted (" + open(HALT).read().strip()[:200] + ")")
        t = s.ensure_chart()
        if not t["paper"]: raise TVError("the page does not show the Paper Trading broker: nothing pressed")
        if s.ours(): raise TVError(f"a {ROW} position is already open: nothing pressed")
        s.click_sel(f"[data-name=side-control-{'buy' if side > 0 else 'sell'}]", "side")
        time.sleep(0.6); s.click_text("Market", what="Market tab"); time.sleep(0.6)
        t = s.ticket()
        if t["qtype"].strip() != "Units":
            s.click_sel("[data-qa-id=quantity-dropdown-types]", "quantity type"); time.sleep(0.8)
            s.click_sel("[data-qa-id=quantity-type-units]", "Units"); time.sleep(0.8)
        s.fill("input[aria-label=Units]", qty, "units")
        t = s.ticket()
        for k, a in (("tp_on", "order-ticket-take-profit-checkbox-bracket"), ("sl_on", "order-ticket-stop-loss-checkbox-bracket")):
            if not t[k]: s.click_sel(f"input[data-qa-id={a}]", k); time.sleep(0.5)
        t = s.ticket(); px = num(t["buy"] if side > 0 else t["sell"])
        if not px: raise TVError(f"no TradingView price on the side button: {t}")
        tp, sl = q(px + side * tp_off), q(px - side * sl_off)
        s.fill("input[data-qa-id*=take-profit-input]", f"{tp:.2f}", "take profit"); s.fill("input[data-qa-id*=stop-loss-input]", f"{sl:.2f}", "stop loss")
        time.sleep(0.6); t = s.ticket(); b = t["button"].replace("\xa0", " ")
        want = ("Buy" if side > 0 else "Sell")
        ok = (b.startswith(want) and re.search(rf"\b{qty:g} {SYM}\b", b) and "MARKET" in b.upper() and t["tp_on"] and t["sl_on"]
              and num(t["tp"]) is not None and abs(num(t["tp"]) - tp) < 1e-6 and num(t["sl"]) is not None and abs(num(t["sl"]) - sl) < 1e-6)
        s.log(f"ticket: {b!r} tp {t['tp']} sl {t['sl']} switches {t['tp_on']}/{t['sl_on']}")
        if not ok: raise TVError(f"ticket not right, nothing pressed: {b!r} tp {t['tp']} (want {tp}) sl {t['sl']} (want {sl})")
        pc = s.click_sel("[data-name=place-and-modify-button]", "place"); pressed = time.time()
        s.log(f"place click: {json.dumps(pc)[:300]}")
        row = None
        for _ in range(6):
            time.sleep(1.5); row = s.ours()
            if row: break
        if not row:
            s._halt(f"pressed {want} {qty} {SYM} but no {ROW} row after 9 s"); return dict(ok=False, halt=True, why="NOT CONFIRMED: no position row", tv_px=px, tp=tp, sl=sl)
        good = row["qty"] == qty and row["side"].startswith("long" if side > 0 else "short") and row["tp"] and row["sl"]
        if not good:
            why = f"NOT CONFIRMED: row {row['raw']} (want {qty} {'long' if side > 0 else 'short'} with TP {tp} SL {sl})"
            s._halt(why); return dict(ok=False, halt=True, why=why, row=row)  # not flattened: a row that is not exactly ours may be Alex's
        return dict(ok=True, tv_px=px, tp=row["tp"], sl=row["sl"], avg=row["avg"], qty=row["qty"], side=row["side"], secs=round(time.time() - pressed, 1))

    def close_ours(s, mine):
        """Close OUR MNQZ2026 row from its own Close control and read back that it is gone. Alex's MNQH2027 row is not looked at.
        `mine` = what we placed (side, qty, avg). The row is closed ONLY if it is exactly that: Alex trades MNQZ2026 by hand too
        (27 Nov 10:00 Athens: 10 short, no TP/SL), and TradingView nets one symbol into one row, so any other row is HIS."""
        row = s.ours()
        if not row: return dict(ok=True, already_flat=True)
        if not (mine and row["side"].startswith(mine["side"]) and row["qty"] == mine["qty"] and row["avg"] is not None and abs(row["avg"] - mine["avg"]) < 1e-6):
            s._halt(f"the {ROW} row is not ours ({row['raw'].get('Side')} {row['raw'].get('Quantity')} @ {row['raw'].get('Avg fill price')}): left untouched")
            return dict(ok=False, not_ours=True, row=row["raw"])
        js = ("JSON.stringify((()=>{for(const t of document.querySelectorAll('table')){for(const r of t.querySelectorAll('tbody tr')){if(!r.getClientRects().length)continue;"
              "const sym=(r.cells[0]&&r.cells[0].innerText||'').trim().split(/\\s/)[0];if(sym!==%s)continue;"
              "const c=[...r.querySelectorAll('button,[role=button],span,div')].find(b=>(b.children.length===0&&/^close$/i.test((b.innerText||'').trim()))||/close position/i.test(b.getAttribute('aria-label')||'')||/close/i.test(b.getAttribute('data-name')||''));"
              "if(c){const q=c.getBoundingClientRect();return [Math.round(q.x+q.width/2),Math.round(q.y+q.height/2)]}}}return null})())") % json.dumps(ROW)
        p = s.ev(js, "find our row's Close")
        if not p:
            # the close control shows on hover: hover our row first, then look again
            s.ev(("(()=>{for(const r of document.querySelectorAll('tbody tr')){const sym=(r.cells[0]&&r.cells[0].innerText||'').trim().split(/\\s/)[0];"
                  "if(sym===%s){for(const t of ['pointerover','pointerenter','mouseover','mouseenter','mousemove'])r.dispatchEvent(new MouseEvent(t,{bubbles:true}));return 1}}return 0})()") % json.dumps(ROW), "hover our row")
            time.sleep(0.6); p = s.ev(js, "find our row's Close (hover)")
        if not p: raise TVError(f"no Close control on the {ROW} row")
        s.must(s.ln({"type": "click", "point": p, "allowRow": True}), "close"); time.sleep(1.2)
        cb = s.ev("JSON.stringify((()=>{const d=[...document.querySelectorAll('[role=dialog]')].filter(x=>x.getClientRects().length).pop();if(!d)return null;"
                  "if(!d.innerText.includes(%s))return 'other dialog';const b=[...d.querySelectorAll('button')].find(b=>/^(close|close position|confirm|yes|ok)$/i.test(b.innerText.trim()));"
                  "if(!b)return null;const q=b.getBoundingClientRect();return [Math.round(q.x+q.width/2),Math.round(q.y+q.height/2)]})())" % json.dumps(SYM), "confirm dialog")
        if isinstance(cb, list): s.must(s.ln({"type": "click", "point": cb, "allowRow": True}), "confirm close"); time.sleep(1.5)
        for _ in range(4):
            if not s.ours(): break
            time.sleep(1.5)
        left = s.ours()
        if left: s._halt(f"close pressed but the {ROW} row is still there"); return dict(ok=False, row=left)
        orders = [r for r in s.table("Orders") if (r.get("Symbol") or "").split(" ")[0] == ROW and not re.search(r"cancel|fill|reject", (r.get("Status") or ""), re.I)]
        s.table("Positions")
        return dict(ok=True, leftover_orders=orders)

    def _halt(s, why):
        open(HALT, "w").write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + why); s.log("TV HALT: " + why)


if __name__ == "__main__":
    # read-only by default: python3 tvpaper.py              -> ticket + our row
    # the end-to-end order test:  python3 tvpaper.py --test  -> 1 MNQZ2026 long, TP +40 / SL -40, read back, then closed
    with TV() as tv:
        print("ticket", tv.ticket()); print("ours", tv.ours())
        if "--test" in sys.argv:
            r = tv.place(1, 1, 40, 40); print("place", r)
            time.sleep(3); print("ours", tv.ours())
            if r.get("ok"): print("close", tv.close_ours(dict(side="long", qty=1, avg=r["avg"]))); print("ours after", tv.ours())
