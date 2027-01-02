# THE EQUATION, read from eq-<lag>.pkl (replay.py). Per trade, exactly additive (fractions of the 0.8 SOL stake):
#   net = I + drift_in + drift_out + impact - fee
#   I         ideal move: price when the exit was decided / last print at the signal - 1 (zero lag, zero cost)
#   drift_in  what the 9 s entry lag cost: (px_dec/entry - 1) - I            drift_out  exit lag: (gross without impact) - (px_dec/entry - 1)
#   impact    our own 0.8 SOL against the curve/pool, both sides            fee        6% (GMGN 1%/side + curve 1.25%/side + tip/priority)
# EV = p*W - (1-p)*L (net, so C is inside W and L) and the cost-free form EV = E[I] - C, C = fee - E[drift_in + drift_out + impact].
#   python3 eq.py eq-9.pkl [eq-2.pkl] [JOURNAL]
import sys, pickle, collections, datetime, json
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); FEE = 0.06
def trades(P):
    T = []
    for r in P["rows"]:
        if r.get("blind"): continue
        e = P["res"].get((r["system"], r["mint"]))
        if not e: continue
        g = e["gross"]; si = 1 + e["slip_in"]; so = 1 + e["slip_out"]
        if e.get("ladder") or not e.get("px_sig") or not e.get("px_dec") or not e.get("entry"):
            I = (1 + g) * si * so - 1; din = dout = 0.0
        else:
            I = e["px_dec"] / e["px_sig"] - 1; g1 = e["px_dec"] / e["entry"] - 1; g2 = (1 + g) * si * so - 1
            din, dout = g1 - I, g2 - g1
        imp = g - ((1 + g) * si * so - 1)
        dd = (e["mn"] / e["entry"] - 1) if e.get("mn") and e.get("entry") else 0.0
        why = e.get("why_out") or ""
        T.append(dict(sys=r["system"], mint=r["mint"], t=r["signal_utc"], net=e["net"], gross=g, I=I, din=din, dout=dout, imp=imp, dd=dd,
                      drop10=e.get("drop10", 0.0), why=why, inn=e["in"], x=e["x"], day=datetime.datetime.fromtimestamp(r["signal_utc"], ATH).strftime("%d")))
    BAD.extend(d for d in T if d["gross"] > 10)
    return sorted((d for d in T if d["gross"] <= 10), key=lambda d: d["t"])
BAD = []
def eqrow(T):
    n = len(T)
    if not n: return None
    win = [d["net"] for d in T if d["net"] > 0]; los = [-d["net"] for d in T if d["net"] <= 0]
    p = len(win) / n; W = sum(win) / len(win) if win else 0.0; L = sum(los) / len(los) if los else 0.0
    m = lambda k: sum(d[k] for d in T) / n
    ev = sum(d["net"] for d in T) / n
    srt = sorted(d["net"] for d in T)
    rug = sum(d["net"] for d in T if kind(d) == "loss: rug crash") / n
    return dict(rug=rug, n=n, p=p, W=W, L=L, EV=ev, pbe=L / (W + L) if W + L else float("nan"), I=m("I"), din=m("din"), dout=m("dout"), imp=m("imp"),
                C=FEE - m("din") - m("dout") - m("imp"), wo3=sum(srt[:-3]) / (n - 3) if n > 3 else float("nan"), sol=0.8 * sum(srt), sol3=0.8 * sum(srt[:-3]))
def killer(e):
    parts = {"edge (E[I] < 0)": min(0.0, e["I"]), "fee 6%": -FEE, "lag drift": min(0.0, e["din"] + e["dout"]), "impact": e["imp"], "rug crashes (L tail)": e["rug"]}
    return min(parts, key=parts.get)
def pc(x): return f"{100 * x:+.1f}%"
def table(T, title):
    S = collections.defaultdict(list)
    for d in T: S[d["sys"]].append(d)
    out = [f"### {title}", "| system | n | p | W | L | EV/trade | break-even p | E[I] ideal | drift in | drift out | impact | C total | rug-crash drag | kills it | EV w/o best 3 |", "|" + "---|" * 15]
    for k in sorted(S, key=lambda k: -eqrow(S[k])["p"]):
        e = eqrow(S[k])
        if e["n"] < 5: continue
        out.append(f"| {k} | {e['n']} | {100 * e['p']:.0f}% | {pc(e['W'])} | {pc(-e['L'])} | {pc(e['EV'])} | {100 * e['pbe']:.0f}% | {pc(e['I'])} | {pc(e['din'])} | {pc(e['dout'])} | {pc(e['imp'])} | {pc(e['C'])} | {pc(e['rug'])} | {killer(e)} | {pc(e['wo3'])} |")
    return "\n".join(out)
