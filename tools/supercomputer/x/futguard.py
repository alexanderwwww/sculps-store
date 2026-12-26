# X futures guard: the prop firm's rules as numbers, checked in code before every futures entry, plus the bot's own stops.
#   A rule never sizes or enters by itself: it asks size() for contracts and entry_ok() for permission. Every refusal says why.
#   Plan numbers live in settings futures.plans.<name> (read from the firm's own help pages; see the futures skill), the bot's
#   own limits in futures.risk. Money is in dollars, prices in points.
import datetime as dt
import core
NY = core.ZoneInfo("America/New_York")
PV = {"MNQ": 2.0, "NQ": 20.0, "MGC": 10.0, "GC": 100.0, "MES": 5.0, "ES": 50.0}       # $ per 1.00 point
TICK = {"MNQ": 0.25, "NQ": 0.25, "MGC": 0.1, "GC": 0.1, "MES": 0.25, "ES": 0.25}
MINI = {"MNQ": 0.1, "NQ": 1.0, "MGC": 0.1, "GC": 1.0, "MES": 0.1, "ES": 1.0}           # 10 micros = 1 mini toward the cap

def ticks(sym, pts): return max(1, int(round(pts / TICK[sym])))
def round_tick(sym, px): return round(round(px / TICK[sym]) * TICK[sym], 6)

def size(sym, stop_pts, risk_usd, fee_rt_usd, max_contracts):
    """contracts so that a full stop (plus round-trip fees) costs at most risk_usd; 0 = the trade is too big for the budget"""
    per = stop_pts * PV[sym] + fee_rt_usd
    if per <= 0: return 0
    return max(0, min(int(risk_usd // per), int(max_contracts)))

def floor(plan, acct):
    """the balance the account must never touch. eod = trails the best end-of-day balance; static = fixed. Locks when plan says."""
    dd = float(plan["drawdown_usd"]); start = float(acct["start_balance"])
    f = start - dd
    if plan.get("drawdown_type", "eod") in ("eod", "intraday"):
        f = max(f, float(acct.get("eod_high", start)) - dd)
    lock = plan.get("drawdown_lock_balance")          # e.g. start + 100: once the floor reaches it, it stops trailing
    if lock is not None: f = min(f, float(lock))
    return f

def ny_minutes(t_s):
    x = dt.datetime.fromtimestamp(t_s, NY); return x.weekday(), x.hour * 60 + x.minute

def entry_ok(plan, risk, acct, *, sym, contracts, stop_pts, balance, open_risk_usd, open_minis, t_s, news):
    """-> (True, "") or (False, why). balance = the account's live balance from the page; open_* = what X already holds."""
    if contracts <= 0: return False, "size 0: the stop is too far for the risk per trade"
    wd, m = ny_minutes(t_s)
    if wd == 5 or (wd == 4 and m >= risk["last_entry_min_ny"]) or (wd == 6 and m < 18 * 60): return False, "market closed (weekend)"
    if risk["last_entry_min_ny"] <= m < 18 * 60: return False, f"no new entries after {risk['last_entry_min_ny'] // 60:02d}:{risk['last_entry_min_ny'] % 60:02d} New York (flat before the close)"
    if news.get("blocked") and not plan.get("news_ok", False): return False, f"news: {news['event']['title']} (red folder, not allowed on this plan)"
    if news.get("blocked") and risk.get("avoid_news_anyway", True): return False, f"news: {news['event']['title']} (bot avoids the release minutes)"
    minis = open_minis + contracts * MINI[sym]
    if minis > float(plan["max_minis"]) + 1e-9: return False, f"contract cap: {minis:g} minis > {plan['max_minis']}"
    if contracts > int(risk.get("max_contracts", 99)): return False, f"bot cap: {contracts} > {risk['max_contracts']} contracts"
    new_risk = stop_pts * PV[sym] * contracts + risk["fee_rt_usd"] * contracts
    if new_risk > risk["max_risk_per_trade_usd"] + 1e-6: return False, f"risk ${new_risk:.0f} > ${risk['max_risk_per_trade_usd']} per trade"
    day = acct.get("day") or {}
    realized = float(day.get("realized", 0.0)); worst = realized - open_risk_usd - new_risk
    if worst < -float(risk["day_stop_usd"]): return False, f"day stop: worst case ${worst:.0f} < -${risk['day_stop_usd']}"
    dll = plan.get("daily_loss_limit_usd")
    if dll and worst < -(float(dll) - float(risk.get("dll_margin_usd", 100))): return False, f"firm daily loss limit ${dll} (keeps ${risk.get('dll_margin_usd', 100)} spare)"
    room = balance - open_risk_usd - new_risk - floor(plan, acct)
    if room < float(risk["floor_margin_usd"]): return False, f"drawdown: a full stop leaves ${room:.0f} above the floor (< ${risk['floor_margin_usd']})"
    if int(day.get("trades", 0)) >= int(risk["max_trades_day"]): return False, f"{risk['max_trades_day']} trades today already"
    cap = day_profit_cap(plan, risk, acct)
    if cap is not None and realized >= cap: return False, f"consistency: today's ${realized:.0f} reached the day cap ${cap:.0f}"
    if risk.get("day_take_usd") and realized >= float(risk["day_take_usd"]): return False, f"day target ${risk['day_take_usd']} reached"
    return True, ""

def day_profit_cap(plan, risk, acct):
    """evaluation consistency: no single day may hold more than pct of the total profit at the moment of passing. The bot stops
    adding once today's profit is pct * target (so the target is reachable without a day over the line)."""
    pct = plan.get("consistency_pct")
    if not pct or not plan.get("profit_target_usd"): return None
    return float(pct) * float(plan["profit_target_usd"]) * float(risk.get("consistency_safety", 0.9))

def new_day(acct, t_s, balance):
    """called at the first look of each New York trading day (the 18:00 reopen starts the next day)"""
    d = (dt.datetime.fromtimestamp(t_s, NY) + dt.timedelta(hours=6)).date().isoformat()
    if (acct.get("day") or {}).get("date") != d:
        acct["day"] = {"date": d, "start_balance": balance, "realized": 0.0, "trades": 0}
    return acct

def end_of_day(plan, acct, balance_close):
    """17:00 New York: the end-of-day balance moves the trailing floor"""
    acct["eod_high"] = max(float(acct.get("eod_high", acct["start_balance"])), float(balance_close))
    acct["floor"] = floor(plan, acct)
    return acct

def booked(acct, pnl_usd):
    d = acct.setdefault("day", {}); d["realized"] = float(d.get("realized", 0.0)) + float(pnl_usd); d["trades"] = int(d.get("trades", 0)) + 1
    return acct
