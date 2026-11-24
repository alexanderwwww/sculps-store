# THE COUNCIL: once a week (Sunday 20:00 Athens, or by hand) every journal in trading-why/ is graded the way the quant did on
# 24 Nov: a signal with entry/stop/target and no recorded result is graded on Hyperliquid's public candles (which came first,
# stop or target, within 2 days; fees in), X's own exits by their R and $, plus the learn ledger's promotions and demotions,
# the refusals by reason and the whale alerts. Writes .claude/skills/trading-why/council-<date>.md (short, results first).
#   python3 x/council.py [--days 7]
import glob, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core, learn, marketdata as M
FEE_R = 0.0012  # round trip taker+slip as a share of price, charged on graded signals (the quant's figure)

def rows(path):
    out = []
    for l in open(path, errors="ignore"):
        try: out.append(json.loads(l))
        except Exception: pass
    return out

def ts(r):
    t = r.get("t") or 0
    return t / 1000 if t > 1e11 else t

def grade_signal(r, cache):
    """R of one journaled signal: its recorded result if it has one, else stop vs target first on 15m candles."""
    e, sl, tp = r.get("e"), r.get("stop"), r.get("tgt")
    if not all(isinstance(x, (int, float)) for x in (e, sl, tp)) or e == sl: return None
    s = 1 if r.get("side") == "long" else -1; d = abs(e - sl); win = abs(tp - e) / d; fee = FEE_R * e / d
    res = r.get("result")
    if res in ("target", "stop"): return (win if res == "target" else -1) - fee
    coin = r.get("coin") or (r.get("mkt") if r.get("mkt") in ("BTC", "ETH", "SOL") else None)
    if not coin: return None
    t0 = int(ts(r) * 1000)
    if t0 > core.now_ms() - 2 * M.DAY: return None  # too fresh to grade
    key = (coin, t0 // M.DAY)
    if key not in cache:
        try: cache[key] = M.candles(coin, "15m", t0 - M.DAY, t0 + 3 * M.DAY)
        except Exception: cache[key] = []
    for b in cache[key]:
        if b[0] < t0: continue
        if (b[3] <= sl) if s > 0 else (b[2] >= sl): return -1 - fee
        if (b[2] >= tp) if s > 0 else (b[3] <= tp): return win - fee
    return None

def stats(Rs):
    if not Rs: return "no graded trades"
    return f"n {len(Rs)}, win {sum(r > 0 for r in Rs) / len(Rs):.0%}, avg {sum(Rs) / len(Rs):+.2f}R, total {sum(Rs):+.1f}R"

def main(days=7):
    since = core.now_s() - days * 86400; out = []; cache = {}
    X = [r for r in core.read_journal() if r.get("t", 0) >= since]
    ex = [r for r in X if r.get("event") == "exit"]
    by = {}
    for r in ex: by.setdefault((r.get("rule"), r.get("mode")), []).append(r)
    money = sum(r.get("usd") or 0 for r in ex if r.get("mode") == "live")
    out.append(f"# Council, week to {core.athens().strftime('%Y-%m-%d')} (Athens)\n")
    out.append(f"**Real money this week: {'+' if money >= 0 else '-'}${abs(money):,.2f}** across {sum(r.get('mode') == 'live' for r in ex)} live exits; {sum(r.get('mode') == 'paper' for r in ex)} paper exits.\n")
    out.append("## X rules")
    for (rule, mode), rs in sorted(by.items(), key=lambda x: str(x[0])):
        out.append(f"- {rule} ({mode}): {stats([r['R'] for r in rs])}, ${sum(r.get('usd') or 0 for r in rs):+,.2f}")
    if not by: out.append("- no exits this week")
    ref = {}
    for r in X:
        if r.get("event") in ("refused", "not_placed", "stopped"): k = str(r.get("reason") or r.get("why") or r.get("state"))[:70]; ref[k] = ref.get(k, 0) + 1
    out.append("\n## Why X did not trade (top reasons)")
    out += [f"- {n} x {k}" for k, n in sorted(ref.items(), key=lambda x: -x[1])[:8]] or ["- nothing refused"]
    out.append("\n## Learn ledger")
    L = learn.load(); cnt = {}
    for r in L["rules"].values(): cnt[r.get("status")] = cnt.get(r.get("status"), 0) + 1
    out.append("- " + ", ".join(f"{v} {k}" for k, v in sorted(cnt.items(), key=lambda x: str(x[0]))))
    for r in X:
        if r.get("job") == "learn" and r.get("event") in ("promote", "demote"):
            out.append(f"- {r['event']}: {r['rule']} {r.get('frm')} -> {r.get('to')} ({r.get('why')}; n {r.get('n', r.get('paper_n', r.get('live_n')))}, avg {r.get('avgR', r.get('paper_sumR', r.get('live_sumR')))})")
    al = [r for r in X if r.get("event") == "alert"]
    out.append(f"\n## Whales\n- {len(al)} alerts" + (": " + "; ".join(f"{r.get('name') or r['wallet'][:8]} {r['coin']} {r['change_usd'] / 1e6:+.1f}M" for r in al[-5:]) if al else ""))
    out.append("\n## Other journals (graded on candles where no result was written)")
    for f in sorted(glob.glob(os.path.join(core.jdir(), "*.jsonl"))):
        if os.path.basename(f) == "x-journal.jsonl": continue
        rs = [r for r in rows(f) if ts(r) >= since][-300:]
        g = [x for x in (grade_signal(r, cache) for r in rs) if x is not None]
        out.append(f"- {os.path.basename(f)}: {len(rs)} rows, {stats(g)}")
    txt = "\n".join(out) + "\n"
    p = os.path.join(core.jdir(), f"council-{core.athens().strftime('%Y-%m-%d')}.md"); open(p, "w").write(txt)
    core.journal("council", "report", path=p); print(txt); return p

if __name__ == "__main__":
    a = sys.argv[1:]; main(int(a[a.index("--days") + 1]) if "--days" in a else 7)
