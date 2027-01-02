# minute grid per trading day (18:00 NY anchored, 1380 slots), forward-filled. Cached to npz.
import sys, os, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
HERE = os.path.dirname(os.path.abspath(__file__))
START = np.datetime64('2024-10-01')
def build(inst):
    f = f'{HERE}/grid_{inst}.npz'
    if os.path.exists(f):
        z = np.load(f); return {k: z[k] for k in z.files}
    M = bars.load(inst, '1m')
    keep = M.ny_date >= START
    d = M.ny_date[keep]; days = np.unique(d)
    di = np.searchsorted(days, d)
    hr = M.hour[keep].astype(int); mn = M.minute[keep].astype(int)
    slot = ((hr*60+mn) - 18*60) % 1440
    ok = slot < 1380
    out = {}
    for k in 'ohlc':
        a = np.full((len(days), 1380), np.nan)
        a[di[ok], slot[ok]] = getattr(M, k)[keep][ok].astype(float)
        out[k] = a
    have = ~np.isnan(out['c'])
    # forward fill c within and across days; o/h/l = c where missing
    c = out['c'].ravel()
    idx = np.where(~np.isnan(c), np.arange(len(c)), 0); np.maximum.accumulate(idx, out=idx)
    c = c[idx]; out['c'] = c.reshape(out['c'].shape)
    for k in 'ohl':
        a = out[k]; m = np.isnan(a); a[m] = out['c'][m]
    out['have'] = have; out['days'] = days.astype('datetime64[D]').astype(str)
    np.savez(f, **out); return out
if __name__ == '__main__':
    for i in ('nq', 'gold'):
        g = build(i); print(i, g['c'].shape, g['days'][0], g['days'][-1], g['have'].mean())