def kind(d):
    if d["net"] > 0: return "win: tp" if d["why"].startswith("tp") else "win: other exit"
    if d["why"].startswith("rug") or d["drop10"] <= -0.30 or d["dd"] <= -0.50: return "loss: rug crash"
    if d["why"].startswith("sl"): return "loss: stop hit"
    if d["why"].startswith("tp"): return "loss: tp decided, lag ate it"
    return "loss: slow bleed (time/stall)"
def split(T, name):
    e = eqrow(T); n = len(T)
    G = collections.defaultdict(list)
    for d in T: G[kind(d)].append(d)
    out = [f"#### {name}: n{n}, p {100 * e['p']:.0f}%, W {pc(e['W'])}, L {pc(-e['L'])}, EV {pc(e['EV'])}/trade, break-even p {100 * e['pbe']:.0f}%",
           "| bucket | n | share of trades | mean net | sum net (stake units) | E[I] | drift in | drift out | impact | fee |", "|" + "---|" * 10]
    for k in sorted(G):
        g = G[k]; m = lambda f: sum(x[f] for x in g) / len(g)
        out.append(f"| {k} | {len(g)} | {100 * len(g) / n:.0f}% | {pc(m('net'))} | {sum(x['net'] for x in g):+.2f} | {pc(m('I'))} | {pc(m('din'))} | {pc(m('dout'))} | {pc(m('imp'))} | -6.0% |")
    # stop slippage and tp shortfall (level vs what the trade booked before the fee)
    sl = [d for d in T if d["why"].startswith("sl")]; tp = [d for d in T if d["why"].startswith("tp")]
    if sl: out.append(f"- stop exits n{len(sl)}: booked gross {pc(sum(d['gross'] for d in sl) / len(sl))} (stop level {d_lvl(sl[0]['why'])}), lag part {pc(sum(d['dout'] for d in sl) / len(sl))}")
    if tp: out.append(f"- tp exits n{len(tp)}: booked gross {pc(sum(d['gross'] for d in tp) / len(tp))} (level {d_lvl(tp[0]['why'])}), exit lag {pc(sum(d['dout'] for d in tp) / len(tp))}, {sum(d['net'] <= 0 for d in tp)} net losers")
    # what flips EV: each single term moved alone
    p, W, L, EV = e["p"], e["W"], e["L"], e["EV"]
    rug = [d for d in T if kind(d) == "loss: rug crash"]
    norug = eqrow([d for d in T if kind(d) != "loss: rug crash"])
    out.append(f"- to flip EV ({pc(EV)}) one term alone: p {100 * p:.0f}% -> {100 * e['pbe']:.0f}% ({100 * (e['pbe'] - p):+.0f} pts), or W {pc(W)} -> {pc(W - EV / p)}, or L {pc(-L)} -> {pc(-(L + EV / (1 - p)))}, or C {pc(e['C'])} -> {pc(e['C'] + EV)}")
    out.append(f"- counterfactuals: fee 3.6% (PumpPortal Local) EV {pc(EV + 0.024)}; fee 2.6% (own signer, the floor on the curve) {pc(EV + 0.034)}; zero lag drift (upper bound of speed) {pc(EV - e['din'] - e['dout'])}; "
               f"zero drift AND 2.6% fee {pc(EV - e['din'] - e['dout'] + 0.034)}; a perfect rug filter (the {len(rug)} rug crashes never bought) {pc(norug['EV']) if norug else 'n/a'} on n{norug['n'] if norug else 0} (w/o best 3 {pc(norug['wo3']) if norug else 'n/a'})")
    return "\n".join(out), e
def d_lvl(why):
    import re
    m = re.search(r"([+-]?\d+)%", why); return (m.group(1) + "%") if m else "?"
if __name__ == "__main__":
    P = pickle.load(open(sys.argv[1], "rb")); T = trades(P)
    days = sorted({d["day"] for d in T})
    print(table(T, f"All systems, merged tape (24 Nov 08:44 - 26 Nov 11:44 Athens), lag {P['lag']:g} s, 0.8 SOL, fee 6%, fixed fills"))
    print(f"(dropped as garbage prices, gross > +1000%: {[(d['sys'], d['mint'][:6], round(d['gross'])) for d in BAD]})")
    for name in ("final_stretch", "older_dip", "crowd_dip_safe"):
        s, _ = split([d for d in T if d["sys"] == name], name); print(); print(s)
    if len(sys.argv) > 2 and sys.argv[2].endswith(".pkl"):
        T2 = trades(pickle.load(open(sys.argv[2], "rb")))
        print(); print(table(T2, f"Same, lag {pickle.load(open(sys.argv[2], 'rb'))['lag']:g} s (the lag grid, real decisions re-made)"))
