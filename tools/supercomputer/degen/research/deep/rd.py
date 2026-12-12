import gzip,json,zlib
def lines(p):
    op=gzip.open if p.endswith('.gz') else open
    with op(p,'rt') as f:
        while True:
            try: l=f.readline()
            except (EOFError,OSError,zlib.error): return
            if not l: return
            try: yield json.loads(l)
            except ValueError: continue
