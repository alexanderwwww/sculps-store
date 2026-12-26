# Robustness on IS only: every numeric parameter x0.8 / x1.2, entry delayed 30 min, window and exit-time shifts.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from rgrid import rstats, Data
def hm(s, d):
    h, m = map(int, s.split(':')); t = h * 60 + m + d; return f'{t // 60:02d}:{t % 60:02d}'
def variants(base):
    V = [('base', dict(base))]
    for k in ('ORM', 'SLF', 'SLA', 'TGT', 'ADRN', 'MIND'):
        dflt = {'ADRN': 14, 'MIND': 5.0}.get(k)
        v0 = base.get(k, dflt)
        if v0 is None or isinstance(v0, str): continue
        for f in (0.8, 1.2):
            nv = round(v0 * f) if k in ('ORM', 'ADRN') else round(v0 * f, 4)
            V.append((f'{k} x{f}', {**base, k: nv}))
    tf = base.get('TF', 'none')
    for part_i, part in enumerate(tf.split('+')):
        if part[:3] in ('mom', 'sma', 'fib'):
            N = int(part[3:])
            for f in (0.8, 1.2):
                parts = tf.split('+'); parts[part_i] = part[:3] + str(max(1, round(N * f)))
                V.append((f'TF {part} x{f}', {**base, 'TF': '+'.join(parts)}))
    for d in (-60, -30, 30, 60): V.append((f'WEND {d:+}m', {**base, 'WEND': hm(base.get('WEND', '11:30'), d)}))
    for t in ('15:00', '14:30'): V.append((f'flat {hm(t, 30)}', {**base, 'TX': t}))
    V.append(('entry +30m', {**base, 'DELAY': 1}))
    return V
if __name__ == '__main__':
    D = Data()
    for base in json.loads(sys.argv[1]):
        print('BASE', base); bad = 0
        for name, p in variants(base):
            s = rstats(p, D)
            ok = s and s['sumR'] > 0 and s['usd1'] > 0
            bad += not ok
            print(f"  {name:16} sumR {s['sumR']:+6.1f} avg {s['avgR']:+.3f} n{s['n']:3} win{s['win']}% dd {s['ddR']:.1f}R A {s['A']:+.1f} B {s['B']:+.1f} 1lot ${s['usd1']:+,} {'OK' if ok else 'NEGATIVE'}")
        print('  variants negative:', bad)
