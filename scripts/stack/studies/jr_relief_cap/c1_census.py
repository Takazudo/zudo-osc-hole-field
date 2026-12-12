"""JR via-in-pad measurement (DS-341, brief Addendum 2) step C1: desk census of an in-pad via for every unsited pin.

Usage: c1_census.py OUT.json LABEL:TRIAL_DIR[:DUMP6] [...]   (repository root; study venv python)
Per trial: the pins class 6 left without a site (route/stage2/rec-6-fanout.json, sited false), on the board as it stands
after class 6 (route/stage2/dump-6.json, or DUMP6: grid_dump.py of board-after-6 when the trial copy holds no dump). For each pin and each via size, 0.6/0.3 mm
(the standard via) and 0.45/0.20 mm (counted only, never routed): is there a site whose hole lies wholly inside the
pin's own pad and that passes every test of s2_exact.inpad_via_ok (the class 6 exact checks with its 0.01 mm margin:
net-class clearance to every other pad, track and via on every layer, no touch of another SMD pad, hole to hole and
hole clearance, via rule areas, outline; not an FH12 land, a through-hole pad, a locked footprint or a part in the
placement lock; its copper disk clear of the FH12 land rows). Sites: the pad centre, then a 0.05 mm grid within 1.0 mm,
nearest first. Results by part type (footprint) and pad size. Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import MultiPoint, Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s2_exact as X  # noqa: E402
import s2_fanout as F  # noqa: E402

ROOT = HERE.parents[3]
SIZES = {'0.6/0.3': (0.6, 0.3), '0.45/0.20': (0.45, 0.2)}
MARGIN = 0.01


def census(trial, dump_p=None):
    st = Path(trial) / 'route/stage2'
    dump = json.loads(Path(dump_p or st / 'dump-6.json').read_text())
    rec = json.loads((st / 'rec-6-fanout.json').read_text())
    fp = {f['ref']: f['fpid'] for f in json.loads((ROOT / '.circuit-cache/jr-relief-cap/base/proof/fp.json').read_text())['footprints']}
    ex = X.Exact(dump, margin=MARGIN)
    fh12_by = [MultiPoint([q['c'] for q in ex.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15) for r in sorted(ex.by_ref) if X.is_fh12(r)]
    fh12 = unary_union(fh12_by)
    rows = []
    for x in rec['pins']:
        if 'skipped' in x or x.get('sited'):
            continue
        ref, pad = x['pin'].split('.', 1)
        p = ex.pad_by[(ref, pad)]
        b = p['g'].bounds
        row = {'pin': x['pin'], 'net': x['net'], 'class': x['class'], 'part_type': fp.get(ref, '').split(':')[-1],
               'pad_mm': [round(b[2] - b[0], 3), round(b[3] - b[1], 3)], 'excluded': None}
        if X.is_fh12(ref) or p['d'] or p.get('locked') or ref in F.LOCK_REFS:
            row['excluded'] = 'FH12 land, through-hole pad, locked footprint or placement lock'
        for lab, (vd, dr) in SIZES.items():
            site = None
            if row['excluded'] is None:
                for vc in [p['c']] + X.via_sites(p['c'], 1.0, step=0.05):
                    if not p['g'].contains(Point(vc).buffer(dr / 2)):
                        continue
                    if not Point(vc).buffer(vd / 2).intersects(fh12) and X.inpad_via_ok(ex, vc, x['net'], vd, dr, p):
                        site = vc
                        break
            row[lab] = site is not None
        rows.append(row)
    sig = [r for r in rows if r['class'] == 'Default']

    def by(key, rs):
        t = defaultdict(lambda: {'pins': 0, '0.6/0.3': 0, '0.45/0.20': 0})
        for r in rs:
            k = key(r)
            t[k]['pins'] += 1
            for lab in SIZES:
                t[k][lab] += int(r[lab])
        return dict(sorted(t.items(), key=lambda kv: (-kv[1]['pins'], kv[0])))
    return {'unsited_pins': len(rows), 'unsited_signal_pins': len(sig),
            'legal_signal': {lab: sum(r[lab] for r in sig) for lab in SIZES},
            'legal_all': {lab: sum(r[lab] for r in rows) for lab in SIZES},
            'legal_0p45_only_signal': sum(1 for r in sig if r['0.45/0.20'] and not r['0.6/0.3']),
            'excluded': sum(1 for r in rows if r['excluded']),
            'by_part_type_signal': by(lambda r: r['part_type'], sig),
            'by_pad_size_signal': by(lambda r: f"{r['pad_mm'][0]} x {r['pad_mm'][1]}", sig),
            'by_class': by(lambda r: r['class'], rows), 'pins': rows}


def main(out, *runs):
    res = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'runs': {}}
    for r in runs:
        lab, d, *dp = r.split(':')
        res['runs'][lab] = {'trial_dir': d, 'dump': dp[0] if dp else f'{d}/route/stage2/dump-6.json', **census(d, dp[0] if dp else None)}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: {kk: v[kk] for kk in ('unsited_pins', 'unsited_signal_pins', 'legal_signal', 'legal_0p45_only_signal', 'excluded')}
                      for k, v in res['runs'].items()}))


if __name__ == '__main__':
    main(*sys.argv[1:])
