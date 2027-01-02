# X venue "lucid": CME futures (MGC gold, MNQ Nasdaq) on Alex's Lucid account, through TradingView's order panel with the
#   Tradovate broker connected, on the bot laptop's Chrome. Orders ONLY through the cursor (the Supercomputer extension on the
#   real page); nothing here knows a TradingView selector by heart: every word and selector is a candidate list in
#   settings.json accounts.lucid.page_words (read off his real page with tvfut_probe.py), and each step uses the ONE candidate
#   that matches exactly one shown control (none or several = refused, nothing pressed).
#   Every order: broker + account checked on the page -> chart on the contract -> ticket filled -> every box read back ->
#   trusted (DevTools) click on Place -> a confirmation is read (contract, side, size) before its confirm is pressed -> the
#   Positions row is read back (side, size, average fill) -> the take profit and stop loss must show on the page (row or
#   working orders) -> else the position is closed and the venue halts.
import calendar, datetime as dt, json, os, re, time
import core, pagecursor
from core import CursorError
import futguard as FG

NAME = "lucid"
CME_MONTHS = "FGHJKMNQUVXZ"
NY = FG.NY

# ---------------- which contract trades now (CME's own calendars; settings can name one outright) ----------------
def _third_friday(y, m):
    d = dt.date(y, m, 15); return d + dt.timedelta(days=(4 - d.weekday()) % 7)
def _last_business_day(y, m):
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5: d -= dt.timedelta(days=1)
    return d
def front_month(root, day):
    """-> (month code, year) of the contract the volume trades in on `day`.
    MNQ/NQ/MES/ES: quarterly H M U Z, expiry the 3rd Friday, the roll 8 days before it (CME equity roll convention).
    MGC/GC: the active months G J M Q V Z; volume leaves a month before its first notice day (the last business day of the
    month before delivery), so the front is the first active month whose first notice day is more than 3 days away."""
    if root in ("MNQ", "NQ", "MES", "ES"):
        for k in range(0, 15):
            y, m = day.year + (day.month - 1 + k) // 12, (day.month - 1 + k) % 12 + 1
            if m not in (3, 6, 9, 12): continue
            if day < _third_friday(y, m) - dt.timedelta(days=8): return CME_MONTHS[m - 1], y
    if root in ("MGC", "GC"):
        for k in range(0, 15):
            y, m = day.year + (day.month - 1 + k) // 12, (day.month - 1 + k) % 12 + 1
            if m not in (2, 4, 6, 8, 10, 12): continue
            py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
            if day < _last_business_day(py, pm) - dt.timedelta(days=3): return CME_MONTHS[m - 1], y
    raise ValueError(f"no front month rule for {root}")

def contract(acct, root, day):
    """TradingView symbol of the contract to trade, e.g. COMEX_MINI:MGCG2027. accounts.lucid.contracts[root] may name it."""
    fixed = (acct.get("contracts") or {}).get(root)
    if fixed and fixed != "auto": return fixed
    code, y = front_month(root, day)
    return f"{acct['exchange_prefix'][root]}:{root}{code}{y}"

def fx(root, px):
    t = FG.TICK[root]; d = max(0, len(str(t).split(".")[1]) if "." in str(t) else 0)
    return f"{round(round(px / t) * t, 6):.{d}f}"

