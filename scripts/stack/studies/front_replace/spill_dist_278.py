"""DS-278 post-process of the DS-277 result (no new placement run): every same-face spill of the best round, measured
from its pad to the nearest pad of its owner on a shared net, in plan (either face), on the applied candidate's oracle
extract (after.json).

Owner, the first rule that finds one:
  1. a bypass part: its IC (io-partition decouples_ref), on a shared non-ground net;
  2. an IC of the part's function (Block) that shares a signal net with it;
  3. another part of its function that shares a signal net with it;
  4. an IC of its function that shares a supply net with it.
Classes per board and face: near (10 mm or less) and stray (over 10 mm); median and maximum of each; every stray named.
Host python. Usage: spill_dist_278.py RUN_DIR OUT.json"""
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

F = C.F
NEAR_MM = 10.0
PASS3 = ('Pass 3 takes the legal pose nearest the part\'s Revision 4 target, not the first free pose it finds: candidates '
         'are generated in rings of 6, 12, 24, 48, 96 and 200 mm around the target and sorted by distance; among the legal '
         'poses up to 2.0 mm farther than the nearest legal one, the lowest distance + 2.0 x (1 - contact share) wins. '
         'The target is the owner\'s pad for bypass parts (IC rail pad) and inverting-node parts (amplifier pin), the jack '
         'pin for jack-wired parts, the centroid of the pads already placed on shared signal nets for net-sharing parts, '
         'and the centroid of the function\'s ICs for the rest. So the chosen pose is the nearest free pose to that target '
         'within a 2.0 mm contact allowance; for net-sharing parts the target is a pad centroid, not a single owner pad.')


def owner(r, fps, func, io, ics_of):
    pads = {p['num']: p for p in fps[r]['pads']}
    mine = [(p['net'], tuple(p['wxy'])) for p in pads.values() if p['net']]

    def best(cands, ok):
        b = None
        for q in cands:
            for p2 in fps[q]['pads']:
                for net, xy in mine:
                    if p2['net'] == net and ok(net):
                        d = ((xy[0] - p2['wxy'][0]) ** 2 + (xy[1] - p2['wxy'][1]) ** 2) ** 0.5
                        if b is None or (round(d, 6), q, net) < (round(b[0], 6), b[1], b[2]):
                            b = (d, q, net)
        return b
    u = (io.get(r) or {}).get('decouples_ref')
    if u in fps and not r.startswith('U'):
        b = best([u], lambda n: n not in F.GROUND)
        if b:
            return b + ('1 bypass IC',)
    ics = [q for q in ics_of.get(func[r], []) if q != r]
    for rule, cands, ok in (('2 IC of the function, signal net', ics, F.sig),
                            ('3 part of the function, signal net', sorted(q for q in fps if q != r and func.get(q) == func[r]), F.sig),
                            ('4 IC of the function, supply net', ics, lambda n: n in F.RAILS)):
        b = best(cands, ok)
        if b:
            return b + (rule,)
    return None


def main(run, out):
    run = Path(run)
    io = F.load_io()
    res = {'decision': 'DS-278', 'source_run': 'DS-277 best rounds', 'rule': __doc__.split('Host python')[0].strip(),
           'third_pass': PASS3, 'status': 'post-process of an unvalidated draft; no placement run', 'boards': {}}
    for b in C.BOARDS:
        best = C.jload(run / b / 'best.json')['best_dir']
        pl = C.jload(run / b / best / 'place' / 'placement.json')
        plan = C.jload(run / b / best / 'plan.json')
        func = {r: v[0] for r, v in plan['part_function'].items()}
        fps = {f['ref']: f for f in C.jload(run / b / 'after.json')['footprints'] if f['ref']}
        ics_of = {}
        for r in sorted(func):
            if r.startswith('U'):
                ics_of.setdefault(func[r], []).append(r)
        rows = []
        for s in pl['spills']:
            o = owner(s['ref'], fps, func, io, ics_of)
            rows.append({'ref': s['ref'], 'function': s['function'], 'face': s['face'], 'pass': s['pass'], 'in': s['in'],
                         'owner': o[1] if o else None, 'owner_rule': o[3] if o else 'none found', 'net': o[2] if o else None,
                         'owner_face': (('rear' if fps[o[1]]['back'] else 'front') if o else None),
                         'distance_mm': round(o[0], 3) if o else None,
                         'class': None if not o else ('near' if o[0] <= NEAR_MM + 1e-9 else 'stray')})
        faces = {}
        for nm in ('rear', 'front'):
            fr = [x for x in rows if x['face'] == nm]
            cls = {}
            for c in ('near', 'stray'):
                d = sorted(x['distance_mm'] for x in fr if x['class'] == c)
                cls[c] = {'count': len(d), 'median_mm': round(statistics.median(d), 3) if d else None, 'max_mm': d[-1] if d else None}
            cls['stray']['named'] = [f"{x['ref']} ({x['function']}, {x['distance_mm']} mm to {x['owner']} on {x['net']})"
                                     for x in sorted(fr, key=lambda x: x['ref']) if x['class'] == 'stray']
            cls['no_owner'] = [x['ref'] for x in fr if x['class'] is None]
            faces[nm] = dict(spills=len(fr), **cls)
        res['boards'][b] = {'best_round': best, 'spills': len(rows), 'faces': faces, 'rows': sorted(rows, key=lambda x: x['ref'])}
        print(b, best, {nm: (v['spills'], v['near']['count'], v['near']['median_mm'], v['near']['max_mm'], v['stray']['count'],
                             v['stray']['median_mm'], v['stray']['max_mm'], len(v['no_owner'])) for nm, v in faces.items()})
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
