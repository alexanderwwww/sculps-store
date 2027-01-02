"""Bar builder for the pattern lab (Nasdaq CFD 'nq' and gold 'gold', Dukascopy 1-minute BID candles).

    import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
    import bars
    b30 = bars.load('nq', '30m')          # tf in 1m 15m 30m 1h 2h 4h 8h 12h 1d
    d1  = bars.load('nq', '1d')
    j   = bars.htf_index(b30, d1)         # j[i] = last daily bar CLOSED when 30m bar i closes, -1 = none yet
    is_ = b30.period('IS')                # boolean mask by trading date ('IS', 'OOS', 'EXT')

Every Bars object carries numpy arrays of equal length:
    t       bar start, unix seconds (UTC)          te   bar close time, unix seconds (nominal end,
    o h l c v   prices / Dukascopy volume                capped at the 17:00 NY session end)
    n       number of 1-minute candles in the bar
    ny_date trading date, datetime64[D] (the session that opens 18:00 NY the evening before)
    hour minute   NY wall-clock time of the bar start
    weekday       weekday of the trading date, Mon=0 .. Fri=4
    cal_weekday   NY calendar weekday of the bar start (a Sunday-evening bar has 6 here, 0 in weekday)
    day           trading-day ordinal 0..D-1 inside this dataset

Session rules (New York time): a trading day runs 18:00 -> 17:00. Bars are anchored on 18:00:
4h starts 18,22,02,06,10,14; 8h starts 18,02,10; 12h starts 18,06; 1d = whole session.
Bars exist only where 1-minute data exists (no empty bars over weekends or holidays). 1-minute
rows in the 17:00-18:00 NY break or on a weekend trading date are dropped and counted in .meta.
A DST switch (02:00 Sunday NY) never falls inside a kept session, so a session has one UTC offset.

Source files: every YYYY-MM-DD.npy in the directories of SOURCES[inst] (rows: t_ms, open, high,
low, close, volume). A day present in more than one directory is taken once (the larger file).
Built bars are cached in CACHE_DIR/{inst}_{tf}.npz with a signature of the source files (name,
size, mtime); any new, grown or changed 1-minute file triggers a rebuild on the next load().
Unreadable files (e.g. one being written by a running download) are skipped and left out of the
signature, so the next load() picks them up.
"""
import os, json, hashlib, datetime as dt
import numpy as np
from zoneinfo import ZoneInfo

ROOT = '/tmp/claude-0/s/243845055370/scratchpad'
SOURCES = {
    'nq':   [ROOT + '/nq/m1', ROOT + '/patterns/m1_nq'],
    'gold': [ROOT + '/gold-asia/duka1m', ROOT + '/patterns/m1_gold'],
}
CACHE_DIR = ROOT + '/patterns/bars'
VERSION = 3                       # bump when the build logic changes -> forces a rebuild
NY = ZoneInfo('America/New_York')
TF_MIN = {'1m': 1, '15m': 15, '30m': 30, '1h': 60, '2h': 120, '4h': 240,
          '8h': 480, '12h': 720, '1d': 1380}
TFS = ['15m', '30m', '1h', '2h', '4h', '8h', '12h', '1d']
SESSION_MIN = 1380                # 18:00 -> 17:00 NY
PERIODS = {                       # by trading date, inclusive
    'EXT': ('2000-01-01', '2025-06-30'),   # extended history (2020- when the files exist)
    'IS':  ('2025-07-01', '2026-06-11'),   # the only period used to choose anything
    'OOS': ('2026-06-12', '2026-12-11'),   # report only
}
FIELDS = ['t', 'te', 'o', 'h', 'l', 'c', 'v', 'n', 'ny_date', 'hour', 'minute', 'weekday',
          'cal_weekday', 'day']


class Bars:
    def __init__(self, inst, tf, arrays, meta=None):
        self.inst, self.tf, self.meta = inst, tf, (meta or {})
        for k in FIELDS:
            setattr(self, k, arrays[k])

    def __len__(self):
        return len(self.t)

    def __repr__(self):
        if not len(self):
            return f'<Bars {self.inst} {self.tf} empty>'
        return f'<Bars {self.inst} {self.tf} n={len(self)} {self.ny_date[0]}..{self.ny_date[-1]}>'

    def arrays(self):
        return {k: getattr(self, k) for k in FIELDS}

    def sel(self, mask):
        """Subset by boolean mask or index array (htf_index works on subsets too)."""
        return Bars(self.inst, self.tf, {k: v[mask] for k, v in self.arrays().items()}, self.meta)

    def period(self, name):
        a, b = PERIODS[name]
        return (self.ny_date >= np.datetime64(a)) & (self.ny_date <= np.datetime64(b))

    def between(self, a, b):
        """Mask for trading dates a..b inclusive ('YYYY-MM-DD')."""
        return (self.ny_date >= np.datetime64(a)) & (self.ny_date <= np.datetime64(b))

    def ny(self, i):
        """NY wall-clock datetime of bar i's start."""
        return dt.datetime.fromtimestamp(int(self.t[i]), NY)


