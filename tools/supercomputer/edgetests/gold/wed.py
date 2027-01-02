# Alex 12 Dec: think Wednesday to Wednesday. What happens inside each 7-day window that starts on Wednesday?
exec(open('daily.py').read().split('if __name__')[0])
import statistics as S
from collections import Counter
wedk=[k for k,d in enumerate(days) if d.weekday()==2]
W=[]
for a,b in zip(wedk,wedk[1:]):
    seg=list(range(a,b+1))                 # Wed .. next Wed (inclusive)
    o=DO[a][0]; c=DO[b][0]                 # Wed open -> next Wed open
    hi_k=max(seg,key=lambda k:DO[k][1]); lo_k=min(seg,key=lambda k:DO[k][2])
    pw=DO[a-5:a] if a>=5 else None
    W.append(dict(d=days[a],o=o,c=c,net=c-o,hi=DO[hi_k][1],lo=DO[lo_k][2],hiday=days[hi_k].strftime('%a'),loday=days[lo_k].strftime('%a'),
                  hi_first=hi_k<lo_k,wed_move=DO[a][3]-DO[a][0],prev=(DO[a][0]-DO[a-5][0]) if a>=5 else 0,
                  wed_took_hi=DO[a][1]>max(x[1] for x in pw) if pw else False, wed_took_lo=DO[a][2]<min(x[2] for x in pw) if pw else False))
def summ(ws,lab):
    print(f"== {lab}: {len(ws)} Wed->Wed windows")
    print(" week up:",sum(w['net']>0 for w in ws),"down:",sum(w['net']<0 for w in ws),"| median range",round(S.median(w['hi']-w['lo'] for w in ws)),"pts, median net",round(S.median(abs(w['net']) for w in ws)))
    print(" day the week's HIGH formed:",Counter(w['hiday'] for w in ws).most_common())
    print(" day the week's LOW formed: ",Counter(w['loday'] for w in ws).most_common())
    print(" this week went the OPPOSITE way of last week:",sum((w['net']>0)!=(w['prev']>0) for w in ws),"of",len(ws))
    print(" Wednesday's own candle direction = the week's direction:",sum((w['net']>0)==(w['wed_move']>0) for w in ws),"of",len(ws))
    t=[w for w in ws if w['wed_took_hi'] and not w['wed_took_lo']]; b=[w for w in ws if w['wed_took_lo'] and not w['wed_took_hi']]
    print(f" Wednesday took the last 5-day HIGH: {len(t)} times -> week ended DOWN {sum(w['net']<0 for w in t)}")
    print(f" Wednesday took the last 5-day LOW:  {len(b)} times -> week ended UP   {sum(w['net']>0 for w in b)}")
    print(" week's extreme on Wednesday itself (high or low made on the first Wed):",sum(w['hiday']=='Wed' or w['loday']=='Wed' for w in ws))
if __name__=="__main__":
    summ([w for w in W if w['d']>=P[0][1]],"last 6 months")
    summ([w for w in W if w['d']>=D(2025,7,1)],"all 17 months")
    for w in [w for w in W if w['d']>=P[0][1]]:
        print(f" {w['d']:%d %b} open {w['o']:.0f} -> next Wed {w['c']:.0f} ({w['net']:+.0f}) | high {w['hi']:.0f} on {w['hiday']}, low {w['lo']:.0f} on {w['loday']} | last week {w['prev']:+.0f} | Wed candle {w['wed_move']:+.0f}"+(" | Wed TOOK 5d HIGH" if w['wed_took_hi'] else "")+(" | Wed TOOK 5d LOW" if w['wed_took_lo'] else ""))
