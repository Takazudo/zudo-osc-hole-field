"""DS-401 (1): the M2 rows the LM13700 key fix adds, on K, JL and JR at the base boards.

Usage: rows_ds401.py X_K.json X_JL.json X_JR.json OUT.json  (k_link_slots_prep/k_extract.py extracts of the base boards)
The canonical measure (front_evict/metrics_front.py) before and after DS-401 differs only in the LM13700 rows. Each new
row carries its base distance and face; a row over its cap on the base falls under DS-340 (inverting node: may reach
the base distance plus 1.0 mm). Scratch study; unvalidated draft."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import fe_common as F  # noqa: E402
import metrics_front as MF  # noqa: E402

DS340_GROWTH_MM = 1.0


def fps_of(path):
    ex = json.loads(Path(path).read_text())
    return [{'ref': f['ref'], 'back': f['side'] == 'B',
             'pads': [{'num': p['pad'], 'net': p['net'], 'wxy': p['xy']} for p in f['pads']]} for f in ex['footprints']]


def rows(fps, io, fixed):
    keep = MF.amp_key
    if not fixed:
        MF.amp_key = lambda mpn: next((a for a in MF.AMP_PINS if (mpn or '').startswith(a)), None)
    try:
        return MF.measure(fps, io)[1]
    finally:
        MF.amp_key = keep


def main(xk, xjl, xjr, out):
    io = F.load_io()
    res = {'decision': 'DS-401 (1)', 'rule': __doc__.split('Usage')[0].strip(), 'boards': {}}
    for name, path in (('K', xk), ('JL', xjl), ('JR', xjr)):
        fps = fps_of(path)
        old = {(r['amp'], r['pin'], r['part'], r['pad']) for r in rows(fps, io, False)}
        new = [r for r in rows(fps, io, True) if (r['amp'], r['pin'], r['part'], r['pad']) not in old]
        over = [dict(r, ds340_bound_mm=round(r['distance_mm'] + DS340_GROWTH_MM, 3)) for r in new if not r['met']]
        res['boards'][name] = {'new_rows': len(new), 'new_rows_over_cap_on_base': over,
                               'amps': sorted({r['amp'] for r in new}), 'rows': new}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print({k: (v['new_rows'], len(v['new_rows_over_cap_on_base'])) for k, v in res['boards'].items()})


if __name__ == '__main__':
    main(*sys.argv[1:5])
