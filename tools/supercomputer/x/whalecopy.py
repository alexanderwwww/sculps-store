# WHALE COPY (Alex, 24 Nov 2026 13:05 Athens, after hearing the risk once: "Copy trade all 7 of them, all at the same time.
# Whoever moves first, it's ok. Whatever they trade, full leverage." Then: "put stop loss is ok", and three take profits "like
# the gold" preset: +15%, +50%, +100% on the position, a third of the size at each).
#   Reads: each wallet's open positions from Hyperliquid's PUBLIC info API (clearinghouseState), every poll_s seconds.
#   Orders: ONLY through the cursor on app.hyperliquid.xyz (hltrade.HLPage via the broker). No exchange API order, ever.
#   A NEW position by any of the wallets (a coin that was flat, or a flip of side) -> the same coin and side on Alex's account,
#   at the coin's maximum leverage (meta, live), with the whole free margin (margin_use), market order. One copy at a time.
#   Stop on the ticket: stop_pct from the entry, or stop_liq_frac of the way to the liquidation price if that is closer.
#   After the fill: the stop is read back on the exchange (else flattened + halted), the liquidation price is read back (a
#   stop beyond it -> flattened + halted), then three reduce-only GTC limit take profits at tp_roe / leverage, read back.
#   Exit: the copied whale closes, cuts the position by exit_reduce or more (from its peak since we copied), or flips -> the
#   rest is closed at market through the page and X's leftover orders are cancelled by price. Or the stop / last TP fills.
#   Positions the wallets already held when the job starts are never copied (a baseline is taken first).
import json, math, os, time
import core, marketdata as M
from core import CursorError, journal, status
JOB = "whale_copy"

def state_path(): return os.path.join(core.jdir(), "whale-copy-state.json")
def load():
    try: return json.load(open(state_path()))
    except Exception: return {}
def save(st):
    os.makedirs(core.jdir(), exist_ok=True); p = state_path() + ".tmp"; json.dump(st, open(p, "w"), indent=1, default=str); os.replace(p, state_path())
def holding(): return bool(load().get("open"))  # other Hyperliquid rules stay off the account while a copy is open

# ---------------- pure pieces (unit-tested) ----------------
def banned(coin, never):
    c = coin.upper(); return c in never or (c.startswith("K") and c[1:] in never)  # kPEPE style names count as the coin
def new_opens(prev, cur):
    """Coins in cur that were flat in prev, or whose side flipped: [(coin, now_szi, before_szi)]."""
    out = []
    for coin, q in cur.items():
        p = prev.get(coin, 0.0)
        if q and (not p or (p > 0) != (q > 0)): out.append((coin, q, p))
    return out
def exit_reason(side, peak, now, cut):
    """Why the copy must close now, or None. side +1/-1 (ours = the whale's at the copy), peak = the whale's largest size since."""
    if not now: return "the whale closed it"
    if (now > 0) != (side > 0): return "the whale flipped"
    if abs(now) <= (1 - cut) * peak + 1e-12: return f"the whale cut it to {abs(now) / peak:.0%} of its peak"
    return None
def floor_to(x, d): f = 10 ** d; return math.floor(x * f + 1e-9) / f
def size_plan(free, lev, px, taker, d, P, min_notional=10.0):
    """Whole free margin at the max leverage; stop = stop_pct, or stop_liq_frac of the way to liquidation if closer.
    Liquidation distance (cross, the whole account behind it): (free - entry fee) / notional - maintenance (1 / (2 x max lev))."""
    size = floor_to(free * lev * P["margin_use"] / px, d); N = size * px
    if N < min_notional: return dict(ok=False, reason=f"free margin ${free:.2f} x {lev}x gives ${N:.2f}, under the ${min_notional:g} minimum order")
    d_liq = (free - N * taker) / N - 1 / (2 * lev)
    stop_d = min(P["stop_pct"], P["stop_liq_frac"] * d_liq)
    if stop_d <= 0: return dict(ok=False, reason=f"no room for a stop before liquidation ({d_liq:.4%})")
    return dict(ok=True, size=size, notional=round(N, 2), lev=lev, d_liq=d_liq, stop_d=stop_d, risk_usd=round(N * stop_d + 2 * N * taker, 2))
