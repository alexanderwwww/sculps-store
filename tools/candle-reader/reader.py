# candle-reader (Alex 13 Dec 2026: "build the reading logic"). Reads yesterday's Nasdaq daily candle, names its type,
# and gives today's plan from the candle-type machine (tested: tuning yr 81%, last 6m 82%, 2020+ 75% win at take 40).
# Data: Yahoo NQ=F daily (session 18:00-17:00 NY). Usage: python3 reader.py [--history N]
import json, sys, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); ATH = ZoneInfo('Europe/Athens')
PT = 2.0          # micro NQ = $2/pt. Day limit $2,000 (rule 42).
RULES = {}        # 13 Dec: the 3 daily candle-type rules were a LOOKAHEAD artefact (read today's unfinished candle); removed.
# Live plan = the one rule that passed tuning yr, last 6m, Yahoo 2024-25 AND 2020: 2h ADVANCE BLOCK (three green 2h candles,
# each body smaller / upper wicks growing) -> BUY next 2h open, take 0.25 x ATR14(2h), stop 3 x ATR14(2h), max 16 bars (32h).
# Size = floor($2,000 / (stop pts x $2)), max 15 micro. Backtest: 118 trades, 98.3% win, worst day -$1,429.
SIZEW = ['small', 'medium', 'big']; WICKW = ['no long wick', 'long top wick', 'long bottom wick']
def ema(v, n):
    k = 2 / (n + 1); out = [None] * len(v); s = sum(v[:n]) / n; out[n - 1] = s
    for i in range(n, len(v)): s = v[i] * k + s * (1 - k); out[i] = s
    return out
def atr(h, l, c, n=14):                                  # Wilder, same as TA-Lib
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    out = [None] * len(c); a = sum(tr[1:n + 1]) / n; out[n] = a
    for i in range(n + 1, len(c)): a = (a * (n - 1) + tr[i]) / n; out[i] = a
    return out
def ctype(o, h, l, c, a):
    rng = max(h - l, 1e-9); body = abs(c - o); up = h - max(o, c); dn = min(o, c) - l
    wick = 1 if up > 0.45 * rng else 2 if dn > 0.45 * rng else 0
    if body < 0.1 * rng: return wick, f"doji ({WICKW[wick]})"
    size = 0 if body < 0.3 * a else 2 if body > 0.8 * a else 1
    d = 1 if c > o else 2
    return 3 + (d - 1) * 9 + size * 3 + wick, f"{SIZEW[size]} {'green' if d == 1 else 'red'} ({WICKW[wick]})"
def plan(D, k):
    """D: list of (date, o, h, l, c) completed daily bars; k: index of yesterday. Returns dict for the next session."""
    o, h, l, c = [[x[j] for x in D] for j in (1, 2, 3, 4)]
    A = atr(h, l, c); E = ema(c, 20)
    if A[k] is None or E[k] is None: return None
    t, words = ctype(o[k], h[k], l[k], c[k], A[k]); ab = int(c[k] > E[k])
    r = None
    out = dict(yesterday=str(D[k][0]), candle=words, type=t, above_ema20=bool(ab), close=round(c[k], 2), ema20=round(E[k], 2), atr=round(A[k], 1))
    if not r: out['plan'] = 'NO TRADE today'; return out
    side, (hh, mm), why = r
    out.update(plan=side, why=why, entry_ny=f"{hh:02d}:{mm:02d}", size_micro=SIZE, stop_pts=STOP, take_pts=TAKE,
               max_loss=-(STOP + 1.5) * PT * SIZE, target_usd=(TAKE - 1.5) * PT * SIZE)
    return out
def fetch(interval='1d', days=400):
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?period1={now - days * 86400}&period2={now}&interval={interval}"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))['chart']['result'][0]
    q = j['indicators']['quote'][0]; D = []
    for i, ts in enumerate(j['timestamp']):
        if None in (q['open'][i], q['high'][i], q['low'][i], q['close'][i]): continue
        t = dt.datetime.fromtimestamp(ts, NY)
        D.append((t.date() if interval == '1d' else t, q['open'][i], q['high'][i], q['low'][i], q['close'][i]))
    return D
def bars2h(H):
    """1h bars -> 2h bars anchored at 18:00 NY (18-20, 20-22, ...), only FINISHED 2h bars."""
    out = {}
    for t, o, h, l, c in H:
        k = (t.hour - 18) % 24 // 2; base = (t - dt.timedelta(hours=(t.hour - 18) % 24 % 2)).replace(minute=0, second=0, microsecond=0)
        if base not in out: out[base] = [base, o, h, l, c, 0]
        b = out[base]; b[2] = max(b[2], h); b[3] = min(b[3], l); b[4] = c; b[5] += 1
    now = dt.datetime.now(NY)
    return [tuple(b[:5]) for k, b in sorted(out.items()) if b[0] + dt.timedelta(hours=2) <= now]
def advance_block_now():
    import numpy as np, talib
    B = bars2h(fetch('1h', 60)); o, h, l, c = [np.array([x[j] for x in B], float) for j in (1, 2, 3, 4)]
    s = talib.CDLADVANCEBLOCK(o, h, l, c); a = talib.ATR(h, l, c, 14)
    last = [dict(start_ny=B[i][0].strftime('%a %d %b %H:%M'), candle=ctype(o[i], h[i], l[i], c[i], a[i])[1]) for i in range(len(B) - 3, len(B))]
    hits = [i for i in range(len(B) - 12, len(B)) if s[i] != 0]
    sig = None
    if hits and hits[-1] == len(B) - 1:
        i = hits[-1]; stop = 3 * a[i]; q = int(min(15, 2000 / (stop * PT)))
        nxt = B[i][0] + dt.timedelta(hours=2)
        sig = dict(plan='BUY', entry_ny=nxt.strftime('%a %d %b %H:%M'), entry_athens=nxt.astimezone(ATH).strftime('%a %d %b %H:%M'),
                   size_micro=q, take_pts=round(0.25 * a[i], 1), stop_pts=round(stop, 1), max_hold='32 hours')
    return last, sig, [B[i][0].strftime('%d %b %H:%M') for i in hits]
if __name__ == '__main__':
    D = fetch(); now = dt.datetime.now(NY); today = now.date()
    done = [x for x in D if x[0] < today] if now.hour < 17 or now.weekday() >= 5 else [x for x in D if x[0] <= today]
    p = plan(done, len(done) - 1)
    last, sig, hits = advance_block_now()
    print(json.dumps(dict(daily=dict((k, p[k]) for k in ('yesterday', 'candle', 'above_ema20', 'close', 'ema20', 'atr')),
                          last_three_2h=last, shrinking_green_signals_last_24h=hits,
                          plan=sig or 'NO TRADE: no shrinking-green signal on the last finished 2h candle'), indent=1))
