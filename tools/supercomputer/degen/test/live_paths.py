# The live-money paths on the stand-ins (inspector round 5), run by test/sim.mjs after the recorded-stream run, on the same
# local line, extension and stand-in GMGN page. The REAL engine (mode "live") and the REAL cursor code (gmgn.py) drive it:
#   1. a buy that lands late (36 s after the Buy click, past buy()'s 30 s wait): the tokens must be watched and sold
#   2. a sell that keeps failing: the position stays open AND its tab stays reserved (no other buy may drive that tab)
#   3. a restart while a live position is open: the new engine resumes watching it and its exit sells it
#   4. the kill switch file and the daily floor stop new entries
# Refuses to run unless both lines point at 127.0.0.1 (nothing real is ever touched).
import json, os, re, sys, time, urllib.request
for k in ("AGENT_LINE", "DEGEN_GMGN_BASE"):
    if not re.match(r"https?://(127\.0\.0\.1|localhost)[:/]", os.environ.get(k, "")): sys.exit(f"REFUSED: {k} is not a 127.0.0.1 stand-in")
HERE = os.path.dirname(os.path.abspath(__file__)); DG = os.path.dirname(HERE); sys.path.insert(0, DG)
TMP = os.environ["DEGEN_TMP"]; J = os.path.join(TMP, "live-paths-journal.jsonl"); SF = os.environ["SIM_SETTINGS"]
sys.argv = [os.path.join(DG, "engine.py"), "--journal", J, "--settings", SF]
import engine as EN, gmgn
from core import Coin
R = {}
def log(m): print(time.strftime("%H:%M:%S"), m, flush=True)
EN.log = log
def api(path, body=None):
    q = urllib.request.Request(gmgn.BASE + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(q, timeout=10))
def setm(ca, **kw): api("/api/set", {"ca": ca, **kw})
def held(ca): return api("/api/meta/" + ca)["held"]
def wait(E, limit=120):
    t0 = time.time()
    while E.busy() and time.time() - t0 < limit: time.sleep(0.2)
def journal(): return [json.loads(l) for l in open(J)] if os.path.exists(J) else []

S = json.load(open(SF)); S["max_concurrent"] = 3
def engine():
    H = gmgn.Hands(3, log)
    for i, sl in enumerate(H.slots):  # the recorded-stream run left its warm tabs; any slot without one is warmed here, not in a buy
        if sl.tab is None: sl.warm("WARM" + "x" * 36 + str(i))
    E = EN.Engine(S, H, J, "live"); E._learn = lambda r: None  # never writes Alex's muscle memory from a test
    return E, H
def coin(E, ca, px=1e-6):
    c = Coin(ca, time.time()); c.px = px; c.sym = ca[:6]; c.mc_sol = 300; c.last_t = time.time(); E.book.coins[ca] = c; return c
def buy(E, ca):  # what _enter does for a live buy, then the buy job itself (inline)
    c = coin(E, ca); sl = E.hands.free(ca); sl.busy = True; why = {"px_sig": c.px}
    E.pending[ca] = {"mint": ca, "sym": c.sym, "due": 1e18, "why": why, "t": time.time()}
    E._live_buy(sl, c, why, time.time()); wait(E); return sl

E, H = engine()
# ---- 1. late fill ----
A = "LATEFILL" + "a" * 36
setm(A, fillDelay=36000); buy(E, A)
t0 = time.time()
while held(A) <= 0 and time.time() - t0 < 20: time.sleep(0.5)
R["late_fill"] = {"held_on_gmgn": held(A), "engine_watches": A in E.pos, "tokens": getattr(E.pos.get(A), "tokens", None),
                  "journal": [r["event"] for r in journal() if r.get("mint") == A]}
if A in E.pos:  # sell it so the next steps start clean
    q = E.pos[A]; E._exit(q, E.book.coins[A], time.time(), "test exit"); wait(E)
R["late_fill"]["held_after_exit"] = held(A)

# ---- 2. a sell that keeps failing ----
B = "SELLFAIL" + "b" * 36
setm(B, sellFail=1000); buy(E, B); q = E.pos.get(B)
if q:
    E._exit(q, E.book.coins[B], time.time(), "test stop"); wait(E, 120)
    other = E.hands.free("OTHER" + "c" * 39)
    R["sell_fail"] = {"state": q.state, "slot_busy": q.slot.busy, "free_slot_is_its_tab": other is q.slot, "held_on_gmgn": held(B),
                      "journal": [r["event"] for r in journal() if r.get("mint") == B]}
else: R["sell_fail"] = {"bought": False}

# ---- 3. restart while live positions are open (B is still held: its sells failed) ----
E._save_open(); saved = json.load(open(EN.OPEN))
E2, H2 = engine(); now = time.time(); E2.book.now = now
E2.restore_open(now)
q2 = E2.pos.get(B)
R["restart"] = {"saved_before": [o["mint"][:8] for o in saved], "watched_after": [m[:8] for m in E2.pos], "slot": bool(q2 and getattr(q2, "slot", None)),
                "open_file_after": [o["mint"][:8] for o in json.load(open(EN.OPEN))]}
setm(B, sellFail=0)
if q2:
    E2.tick(now + S["exit"]["max_hold_s"] + 5); wait(E2, 120)  # the exit watcher itself (time exit) must fire on the restored position
R["restart"].update({"held_on_gmgn_after": held(B), "closed_row": [r.get("out") for r in journal() if r.get("event") == "trade" and r.get("mint") == B]})

# ---- 4. kill switch and daily floor ----
open(EN.STOP, "w").close(); k = E2._can_enter(); os.remove(EN.STOP)
E2.day_pnl = -S["daily_loss_sol"]; d = E2._can_enter(); E2.day_pnl = 0.0
R["stops"] = {"kill_switch": k, "daily_floor": d, "after": E2._can_enter()}
print("RESULT " + json.dumps(R, default=str), flush=True)
