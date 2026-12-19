# X core: the paths, the clock, the ONE journal format, the status line, one lock per account, and the cursor line with
# answers that can never be mistaken for success (a timeout, a hung tab, a quiet skip are failures).
#   Everything that could collide with Alex's other bots is a path under X_TMP (default /tmp, a temp dir in the simulation).
import datetime as dt, fcntl, json, os, sys, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE); ROOT = os.path.abspath(os.path.join(SC, "..", ".."))
sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, "hlscalp"))
from zoneinfo import ZoneInfo
TZ = ZoneInfo("Europe/Athens")
REAL_LINE = "https://daytrader.gardenbuddystore.workers.dev/agent"

def tmp(name): return os.path.join(os.environ.get("X_TMP", "/tmp"), name)
def jdir(): return os.environ.get("X_JOURNAL_DIR") or os.path.join(ROOT, ".claude", "skills", "trading-why")
def settings_path(): return os.environ.get("X_SETTINGS") or os.path.join(HERE, "settings.json")
def settings(): return json.load(open(settings_path()))
def rootpath(p): return p if os.path.isabs(p) else os.path.join(ROOT, p)

# ---------------- the clock (Athens). X_CLOCK="2026-11-24 22:15" runs X as if it were that time (simulation only) ----------------
_OFF = None
def _offset():
    global _OFF
    if _OFF is None:
        c = os.environ.get("X_CLOCK")
        _OFF = (dt.datetime.strptime(c, "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp() - time.time()) if c else 0.0
    return _OFF
def now_s(): return time.time() + _offset()
def now_ms(): return int(now_s() * 1000)
def athens(t_s=None): return dt.datetime.fromtimestamp(now_s() if t_s is None else t_s, TZ)
def hhmm(t_s=None): return athens(t_s).strftime("%H:%M")

# ---------------- the journal: one format for every job ----------------
def journal(job, event, **kw):
    row = dict(t=round(now_s(), 3), athens=athens().strftime("%Y-%m-%d %H:%M:%S"), job=job, event=event, **kw)
    os.makedirs(jdir(), exist_ok=True)
    with open(os.path.join(jdir(), "x-journal.jsonl"), "a") as f: f.write(json.dumps(row, default=str) + "\n")
    return row
def read_journal(path=None):
    p = path or os.path.join(jdir(), "x-journal.jsonl")
    if not os.path.exists(p): return []
    out = []
    for l in open(p):
        try: out.append(json.loads(l))
        except Exception: pass
    return out

# ---------------- one status line per job ----------------
STATUS = {}
def status(job, text):
    STATUS[job] = f"{hhmm()} {job}: {text}"
    try:
        with open(tmp("x-status.txt"), "w") as f: f.write("\n".join(STATUS[k] for k in sorted(STATUS)) + "\n")
    except Exception: pass
    return STATUS[job]

# ---------------- state that survives a restart (what X opened, so it never touches anything else) ----------------
def state_path(): return os.path.join(jdir(), "x-state.json")
def load_state():
    try: return json.load(open(state_path()))
    except Exception: return {"open": {}, "day": {}, "halted": {}}
def save_state(st):
    os.makedirs(jdir(), exist_ok=True); p = state_path() + ".tmp"; json.dump(st, open(p, "w"), indent=1, default=str); os.replace(p, state_path())

# ---------------- one lock per account ----------------
class Lock:
    """Non-blocking per-account lock (tvpaper uses /tmp/tv.lock, the lock every TradingView job already takes)."""
    def __init__(s, account): s.path = tmp("tv.lock" if account == "tvpaper" else f"x-{account}.lock"); s.f = None
    def __enter__(s):
        s.f = open(s.path, "w")
        try: fcntl.flock(s.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: s.f.close(); s.f = None; raise Busy(f"{s.path} is held by another job")
        return s
    def __exit__(s, *a):
        if s.f: fcntl.flock(s.f, fcntl.LOCK_UN); s.f.close()
class Busy(Exception): pass

# ---------------- the cursor line ----------------
class CursorError(Exception): pass
def line_url(): return os.environ.get("AGENT_LINE", REAL_LINE)
def local_line():
    """True when the line is a local stand-in (the simulation). Dry runs press order buttons ONLY on a local line."""
    return urllib.parse.urlparse(line_url()).hostname in ("127.0.0.1", "localhost")
def quiet(): return os.path.exists(tmp("quiet"))
SENT = []  # every command this process sent (the simulation checks that nothing fronted a tab while quiet)
def line(cmd, wait=20):
    if cmd.get("type") in ("front", "activate") and quiet(): return {"skipped": "quiet"}  # never front a tab while quiet
    if quiet() and cmd.get("type") == "click": cmd = {**cmd, "look": False}  # a failed click's picture must not front the tab
    os.environ.setdefault("AGENT_LINE", line_url())
    import ln_helper
    ln_helper.AG = line_url()
    SENT.append(cmd)
    try: return ln_helper.line(cmd, wait)
    except Exception as e: return {"error": f"line: {e}"}
def must(r, what):
    """The answer of a command that has to have happened. A timeout, a hung page, a skip or an error all STOP the job."""
    if not isinstance(r, dict): raise CursorError(f"{what}: no answer")
    if r.get("timeout"): raise CursorError(f"{what}: the line timed out (id {r.get('id')}): NOT done")
    if r.get("hung"): raise CursorError(f"{what}: the tab is frozen (hung): NOT done")
    if r.get("skipped"): raise CursorError(f"{what}: skipped ({r['skipped']}): NOT done")
    if r.get("error"): raise CursorError(f"{what}: {r['error']}")
    return r

# ---------------- the WHY, before every trade ----------------
WHY_JS = r"""((t) => { let d = document.getElementById('sc-why'); if (!d) { d = document.createElement('div'); d.id = 'sc-why'; document.body.appendChild(d); }
 d.style.cssText = 'position:fixed;left:50%;top:18%;transform:translateX(-50%);z-index:2147483002;pointer-events:none;max-width:78vw;font:700 26px -apple-system,Inter,sans-serif;line-height:1.35;padding:22px 30px;border-radius:22px;background:rgba(10,10,18,.9);color:#f4f3ff;white-space:pre-wrap;box-shadow:0 10px 40px rgba(0,0,0,.4)';
 d.textContent = t; clearTimeout(window.__scWhyT); window.__scWhyT = setTimeout(() => d.remove(), 120000); return 'why'; })(__T__)"""
def show_why(job, lines, host, delay):
    """Writes the reason first (file + journal + the sc-why box on the venue's page, which never fronts the tab), then waits
    `delay` seconds; /tmp/hl-stop cancels. Returns True to go ahead."""
    text = "\n".join(lines) + f"\nplaces in {delay} s unless {tmp('hl-stop')} exists"
    with open(tmp("hl-why-next.txt"), "w") as f: f.write(text + "\n")
    journal(job, "why", why=lines)
    if host: line({"type": "eval", "host": host, "js": WHY_JS.replace("__T__", json.dumps(text))}, 10)
    end = time.time() + delay
    while time.time() < end:
        if os.path.exists(tmp("hl-stop")): return False
        time.sleep(min(1.0, max(0.05, end - time.time())))
    return not os.path.exists(tmp("hl-stop"))
