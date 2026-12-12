"""JR pilot 5: the test of the exact clearance check (s2_exactclr.py). Host python.

Usage: s2_exactclr_test.py PRO STOP_DUMP STOP_PROP P4_DIR_6L P4_DIR_8L OUT.json SHAPES_6L.json SHAPES_8L.json
  The pad shapes (s2_padshapes.py) of each branch's board after class 5; parts never move, so they hold for pilot 4 too.
  1. The STOP case: the copper of pilot 5's first 6L class 9 proposal (STOP_PROP), in order, on the dump after class 8a
     (STOP_DUMP); the AGND track 56836089 beside U8402 pad 15 must be rejected. Every rejected row is listed.
  2. Pilot 4: every class 7, 8, 8a and 9 copper row of each branch (P4_DIR/prop-*.json, pilot 4's durable copies) against
     the dump of pilot 4's final board of that branch (P4_DIR/dump-final.json, grid_dump.py through the KiCad oracle);
     each row that would fail is listed with the item, the required and the exact clearance.
Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exactclr as E  # noqa: E402

STOP_TRACK = '56836089-015d-5cb3-ac3b-e8dc40ba177d'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(pro, stop_dump, stop_prop, p4_6l, p4_8l, out, sh6, sh8):
    clr = E.net_clearance_nm(pro)
    E.load_shapes(sh6)
    d = json.loads(Path(stop_dump).read_text())
    rows = json.loads(Path(stop_prop).read_text())['copper']
    bad = E.check_rows(d, clr, rows)
    stop = {'dump': stop_dump, 'dump_sha256': sha(stop_dump), 'proposal': stop_prop, 'proposal_sha256': sha(stop_prop), 'rows': len(rows),
            'rejected_rows': len(bad), 'stop_track_rejected': any(b['uuid'] == STOP_TRACK for b in bad), 'rejected': bad}
    p4 = {}
    for b, dr, sh in (('6l', p4_6l, sh6), ('8l', p4_8l, sh8)):
        E.load_shapes(sh)
        E._CORE.clear()
        E._PADG.clear()
        fd = Path(dr) / 'dump-final.json'
        dump = json.loads(fd.read_text())
        chk = E.Checker(dump, clr)
        res = {'final_dump_sha256': sha(fd), 'classes': {}}
        for n in ('7-link', '8-dist', '8a-m12', '9-rest'):
            p = Path(dr) / f'prop-{n}.json'
            if not p.exists():
                continue
            rr = json.loads(p.read_text())['copper']
            fails = []
            for r in rr:
                f = chk.failures([r])
                if f:
                    fails.append({'uuid': r['uuid'], 'net': r['net'], 'kind': r['kind'], 'failures': f[:4]})
            res['classes'][n] = {'proposal_sha256': sha(p), 'rows': len(rr), 'would_fail': len(fails), 'rows_that_would_fail': fails}
        p4[b] = res
    o = {'test': __doc__.split('\n\n')[1].split('Unvalidated')[0].strip(), 'max_arc_error_mm': E.MAX_ARC_ERROR_NM / 1e6,
         'stop_case': stop, 'pilot4': p4, 'pads_on_polygon_fallback': dict(sorted(E.FALLBACK.items())),
         'pass': stop['stop_track_rejected'] and all(c['would_fail'] == 0 for x in p4.values() for c in x['classes'].values())}
    Path(out).write_text(json.dumps(o, indent=1) + '\n')
    print(json.dumps({'stop_track_rejected': stop['stop_track_rejected'], 'stop_rejected_rows': len(bad),
                      'pilot4': {b: {n: c['would_fail'] for n, c in x['classes'].items()} for b, x in p4.items()}, 'pass': o['pass']}))


if __name__ == '__main__':
    main(*sys.argv[1:9])
