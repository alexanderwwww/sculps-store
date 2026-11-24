# calc: one trade calculator for every account Alex has. For a venue + side + entry + stop + target it returns the size, the $ at risk,
# the fees in $, the net R after fees, and whether the trade is allowed. Pure math, no network (the live fee numbers below were read
# from each venue on 24 Nov 2026; refresh_* functions re-read them, public endpoints only).
#   python3 calc.py hyperliquid long 87000 86700 87450 --equity 43.43 [--coin BTC]
#   python3 calc.py kraken short 3000 3012 2982 --equity 4985 --market PF_ETHUSD
#   python3 calc.py fundednext long 21000 20990 21015
import json, math, sys, urllib.request

VENUES = {
    # Hyperliquid: userFees for 0x654A...259a (24 Nov 2026): userAddRate 0.00015 (maker), userCrossRate 0.00045 (taker).
    "hyperliquid": dict(kind="pct", maker=0.00015, taker=0.00045, slip=0.0002, min_notional=10.0, risk_pct=0.05, max_notional_x=3.0,
                        max_lev=5.0, death_line=None, source="api.hyperliquid.xyz/info userFees, 24 Nov 2026"),
    # Kraken Futures: /derivatives/api/v3/feeschedules, schedule 723888f7 "MTF Linear Rebate Fees" (the one PF_XBTUSD/ETH/SOL/XAU/XAG
    # point to in /instruments), tier 0: maker 0.02%, taker 0.05%. Kraken Prop may bill differently; this is the published schedule.
    "kraken": dict(kind="pct", maker=0.0002, taker=0.0005, slip=0.0002, min_notional=0.0, risk_pct=0.05, max_notional_x=3.0,
                   max_lev=5.0, death_line=4850.0, source="futures.kraken.com/derivatives/api/v3/feeschedules, 24 Nov 2026"),
    # FundedNext Futures Flex 50K, MNQ: $2 per index point, tick 0.25. FundedNext's page says "all-in rate per contract x 2" but does not
    # print the MNQ number; third-party pages range $0.50-$1.90 round turn per micro. We use $1.90 (the highest published) until the
    # platform's own fill report shows the real one. Rule (funded skill): 2 MNQ max, $150 max risk a trade.
    "fundednext": dict(kind="contract", point_value=2.0, tick=0.25, comm_rt=1.90, slip_ticks=1, max_contracts=2, max_risk=150.0,
                       source="funded/SKILL.md + fundednext.com general rules; MNQ commission = upper published estimate"),
}
KRAKEN_PREC = {"PF_XBTUSD": 4, "PF_ETHUSD": 3, "PF_SOLUSD": 2, "PF_XAUUSD": 3, "PF_XAGUSD": 1}  # contractValueTradePrecision, /instruments 24 Nov

