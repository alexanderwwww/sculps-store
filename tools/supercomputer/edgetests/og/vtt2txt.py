import re,sys,glob,os
for f in glob.glob('/tmp/claude-0/s/243845055370/scratchpad/og/vtt/*.vtt'):
    out=[];last=''
    for line in open(f,encoding='utf8'):
        line=line.strip()
        if not line or '-->' in line or line.startswith(('WEBVTT','Kind:','Language:')): continue
        line=re.sub(r'<[^>]+>','',line)
        if line!=last and (not out or line not in out[-1]): out.append(line)
        last=line
    open(f.split('.')[0]+'.txt','w').write(' '.join(out))
    print(f, len(' '.join(out).split()))
