# Feeds the big PnL screen (daytrader /screen): every 20 s reads Alex's own TradingView paper account and Kraken Prop account
# off his tabs (read only, no clicks) and posts the numbers. Takes /tmp/tv.lock for the TradingView read.
import fcntl, json, re, sys, time, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
def num(s): return float(s.replace(",", "").replace("−", "-").replace("−", "-"))
def tv():
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    s = line({"type": "read", "host": "www.tradingview.com", "selector": "body"}, 20).get("text", "")
    g = lambda k: (lambda m: num(m.group(1)) if m else None)(re.search(k + r"\s*\n?\s*([−\-]?[\d,]+\.\d+)", s))
    rows = [x.strip() for x in line({"type": "read", "host": "www.tradingview.com", "selector": "tbody"}, 20).get("text", "").split("\n") if x.strip()]
    pos = [f"{rows[i].split(':')[-1]} {rows[i + 1]} {rows[i + 2]}" for i in range(len(rows) - 2) if re.match(r"^[A-Z_]+:[A-Z0-9]+$", rows[i]) and rows[i + 1] in ("Long", "Short")]
    return {"equity": g("Equity"), "realized": g("Realized PnL"), "unrealized": g("Unrealized PnL"), "positions": pos[:4]}
def kr():
    p = line({"type": "page", "host": "pro.kraken.com"}, 20); a = p.get("account") or {}
    return {"equity": a.get("equity"), "positions": []}
# THE WIDGET (Alex 23 Nov: "an extra widget PnL for each trading thing that I'm gonna be able to see on the white space of the
# TV"): a big box drawn into the empty top-left of the TradingView chart and of the Kraken page, updated by this feeder every
# 20 s through the line (no fetch from the page, so the sites' own security rules cannot block it).
WIDGET = r"""((d) => { let w = document.getElementById('sc-pnl');
 if (!w) { w = document.createElement('div'); w.id = 'sc-pnl'; document.body.appendChild(w);
  w.style.cssText = 'position:fixed;left:%(left)s;top:%(top)s;z-index:2147483000;pointer-events:none;font:800 34px -apple-system,BlinkMacSystemFont,Inter,sans-serif;padding:18px 26px;border-radius:22px;background:rgba(10,10,18,.88);color:#f4f3ff;box-shadow:0 10px 40px rgba(0,0,0,.35);min-width:360px;display:%(disp)s;gap:44px;align-items:flex-end'; }
 const f = (n) => n == null ? '—' : (n < 0 ? '−' : '+') + '$' + Math.abs(n).toLocaleString('en-US', {maximumFractionDigits: 0});
 const c = (n) => n == null ? '#f4f3ff' : n >= 0 ? '#2ee07a' : '#ff4d5e';
 w.innerHTML = d.map(r => `<div><div style="font:700 14px -apple-system,Inter,sans-serif;letter-spacing:.14em;color:#8c89b8;margin-top:6px">${r[0]}</div><div style="font-size:${r[3]||52}px;color:${c(r[2])}">${r[1]}</div></div>`).join('');
 return 'ok'; })(%(rows)s)"""
def widget(host, rows, left="90px", top="120px", disp="block"):
    js = WIDGET % {"disp": disp, "left": json.dumps(left)[1:-1], "top": json.dumps(top)[1:-1], "rows": json.dumps(rows)}
    try: return line({"type": "eval", "host": host, "js": js}, 15).get("value")
    except Exception as e: return str(e)
def money(n): return None if n is None else ("−" if n < 0 else "+") + "$" + f"{abs(n):,.0f}"
while True:
    out = {}
    try: out["tv"] = tv()
    except Exception as e: print("tv", e, flush=True)
    try: out["kraken"] = kr()
    except Exception as e: print("kraken", e, flush=True)
    try: urllib.request.urlopen(urllib.request.Request("https://daytrader.gardenbuddystore.workers.dev/pnl", data=json.dumps(out).encode(), headers={"content-type": "application/json", "user-agent": "pnlfeed"}), timeout=15)
    except Exception as e: print("post", e, flush=True)
    t, k = out.get("tv") or {}, out.get("kraken") or {}
    tvp = (t["equity"] - 100000) if t.get("equity") is not None else None
    rows_tv = [["TRADINGVIEW PAPER", money(tvp) if tvp is not None else "open the paper panel", tvp, 52], ["OPEN NOW", money(t.get("unrealized")), t.get("unrealized"), 30],
               ["KRAKEN PROP", f"${k['equity']:,.2f}" if k.get("equity") else "—", (k.get("equity") or 0) - 4984.84 if k.get("equity") else None, 30]]
    rows_kr = [["KRAKEN PROP", f"${k['equity']:,.2f}" if k.get("equity") else "—", (k.get("equity") or 0) - 4984.84 if k.get("equity") else None, 52],
               ["ROOM ABOVE $4,850", money((k.get("equity") or 0) - 4850) if k.get("equity") else "—", 1, 30], ["TO THE $5,600 GOAL", money(5600 - (k.get("equity") or 0)) if k.get("equity") else "—", None, 30]]
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX); r1 = widget("www.tradingview.com", rows_tv, "330px", "150px"); L.close()
    r2 = widget("pro.kraken.com", rows_kr, "420px", "690px", "flex")  # the empty positions area under the chart, not on the candles
    print(time.strftime("%H:%M:%S"), json.dumps(out)[:200], flush=True); time.sleep(20)

