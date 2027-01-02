# The three most concrete YouTube scalping rules (25 Nov 2026 transcripts), tested with winners.sim (8 s delay, cost 7% or 3%).
#   python3 ytv_rules.py REC.pkl [REC.pkl ...]   (REC.pkl from winners_load.py; cr_REC.pkl beside it from ytv_creators.py; DL=1 env = 1 s delay)
# Each rule is fixed from the video's own words (no tuning) -> every trade is out of sample. A second line per rule uses the
# best exit found on H1 only (grid) and reports H2 with it.
import sys, pickle, itertools
import numpy as np
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research")
import winners as W

L = W.LAUNCH_MC  # 28 SOL = pump.fun start; Setuh's "launch 3-4K" -> his USD levels are read as multiples of launch
CAP = 1.0
import os
DL = float(os.environ.get("DL", "8"))
COOL = 300

def rsi_update(st, close):
    # Wilder RSI(14) on closed candles; st = [prev_close, avg_gain, avg_loss, count]
    if st[0] is None: st[0] = close; return None
    ch = close - st[0]; st[0] = close; g, l = max(ch, 0.0), max(-ch, 0.0); st[3] += 1
    if st[3] <= 14:
        st[1] += g / 14; st[2] += l / 14
        if st[3] < 14: return None
    else:
        st[1] = (st[1] * 13 + g) / 14; st[2] = (st[2] * 13 + l) / 14
    return 100.0 if st[2] == 0 else 100 - 100 / (1 + st[1] / st[2])

