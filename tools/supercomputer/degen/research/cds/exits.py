# crowd_dip_safe study 25 Nov, step 5: the exit (TP / stop / hold) and an Athens-hour window, same 60/40 split, judged on the 40%.
import sys, json, time, subprocess
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import sim as S
R = S.load(sys.argv[1])
bad = {json.loads(l)[2] for l in subprocess.run(["grep", "-a", '^\\["X"', sys.argv[2]], capture_output=True, text=True).stdout.splitlines()}
sig = S.signals(R, bad=bad); ts = sorted(c["t"] for c in sig.values()); cut = ts[0] + 0.6 * (ts[-1] - ts[0])
for tp in (0.06, 0.10, 0.15, 0.20, 0.30):
    for sl in (None, -0.15, -0.25):
        for hold in (300, 900, 1800):
            T = S.run(R, sig, tp=tp, sl=sl, hold=hold)
            a = S.summ([r for r in T if r["t_sig"] < cut]); b = S.summ([r for r in T if r["t_sig"] >= cut])
            print(f"tp{tp} sl{sl} hold{hold}: train n{a['n']} {a['win']:.0%} {a['net']:+.2f} wo3 {a['wo3']:+.2f} | TEST n{b['n']} {b['win']:.0%} {b['net']:+.2f} wo3 {b['wo3']:+.2f}")
T = S.run(R, sig); h = lambda r: time.gmtime(r["t_sig"] + 7200).tm_hour
for nm, f in (("08-16 Athens", lambda r: 8 <= h(r) < 16), ("other hours", lambda r: not 8 <= h(r) < 16)):
    for d in ("24", "25"):
        v = [r for r in T if f(r) and time.strftime("%d", time.gmtime(r["t_sig"] + 7200)) == d]; print(nm, "day", d, S.summ(v))