class LucidTV:
    name = NAME
    def __init__(s, S, press, out=None):
        s.S = S; s.acct = S["accounts"][NAME]; s.press = press
        s.host = os.environ.get("X_TVF_HOST") or s.acct["host"]
        s.W = pagecursor.words(S, NAME); s.pg = pagecursor.Page(s.host); s.out = out or (lambda *a, **k: None)

    # ---------------- low level: one eval, one trusted click ----------------
    def ev(s, js, what, wait=20):
        r = core.must(core.line({"type": "eval", "tab": s.host, "js": js, "timeout": (wait - 3) * 1000}, wait), what)
        if r.get("exception"): raise CursorError(f"{what}: page exception {r['exception']}")
        v = r.get("value"); return json.loads(v) if isinstance(v, str) and v[:1] in "[{\"n" else v
    def wake(s):
        """TradingView keeps a background tab's panels live only while it thinks the tab is focused (as Kraken, 24 Nov)."""
        for m, prm in (("Emulation.setFocusEmulationEnabled", {"enabled": True}), ("Page.setWebLifecycleState", {"state": "active"})):
            try: core.line({"type": "cdp", "tab": s.host, "method": m, "params": prm}, 15)
            except Exception: pass
        return s.pg.ready()
    def find(s, key, within=None):
        """The ONE shown element for page_words[key]: a list of candidates, 'css:<selector>' or a pattern of its words.
        -> {sel, n, rect, text, checked, value, disabled} of the first candidate that matches exactly one; None if none matches."""
        cands = s.W.get(key); cands = cands if isinstance(cands, list) else [cands]
        js = r"""JSON.stringify(((cands, within) => {
          const box = (e) => { let r = e.getBoundingClientRect(); if ((!r.width || !r.height) && e.tagName === 'INPUT') { const l = e.closest('label') || e.parentElement; if (l) r = l.getBoundingClientRect(); } return r; };
          const shown = (e, css) => { const r = css ? box(e) : e.getBoundingClientRect(); if (!r.width || !r.height) return false; const st = getComputedStyle(e); return st.visibility === 'visible' && (css || +st.opacity > 0.05); };
          const txt = (e) => (e.innerText || e.textContent || e.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim();
          const roots = within ? [...document.querySelectorAll(within)].filter(shown) : [document]; const root = roots[roots.length - 1];
          if (!root) return {none: 'no ' + within};
          const tried = [];
          for (const c of cands) {
            let els;
            if (c.startsWith('css:')) els = [...root.querySelectorAll(c.slice(4))].filter((e) => shown(e, true));
            else { const re = new RegExp(c, 'i'); els = [...root.querySelectorAll('button,[role=button],[role=tab],[role=switch],[role=checkbox],[role=option],[role=menuitem],label,a,span,div,input')]
                     .filter((e) => shown(e) && re.test(txt(e))).filter((e, _, a) => !a.some((o) => o !== e && e.contains(o))); }
            tried.push([c, els.length]);
            if (els.length === 1) { const e = els[0], r = box(e);
              return {sel: c, n: 1, rect: [r.left, r.top, r.width, r.height], text: txt(e).slice(0, 200), checked: e.type === 'checkbox' ? e.checked : (e.getAttribute('aria-checked') === 'true' ? true : (e.getAttribute('aria-checked') === 'false' ? false : null)),
                      value: 'value' in e && e.tagName !== 'BUTTON' ? String(e.value) : null, disabled: !!e.disabled || e.getAttribute('aria-disabled') === 'true'}; }
          }
          return {none: tried};
        })(%s, %s))""" % (json.dumps(cands), json.dumps(within))
        v = s.ev(js, f"find {key}")
        return v if isinstance(v, dict) and v.get("n") == 1 else None
    def need(s, key, within=None):
        f = s.find(key, within)
        if not f: raise CursorError(f"{key}: no single control on the page for {s.W.get(key)}")
        return f
    def tclick(s, key, within=None, what=None):
        """A trusted click (DevTools Input.dispatchMouseEvent) at the centre of the ONE control for page_words[key]."""
        f = s.need(key, within)
        if f.get("disabled"): raise CursorError(f"{what or key}: the control is disabled ({f['text'][:60]!r})")
        x, y = f["rect"][0] + f["rect"][2] / 2, f["rect"][1] + f["rect"][3] / 2
        for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
            core.must(core.line({"type": "cdp", "tab": s.host, "method": "Input.dispatchMouseEvent",
                                 "params": {"type": typ, "x": x, "y": y, "button": "left" if typ != "mouseMoved" else "none", "clickCount": 1}}, 15), what or key)
        time.sleep(0.5); return f
    def type_into(s, key, value, within=None):
        """Type a number into the ONE box for page_words[key] (React-proof setter), then read it back."""
        f = s.need(key, within)
        sel = f["sel"][4:] if f["sel"].startswith("css:") else None
        if sel: r = s.pg.do({"type": "fill", "selector": sel, "value": str(value), **({"within": within} if within else {})}, f"type {key}")
        else: r = s.pg.do({"type": "fill", "labelMatch": f["sel"], "value": str(value), **({"within": within} if within else {})}, f"type {key}")
        got = s.need(key, within).get("value")
        n = pagecursor.numbers(got)
        if not n or abs(n[0] - float(value)) > abs(float(value)) * 1e-9 + 1e-9: raise CursorError(f"{key}: typed {value} but the box shows {got!r}")
        return r

    # ---------------- the account: broker and account id must be the Lucid one, read on the page ----------------
    def panel(s):
        t = s.pg.read("body", max=60000)
        broker = bool(re.search(s.W["broker"], t, re.I))
        want = str(s.acct.get("account") or "").strip()
        acc = bool(want) and want in t
        paper_on = bool(re.search(s.W["paper_broker"], t, re.I)) if s.W.get("paper_broker") else False
        return dict(broker=broker, account=acc, account_id=want or None, paper=paper_on)
    def check_account(s):
        p = s.panel()
        if not p["account_id"]: raise CursorError("no Lucid account id in settings (accounts.lucid.account): read it with tvfut_probe.py; nothing pressed")
        if not p["broker"]: raise CursorError(f"the page does not show the {s.W['broker']} broker: nothing pressed")
        if not p["account"]: raise CursorError(f"the page does not show the Lucid account {p['account_id']}: nothing pressed")
        if p["paper"]: raise CursorError("the page shows the Paper Trading broker as connected: nothing pressed")
        return p
    def balance(s):
        """The account's cash balance as the page prints it (Tradovate through TradingView), by its caption."""
        v = s.pg.values()["values"]
        for pat in (s.W["balance"] if isinstance(s.W["balance"], list) else [s.W["balance"]]):
            hit = [x for x in v if re.search(pat, x["label"], re.I)]
            if hit: return float(hit[0]["value"]), hit[0]["label"]
        raise CursorError(f"no account balance on the page ({s.W['balance']})")

    # ---------------- the chart: on the contract, read back ----------------
    def chart_symbol(s):
        return s.ev("JSON.stringify((()=>{try{const c=TradingViewApi.activeChart();return {sym:c.symbol(),ext:(c.symbolExt&&c.symbolExt())||null}}catch(e){return {error:String(e)}}})())", "read the chart symbol")
    def set_chart(s, sym):
        cur = s.chart_symbol()
        if cur.get("error"): raise CursorError(f"the chart API is not on the page ({cur['error']}): nothing pressed")
        if cur["sym"] == sym or cur["sym"].split(":")[-1] == sym.split(":")[-1]: return cur
        s.ev("JSON.stringify((()=>{TradingViewApi.activeChart().setSymbol(%s);return 'set'})())" % json.dumps(sym), f"set the chart to {sym}")
        end = time.time() + 20
        while time.time() < end:
            time.sleep(1); cur = s.chart_symbol()
            if not cur.get("error") and cur["sym"].split(":")[-1] == sym.split(":")[-1]: time.sleep(1.5); return cur
        raise CursorError(f"the chart did not change to {sym} (it shows {cur})")

    # ---------------- tables: positions and working orders, by their header words ----------------
    def _table(s, kind):
        W = {f"{kind}_headers": s.W[f"{kind}_headers"], f"{kind}_none": s.W[f"{kind}_none"], f"{kind}_tab": s.W[f"{kind}_tab"]}
        s.pg.show_tab(W, kind); rows = s.pg.table(W, kind)
        if rows is None: raise CursorError(f"cannot tell the {kind}: no {kind} table and no 'none' line on screen")
        return rows
    def _col(s, row, key):
        k = next((h for h in row if h != "_cells" and re.search(s.W[key], h, re.I)), None)
        return row.get(k, "") if k else ""
    def row_click(s, code, key, extra=None, what=None):
        """Hover the ONE table row that shows `code` (and every word in extra), then a trusted click on its control matching
        page_words[key] (a pattern of its words or aria-label). Several rows or none = refused."""
        js = r"""JSON.stringify(((code, extra, pat, hover) => {
          const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
          const txt = (e) => (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim();
          const rows = [...document.querySelectorAll('tr,[role=row]')].filter(shown).filter((r) => { const t = txt(r).replace(/ /g, '');
            return t.includes(code) && (extra || []).every((w) => txt(r).includes(String(w))); });
          if (rows.length !== 1) return {error: rows.length + ' rows show ' + code};
          const r = rows[0], q = r.getBoundingClientRect();
          if (hover) return {hover: [q.left + Math.min(q.width / 2, 200), q.top + q.height / 2]};
          const re = new RegExp(pat, 'i');
          const c = [...r.querySelectorAll('button,[role=button],span,div,a')].filter(shown).filter((b) => re.test(txt(b)) || re.test(b.getAttribute('aria-label') || '') || re.test(b.getAttribute('data-name') || '') || re.test(b.getAttribute('title') || ''))
                     .filter((b, _, a) => !a.some((o) => o !== b && b.contains(o)));
          if (c.length !== 1) return {error: c.length + ' controls in the ' + code + ' row match ' + pat};
          const b = c[0].getBoundingClientRect(); return {at: [b.left + b.width / 2, b.top + b.height / 2], text: txt(c[0]) || c[0].getAttribute('aria-label')};
        })(%s, %s, %s, %s))"""
        args = (json.dumps(code), json.dumps(extra or []), json.dumps(s.W[key]))
        h = s.ev(js % (*args, "true"), f"find the {code} row")
        if h.get("error"): raise CursorError(f"{what or key}: {h['error']}")
        core.must(core.line({"type": "cdp", "tab": s.host, "method": "Input.dispatchMouseEvent", "params": {"type": "mouseMoved", "x": h["hover"][0], "y": h["hover"][1], "button": "none"}}, 15), "hover the row")
        time.sleep(0.5)
        c = s.ev(js % (*args, "false"), f"find {key} in the {code} row")
        if c.get("error"): raise CursorError(f"{what or key}: {c['error']}")
        for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
            core.must(core.line({"type": "cdp", "tab": s.host, "method": "Input.dispatchMouseEvent",
                                 "params": {"type": typ, "x": c["at"][0], "y": c["at"][1], "button": "left" if typ != "mouseMoved" else "none", "clickCount": 1}}, 15), what or key)
        time.sleep(0.6); return c
    def positions(s):
        """{contract code: {qty (signed), avg, tp, sl, raw}} from the Positions table (exact contract code in the Symbol cell)."""
        out = {}
        for r in s._table("positions"):
            sym = s._col(r, "col_symbol").split(" ")[0].split(":")[-1].strip()
            q = (pagecursor.numbers(s._col(r, "col_qty")) or [0])[0]
            if not sym or not q: continue
            short = re.search(s.W["short_word"], s._col(r, "col_side"), re.I) or q < 0
            g = lambda k: (pagecursor.numbers(s._col(r, k)) or [None])[0]
            out[sym] = dict(qty=-abs(q) if short else abs(q), avg=g("col_avg"), tp=g("col_tp"), sl=g("col_sl"), raw=r["_cells"])
        return out
    def working(s, code):
        """Working (not filled / cancelled) orders on this contract: [{side, type, qty, price}]."""
        out = []
        for r in s._table("orders"):
            if s._col(r, "col_symbol").split(" ")[0].split(":")[-1].strip() != code: continue
            st = s._col(r, "col_status")
            if st and not re.search(s.W["working_word"], st, re.I): continue
            nums = [x for x in pagecursor.numbers(" ".join(r["_cells"]))]
            out.append(dict(side=s._col(r, "col_side"), type=s._col(r, "col_type"), qty=(pagecursor.numbers(s._col(r, "col_qty")) or [None])[0],
                            prices=nums, raw=r["_cells"]))
        return out
    def protected(s, code, tp, sl):
        """The take profit and the stop loss each show on the page: on the position's row, or as working orders at those prices."""
        p = s.positions().get(code)
        close = lambda a, b: a is not None and abs(a - b) <= FG.TICK[s.root(code)] * 0.51
        if p and close(p.get("tp"), tp) and close(p.get("sl"), sl): return True
        w = s.working(code)
        has = lambda px: any(any(close(n, px) for n in o["prices"]) for o in w)
        return has(tp) and has(sl)
    def root(s, code):
        m = re.match(r"^([A-Z]+?)[FGHJKMNQUVXZ]\d{4}$", code) or re.match(r"^([A-Z]+?)[FGHJKMNQUVXZ]\d{1,2}$", code)
        return m.group(1) if m else code

    # ---------------- the ticket ----------------
    def ticket(s):
        """Read the order ticket as it is now (nothing typed)."""
        P = s.W["ticket"]
        def g(k):
            f = s.find(k, within=P); return f
        out = {k: g(k) for k in ("buy_button", "sell_button", "quantity", "tp_switch", "sl_switch", "tp_price", "sl_price", "place")}
        return out
    def open_ticket(s, side):
        """Bring up the order panel on `side` by its side control (no order is sent by this click)."""
        if not s.find("buy_button", within=s.W["ticket"]):
            s.tclick("open_panel", what="open the order panel"); time.sleep(1.0)
        s.tclick("buy_button" if side == "buy" else "sell_button", within=s.W["ticket"], what=f"{side} side"); time.sleep(0.6)
    def fill(s, code, side, contracts, tp, sl):
        """Fill the ticket (market, contracts, TP and SL as prices) and read every box back. -> the read-back."""
        P = s.W["ticket"]; root = s.root(code)
        s.open_ticket(side)
        s.tclick("market_tab", within=P, what="Market"); time.sleep(0.5)
        s.type_into("quantity", contracts, within=P)
        for sw in ("tp_switch", "sl_switch"):
            f = s.need(sw, within=P)
            if f.get("checked") is not True: s.tclick(sw, within=P, what=sw); time.sleep(0.5)
            if s.need(sw, within=P).get("checked") is not True: raise CursorError(f"{sw}: still off after the click")
        s.type_into("tp_price", fx(root, tp), within=P); s.type_into("sl_price", fx(root, sl), within=P)
        time.sleep(0.6)
        return s.verify(code, side, contracts, tp, sl)
    def verify(s, code, side, contracts, tp, sl):
        P = s.W["ticket"]; root = s.root(code)
        b = s.need("place", within=P)["text"].replace("\xa0", " ")
        want, other = (s.W["buy_word"], s.W["sell_word"]) if side == "buy" else (s.W["sell_word"], s.W["buy_word"])
        if not re.search(want, b, re.I) or re.search(other, b, re.I): raise CursorError(f"the Place button reads {b!r}: not a {side}")
        if code not in b.replace(" ", "") and code not in b: raise CursorError(f"the Place button reads {b!r}: not {code}")
        if not re.search(rf"(^|\D){contracts:g}(\D|$)", b): raise CursorError(f"the Place button reads {b!r}: not {contracts} contracts")
        if not re.search(s.W["market_word"], b, re.I): raise CursorError(f"the Place button reads {b!r}: not a market order")
        got = {}
        for k, val in (("quantity", contracts), ("tp_price", float(fx(root, tp))), ("sl_price", float(fx(root, sl)))):
            n = pagecursor.numbers(s.need(k, within=P).get("value"))
            if not n or abs(n[0] - float(val)) > abs(float(val)) * 1e-9 + 1e-9: raise CursorError(f"{k}: the box shows {n}, meant {val}")
            got[k] = n[0]
        for sw in ("tp_switch", "sl_switch"):
            if s.need(sw, within=P).get("checked") is not True: raise CursorError(f"{sw} is off")
        got["button"] = b; return got
    def dialog_says(s, txt, code, side, contracts):
        """True only if a confirmation reads OUR order: its first side word is ours, our contract code is in it, and our count is a
        number on its own (prices and the code itself taken out first, so '4264.2' or 'MGCG2027' never pass for a count of 2)."""
        t = txt or ""
        m = re.search(s.W.get("dialog_side_re") or r"\b(buy|sell|long|short)\b", t, re.I)
        if not m or ("buy" if m.group(1).lower() in ("buy", "long") else "sell") != side: return False
        if code not in t.replace(" ", ""): return False
        rest = re.sub(r"\d[\d,]*\.\d+", " ", t.replace(code, " "))
        return bool(re.search(rf"(^|[^\d.,]){contracts:g}([^\d.,]|$)", rest))
    def side_price(s, side):
        f = s.need("buy_button" if side == "buy" else "sell_button", within=s.W["ticket"])
        t = re.sub(r"(?<=\d)[\s\u202f\u00a0\u2009](?=\d{3}(\D|$))", "", f["text"])
        n = [x for x in pagecursor.numbers(t) if x > 0]
        if not n: raise CursorError(f"no price on the {side} button ({f['text']!r})")
        return n[-1]

    # ---------------- orders ----------------
    def enter(s, root, side, contracts, stop_pts, target_pts, why=None, log=None):
        """Market `contracts` of the front contract with TP and SL on the ticket at those distances from the ticket's price.
        -> dict(ok, state, fill, tp, sl, code, contracts) | dict(ok=False, state, why, halt?)."""
        log = log or (lambda *a, **k: None)
        day = dt.datetime.fromtimestamp(core.now_s(), NY).date()
        sym = contract(s.acct, root, day); code = sym.split(":")[-1]
        try:
            s.wake(); s.check_account()
            before = s.positions()
            if code in before: return dict(ok=False, state="refused", why=f"a {code} position is already open on the page: nothing pressed")
            s.set_chart(sym)
            s.open_ticket(side); px = s.side_price(side); sg = 1 if side == "buy" else -1
            tp, sl = px + sg * target_pts, px - sg * stop_pts
            got = s.fill(code, side, contracts, tp, sl)
        except CursorError as e: return dict(ok=False, state="refused", why=f"nothing pressed: {e}")
        log("ticket", code=code, side=side, contracts=contracts, px=px, tp=fx(root, tp), sl=fx(root, sl), read=got)
        if not s.press: return dict(ok=False, state="dry", why="dry: ticket filled and read back, Place not pressed", ticket=got)
        try:
            s.tclick("place", within=s.W["ticket"], what="Place"); pressed = time.time(); time.sleep(1.0)
            if s.find("dialog_any"):
                txt = s.pg.read(s.W["dialog"], last=True)
                if not s.dialog_says(txt, code, side, contracts):
                    try: s.tclick("dialog_cancel", within=s.W["dialog"], what="cancel the confirmation")
                    except CursorError: pass
                    return dict(ok=False, state="refused", why=f"the confirmation does not read {side} {contracts} {code}: cancelled ({txt[:160]!r})")
                s.tclick("dialog_confirm", within=s.W["dialog"], what="confirm the order"); time.sleep(1.0)
        except CursorError as e:
            return dict(ok=False, state="unconfirmed", why=f"NOT CONFIRMED (Place may have been pressed): {e}", halt=True)
        row = None; end = time.time() + 12
        while time.time() < end:
            try: row = s.positions().get(code)
            except CursorError: row = None
            if row and abs(row["qty"]) >= contracts: break
            time.sleep(1.0)
        if not row:
            return dict(ok=False, state="unconfirmed", why=f"NOT CONFIRMED: no {code} position row {round(time.time() - pressed)} s after Place", halt=True)
        if (row["qty"] > 0) != (side == "buy") or abs(row["qty"]) != contracts:
            return dict(ok=False, state="unconfirmed", why=f"NOT CONFIRMED: the row shows {row['qty']} {code} (want {sg * contracts})", halt=True, row=row)
        log("filled", code=code, qty=row["qty"], avg=row["avg"])
        tpq, slq = float(fx(root, tp)), float(fx(root, sl))
        ok_prot = False
        for _ in range(4):
            try: ok_prot = s.protected(code, tpq, slq)
            except CursorError: ok_prot = False
            if ok_prot: break
            time.sleep(1.5)
        if not ok_prot:
            c = s.close(root, log, code=code, force=True)
            return dict(ok=False, state="flattened", why=f"TP {tpq} / SL {slq} not on the page after the fill: closed ({c.get('ok')}) and halted", halt=True)
        log("protected", code=code, tp=tpq, sl=slq)
        return dict(ok=True, state="open", fill=row["avg"] if row["avg"] else px, tp=tpq, sl=slq, code=code, contracts=contracts, tv_px=px)
    def close(s, root, log=None, code=None, force=False):
        """Close OUR contract's row from its own Close control (confirmed if asked), read back that it is gone, then cancel any
        TP/SL order left working on it."""
        log = log or (lambda *a, **k: None)
        if not s.press and not force: return dict(ok=False, state="dry")
        code = code or contract(s.acct, root, dt.datetime.fromtimestamp(core.now_s(), NY).date()).split(":")[-1]
        try:
            s.wake(); s.check_account()
            if code not in s.positions(): left = 0
            else:
                s._table("positions"); s.row_click(code, "row_close", what="close the position"); time.sleep(1.0)
                if s.find("dialog_any"):
                    txt = s.pg.read(s.W["dialog"], last=True)
                    if code not in txt.replace(" ", ""): raise CursorError(f"the close confirmation does not name {code}: {txt[:120]!r}")
                    s.tclick("dialog_close_confirm", within=s.W["dialog"], what="confirm the close"); time.sleep(1.0)
                left = None
                for _ in range(10):
                    left = (s.positions().get(code) or {}).get("qty", 0)
                    if not left: break
                    time.sleep(1.0)
            leftovers = s.working(code)
            for o in leftovers:
                try: s._table("orders"); s.row_click(code, "row_cancel", extra=[c for c in o["raw"] if re.search(r"\d", c)][-1:], what="cancel a leftover order"); time.sleep(0.8)
                except CursorError as e: log("cancel_failed", code=code, error=str(e))
            log("closed" if not left else "close_failed", code=code, left=left, leftovers=len(leftovers))
            return dict(ok=not left, left=left)
        except CursorError as e:
            log("close_failed", code=code, error=str(e)); return dict(ok=False, why=str(e))
