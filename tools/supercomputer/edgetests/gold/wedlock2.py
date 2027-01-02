# Profit lock in POINTS on the chart, not in dollars: once gold has gone TRIG points our way from the first entry,
# the whole position is closed if gold comes back to FLOOR points from the first entry ("pillow" kept).
exec(open('wedmanage.py').read().rsplit('if __name__',1)[0])
def run7(ADD,TRIG,FLOOR,MODE='entry'):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if not sure(a,s): continue
        en=DO[a][3]; lots=[(1,en)]; bought=1; armed=False; out=None
        for d in days[a+1:b+1]:
            for i in bars[d]:
                t,o,h,l,c=R[i]; best=h if s>0 else l; worst=l if s>0 else h
                M=sum(m for m,_ in lots); ref=en if MODE=='entry' else sum(m*p for m,p in lots)/M
                if armed and s*(worst-(ref+s*FLOOR))<=0: out=ref+s*FLOOR; break
                if s*(best-en)>=TRIG: armed=True
            if out is not None: break
            k=days.index(d)
            if k<b:
                c=DO[k][3]
                if s*(c-DO[k-1][3])>0 and s*(c-en)>0: lots.append((ADD,c)); bought+=ADD
        ex=out if out is not None else DO[b][3]
        T.append((days[a],sum(m*10*s*(ex-p) for m,p in lots)-5.1*bought))
    return T
if __name__=="__main__":
  print("baseline 15/day, hold to Wed: last6 +214,296 / prev6 +371,941 / Aug-Dec25 +117,647, worst -10,807")
  for MODE in ('entry','avg'):
    for TRIG in (60,80,100,150):
      for FLOOR in (0,30,50):
        if FLOOR>=TRIG: continue
        T=run7(15,TRIG,FLOOR,MODE); row=[]
        for nm,a_,b_ in P[:3]:
            t=[u for d,u in T if a_<=d<b_]
            row.append(f"{nm} ${sum(t):+,.0f} win {100*sum(u>0 for u in t)/max(1,len(t)):.0f}% worst ${min(t):+,.0f}")
        print(f"once +{TRIG} pts, floor +{FLOOR} from {MODE}: "+" || ".join(row),flush=True)
