#!/usr/bin/env python3
"""FA5 lock: every locked part on a synced board equals its lock row (position and angle), except the listed rows of
design/grid/lock-exceptions.json at exactly their listed value; the lock file is byte-equal before and after.

  fa5_lock.py EXTRACT.json OUT.json      EXTRACT from extract.py (KiCad board frame, panel + (100, 50))
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.geometry.panel_frame import to_kicad  # noqa: E402
from scripts.pcbgen import lock_exceptions  # noqa: E402
from scripts.pcbgen.definition import load_definition, load_lock, selected_hardware  # noqa: E402

LOCK = ROOT / 'design/grid/placements.lock.json'
TOL = 0.0005


def main(extract_path, out_path):
    before = hashlib.sha256(LOCK.read_bytes()).hexdigest()
    lock = load_lock(LOCK)
    raw = {p['uid']: p for p in json.loads(LOCK.read_text())['placements']}
    ex = json.loads(Path(extract_path).read_text())
    report = {}
    for path, board in sorted(ex.items()):
        bid = Path(path).stem
        d = load_definition(ROOT / 'design/boards' / f'{bid}.json')
        rows = selected_hardware(d, lock)
        listed = {(e['ref'], e['field']): e for e in lock_exceptions.for_board(bid, lock)}
        diffs, excepted = [], []
        for p in rows:
            fp = board['footprints'].get(p['ref'])
            if fp is None:
                diffs.append([p['ref'], 'missing'])
                continue
            want = to_kicad(p['x_mm'], p['y_mm'])
            if abs(fp['xy'][0] - want[0]) > TOL or abs(fp['xy'][1] - want[1]) > TOL:
                diffs.append([p['ref'], 'xy', fp['xy'], list(want)])
            ang = round(fp['angle'] % 360, 6)
            lock_ang = raw[p['uid']]['rot_deg'] % 360
            if abs(ang - p['rot_deg'] % 360) > 1e-6:
                diffs.append([p['ref'], 'angle', ang, p['rot_deg']])
            elif abs(ang - lock_ang) > 1e-6:
                e = listed.get((p['ref'], 'rot_deg'))
                if e is None or e['value'] % 360 != ang:
                    diffs.append([p['ref'], 'angle vs lock, not listed', ang, lock_ang])
                else:
                    excepted.append({'ref': p['ref'], 'lock': lock_ang, 'board': ang, 'decision': e['decision']})
        report[bid] = {'locked_parts': len(rows), 'differences': diffs, 'listed_exceptions_met': excepted,
                       'FA5': not diffs}
    after = hashlib.sha256(LOCK.read_bytes()).hexdigest()
    out = {'lock_sha256_before': before, 'lock_sha256_after': after, 'lock_byte_equal': before == after,
           'boards': report}
    Path(out_path).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    for b, r in report.items():
        print(b, r['locked_parts'], 'FA5', r['FA5'], len(r['differences']), r['listed_exceptions_met'])
    print('lock byte-equal', before == after, before[:8])
    return 0 if all(r['FA5'] for r in report.values()) and before == after else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
