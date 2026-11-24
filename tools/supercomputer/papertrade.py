# ΑΠΟΛΛΩΝ
# One paper trade on Alex's TradingView paper account through the cursor line (the steps proven on 23 Nov 2026):
# chart -> Trade ticket -> side -> Market -> % balance -> TP and SL switches -> TP, SL -> check every box -> place -> read the row.
#   python3 papertrade.py <TV symbol e.g. CRYPTO:ETHUSD> <long|short> <pct of balance> <tp> <sl>
import json, re, sys, time, urllib.parse, urllib.request
open("/tmp/screen-hold", "w").close()  # the TV rotator holds on this tab while the trade is placed
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"; H = "www.tradingview.com"
SYM, SIDE, PCT, TP, SL = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
# optional 6th arg: the entry price the levels were computed from (another feed). TP/SL are shifted by (TradingView live - that
# entry), so a 0.5% gap between Hyperliquid and TradingView's CRYPTO index can't put the target on the wrong side (24 Nov ETH).
REF = float(sys.argv[6]) if len(sys.argv) > 6 else None
def http(u, b=None): return json.load(urllib.request.urlopen(urllib.request.Request(u, data=b.encode() if b else None, headers={"content-type": "application/json", "user-agent": "paper"}), timeout=20))
def line(cmd, wait=20):
    if __import__('os').path.exists('/tmp/quiet') and cmd.get('type') in ('front', 'look'): return {'skipped': 'quiet'}  # QUIET mode (24 Nov)
    if __import__('os').path.exists('/tmp/quiet') and cmd.get('type') == 'click': cmd = {**cmd, 'look': False}  # a failed click screenshots, and a screenshot fronts the tab (24 Nov)
    c = http(f"{AG}/cmd", json.dumps({"host": H, **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {"error": "no answer"}
def vals(): return [e.get("value") for e in line({"type": "query", "selector": "input[inputmode=decimal]", "max": 8}).get("els", [])]
def button(): return line({"type": "read", "selector": "[data-name=place-and-modify-button]"}).get("text", "")
# ONE job on the TradingView tab at a time (23 Nov 2026, 06:52: the whale copier's BTC ticket was filled while another job had
# switched the chart to Nasdaq, so BTC's stop and target sat on a NAS100 ticket). Every TV job takes /tmp/tv.lock first.
import fcntl
LOCK = open("/tmp/tv.lock", "w"); fcntl.flock(LOCK, fcntl.LOCK_EX)
line({"type": "go", "url": "/chart/GBourfmU/?symbol=" + urllib.parse.quote(SYM, safe="")}); time.sleep(14)
line({"type": "clear"}); line({"type": "front"})  # TradingView comes to the front for every paper trade, so Alex sees it (build 853+)
if not button(): line({"type": "click", "text": "Trade"}); time.sleep(3)
if not button(): line({"type": "click", "text": "Trade"}); time.sleep(3)
want = "side-control-sell" if SIDE == "short" else "side-control-buy"
exp = ""  # stays empty if the side button is never found (the REF check below then exits cleanly, nothing placed)
for _ in range(8):
    e = [x for x in line({"type": "query", "selector": "[role=button]", "max": 60}).get("els", []) if x.get("testid") == want]
    if not e: time.sleep(1); continue
    x, y, w, h = e[0]["rect"]; exp = e[0]["text"]; done = False
    for _ in range(6):  # the button text carries the live price; retry at once with the text the page just showed
        r = line({"type": "click", "point": [x + w // 2, y + h // 2], "expect": exp})
        if r.get("clicked"): done = True; break
        exp = ((r.get("found") or {}).get("text") or exp).strip()
    if done: break
if REF:
    mlive = re.search(r"([\d,]+\.?\d*)", exp or "")
    live = float(mlive.group(1).replace(",", "")) if mlive else None
    if live and abs(live / REF - 1) < 0.05:
        nd = max(len(sys.argv[4].split(".")[1]) if "." in sys.argv[4] else 0, 0); shift = live - REF; TP, SL = round(TP + shift, nd), round(SL + shift, nd); print("levels shifted by", round(shift, 6), "to TradingView's price", live)
    else: sys.exit(f"no TradingView price to align to (read {live}), nothing placed")
time.sleep(1.2); line({"type": "click", "text": "Market"}); time.sleep(1)
UNITS = float(PCT[:-1]) if PCT.endswith("u") else None  # "10u" = exactly 10 units (Alex 23 Nov: "resemble my funded account")
if UNITS:  # the ticket only takes % of balance: set 1%, read the units it gives, scale, repeat until it says the asked size
    pct = 1.0
    for _ in range(4):
        line({"type": "fill", "selector": 'input[aria-label="% balance"]', "value": f"{pct:.4f}".rstrip("0").rstrip(".")})
        time.sleep(0.8); m = re.search(r"(?:Buy|Sell)\s+([\d.,]+)\s", button())
        got = float(m.group(1).replace(",", "")) if m else 0
        if got and abs(got - UNITS) <= max(0.5, UNITS * 0.05): break
        if got: pct = pct * UNITS / got
else: line({"type": "fill", "selector": 'input[aria-label="% balance"]', "value": PCT})
for _ in range(2): line({"type": "click", "selector": "input[role=switch]:not(:checked)"}); time.sleep(0.8)
dp = max(len(str(TP).split(".")[-1]) if "." in str(TP) else 0, 2)
line({"type": "fill", "selector": "input[inputmode=decimal]:not([aria-label])", "value": str(TP)})
line({"type": "fill", "selector": "div:has(input[role=switch]):has(input[inputmode=decimal]) ~ div:has(input[role=switch]):has(input[inputmode=decimal]) input[inputmode=decimal]", "value": str(SL)})
v = vals(); b = button()
ok = SYM.split(":")[-1] in b and len(v) >= 3 and abs(float(v[1]) - TP) < 1e-6 * max(1, TP) + 1e-9 and abs(float(v[2]) - SL) < 1e-6 * max(1, SL) + 1e-9 and b.startswith("Sell" if SIDE == "short" else "Buy")
print("ticket", v, b.replace("\n", " "))
if not ok: sys.exit("ticket not right, nothing placed")
pc = line({"type": "click", "selector": "[data-name=place-and-modify-button]"}); print("place click:", json.dumps(pc)[:300]); time.sleep(4)
row = [r for r in line({"type": "read", "selector": "tbody"}, 25).get("text", "").split("\n") if SYM in r]
print("placed" if row else "NOT SEEN in positions", (row[0][:160] if row else ""))
# THE BOX (Alex 23 Nov: "I wanna see these boxes too"): TradingView's own long/short position tool drawn at the entry, with
# the stop and the target, so the trade looks on the chart the way the pros' charts look. Ticks come from the price's decimals.
if row:
    # the box sits at the REAL fill: the position row's average fill price (the chart header shows whatever candle the mouse is
    # over, so it put the first box at 25,200 on 23 Nov)
    line({"type": "click", "text": "Positions"}); time.sleep(1)  # the row lives in the Positions tab
    cells = [x.strip() for x in line({"type": "read", "selector": "tbody"}, 25).get("text", "").split("\n") if x.strip()]
    i = next((k for k, x in enumerate(cells) if SYM in x), None); px = dec = None
    # row layout: symbol, side, quantity, AVG FILL PRICE, take profit, stop loss, last price, ...
    mm = re.fullmatch(r"([\d,]+)\.(\d+)", cells[i + 3]) if i is not None and len(cells) > i + 3 else None
    if mm: px = float(cells[i + 3].replace(",", "")); dec = len(mm.group(2))
    if px:
        tick = 10 ** -dec; prof = round(abs(TP - px) / tick); stop = round(abs(px - SL) / tick)
        js = ("(async () => { const c = window.TradingViewApi.activeChart(); const id = await c.createMultipointShape([{time: Math.floor(Date.now()/1000), price: %s}],"
              " {shape: '%s', overrides: {profitLevel: %d, stopLevel: %d}}); return String(id); })()") % (px, "long_position" if SIDE == "long" else "short_position", prof, stop)
        print("box", line({"type": "eval", "js": js}).get("value"))