def htf_index(lower, higher):
    """For each lower bar, the index into `higher` of the last higher bar that has CLOSED by the
    time the lower bar closes (higher.te <= lower.te). -1 where no higher bar has closed yet."""
    te = np.asarray(higher.te)
    if len(te) > 1 and np.any(np.diff(te) < 0):
        raise ValueError('higher.te is not sorted')
    return (np.searchsorted(te, np.asarray(lower.te), side='right') - 1).astype(np.int64)


# ---------------------------------------------------------------- source files

def _scan(inst):
    """Pick one file per day across the source directories (larger file wins, earlier dir on ties)."""
    best, dups = {}, 0
    for d in SOURCES[inst]:
        try:
            ents = list(os.scandir(d))
        except FileNotFoundError:
            continue
        for e in ents:
            nm = e.name
            if len(nm) != 14 or not nm.endswith('.npy'):
                continue
            try:
                dt.date.fromisoformat(nm[:10])
                st = e.stat()
            except (ValueError, OSError):
                continue
            rec = (e.path, st.st_size, st.st_mtime_ns)
            if nm in best:
                dups += 1
                if st.st_size <= best[nm][1]:
                    continue
            best[nm] = rec
    return [best[k] for k in sorted(best)], dups


def _sig(files):
    h = hashlib.sha1(f'v{VERSION}'.encode())
    for p, s, m in files:
        h.update(f'{p}|{s}|{m}\n'.encode())
    return h.hexdigest()


def _read_files(files):
    good, chunks, bad = [], [], []
    for rec in files:
        try:
            a = np.load(rec[0], allow_pickle=False)
            if a.ndim != 2 or a.shape[1] != 6:
                if a.size == 0:
                    good.append(rec)
                    continue
                raise ValueError(f'shape {a.shape}')
        except Exception as ex:          # partially written / corrupt -> skip, retry on next load
            bad.append((rec[0], str(ex)[:80]))
            continue
        good.append(rec)
        if len(a):
            chunks.append(a)
    return good, chunks, bad


def _ny_offsets(t):
    """UTC offset (seconds) of America/New_York for each unix second in t (int64 array)."""
    hours = t // 3600
    uh, inv = np.unique(hours, return_inverse=True)
    off = np.array([int(dt.datetime.fromtimestamp(int(x) * 3600, NY).utcoffset().total_seconds())
                    for x in uh], dtype=np.int64)
    return off[inv]