def tp_legs(size, d, entry, side, lev, roes, px_round, min_notional=10.0):
    """Equal parts at each ROE (price move = roe / lev). A part under the minimum order is folded into the next level."""
    n = len(roes); legs = []; left = size; carry = 0.0
    for i, r in enumerate(roes):
        q = left if i == n - 1 else floor_to(size / n, d) + carry
        q = round(min(q, left), d); px = px_round(entry * (1 + side * r / lev), d)
        if i < n - 1 and q * px < min_notional: carry = q; continue
        if q <= 0: continue
        legs.append(dict(roe=r, px=px, sz=q)); left = round(left - q, d); carry = 0.0
    if len(legs) > 1 and legs[-1]["sz"] * legs[-1]["px"] < min_notional:  # the last part too small: it joins the level before
        last = legs.pop(); legs[-1]["sz"] = round(legs[-1]["sz"] + last["sz"], d)
    return legs

class WhaleCopy:
    def __init__(s, x):
        s.x = x; s.S = x.S; s.P = x.S["strategies"][JOB]; s.st = load(); s.fresh = True; s._meta = (0, {}); s.tab_t = 0; s.tab_note = "tab not checked yet"
        s.never = {c.upper() for c in s.P.get("never", [])}
    @property
    def V(s): return s.x.v(s.P["venue"])
    def wallets(s): return [(w["a"].lower(), w.get("name") or w["a"][:10]) for w in s.P["wallets"]]
    def read(s, a):
        c = M.info({"type": "clearinghouseState", "user": a})
        return {p["position"]["coin"]: float(p["position"]["szi"]) for p in c.get("assetPositions", []) if float(p["position"]["szi"])}
    def meta(s):
        if time.time() - s._meta[0] > 600: s._meta = (time.time(), {u["name"]: u for u in M.info({"type": "meta"})["universe"]})
        return s._meta[1]
    def save(s): save(s.st)

    # ---------------- the one Hyperliquid tab (never-again: never pile up tabs) ----------------
    def ensure_tab(s):
        if time.time() - s.tab_t < 60: return
        s.tab_t = time.time(); host = s.V.host; tabs = []
        for _ in range(3):  # an empty answer is not "no tabs" (audit 24 Nov): read up to 3 times, and never open on an empty list
            r = core.line({"type": "tabs"}, 20); tabs = r.get("tabs") or []
            if tabs: break
        if not tabs: s.tab_note = "the line did not list Chrome's tabs: no tab opened"; return
        mine = [t for t in tabs if host in (t.get("url") or "")]
        if mine:
            if s.st.get("tab") != mine[0]["id"]: s.st["tab"] = mine[0]["id"]; s.save(); journal(JOB, "tab", reuse=mine[0]["id"], hl_tabs=len(mine), tabs=len(tabs))
            s.tab_note = f"tab {mine[0]['id']} ({len(mine)} Hyperliquid, {len(tabs)} tabs)"; return
        if time.time() - s.st.get("tab_opened_t", 0) < 600:
            s.tab_note = f"no Hyperliquid tab listed; one was opened {time.time() - s.st['tab_opened_t']:.0f} s ago, not opening another"; return
        url = ("http://" if host.startswith(("127.0.0.1", "localhost")) else "https://") + host + "/trade/BTC"
        r = core.line({"type": "open", "url": url, "active": False}, 20); tid = (r.get("opened") or {}).get("id")
        s.st.update(tab=tid, tab_opened_t=time.time()); s.save(); time.sleep(3)
        after = (core.line({"type": "tabs"}, 20).get("tabs") or [])
        n_hl = len([t for t in after if host in (t.get("url") or "")])
        journal(JOB, "tab_open", id=tid, tabs_before=len(tabs), tabs_after=len(after), hl_tabs=n_hl, answer=r)
        s.tab_note = f"opened ONE background tab {tid} (tabs {len(tabs)} -> {len(after)}, Hyperliquid {n_hl})"

    # ---------------- every poll ----------------
    def tick(s):
        P = s.P
        if not P.get("on"): return status("whale-copy", "off in settings")
        s.ensure_tab()
        if s.st.get("halted"): return status("whale-copy", f"HALTED: {s.st['halted']} (Claude checks it before anything else) | {s.tab_note}")
        cur = {}; bad = 0
        for a, n in s.wallets():
            try: cur[a] = s.read(a)
            except Exception: bad += 1
        seen = s.st.get("seen") or {}
        if s.fresh and (not seen or time.time() - s.st.get("seen_t", 0) > P["baseline_max_age_s"]):
            s.st.update(seen=cur, seen_t=time.time()); s.fresh = False; s.save()
            journal(JOB, "baseline", wallets={a[:10]: v for a, v in cur.items()})
            return status("whale-copy", f"watching {len(cur)}/{len(P['wallets'])} whales every {P['poll_s']} s; baseline taken, their {sum(len(v) for v in cur.values())} existing positions are never copied | {s.tab_note}")
        s.fresh = False
        o = s.st.get("open")
        if o: s.manage(o, cur.get(o["wallet"]) if o["wallet"] in cur else None)
        events = []
        for a, n in s.wallets():
            if a not in cur: continue
            if a in seen: events += [(a, n, c, q, p) for c, q, p in new_opens(seen[a], cur[a])]
            seen[a] = cur[a]
        s.st.update(seen=seen, seen_t=time.time()); s.save()
        for a, n, c, q, p in events: journal(JOB, "whale_open", wallet=a, name=n, coin=c, szi=q, before=p)
        for a, n, c, q, p in events:
            if s.st.get("open"): journal(JOB, "skip", coin=c, wallet=a, reason="one copied position at a time (first mover wins)"); continue
            if s.copy(a, n, c, q): break  # tried: the next event is the next poll's business only if it is still new (it is not)
        o = s.st.get("open"); tail = f"{bad} wallet read(s) failed | " if bad else ""
        if o: return status("whale-copy", f"{tail}{o['coin']} {'long' if o['side'] > 0 else 'short'} copied from {o['name']} @ {o['entry']:.6g}, {o['lev']}x, SL {o['sl']:.6g}, TPs {', '.join(f'{t:.6g}' for t in o.get('tps', []))}, left {o['size_now']:g} | {s.tab_note}")
        status("whale-copy", f"{tail}watching {len(cur)}/{len(P['wallets'])} whales every {P['poll_s']} s, flat, waiting for a new open | {s.tab_note}")

    # ---------------- copy one new open ----------------
    def copy(s, a, n, coin, q):
        """True when the copy got as far as the WHY (placed, refused by the page, or stopped); False for a quiet skip."""
        P = s.P; J = lambda ev, **kw: journal(JOB, ev, coin=coin, wallet=a, name=n, **kw); sd = 1 if q > 0 else -1; sdw = "long" if sd > 0 else "short"
        if banned(coin, s.never): J("skip", reason=f"{coin} is never traded (standing rule)"); return False
        u = s.meta().get(coin)
        if not u or u.get("isDelisted"): J("skip", reason=f"{coin} is not on Hyperliquid's main perp list"); return False
        if os.path.exists(core.tmp("hl-stop")): J("stopped", reason=f"{core.tmp('hl-stop')} exists"); return True
        V = s.V
        try:
            theirs = V.positions(); rest = V.b.open_orders()
            if theirs or rest: J("skip", reason=f"Alex's account is not flat ({len(theirs)} position(s), {len(rest)} order(s)): a copy needs the whole margin"); return False
            snap = V.snapshot(coin); bid, ask = M.book(coin)
        except Exception as ex: J("skip", reason=f"cannot read the account live ({ex})"); return False
        free = snap["equity"] - snap["margin_used"]; lev = int(snap["venue_max_lev"]) if P["leverage"] == "max" else int(P["leverage"]); px = ask if sd > 0 else bid
        d = snap["sz_decimals"]; pl = size_plan(free, lev, px, snap["taker"], d, P, snap.get("min_notional", 10.0))
        if not pl["ok"]: J("skip", reason=pl["reason"]); return False
        import rules
        sl = rules.px_round(px * (1 - sd * pl["stop_d"]), d)
        tps = [rules.px_round(px * (1 + sd * r / lev), d) for r in P["tp_roe"]]
        lines = [f"COPY {sdw.upper()} {coin} on hyperliquid @ ~{px:.6g}: {n} opened {abs(q):g} {coin} {sdw}",
                 f"size {pl['size']} {coin} = ${pl['notional']:.2f} at {lev}x (the coin's max), {P['margin_use']:.0%} of ${free:.2f} free margin, market",
                 f"stop {sl:.6g} ({pl['stop_d']:.2%}; liquidation ~{pl['d_liq']:.2%} away), loss at the stop ~${pl['risk_usd']:.2f}",
                 f"take profits after the fill: {', '.join(f'+{r:.0%} ROE {t:.6g}' for r, t in zip(P['tp_roe'], tps))}, 1/3 each",
                 f"out when {n} closes, cuts {P['exit_reduce']:.0%}+ or flips",
                 "Alex 13:05: copy all 7, first mover wins, full leverage"]
        why_s = float(os.environ.get("X_WHY_DELAY", P["why_delay_s"]))
        if not core.show_why(JOB, lines, V.host if s.x.press else None, why_s): J("stopped", reason="hl-stop appeared during the WHY wait, not placed"); return True
        try: still = s.read(a).get(coin, 0.0)
        except Exception as ex: J("skip", reason=f"cannot re-read the whale after the WHY ({ex})"); return True
        if not still or (still > 0) != (sd > 0): J("skip", reason=f"{n} is already out of {coin} after the WHY wait"); return True
        try:
            with core.Lock(P["venue"]): res = s.place(coin, sd, pl, sl, lev, d, J)
        except core.Busy as b: J("skip", reason=str(b)); return True
        if res.get("halt"): s.st["halted"] = res.get("why"); s.save()
        if not res.get("ok"): J("not_placed", state=res.get("state"), why=res.get("why")); return True
        s.st["open"] = dict(coin=coin, side=sd, wallet=a, name=n, peak=abs(still), entry=res["entry"], size=res["size"], size_now=res["size"], lev=lev,
                            sl=res["sl"], tps=res["tps"], oids=res["oids"], at=core.now_s(), risk_usd=pl["risk_usd"])
        s.save(); J("open", entry=res["entry"], size=res["size"], lev=lev, sl=res["sl"], tps=res["tps"]); return True

    def place(s, coin, sd, pl, sl, lev, d, J):
        V = s.V; b = V.b; side = "long" if sd > 0 else "short"; cside = "short" if sd > 0 else "long"; import rules
        ok, r = b.set_leverage(coin, lev)
        if not ok: return dict(ok=False, state="rejected", why=f"leverage {lev}x: {r}")
        try:
            before, _ = b.position(coin)
            t = b.pg.ticket(coin, side, pl["size"], None, sl, kind="market")
            if not s.x.press: J("dry_ticket", ticket=t, size=pl["size"], sl=sl, lev=lev); return dict(ok=False, state="dry", why="dry: ticket filled, Place Order not pressed")
            msg = b.pg.submit()
        except CursorError as ex: return dict(ok=False, state="error", why=str(ex), halt="confirm" in str(ex))
        if msg: return dict(ok=False, state="rejected", why=msg)
        rb = b.H.readback(V.addr, coin, side, pl["size"], None, before)
        if rb["state"] != "filled": return dict(ok=False, state="unconfirmed", why="NOT CONFIRMED: no position on the exchange after Place Order", halt=True)
        pos, entry = b.position(coin); J("filled", position=pos, entry=entry, of=pl["size"])
        pr = b.protections(coin, side, entry)
        if not (pr["sl"] and sum(o["sz"] for o in pr["sl"]) >= abs(pos) * 0.999):
            J("unprotected", seen=pr); c = b.close(coin); J("flattened", result=c)
            return dict(ok=False, state="flattened", why="the stop is not on the exchange after the fill: closed and halted", halt=True)
        slx = pr["sl"][0]["px"]
        try: liq = next((float(p["position"].get("liquidationPx") or 0) for p in M.info({"type": "clearinghouseState", "user": V.addr}).get("assetPositions", []) if p["position"]["coin"] == coin), 0.0)
        except Exception: liq = 0.0
        if liq and ((slx <= liq) if sd > 0 else (slx >= liq)):
            J("stop_beyond_liquidation", sl=slx, liq=liq); c = b.close(coin); b.cleanup(coin, oids=[o["oid"] for o in pr["sl"]]); J("flattened", result=c)
            return dict(ok=False, state="flattened", why=f"the stop {slx} sits beyond the liquidation price {liq}: closed and halted", halt=True)
        legs = tp_legs(abs(pos), d, entry, sd, lev, s.P["tp_roe"], rules.px_round)
        for g in legs:
            for attempt in (1, 2):
                try: m = b.pg.reduce_limit(coin, cside, g["sz"], g["px"])
                except CursorError as ex: m = str(ex)
                if not m: break
                J("tp_reject", px=g["px"], sz=g["sz"], attempt=attempt, error=m)
        oo = b.open_orders(coin); want = "A" if sd > 0 else "B"
        tps = [o for o in oo if o.get("side") == want and not o.get("isTrigger") and any(abs(float(o["limitPx"]) - g["px"]) <= g["px"] * 1e-6 for g in legs)]
        got = sorted({float(o["limitPx"]) for o in tps})
        J("protected" if len(got) == len(legs) else "tp_missing", sl=slx, liq=liq, tps=got, wanted=[g["px"] for g in legs])
        oids = [o["oid"] for o in pr["sl"]] + [o["oid"] for o in tps]
        return dict(ok=True, entry=entry, size=abs(pos), sl=slx, tps=got, oids=oids)

    # ---------------- the open copy ----------------
    def manage(s, o, whale):
        V = s.V; b = V.b; coin = o["coin"]; J = lambda ev, **kw: journal(JOB, ev, coin=coin, wallet=o["wallet"], name=o["name"], **kw)
        try: pos, _ = b.position(coin)
        except Exception: return
        fl = lambda: [x for x in b.fills_since(coin, int(o["at"] * 1000) - 60_000) if str(x.get("dir", "")).startswith("Close")]
        if not pos:  # the stop or the last take profit closed it on the exchange
            try: cl = fl()
            except Exception: cl = []
            usd = sum(float(x.get("closedPnl") or 0) - float(x.get("fee") or 0) for x in cl)
            last = float(cl[-1]["px"]) if cl else o["sl"]
            kind = "stop" if abs(last - o["sl"]) <= abs(last - (o["tps"][-1] if o.get("tps") else o["entry"])) else "target"
            try: b.cleanup(coin, oids=o.get("oids"))
            except Exception: pass
            return s.done(J, kind, last, f"closed on the exchange by its own {'stop' if kind == 'stop' else 'take profits'} (fills read back)", usd)
        if abs(pos) < o["size_now"] * 0.999: J("tp_hit", left=abs(pos), was=o["size_now"]); o["size_now"] = abs(pos); s.save()
        if whale is None: return  # the whale's read failed this poll: no decision on a missing read
        w = whale.get(coin, 0.0)
        if w and (w > 0) == (o["side"] > 0) and abs(w) > o["peak"]: o["peak"] = abs(w); s.save()
        why = exit_reason(o["side"], o["peak"], w, s.P["exit_reduce"])
        if not why: return
        if not s.x.press: J("dry_close", why=why); return
        try:
            with core.Lock(s.P["venue"]): r = b.close(coin)
        except core.Busy as ex: return J("close_failed", why=str(ex))
        if r.get("status") != "ok": return J("close_failed", result=r)
        try: b.cleanup(coin, oids=o.get("oids"))
        except Exception: pass
        time.sleep(1)
        try: cl = fl()
        except Exception: cl = []
        usd = sum(float(x.get("closedPnl") or 0) - float(x.get("fee") or 0) for x in cl)
        J("closed", result=r); s.done(J, "whale", float(cl[-1]["px"]) if cl else 0.0, why, usd)
    def done(s, J, kind, px, why, usd):
        o = s.st.pop("open", None) or {}; s.save()  # R against the planned loss at the stop (the council reads R on every exit)
        J("exit", rule=JOB, mode="live", kind=kind, px=px, usd=round(usd, 4), R=round(usd / max(o.get("risk_usd") or 1e-9, 1e-9), 3), why=why)
