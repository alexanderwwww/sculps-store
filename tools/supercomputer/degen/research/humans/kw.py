import sys, re
t = open(sys.argv[1]).read().split()
pat = re.compile(r"(\d|percent|%|k\b|dip|flag|volume|holder|curve|bond|migrat|stop|profit|initial|support|resist|higher low|ath|top|wick|candle|fib|journal|screen|hours|practice|chart|entry|exit|sell|bundle|dev|sniper|insider|kol|minute|second)", re.I)
keep = set()
for i, w in enumerate(t):
    if re.search(r"\d", w) or re.search(r"flag|dip|higher low|migrat|bonding|stop loss|initials|journal|fib|pullback|volume", w, re.I):
        for j in range(max(0, i - 8), min(len(t), i + 9)): keep.add(j)
out = []; prev = -2
for j in sorted(keep):
    if j != prev + 1: out.append(" | ")
    out.append(t[j]); prev = j
s = " ".join(out)
print(s[:int(sys.argv[2]) if len(sys.argv) > 2 else 9000])
