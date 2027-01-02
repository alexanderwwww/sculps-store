import json, sys
rows = []
for f in sys.argv[1:]: rows += json.load(open(f))
def ok(s, n=30): return s.get("n", 0) >= n
pats = sorted({r["pattern"] for r in rows})
for p in pats:
    R = [r for r in rows if r["pattern"] == p]
    # chosen on TRAIN: highest train avg among train n>=30 and train win>=0.5
    cand = [r for r in R if ok(r["train"])]
    cand.sort(key=lambda r: (r["train"]["sol"]), reverse=True)
    print(f"== {p}: {len(R)} cells, {len(cand)} with train n>=30; train-positive {sum(1 for r in cand if r['train']['sol']>0)}; train win>=60% & sol>=0: {sum(1 for r in cand if r['train']['win']>=0.6 and r['train']['sol']>=0)}")
    for r in cand[:4]:
        tr, te = r["train"], r["test"]
        print(f"  {r['prm']} {r['exit']}\n     TRAIN n{tr['n']} win {tr['win']:.0%} avg {tr['avg']}% {tr['sol']} SOL wo3 {tr['wo3']} | TEST n{te.get('n')} win {te.get('win',0):.0%} avg {te.get('avg')}% {te.get('sol')} SOL wo3 {te.get('wo3')} h1 {r['test_h1'].get('sol')} h2 {r['test_h2'].get('sol')}")
    hw = [r for r in cand if r["train"]["win"] >= 0.6]; hw.sort(key=lambda r: r["train"]["sol"], reverse=True)
    for r in hw[:2]:
        tr, te = r["train"], r["test"]
        print(f"  HI-WIN {r['prm']} {r['exit']}\n     TRAIN n{tr['n']} win {tr['win']:.0%} avg {tr['avg']}% {tr['sol']} | TEST n{te.get('n')} win {te.get('win',0):.0%} avg {te.get('avg')}% {te.get('sol')} wo3 {te.get('wo3')}")
    # hindsight best on test (for the 'not losing' question)
    T = [r for r in R if ok(r["test"])]; T.sort(key=lambda r: r["test"]["sol"], reverse=True)
    for r in T[:1]:
        print(f"  HINDSIGHT-best test: {r['prm']} {r['exit']} TEST n{r['test']['n']} win {r['test']['win']:.0%} {r['test']['sol']} SOL wo3 {r['test']['wo3']} (train {r['train'].get('n')} {r['train'].get('win')} {r['train'].get('sol')})")
