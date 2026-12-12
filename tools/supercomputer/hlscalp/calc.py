# calc: one trade calculator for every account. Input: venue, side, entry, stop, target, a LIVE snapshot from readers.py, and Alex's
# limits from settings.json. Output: size, $ risk, fees in $, net R after fees, and ok/refused with the reason.
# Nothing account-specific lives here: balances, fees, tick, size precision, leverage caps and contract values come from the snapshot;
# risk %, death line, $ caps and refusal thresholds come from settings.json.
#   python3 calc.py hyperliquid BTC long 87000 86700 87450          (reads the account live, then plans)
import json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import readers

NEED = {"hyperliquid": ("equity", "maker", "taker", "sz_decimals", "venue_max_lev", "min_notional", "ts"),
        "kraken": ("equity", "maker", "taker", "sz_decimals", "venue_max_lev", "contract_size", "ts"),
        "fundednext": ("equity", "day_pnl", "drawdown_left", "point_value", "tick", "commission_rt", "ts"),
        "tvpaper": ("equity", "day_pnl", "drawdown_left", "point_value", "tick", "commission_rt", "ts")}  # TradingView paper, sized as the funded MNQ

def _refuse(out, why): return dict(out, ok=False, reason=why)

def plan(venue, side, entry, stop, target, snap, S=None, size_factor=1.0, entry_maker=True, tp_maker=True, now=None, limits=None):
    """limits: a rule's own leverage / risk % (e.g. the 24/7 dip scalp: 5x, 1.5%), never above reborn's 5x and 5%."""
    S = S or readers.settings(); A = S["all"]; V = S[venue]; s = 1 if side == "long" else -1
    if limits:
        V = dict(V); V.update({k: v for k, v in limits.items() if k in ("max_leverage", "risk_pct_per_stop")})
        V["max_leverage"] = min(V["max_leverage"], A.get("leverage_cap", 5)); V["risk_pct_per_stop"] = min(V["risk_pct_per_stop"], 0.05)  # cap from settings (Alex 24 Nov: 20x)
    out = dict(venue=venue, side=side, entry=entry, stop=stop, target=target)
    if not snap: return _refuse(out, "no live read of the account")
    miss = [k for k in NEED[venue] if snap.get(k) is None]
    if miss: return _refuse(out, f"live read is missing {miss}")
    age = (now or time.time()) - snap["ts"]
    if age > A["max_read_age_s"]: return _refuse(out, f"live read is {age:.0f} s old (> {A['max_read_age_s']} s)")
    d = abs(entry - stop); g = (target - entry) * s
    if d <= 0 or g <= 0 or (stop - entry) * s >= 0: return _refuse(out, "stop/target on the wrong side")
    eq = snap["equity"]; slip = A["taker_slippage"]
    if venue in ("hyperliquid", "kraken"):
        fin = snap["maker"] if entry_maker else snap["taker"] + slip
        ftp = snap["maker"] if tp_maker else snap["taker"] + slip
        fsl = snap["taker"] + slip
        risk_cap = V["risk_pct_per_stop"] * eq * size_factor
        if V.get("max_risk_per_trade_usd"): risk_cap = min(risk_cap, V["max_risk_per_trade_usd"] * size_factor)  # Kraken: $25 a trade (council)
        if venue == "kraken":
            room = eq - V["death_line_usd"]
            if room <= 0: return _refuse(out, f"equity ${eq:.2f} is at or under the death line ${V['death_line_usd']}")
            risk_cap = min(risk_cap, room * d / (d + entry * fin + stop * fsl))  # the stop's loss + its fees stay above the line
        lev = min(V["max_leverage"], snap["venue_max_lev"])
        cs = snap.get("contract_size", 1.0)
        q = min(risk_cap / d, V["max_notional_x_equity"] * eq * size_factor / entry, lev * eq / entry) / cs
        dec = snap["sz_decimals"]; q = math.floor(q * 10 ** dec + 1e-9) / 10 ** dec
        if q <= 0: return _refuse(out, "size rounds to 0")
        units = q * cs
        if units * entry < snap["min_notional"]: return _refuse(dict(out, size=q), f"notional ${units * entry:.2f} under the venue minimum ${snap['min_notional']:.0f}")
        fees_t = units * (entry * fin + target * ftp); fees_s = units * (entry * fin + stop * fsl)
        risk = units * d; gross_t = units * g; out.update(notional=round(units * entry, 4), leverage=lev)
    else:
        pv = snap["point_value"]; tick = snap["tick"]; com = snap["commission_rt"]
        stop_left = min(V["max_risk_per_trade_usd"] * size_factor, snap["drawdown_left"], snap["day_pnl"] - V["day_stop_loss_usd"])
        if snap["day_pnl"] >= V["day_stop_profit_usd"]: return _refuse(out, f"day is done: +${snap['day_pnl']:.0f} reached the ${V['day_stop_profit_usd']} stop")
        per = d * pv + V["slip_ticks_on_stop"] * tick * pv + com
        q = min(V["max_contracts"], int(stop_left // per)) if stop_left > 0 else 0
        if q < 1: return _refuse(out, f"one contract risks ${per:.2f}; room ${stop_left:.2f} (trade cap / drawdown / day stop)")
        fees_t = q * com; fees_s = q * (com + V["slip_ticks_on_stop"] * tick * pv); risk = q * d * pv; gross_t = q * g * pv
    out.update(size=q, risk_usd=round(risk, 4), fees_target=round(fees_t, 4), fees_stop=round(fees_s, 4), gross_target=round(gross_t, 4),
               net_r_target=round((gross_t - fees_t) / risk, 4), net_r_stop=round(-(risk + fees_s) / risk, 4), fee_share=round(fees_t / gross_t, 4),
               read_age_s=round(age, 1))
    if out["net_r_target"] < A["min_net_r_at_target"]: return _refuse(out, f"net R at target {out['net_r_target']:.2f} < {A['min_net_r_at_target']}")
    if out["fee_share"] > A["max_fee_share_of_target"]: return _refuse(out, f"fees eat {out['fee_share']:.0%} of the target (> {A['max_fee_share_of_target']:.0%})")
    return dict(out, ok=True, reason="ok")

def exit_r(venue, side, entry, stop, exit_px, kind, snap, S=None, entry_maker=True):
    """Net R of one finished trade (size-free). kind: target (maker), stop or time (taker + slippage)."""
    S = S or readers.settings(); slip = S["all"]["taker_slippage"]; s = 1 if side == "long" else -1; d = abs(entry - stop)
    if venue in ("hyperliquid", "kraken"):
        fin = snap["maker"] if entry_maker else snap["taker"] + slip
        fout = snap["maker"] if kind == "target" else snap["taker"] + slip
        return ((exit_px - entry) * s - entry * fin - exit_px * fout) / d
    sl = 0 if kind == "target" else S["fundednext"]["slip_ticks_on_stop"] * snap["tick"]
    return ((exit_px - entry) * s - sl - snap["commission_rt"] / snap["point_value"]) / d

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 6: sys.exit("usage: calc.py venue market side entry stop target")
    try: snap = readers.reader(a[0]).snapshot(a[1])
    except readers.ReadError as e: snap = None; print("live read failed:", e)
    print(json.dumps(plan(a[0], a[2], float(a[3]), float(a[4]), float(a[5]), snap), indent=1))