def scan(v, amm, cuid=-1):
    """One pass over a coin's trades; returns {rule: [signal times]}."""
    out = {"S1_setuh_40dip": [], "S2_setuh_floor": [], "S3_sajad_rsi": [], "bot_now": [], "S1b_40dip_clean": [], "S2b_floor_clean": [], "S4_seb_lowbreak": [], "S5_devsell_quick": [], "S5b_devsell_setuh": []}
    # Setuh's bundle check, as far as trades show it (birth must be in the recording, else not proven clean): in the first 10 s
    # after creation (i) a launch candle with no sells that at least doubled the price, or (ii) 4+ buys of near-equal size
    # (all within 10% of their median: ".1 sol .1 sol .1 sol")
    clean = False
    if np.isfinite(v.born):
        m = v.t <= v.born + 10
        if m.any():
            b0 = v.b[m]; p0 = v.px[m]; s0 = v.sol[m][b0]
            one_candle = (~b0).sum() == 0 and p0.max() / p0[0] >= 2.0
            eq = len(s0) >= 4 and np.all(np.abs(s0 / np.median(s0) - 1) <= 0.10)
            clean = not (one_candle or eq)
        else: clean = True
    last = {k: -1e18 for k in out}
    born = v.born if np.isfinite(v.born) else v.first
    ath = 0.0; ath_t = 0.0
    # RSI candle state: 5 s candles while the coin is < 30 min old, 15 s after (Sajad: "5-second if minutes old ... 15-second
    # if running an hour"); one state per timeframe
    rs = {5: [None, 0.0, 0.0, 0], 15: [None, 0.0, 0.0, 0]}; cur = {5: None, 15: None}; cl = {5: None, 15: None}
    was_os = {5: False, 15: False}; prev_r = {5: None, 15: None}
    bot = []  # the live R4 book (settings.json 25 Nov): tourney_dip base + 5-min high <= 30 s old + 20+ buyers in 60 s
    for tb in W.bot_signals(v):
        f = W.feat_at(v, tb)
        if f and f["s_since_hi5"] <= 30 and f["ubuy60"] >= 20: bot.append(tb)
    for k in range(len(v.t)):
        t = v.t[k]; px = v.px[k]; mc = v.mc[k]; age = t - born
        # close candles that ended before this trade
        rsi_cross = False
        for tf in (5, 15):
            b = int(t // tf)
            if cur[tf] is None: cur[tf] = b
            if b != cur[tf]:
                r = rsi_update(rs[tf], cl[tf])
                if r is not None:
                    if r < 30: was_os[tf] = True
                    elif was_os[tf] and prev_r[tf] is not None and prev_r[tf] < 30 and r >= 30:
                        if (tf == 5) == (age < 1800): rsi_cross = True
                        was_os[tf] = False
                    elif r > 50: was_os[tf] = False
                    prev_r[tf] = r
                cur[tf] = b
            cl[tf] = px
        if px > ath: ath = px; ath_t = t
        dd = px / ath - 1; athmc = mc * ath / px
        sig = t + 1e-6
        curve = amm[k] == 0
        # S1 Setuh final stretch: on the curve, <= 40 min old, topped >= 4x launch ("don't trade 40% dips below 15K"),
        # now 40-50% under the all-time high
        if curve and age <= 2400 and athmc >= 4 * L and -0.50 <= dd <= -0.40 and t - last["S1_setuh_40dip"] >= COOL:
            out["S1_setuh_40dip"].append(sig); last["S1_setuh_40dip"] = t
        # S2 Setuh new pairs: <= 10 min old, bundle/dev ran it to >= 2.5x launch (his "6-9K" from "2-3K"), then dumped it
        # back to the floor (<= 1.4x launch, >= 50% off the top): buy the floor
        if curve and age <= 600 and athmc >= 2.5 * L and mc <= 1.4 * L and dd <= -0.50 and t - last["S2_setuh_floor"] >= COOL:
            out["S2_setuh_floor"].append(sig); last["S2_setuh_floor"] = t
        if clean and curve and age <= 2400 and athmc >= 4 * L and -0.50 <= dd <= -0.40 and t - last["S1b_40dip_clean"] >= COOL:
            out["S1b_40dip_clean"].append(sig); last["S1b_40dip_clean"] = t
        if clean and curve and age <= 600 and athmc >= 2.5 * L and mc <= 1.4 * L and dd <= -0.50 and t - last["S2b_floor_clean"] >= COOL:
            out["S2b_floor_clean"].append(sig); last["S2b_floor_clean"] = t
        # S4 Sebastian "break of the low" (final stretch: 8-15 min old, >= $10K ~ 1.8x launch in his SOL terms, global fees
        # >= 0.3 SOL ~ 30 SOL traded at 1%): the key low = lowest price 20-120 s ago; price broke under it in the last 30 s and is
        # back above it now with buyers > sellers in the last 15 s (his "retrace of that low and volume coming in")
        if curve and 480 <= age <= 900 and mc >= 1.8 * L and t - last["S4_seb_lowbreak"] >= COOL:
            i = k + 1
            if v.bsol[k] + v.ssol[k] >= 30:
                a1, a2, a3 = (int(np.searchsorted(v.t, t - x, side="left")) for x in (120, 20, 30))
                if a2 > a1:
                    key = v.px[a1:a2].min(); rec = v.px[a3:i]
                    b15, s15, _ = v.flows(i, t + 1e-6, 15)
                    if len(rec) and rec.min() < key and px > key and b15 > s15:
                        out["S4_seb_lowbreak"].append(sig); last["S4_seb_lowbreak"] = t
        # S5 dev-sell dip (leensx100, Sebastian, Setuh): on a coin <= 10 min old still on the curve, the creator sells >= 0.3 SOL:
        # buy that dip. Two exits: leensx100's quick flip into the next buys, Setuh's +50-60% / -20%
        if cuid >= 0 and curve and age <= 600 and v.u[k] == cuid and not v.b[k] and v.sol[k] >= 0.3:
            for nm in ("S5_devsell_quick", "S5b_devsell_setuh"):
                if t - last[nm] >= COOL: out[nm].append(sig); last[nm] = t
        # S3 Sajad: RSI(14) left oversold (<30 back above 30) on the coin's timeframe, still an uptrend coin (topped >= 2x
        # launch), the dip from the high not past 60% ("more than 50-60% stay away")
        if rsi_cross and athmc >= 2 * L and -0.60 <= dd <= -0.10 and t - last["S3_sajad_rsi"] >= COOL:
            out["S3_sajad_rsi"].append((sig, ath / px - 1)); last["S3_sajad_rsi"] = t
    out["bot_now"] = sorted(bot)
    return out

def fmt(R, cost):
    if not R: return "n    0"
    r = np.minimum(np.array(R), CAP); n = r - cost
    return f"n {len(n):4d} win {np.mean(n > 0)*100:3.0f}% avg {np.mean(n)*100:+6.1f}% med {np.median(n)*100:+6.1f}% tot {n.sum()*0.1:+6.3f} SOL"

EXITS = {"S1_setuh_40dip": (0.50, 0.20, 600), "S2_setuh_floor": (0.55, 0.20, 600), "S3_sajad_rsi": (None, 0.20, 600),
         "bot_now": (0.60, 0.25, 120), "S1b_40dip_clean": (0.50, 0.20, 600), "S2b_floor_clean": (0.55, 0.20, 600), "S4_seb_lowbreak": (0.50, 0.20, 600), "S5_devsell_quick": (0.20, 0.15, 60), "S5b_devsell_setuh": (0.55, 0.20, 600)}
GRID = list(itertools.product((0.15, 0.25, 0.5, 1.0), (0.10, 0.20, 0.35), (60, 180, 600)))

if __name__ == "__main__":
    for rec in sys.argv[1:]:
        d = pickle.load(open(rec, "rb")); A = d["T"]; mid = (A[0, 0] + A[-1, 0]) / 2; end = A[-1, 0]
        bc = W.by_coin(d); sigs = {}; V = {}
        import os
        cr = pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(rec)), "cr_" + os.path.basename(rec)), "rb"))
        uix = {u: i for i, u in enumerate(d["users"])}
        for c, blk in bc.items():
            v = W.CoinView(blk, d["born"][c]); V[c] = v
            for name, L_ in scan(v, blk[:, W.A_], uix.get(cr.get(d["mints"][c]), -1)).items():
                for s in L_: sigs.setdefault(name, []).append((c, s))
        print(f"== {rec.split('/')[-1]}  {(end - A[0,0])/3600:.2f} h  coins {len(bc)}", flush=True)
        for name in EXITS:
            tp0, sl0, tm0 = EXITS[name]
            for cost in (0.07, 0.03):
                h = {1: [], 2: []}
                for c, s in sigs.get(name, []):
                    t, tp = (s if isinstance(s, tuple) else (s, tp0))
                    if tp0 is None: tp = min(max(tp, 0.20), 1.0)  # Sajad: target the previous high (capped 20-100%)
                    if t + 8 + tm0 + 8 > end: continue  # horizon past the recording: dropped by horizon, not outcome
                    x = W.sim(V[c], t, tp, sl0, tm0, cost=cost, delay=DL)
                    if x: h[1 if t < mid else 2].append(x["ret"])
                print(f"  {name:15s} cost {cost*100:.0f}% video exit tp {'prevHigh' if tp0 is None else tp0} sl {sl0} t {tm0} | "
                      f"H1 {fmt(h[1], cost)} | H2 {fmt(h[2], cost)} | all {fmt(h[1] + h[2], cost)}", flush=True)
            # exit tuned on H1 only (7% cost), applied to H2
            best = None
            for tp, sl, tm in GRID:
                r1 = []
                for c, s in sigs.get(name, []):
                    t = s[0] if isinstance(s, tuple) else s
                    if t >= mid: continue
                    x = W.sim(V[c], t, tp, sl, tm)
                    if x: r1.append(min(x["ret"], CAP) - 0.07)
                if len(r1) >= 15 and (best is None or np.mean(r1) > best[0]): best = (np.mean(r1), tp, sl, tm)
            if best:
                _, tp, sl, tm = best; r2 = []
                for c, s in sigs.get(name, []):
                    t = s[0] if isinstance(s, tuple) else s
                    if t < mid or t + 8 + tm + 8 > end: continue
                    x = W.sim(V[c], t, tp, sl, tm)
                    if x: r2.append(x["ret"])
                print(f"  {name:15s} H1-tuned exit tp {tp} sl {sl} t {tm}: H1 avg {best[0]*100:+.1f}% -> H2 (7%) {fmt(r2, 0.07)} | (3%) {fmt(r2, 0.03)}", flush=True)