def plan(venue, side, entry, stop, target, equity=None, size_factor=1.0, entry_maker=True, tp_maker=True, sz_decimals=None,
         min_net_r=0.5, max_fee_share=0.20):
    """Returns a dict: size, notional, risk_usd (price risk at the stop), fees_target / fees_stop ($, entry + exit), net_r_target,
    net_r_stop, fee_share (fees at target / gross target $), ok, reason. Refuses: wrong side, size 0 / under the minimum,
    net R at target below min_net_r, fees eating more than max_fee_share of the target, or (Kraken) a stop that would cross the death line."""
    V = VENUES[venue]; s = 1 if side == "long" else -1
    d = abs(entry - stop); g = (target - entry) * s
    out = dict(venue=venue, side=side, entry=entry, stop=stop, target=target)
    if d <= 0 or g <= 0 or (stop - entry) * s >= 0: return dict(out, ok=False, reason="stop/target on the wrong side")
    if V["kind"] == "pct":
        fin = V["maker"] if entry_maker else V["taker"] + V["slip"]
        ftp = V["maker"] if tp_maker else V["taker"] + V["slip"]
        fsl = V["taker"] + V["slip"]
        risk_cap = V["risk_pct"] * equity * size_factor
        if V["death_line"] is not None:
            room = equity - V["death_line"]
            # the stop's loss PLUS its fees must stay above the death line: room >= q*d + q*entry*fin + q*stop*fsl
            risk_cap = min(risk_cap, room * d / (d + entry * fin + stop * fsl))
        q = min(risk_cap / d, V["max_notional_x"] * equity * size_factor / entry, V["max_lev"] * equity / entry)
        dec = sz_decimals if sz_decimals is not None else 8
        q = math.floor(q * 10 ** dec + 1e-9) / 10 ** dec
        if q <= 0: return dict(out, ok=False, reason="size rounds to 0")
        if q * entry < V["min_notional"]: return dict(out, size=q, ok=False, reason=f"notional ${q * entry:.2f} under the ${V['min_notional']:.0f} minimum")
        fees_t = q * (entry * fin + target * ftp); fees_s = q * (entry * fin + stop * fsl)
        notional = q * entry
    else:
        pv = V["point_value"]; per = d * pv + V["slip_ticks"] * V["tick"] * pv + V["comm_rt"]
        q = min(V["max_contracts"], int((V["max_risk"] * size_factor) // per))
        if q < 1: return dict(out, ok=False, reason=f"one contract risks ${per:.2f}, over the ${V['max_risk']:.0f} cap")
        fees_t = q * V["comm_rt"]; fees_s = q * (V["comm_rt"] + V["slip_ticks"] * V["tick"] * pv)
        notional = None; pv_q = pv * q
    risk = q * d * (V["point_value"] if V["kind"] == "contract" else 1)
    gross_t = q * g * (V["point_value"] if V["kind"] == "contract" else 1)
    out.update(size=q, notional=notional, risk_usd=round(risk, 4), fees_target=round(fees_t, 4), fees_stop=round(fees_s, 4),
               gross_target=round(gross_t, 4), net_r_target=round((gross_t - fees_t) / risk, 4), net_r_stop=round(-(risk + fees_s) / risk, 4),
               fee_share=round(fees_t / gross_t, 4))
    if out["net_r_target"] < min_net_r: return dict(out, ok=False, reason=f"net R at target {out['net_r_target']:.2f} < {min_net_r}")
    if out["fee_share"] > max_fee_share: return dict(out, ok=False, reason=f"fees eat {out['fee_share']:.0%} of the target (> {max_fee_share:.0%})")
    return dict(out, ok=True, reason="ok")

def exit_r(venue, side, entry, stop, exit_px, kind, entry_maker=True):
    """Net R of one finished trade, size-free for % venues (R = pnl / risk). kind: target (maker), stop or time (taker + slip)."""
    V = VENUES[venue]; s = 1 if side == "long" else -1; d = abs(entry - stop)
    if V["kind"] == "pct":
        fin = V["maker"] if entry_maker else V["taker"] + V["slip"]
        fout = V["maker"] if kind == "target" else V["taker"] + V["slip"]
        return ((exit_px - entry) * s - entry * fin - exit_px * fout) / d
    pv = V["point_value"]; slip = 0 if kind == "target" else V["slip_ticks"] * V["tick"]
    return ((exit_px - entry) * s - slip - V["comm_rt"] / pv) / d

def refresh_kraken():  # public: re-read the published fee schedule tier 0 for the PF_ linear perps
    fs = json.load(urllib.request.urlopen("https://futures.kraken.com/derivatives/api/v3/feeschedules", timeout=20))["feeSchedules"]
    t = next(f for f in fs if f["uid"] == "723888f7-0a8e-4183-8648-f920a22339e3")["tiers"][0]
    return t["makerFee"] / 100, t["takerFee"] / 100

def refresh_hyperliquid(addr):  # public: the account's own fee rates
    b = json.dumps({"type": "userFees", "user": addr}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=b, headers={"content-type": "application/json"}), timeout=20))
    return float(r["userAddRate"]), float(r["userCrossRate"])

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 5: sys.exit(__doc__ or "usage: calc.py venue side entry stop target [--equity N] [--market PF_..] [--night]")
    eq = float(a[a.index("--equity") + 1]) if "--equity" in a else None
    m = a[a.index("--market") + 1] if "--market" in a else None
    print(json.dumps(plan(a[0], a[1], float(a[2]), float(a[3]), float(a[4]), equity=eq, size_factor=0.5 if "--night" in a else 1.0,
                          sz_decimals=KRAKEN_PREC.get(m) if a[0] == "kraken" else None), indent=1))
