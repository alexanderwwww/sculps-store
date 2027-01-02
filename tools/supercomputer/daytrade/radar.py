# Level radar (Alex's reel DgNE988KyeK, 27 Nov 2026): for Nasdaq, yesterday's RTH high/low, the overnight high/low (since the
# prior close) and the 15-minute opening range high/low, each with the probability that price TOUCHES it before today's close.
# The odds come from a logistic model fitted on NQ=F history (radar_fit.py) and frozen in radar_model.json; an untouched
# high-odds level is a magnet: the "radar" system trades toward it. PAPER ONLY: nothing here can send an order.
#
# Shared by the fit/backtest (Yahoo NQ=F candles) and the live bot (XYZ100 footprint candles), so both run the same code.
import datetime as dt, json, math, os
from zoneinfo import ZoneInfo
import systems as S, paper as P

NY = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "radar_model.json")
LEVELS = ("YH", "YL", "ONH", "ONL", "ORH", "ORL")
NAMES = dict(YH="yesterday high", YL="yesterday low", ONH="overnight high", ONL="overnight low", ORH="opening-range high", ORL="opening-range low")
MIN = 60_000

# ---------------- the SIGNAL rule: FROZEN before today's (27 Nov 2026) session results ----------------
# FROZEN_AT 2026-11-27 14:44 Athens (12:44 UTC), before the backtest was run and before the 16:30 US open; the backtest did not
# change it. A change after this is a new system name.
SIGNAL_FROZEN_AT = "2026-11-27 14:44 Athens"
MIN_ODDS = 0.70        # the level's touch odds at the signal candle's close
SWING_N = 10           # 1m bars: the swing is the extreme of the last 10, and it must sit in the last 5 (a fresh pullback)
MIN_R_NET = 1.5        # reward/risk in $ after $1.80/contract and 0.25 pt slippage on entry, on the stop and on the target
MIN_STOP, MAX_STOP = 2.0, 30.0   # pts from the entry to the stop fill
STOP_PAD = 1.0         # stop = swing extreme -/+ 1 pt


def rule_text():
    return ("radar: on each closed 1m candle from the opening range end (open+15 min) until close-30 min (19:45 Athens on the 27 Nov "
            f"half day): take the untouched level (not traded since the open; opening-range levels since open+15) with the highest "
            f"touch odds >= {MIN_ODDS:.0%}; long if it is above, short if below. Price must turn toward it: the 1m candle closes in the "
            f"level's direction (green for long) and beyond the previous close, the 1m footprint delta and the last-5-minute delta both "
            f"agree, and the extreme of the last {SWING_N} 1m bars (the swing) is in the last {SWING_N // 2}. Entry = next print + 0.25; "
            f"stop = swing -/+ {STOP_PAD:g} pt (fills 0.25 worse); target = the level (fills 0.25 before it, on the first print at it); "
            f"risk {MIN_STOP:g}-{MAX_STOP:g} pts; reward/risk in $ after $1.80/contract and slippage >= {MIN_R_NET}; max 2 MNQ and "
            f"<= $150 risk; one trade at a time, each level once a day; flat at close-5 min. Frozen {SIGNAL_FROZEN_AT}.")


# ---------------- sessions and levels from candles ----------------
def rth_bounds(day, bars_by_start=None):
    """(open_ms, close_ms) for a New York date: 09:30 to 16:00, or 13:15 on CME early-close days (paper.HALF_DAYS, or for history:
    no bar starting in 14:00-16:00 while bars exist before 13:15)."""
    ms = lambda h, m: int(dt.datetime(day.year, day.month, day.day, h, m, tzinfo=NY).timestamp() * 1000)
    hh, mm = P.HALF_DAYS.get(day, (16, 0))
    if bars_by_start is not None and (hh, mm) == (16, 0):
        if not any(ms(14, 0) <= t < ms(16, 0) for t in bars_by_start) and any(ms(9, 30) <= t < ms(13, 15) for t in bars_by_start):
            hh, mm = 13, 15
    return ms(9, 30), ms(hh, mm)


