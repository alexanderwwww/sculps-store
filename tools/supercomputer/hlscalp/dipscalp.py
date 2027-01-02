# The 24/7 leveraged dip scalp on Hyperliquid (strats.dip + strats.dip_gate), tested before it was built (Alex, 24 Nov 2026).
#   python3 dipscalp.py            24 months Binance 1m BTC/ETH/SOL (hlscalp/data), Hyperliquid fees read live, 24/7, one trade at a time
# Model = the live road in x/run.py: signal on a closed tf bar, the WHY waits 60 s, then the gate on the price at that moment (late,
# through the stop, 3x cost), a post-only limit at that price that fills only when a later 1m bar trades THROUGH it (90 s, cancelled
# if price runs 0.1% away), maker TP, taker stop + 0.02% slip, out at market after max_hold_min, 1h+4h trend (reborn check 1),
# calc.plan at the live equity with up to 5x leverage / 1.5% risk / 3x notional, and the day floor: -6% of equity stops the day.
# Variant chosen on the first 2/3 of the span ONLY; the last 1/3 is reported as it comes out.
import datetime as dt, json, os, sys, time, statistics as stt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules, calc, readers, strats
import backtest as BT
MIN = 60_000; TZ = rules.schedule.TZ
LIMITS = dict(max_leverage=5, risk_pct_per_stop=0.015)
BASE = dict(rules.DEFAULT, family="dip", trend="1h4h", min_stop=0.0015, max_stop=0.012, alo_secs=90, alo_away=0.001, dip_bars=12, dip_atr=1.0)

def grid():
    G = []
    for dip in ("ema", "pull"):
        for tf in (1, 5):
            for tr in (1.0, 1.5, 2.0): G.append(dict(BASE, dip=dip, tf=tf, tgt_r=tr, max_hold_min=30 if tf == 1 else 90))
    return G
def tag(P): return f"dip-{P['dip']} {P['tf']}m {P['tgt_r']}R hold{P['max_hold_min']}"

def simulate(markets, P, S, why_s=60, day_floor=0.06):
    sigs = []
    for o, (name, pr) in enumerate(markets):
        for sg in pr.signals(P): sigs.append(dict(sg, mkt=name, pr=pr, o=o))
    sigs.sort(key=lambda x: (x["t"], x["o"])); T = []; busy = 0; day = None; dpnl = 0.0; F = dict(sig=0, gate=0, refused=0, missed=0, fill=0, floor=0)
    for sg in sigs:
        if sg["t"] < busy: continue
        dk = dt.datetime.fromtimestamp(sg["t"] / 1000, TZ).date()
        if dk != day: day = dk; dpnl = 0.0
        if dpnl <= -day_floor: F["floor"] += 1; continue
        pr = sg["pr"]
        if not pr.trends["1h4h"].ok(sg["t"], sg["side"]): continue
        F["sig"] += 1; B = pr.base; snap = pr.snap
        i = rules.idx_after(B, sg["t"] + why_s * 1000)
        if i is None: continue
        px = B[i][1]
        ok, _ = strats.dip_gate(sg["side"], sg["e"], sg["stop"], sg["tgt"], px, snap["maker"], snap["taker"], S["all"]["taker_slippage"], P["min_stop"])
        if not ok: F["gate"] += 1; continue
        pl = calc.plan("hyperliquid", sg["side"], px, sg["stop"], sg["tgt"], snap, S, now=snap["ts"], limits=LIMITS)
        if not pl["ok"]: F["refused"] += 1; continue
        ok, j = rules.alo_fill(B, i, sg["side"], px, max(1, int(P["alo_secs"] // 60) + 1), P["alo_away"])
        if not ok: F["missed"] += 1; busy = sg["t"] + MIN; continue
        F["fill"] += 1
        xp, k, kind = rules.walk1m(B, j, sg["side"], sg["stop"], sg["tgt"], P["max_hold_min"])
        r = calc.exit_r("hyperliquid", sg["side"], px, sg["stop"], xp, kind, snap, S)
        frac = r * pl["risk_usd"] / snap["equity"]; dpnl += frac
        T.append(dict(t=sg["t"], mkt=sg["mkt"], side=sg["side"], kind=kind, r=r, frac=frac, lev=pl["leverage"], risk_pct=pl["risk_usd"] / snap["equity"]))
        busy = B[k][0] + MIN
    return T, F

def stats(T):
    if not T: return dict(n=0, win=None, avgR=None, sumR=0, ret_pct=0)
    rs = [t["r"] for t in T]; eq = 1.0; peak = 1.0; dd = 0.0
    for t in T: eq *= 1 + t["frac"]; peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return dict(n=len(T), win=round(sum(r > 0 for r in rs) / len(rs), 3), avgR=round(stt.mean(rs), 3), sumR=round(sum(rs), 1),
                ret_pct=round((eq - 1) * 100, 1), maxdd_pct=round(dd * 100, 1), per_day=round(len(T) / max(1, (T[-1]["t"] - T[0]["t"]) / 86_400_000), 2))

def main():
    S = readers.settings(); hl = readers.reader("hyperliquid"); SN = {c: hl.snapshot(c) for c in ("BTC", "ETH", "SOL")}
    out = [f"live read: equity ${SN['BTC']['equity']:.2f}, maker {SN['BTC']['maker']:.4%}, taker {SN['BTC']['taker']:.4%}, slip {S['all']['taker_slippage']:.2%}"]
    mk = [(c, BT.Prep(BT.binance_1m(c), 1, "utc", SN[c])) for c in ("BTC", "ETH", "SOL")]
    t0 = min(p.base[0][0] for _, p in mk); t1 = max(p.base[-1][0] for _, p in mk); cut = t0 + (t1 - t0) * 2 / 3
    f = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    out.append(f"data: Binance USDT-M 1m BTC/ETH/SOL {f(t0)} to {f(t1)}; IS < {f(cut)} <= OOS; 24/7, one position at a time")
    rows = []
    for P in grid():
        T, F = simulate(mk, P, S)
        a = stats([t for t in T if t["t"] < cut]); b = stats([t for t in T if t["t"] >= cut]); s = stats(T)
        rows.append((P, T, s, a, b, F))
        out.append(f"  {tag(P):26s} n {s['n']:5d} win {s['win']} avgR {s['avgR']} | IS {a['avgR']} n {a['n']} ret {a['ret_pct']}% | OOS {b['avgR']} n {b['n']} ret {b['ret_pct']}% | {F}")
        print(out[-1], flush=True)
    P, T, s, a, b, F = max([r for r in rows if r[3]["n"] >= 30], key=lambda r: r[3]["avgR"])
    per = {c: dict(IS=stats([t for t in T if t["mkt"] == c and t["t"] < cut]), OOS=stats([t for t in T if t["mkt"] == c and t["t"] >= cut])) for c, _ in mk}
    ex = {k: sum(t["kind"] == k for t in T) for k in ("target", "stop", "time")}
    out.append(f"\nCHOSEN on IS only: {tag(P)}\n  all {s}\n  IS  {a}\n  OOS {b}\n  exits {ex}\n  per coin {json.dumps(per)}")
    print("\n".join(out[-6:]))
    res = dict(rule=tag(P), params=P, all=s, IS=a, OOS=b, fills=F, exits=ex, per_coin=per, tested=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
               variants=[dict(rule=tag(r[0]), all=r[2], IS=r[3], OOS=r[4]) for r in rows])
    json.dump(res, open(os.path.join(HERE, "dipscalp-results.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "dipscalp-report.txt"), "w").write("\n".join(out) + "\n")

if __name__ == "__main__": main()
