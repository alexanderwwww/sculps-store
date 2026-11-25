import sys, re, glob, os
for p in sorted(glob.glob(sys.argv[1] + "/*.vtt")):
    vid = os.path.basename(p).split(".")[0]
    if "orig" in p and os.path.exists(p.replace(".en-orig", ".en")): continue
    out = []; last = None
    for line in open(p, encoding="utf-8", errors="ignore"):
        line = line.strip()
        if not line or "-->" in line or line.startswith(("WEBVTT", "Kind:", "Language:")): continue
        line = re.sub(r"<[^>]+>", "", line)
        if line != last: out.append(line); last = line
    txt = re.sub(r"\s+", " ", " ".join(out))
    open(sys.argv[2] + "/" + vid + ".txt", "w").write(txt)
    print(vid, len(txt.split()))
