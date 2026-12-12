# The paper books (one per system) and the US session calendar. PAPER: nothing here sends an order anywhere.
import datetime as dt
from zoneinfo import ZoneInfo
import systems as S

NY = ZoneInfo("America/New_York"); ATH = ZoneInfo("Europe/Athens"); UTC = dt.timezone.utc
# CME equity index futures: full holidays and early closes (13:15 New York = 12:15 Chicago). 27 Nov 2026: CME's own
# "thanksgiving-holiday-settlement-times-2026" lists Friday 27 Nov with equity settlement at 12:00 CT = the early-close day.
HOLIDAYS = {dt.date(2026, 11, 26), dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2027, 1, 18), dt.date(2027, 2, 15)}
HALF_DAYS = {dt.date(2026, 11, 27): (13, 15), dt.date(2026, 12, 24): (13, 15)}


def athens(ms): return dt.datetime.fromtimestamp(ms / 1000, ATH)
def ahm(ms): return athens(ms).strftime("%H:%M:%S")


class Session:
    """One New York cash session in ms: entries from open+1 min (the 16:30 Athens spike minute is skipped) until close-30 min,
    every book flat at close-5 min."""

    def __init__(s, day):
        s.day = day; hh, mm = HALF_DAYS.get(day, (16, 0)); s.half = day in HALF_DAYS
        ms = lambda h, m: int(dt.datetime(day.year, day.month, day.day, h, m, tzinfo=NY).timestamp() * 1000)
        s.open = ms(9, 30); s.close = ms(hh, mm)
        s.entry_from = s.open + 60_000; s.entry_to = s.close - 30 * 60_000; s.flat = s.close - 5 * 60_000

    def info(s):
        return dict(date=str(s.day), half_day=s.half, open_athens=athens(s.open).strftime("%H:%M"), close_athens=athens(s.close).strftime("%H:%M"),
                    entries_athens=f"{athens(s.entry_from).strftime('%H:%M')}-{athens(s.entry_to).strftime('%H:%M')}", flat_athens=athens(s.flat).strftime("%H:%M"))


def session_for(ms):
    """The session whose New York date is that of ms, or None on weekends and holidays."""
    d = dt.datetime.fromtimestamp(ms / 1000, NY).date()
    if d.weekday() >= 5 or d in HOLIDAYS: return None
    return Session(d)


def money(pts, n): return round(pts * S.POINT_VALUE * n - S.COMMISSION_RT * n, 2)


class Book:
    """One system's paper account for one day: one position at a time."""

    def __init__(s, name):
        s.name = name; s.pending = None; s.pos = None; s.trades = []; s.halted = None

    def stats(s):
        t = s.trades
        return dict(trades=len(t), wins=sum(1 for x in t if x["pts"] > 0), losses=sum(1 for x in t if x["pts"] <= 0),
                    pts=round(sum(x["pts"] for x in t), 2), usd_1mnq=round(sum(x["usd_1"] for x in t), 2),
                    usd_2mnq=round(sum(x["usd_2"] for x in t), 2), R=round(sum(x["R"] for x in t), 2),
                    open=s.pos and {k: s.pos[k] for k in ("side", "entry", "stop", "target", "in_athens")}, halted=s.halted)

    def day_usd(s): return sum(x["usd_2"] for x in s.trades)

    def signal(s, sig, bar, t):
        """A frozen system fired on the closed candle `bar`: queue it for the next print."""
        if s.pos or s.pending: return None
        u = s.day_usd()
        if u <= S.DAY_STOP_USD: s.halted = f"day stop {u:.0f}"; return dict(event="skip", why=f"{s.name} at its day stop ({u:.0f} $)")
        if u >= S.DAY_TAKE_USD: s.halted = f"day take {u:.0f}"; return dict(event="skip", why=f"{s.name} at its day take ({u:.0f} $)")
        side, stop, why = sig
        s.pending = dict(side=side, stop=stop, why=why, sig_t=t, bar=bar.summary(full=True))
        return None

    def on_print(s, t, px):
        """Every trade print: fill a pending entry, or check the open trade's stop / target / time. Returns events."""
        ev = []
        if s.pending:  # the fill print returns here: stop/target are checked from the print AFTER the fill
            p = s.pending; s.pending = None; side = p["side"]
            entry = px + side * S.SLIP; R = side * (entry - p["stop"])
            if R < S.MIN_STOP or R > S.MAX_STOP:
                ev.append(dict(event="skip", system=s.name, side=side, why=f"stop {R:.2f} pts from the fill {entry:g} is outside {S.MIN_STOP:g}-{S.MAX_STOP:g}", signal=p["why"]))
                return ev
            n = S.MAX_CONTRACTS
            while n and R * S.POINT_VALUE * n + S.COMMISSION_RT * n > S.MAX_RISK_USD: n -= 1
            if not n:
                ev.append(dict(event="skip", system=s.name, why=f"risk {R:.2f} pts is over ${S.MAX_RISK_USD:g} even at 1 MNQ")); return ev
            s.pos = dict(side=side, entry=round(entry, 2), stop=p["stop"], target=round(entry + side * S.TARGET_R * R, 2), R_pts=round(R, 2),
                         t_in=t, in_athens=ahm(t), signal_athens=ahm(p["sig_t"]), why_in=p["why"], contracts=n, bar=p["bar"], fill_print=px)
            ev.append(dict(event="entry", system=s.name, **s.pos))
            return ev
        if s.pos:
            q = s.pos
            side = q["side"]
            if side * (px - q["stop"]) <= 0:
                worse = min(q["stop"], px) if side > 0 else max(q["stop"], px)
                ev.append(s._exit(t, worse - side * S.SLIP, "stop", f"print {px:g} reached the stop {q['stop']:g}; filled 1 tick worse"))
            elif side * (px - q["target"]) > 0:
                ev.append(s._exit(t, q["target"], "target", f"print {px:g} traded through the {S.TARGET_R:g}R target {q['target']:g}"))
            elif t - q["t_in"] >= S.TIME_EXIT_MIN * 60_000:
                ev.append(s._exit(t, px - side * S.SLIP, "time", f"{S.TIME_EXIT_MIN} min in the trade, out at market (print {px:g} - 1 tick)"))
        return ev

    def flat(s, t, px, why):
        s.pending = None
        return [s._exit(t, px - s.pos["side"] * S.SLIP, "session", why)] if s.pos else []

    def _exit(s, t, px, kind, why):
        q = s.pos; s.pos = None; side = q["side"]; pts = round(side * (px - q["entry"]), 2)
        row = dict(event="exit", system=s.name, side="long" if side > 0 else "short", entry=q["entry"], stop=q["stop"], target=q["target"],
                   exit=round(px, 2), exit_kind=kind, R_pts=q["R_pts"], pts=pts, R=round(pts / q["R_pts"], 2),
                   usd_1=money(pts, 1), usd_2=money(pts, 2), contracts=q["contracts"], usd_at_contracts=money(pts, q["contracts"]),
                   in_athens=q["in_athens"], signal_athens=q["signal_athens"], out_athens=ahm(t), held_s=round((t - q["t_in"]) / 1000),
                   why_in=q["why_in"], why_out=why, bar=q["bar"])
        s.trades.append(row); return row

    def dump(s): return dict(name=s.name, pending=s.pending, pos=s.pos, trades=s.trades, halted=s.halted)

    @classmethod
    def load(cls, d):
        b = cls(d["name"]); b.pending = d.get("pending"); b.pos = d.get("pos"); b.trades = d.get("trades", []); b.halted = d.get("halted"); return b