def build_sessions(bars, bar_min):
    """bars: [(t_ms_start, o, h, l, c)] sorted. -> list of dicts, one per New York weekday with RTH bars:
    open, close, rth (bars inside RTH; for 1h bars the 09:00 bar counts, an approximation), on (bars since the prior close),
    prev (index of the prior session). bar_min=60 marks the session approximate (no opening range)."""
    by_day = {}
    for b in bars:
        d = dt.datetime.fromtimestamp(b[0] / 1000, NY).date()
        by_day.setdefault(d, []).append(b)
    out = []
    for d in sorted(by_day):
        if d.weekday() >= 5: continue
        op, cl = rth_bounds(d, [b[0] for b in by_day[d]])
        lo = op - (30 * MIN if bar_min == 60 else 0)   # the 09:00 hourly bar straddles the open
        rth = [b for b in by_day[d] if lo <= b[0] < cl]
        if len(rth) < (3 if bar_min == 60 else 20): continue
        out.append(dict(day=d, open=op, close=cl, rth=rth, bar_min=bar_min, approx=bar_min == 60))
    allb = bars
    for i, s in enumerate(out):
        s["prev"] = None; s["on"] = []
        if i == 0: continue
        p = out[i - 1]
        if (s["day"] - p["day"]).days > 5: continue
        s["prev"] = i - 1
        start = p["close"]; end = s["rth"][0][0]
        s["on"] = [b for b in allb if start <= b[0] < end]
    return out


def atr_of(sessions, i, n=14):
    """Mean RTH range (high - low) of up to the n sessions before i (>= 5 needed)."""
    r = [max(b[2] for b in x["rth"]) - min(b[3] for b in x["rth"]) for x in sessions[max(0, i - n):i]]
    return sum(r) / len(r) if len(r) >= 5 else None


def levels_for(sess, prev, on_bars, or_bars):
    """Level prices. Yesterday = the prior session's RTH; overnight = every bar from the prior close to today's open; opening
    range = the bars of the first 15 minutes."""
    L = {}
    if prev:
        L["YH"] = max(b[2] for b in prev["rth"]); L["YL"] = min(b[3] for b in prev["rth"])
    if on_bars:
        L["ONH"] = max(b[2] for b in on_bars); L["ONL"] = min(b[3] for b in on_bars)
    if or_bars:
        L["ORH"] = max(b[2] for b in or_bars); L["ORL"] = min(b[3] for b in or_bars)
    return L