def _build_m1(inst):
    files, dups = _scan(inst)
    good, chunks, bad = _read_files(files)
    sig = _sig(good)
    raw = np.concatenate(chunks) if chunks else np.zeros((0, 6))
    t = np.rint(raw[:, 0] / 1000.0).astype(np.int64)
    order = np.argsort(t, kind='stable')
    raw, t = raw[order], t[order]
    t, first = np.unique(t, return_index=True)          # dedupe minutes across files
    n_dup_rows = len(raw) - len(first)
    raw = raw[first]
    px = raw[:, 1:5]
    ok = np.all(np.isfinite(px), axis=1) & np.all(px > 0, axis=1)
    n_badpx = int((~ok).sum())
    off = _ny_offsets(t)
    loc = t + off                                        # NY wall clock as naive seconds
    s = loc + 6 * 3600                                   # 18:00 NY -> 00:00 of the trading date
    tday = s // 86400                                    # trading date, days since 1970-01-01
    m = (s % 86400) // 60                                # minutes since 18:00 NY
    wd = (tday + 3) % 7                                  # 1970-01-01 was a Thursday -> Mon=0
    in_break = m >= SESSION_MIN
    weekend = wd >= 5
    keep = ok & ~in_break & ~weekend
    meta = {'inst': inst, 'files': len(good), 'files_empty': 0, 'dup_day_files': dups,
            'skipped_unreadable': bad, 'dup_rows': int(n_dup_rows), 'bad_price_rows': n_badpx,
            'dropped_break_17_18': int((ok & in_break).sum()),
            'dropped_weekend': int((ok & ~in_break & weekend).sum()),
            'rows': int(keep.sum()), 'sig': sig,
            'built_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    meta['files_empty'] = len(good) - len(chunks)
    raw, t, off, tday, m = raw[keep], t[keep], off[keep], tday[keep], m[keep]
    return {'t': t, 'off': off, 'tday': tday, 'm': m, 'o': raw[:, 1], 'h': raw[:, 2],
            'l': raw[:, 3], 'c': raw[:, 4], 'v': raw[:, 5]}, meta


def _aggregate(x, tfmin):
    t, off, tday, m = x['t'], x['off'], x['tday'], x['m']
    if tfmin == 1:
        b = m
    else:
        b = m // tfmin
    key = tday * 2000 + b                               # monotonic in time (sorted rows)
    if len(key) == 0:
        idx = np.zeros(0, dtype=np.int64)
    else:
        idx = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    end = np.r_[idx[1:], len(key)].astype(np.int64)
    if len(idx) and np.any(np.diff(key[idx]) <= 0):
        raise RuntimeError('bar keys not monotonic')
    bm = b[idx] * tfmin                                 # minutes after 18:00 of the bar start
    bday = tday[idx]
    boff = off[idx]
    start_loc = bday * 86400 - 6 * 3600 + bm * 60       # NY wall clock seconds of bar start
    end_loc = bday * 86400 - 6 * 3600 + np.minimum(bm + tfmin, SESSION_MIN) * 60
    ts = start_loc - boff
    te = end_loc - boff
    if len(idx):
        o = x['o'][idx]
        c = x['c'][end - 1]
        h = np.maximum.reduceat(x['h'], idx)
        l = np.minimum.reduceat(x['l'], idx)
        v = np.add.reduceat(x['v'], idx)
    else:
        o = c = h = l = v = np.zeros(0)
    hm = (bm + 18 * 60) % 1440
    nyd = bday.astype('datetime64[D]')
    _, dayi = np.unique(bday, return_inverse=True)
    return {'t': ts.astype(np.int64), 'te': te.astype(np.int64), 'o': o, 'h': h, 'l': l, 'c': c,
            'v': v, 'n': (end - idx).astype(np.int32), 'ny_date': nyd,
            'hour': (hm // 60).astype(np.int8), 'minute': (hm % 60).astype(np.int8),
            'weekday': ((bday + 3) % 7).astype(np.int8),
            'cal_weekday': (((start_loc // 86400) + 3) % 7).astype(np.int8),
            'day': dayi.astype(np.int32)}


# ---------------------------------------------------------------- cache

def _cache_path(inst, tf):
    return os.path.join(CACHE_DIR, f'{inst}_{tf}.npz')


def _save(path, arrays, meta):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f'{path}.{os.getpid()}.tmp.npz'
    np.savez(tmp, __meta__=np.array(json.dumps(meta)), **arrays)
    os.replace(tmp, path)                               # atomic: readers never see half a file


def _try_cache(path, sig):
    try:
        with np.load(path, allow_pickle=False) as z:
            meta = json.loads(str(z['__meta__']))
            if meta.get('sig') != sig:
                return None
            return {k: z[k] for k in z.files if k != '__meta__'}, meta
    except Exception:
        return None


_M1_KEYS = ['t', 'off', 'tday', 'm', 'o', 'h', 'l', 'c', 'v']


def _current_sig(inst):
    """Signature of the files that are readable right now (an unreadable file is not counted)."""
    files, _ = _scan(inst)
    return files, _sig(files)


def _m1(inst, sig_hint=None):
    path = _cache_path(inst, 'm1raw')
    if sig_hint is not None:
        hit = _try_cache(path, sig_hint)
        if hit:
            return hit
    x, meta = _build_m1(inst)
    _save(path, x, meta)
    return x, meta


def load(inst, tf, rebuild=False):
    """Bars for inst in {'nq','gold'} and tf in {'1m','15m','30m','1h','2h','4h','8h','12h','1d'}."""
    if inst not in SOURCES:
        raise ValueError(f'inst must be one of {list(SOURCES)}')
    if tf not in TF_MIN:
        raise ValueError(f'tf must be one of {list(TF_MIN)}')
    files, sig = _current_sig(inst)
    path = _cache_path(inst, tf)
    if not rebuild:
        hit = _try_cache(path, sig)
        if hit:
            return Bars(inst, tf, hit[0], hit[1])
    x, m1meta = _m1(inst, None if rebuild else sig)
    arrays = _aggregate(x, TF_MIN[tf])
    meta = dict(m1meta)
    meta.update({'tf': tf, 'bars': int(len(arrays['t']))})
    # The signature stored is the one of the files actually read. If a file was unreadable at
    # build time the stored sig differs from the directory sig, so the next load() rebuilds.
    _save(path, arrays, meta)
    return Bars(inst, tf, arrays, meta)


def load_all(inst, tfs=TFS):
    return {tf: load(inst, tf) for tf in tfs}


if __name__ == '__main__':
    import sys, time
    for inst in (sys.argv[1:] or ['nq', 'gold']):
        for tf in ['1m'] + TFS:
            t0 = time.time()
            b = load(inst, tf)
            print(inst, tf, len(b), b.ny_date[0] if len(b) else '-', b.ny_date[-1] if len(b) else '-',
                  f'{time.time() - t0:.2f}s', flush=True)
