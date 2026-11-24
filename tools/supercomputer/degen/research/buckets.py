import pickle, sys, numpy as np, pandas as pd
R = pd.DataFrame(pickle.load(open(sys.argv[1], "rb")))
lo, hi = (float(x) for x in (sys.argv[2:4] if len(sys.argv) > 3 else (0, 1e9)))
R["net"] = R.net.clip(upper=1.0)
R = R[(R.mc_usd >= lo) & (R.mc_usd <= hi)]
mid = (R.t.min() + R.t.max()) / 2; R["h"] = np.where(R.t < mid, 1, 2)
print(f"samples {len(R)}, coins {R.mint.nunique()}, all: avg {R.net.mean():+.2%} win {(R.net > 0).mean():.0%} | h1 {R[R.h == 1].net.mean():+.2%} h2 {R[R.h == 2].net.mean():+.2%}")
for k in ["mc_usd", "age", "prog", "from_hi5", "pos5", "pump", "dip_age", "dip_speed_pm", "dip_rate_vs_pump", "dip_sell_share", "pump_buy_share",
          "bounce", "low_age", "buyers60", "sellers60", "buy_share60", "vol60", "net15", "ret60", "ret300", "wick15", "green15", "higher_low", "n_dips", "amm"]:
    x = pd.to_numeric(R[k], errors="coerce")
    if x.notna().sum() < 100: continue
    try: q = pd.qcut(x, 5, duplicates="drop")
    except Exception: q = x
    g = R.assign(q=q).groupby("q", observed=True)
    s = g.apply(lambda d: f"n{len(d):5d} c{d.mint.nunique():4d} {d.net.mean():+6.1%} w{(d.net > 0).mean():3.0%} | {d[d.h == 1].net.mean():+6.1%} {d[d.h == 2].net.mean():+6.1%}", include_groups=False)
    print(f"--- {k}"); [print(f"  {str(i):28} {v}") for i, v in s.items()]