# ---------------- the model ----------------
def bucket(t_ms, open_ms): return max(0, min(12, int((t_ms - open_ms) // (30 * MIN))))


def features(kind, level, px, t_ms, open_ms, close_ms, atr, touched):
    """State at time t -> feature vector. Distance in ATR units, scaled by the square root of the time left (a random walk's
    reach), whether the level is above, whether it was already touched today, the level family, and the 30-min bucket."""
    rem = max(1.0, (close_ms - t_ms) / MIN)
    d_atr = abs(level - px) / atr
    z = d_atr / math.sqrt(rem / 390.0)
    zc = min(z, 6.0)
    f = [1.0, zc, zc * zc, d_atr, 1.0 if touched else 0.0, (1.0 if touched else 0.0) * zc, 1.0 if level > px else 0.0,
         1.0 if kind in ("ONH", "ONL") else 0.0, 1.0 if kind in ("ORH", "ORL") else 0.0]
    b = bucket(t_ms, open_ms)
    f += [1.0 if b == k else 0.0 for k in range(1, 13)]
    return f


FEATURE_NAMES = ["const", "z", "z2", "dist_atr", "touched", "touched_z", "above", "overnight", "opening_range"] + [f"bucket_{k}" for k in range(1, 13)]


def sigmoid(x): return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


class Model:
    def __init__(s, path=MODEL_PATH):
        d = json.load(open(path)); s.d = d; s.w = d["weights"]; s.frozen_at = d["frozen_at_athens"]
        assert d["features"] == FEATURE_NAMES, "radar_model.json was fitted on other features"

    def p(s, f): return sigmoid(sum(a * b for a, b in zip(s.w, f)))


def touched_in(bars, level):
    """True if any of these bars traded at the level (low <= level <= high)."""
    return any(b[3] <= level <= b[2] for b in bars)


# ---------------- the signal (shared by the live bot and the backtest) ----------------
def money(pts, n): return round(pts * S.POINT_VALUE * n - S.COMMISSION_RT * n, 2)


def contracts_for(risk_pts):
    n = S.MAX_CONTRACTS
    while n and risk_pts * S.POINT_VALUE * n + S.COMMISSION_RT * n > S.MAX_RISK_USD: n -= 1
    return n


def plan(side, entry, stop, level):
    """Entry/stop/target -> risk, reward and $ after costs, or None if outside the frozen limits."""
    stop_fill = stop - side * S.SLIP; tgt_fill = level - side * S.SLIP
    risk = side * (entry - stop_fill); reward = side * (tgt_fill - entry)
    if risk < MIN_STOP or risk > MAX_STOP or reward <= 0: return None
    r_net = (reward * S.POINT_VALUE - S.COMMISSION_RT) / (risk * S.POINT_VALUE + S.COMMISSION_RT)
    n = contracts_for(risk)
    return dict(risk_pts=round(risk, 2), reward_pts=round(reward, 2), R_net=round(r_net, 2), contracts=n,
                win_usd_1=money(reward, 1), win_usd_2=money(reward, 2), loss_usd_1=money(-risk, 1), loss_usd_2=money(-risk, 2),
                stop_fill=round(stop_fill, 2), target_fill=round(tgt_fill, 2))


def signal(bars, odds, untouched, used, footprint=True):
    """bars: closed 1m bars as dicts (o,h,l,c and, with footprint, delta), oldest first; the last one just closed.
    odds: {kind: (price, p)}; untouched: set of kinds; used: kinds already traded today.
    -> dict(kind, side, stop, level, odds, why, plan) or None. footprint=False (history backtest): candle colour stands in for delta."""
    if len(bars) < SWING_N + 1: return None
    last, prev = bars[-1], bars[-2]; win = bars[-SWING_N:]
    cands = sorted(((p, k, L) for k, (L, p) in odds.items() if k in untouched and k not in used and p is not None and p >= MIN_ODDS), reverse=True)
    for p, k, L in cands:
        side = 1 if L > last["c"] else -1
        if side * (last["c"] - last["o"]) <= 0 or side * (last["c"] - prev["c"]) <= 0: continue
        if footprint:
            d1 = last.get("delta") or 0.0; d5 = sum((b.get("delta") or 0.0) for b in bars[-5:])
            if side * d1 <= 0 or side * d5 <= 0: continue
            dtxt = f"1m delta {d1:+.2f}, 5m delta {d5:+.2f}"
        else: dtxt = "candles only (no footprint in the history)"
        ext_i = min(range(len(win)), key=lambda i: win[i]["l"]) if side > 0 else max(range(len(win)), key=lambda i: win[i]["h"])
        if ext_i < SWING_N // 2: continue
        swing = win[ext_i]["l"] if side > 0 else win[ext_i]["h"]
        stop = swing - side * STOP_PAD
        pl = plan(side, last["c"] + side * S.SLIP, stop, L)
        if not pl or pl["R_net"] < MIN_R_NET or not pl["contracts"]: continue
        why = (f"{NAMES[k]} {L:g} untouched, touch odds {p:.0%}; price turned toward it: closed {last['c']:g} "
               f"{'green' if side > 0 else 'red'} past {prev['c']:g}, {dtxt}; swing {swing:g}")
        return dict(kind=k, side=side, stop=round(stop, 2), level=L, odds=round(p, 3), why=why, plan=pl)
    return None


class RadarBook(P.Book):
    """The radar system's paper book: target is the LEVEL (filled 0.25 before it on the first print that reaches it), stop beyond
    the swing (1 tick worse, or the print on a gap), no time exit: out at the target, the stop or the session flat."""

    def signal(s, sig, bar, t):
        if s.pos or s.pending: return None
        u = s.day_usd()
        if u <= S.DAY_STOP_USD: s.halted = f"day stop {u:.0f}"; return dict(event="skip", why=f"radar at its day stop ({u:.0f} $)")
        if u >= S.DAY_TAKE_USD: s.halted = f"day take {u:.0f}"; return dict(event="skip", why=f"radar at its day take ({u:.0f} $)")
        s.pending = dict(side=sig["side"], stop=sig["stop"], level=sig["level"], kind=sig["kind"], odds=sig["odds"], why=sig["why"], sig_t=t,
                         bar=bar.summary(full=True))
        return None

    def on_print(s, t, px):
        ev = []
        if s.pending:
            p = s.pending; s.pending = None; side = p["side"]
            entry = px + side * S.SLIP; pl = plan(side, entry, p["stop"], p["level"])
            if not pl or pl["R_net"] < MIN_R_NET or not pl["contracts"]:
                ev.append(dict(event="skip", system=s.name, side=side, why=f"at the fill {entry:g} the trade no longer passes (plan {pl})", signal=p["why"]))
                return ev
            s.pos = dict(side=side, entry=round(entry, 2), stop=p["stop"], target=pl["target_fill"], level=p["level"], kind=p["kind"], odds=p["odds"],
                         R_pts=pl["risk_pts"], R_net=pl["R_net"], t_in=t, in_athens=P.ahm(t), signal_athens=P.ahm(p["sig_t"]), why_in=p["why"],
                         contracts=pl["contracts"], bar=p["bar"], fill_print=px)
            ev.append(dict(event="entry", system=s.name, **s.pos))
            return ev
        if s.pos:
            q = s.pos; side = q["side"]
            if side * (px - q["stop"]) <= 0:
                worse = min(q["stop"], px) if side > 0 else max(q["stop"], px)
                ev.append(s._exit(t, worse - side * S.SLIP, "stop", f"print {px:g} reached the stop {q['stop']:g}; filled 1 tick worse"))
            elif side * (px - q["level"]) >= 0:
                ev.append(s._exit(t, q["target"], "target", f"print {px:g} touched the {NAMES[q['kind']]} {q['level']:g}; filled 1 tick before it at {q['target']:g}"))
        return ev

    def _exit(s, t, px, kind, why):
        q = s.pos; row = super()._exit(t, px, kind, why)
        row.update(level=q["level"], level_kind=q["kind"], odds=q["odds"], R_net_plan=q["R_net"]); return row


# ---------------- live: levels + odds every minute from the bot's own candles ----------------
class Radar:
    """Live radar for one session. Levels from Hyperliquid xyz:XYZ100 1m candles (prior session RTH, overnight) and the bot's own
    1m footprint candles (opening range, touches); ATR from Yahoo NQ=F 5m RTH ranges (same scale; XYZ100 ~ NQ)."""

    def __init__(s, model=None, hist_1m=None, atr=None):
        s.model = model; s.hist = hist_1m or []; s.atr = atr; s.day = None; s.L = {}; s.touched = {}; s.used = set(); s.odds = {}
        s.updated = None; s.note = None; s.sess = None

    def start_session(s, sess):
        """sess: paper.Session. Yesterday = the latest earlier New York date with RTH candles in the history."""
        s.sess = sess; s.day = sess.day; s.used = set(); s.touched = {}; s.odds = {}; s.L = {}
        prev_day = sess.day - dt.timedelta(days=1)
        while prev_day.weekday() >= 5 or prev_day in P.HOLIDAYS: prev_day -= dt.timedelta(days=1)
        pop, pcl = rth_bounds(prev_day)
        prev = [b for b in s.hist if pop <= b[0] and b[0] + MIN <= pcl]
        on = [b for b in s.hist if pcl <= b[0] < sess.open]
        if len(prev) >= 60: s.L["YH"] = max(b[2] for b in prev); s.L["YL"] = min(b[3] for b in prev)
        if on: s.L["ONH"] = max(b[2] for b in on); s.L["ONL"] = min(b[3] for b in on)
        s.note = f"yesterday = {prev_day} RTH ({len(prev)} 1m candles), overnight {len(on)} 1m candles since {P.athens(pcl).strftime('%d %b %H:%M')} Athens"

    def add_overnight(s, b):
        """A live 1m candle before the open extends the overnight range (the history ends when the bot started)."""
        if s.sess and b["t0"] < s.sess.open:
            s.L["ONH"] = max(s.L.get("ONH", b["h"]), b["h"]); s.L["ONL"] = min(s.L.get("ONL", b["l"]), b["l"])

    def on_bar(s, bars_sess, t_ms):
        """bars_sess: today's closed 1m candles since the open (dicts). Updates the opening range, touches and odds."""
        se = s.sess
        orb = [b for b in bars_sess if b["t0"] < se.open + 15 * MIN]
        if t_ms >= se.open + 15 * MIN and orb:
            s.L["ORH"] = max(b["h"] for b in orb); s.L["ORL"] = min(b["l"] for b in orb)
        for k, L in s.L.items():
            if s.touched.get(k): continue
            since = se.open + 15 * MIN if k in ("ORH", "ORL") else se.open
            for b in bars_sess:
                if b["t0"] >= since and b["l"] <= L <= b["h"]: s.touched[k] = P.ahm(b["t0"] + MIN)[:5]; break
        px = bars_sess[-1]["c"] if bars_sess else None
        s.odds = {}
        if px is None or not s.model or not s.atr or t_ms < se.open + 15 * MIN: return
        for k, L in s.L.items():
            f = features(k, L, px, t_ms, se.open, se.close, s.atr, bool(s.touched.get(k)))
            s.odds[k] = (L, round(s.model.p(f), 3))
        s.updated = P.ahm(t_ms)

    def untouched(s): return {k for k in s.L if not s.touched.get(k)}

    def status(s, px=None):
        lv = []
        for k in LEVELS:
            if k not in s.L: continue
            L = s.L[k]; p = s.odds.get(k, (L, None))[1]
            lv.append(dict(level=k, name=NAMES[k], price=L, odds=p, touched_athens=s.touched.get(k), above=(L > px) if px else None,
                           dist_pts=round(L - px, 2) if px else None, magnet=bool(p is not None and p >= MIN_ODDS and not s.touched.get(k))))
        return dict(updated_athens=s.updated, atr_pts=round(s.atr, 1) if s.atr else None, levels=lv, used_today=sorted(s.used),
                    model_frozen_at=s.model.frozen_at if s.model else None, signal_frozen_at=SIGNAL_FROZEN_AT, note=s.note,
                    rule=rule_text())
