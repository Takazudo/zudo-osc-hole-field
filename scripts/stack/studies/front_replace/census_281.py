"""DS-281 census, no placement run: on one extract of JL or JR (today's board or a candidate), every movable part over
10 mm from its owner pad and not within 10 mm of a jack pin on a signal net of its own (the DS-280 step 3 census).
Owners are the same parts and nets as in DS-280 for every board (result-ds278.json rows; others by spill_dist_278.py's
rules on the DS-277 candidate), so today's board and the candidate are measured against the same owners. Distances are
pad to owner pad on the owner net, in plan, on the given extract.
The census is split three ways: ICs; other parts whose owner net has more than four pads on the board; all other
parts. Each class gives its count, median and maximum distance, in total and by face.
With OWNERS 'own', every owner is chosen instead by the same rules (spill_dist_278.py) on the given extract itself, so
neither placement is measured against owners picked on the other.
Host python. Usage: census_281.py BOARD EXTRACT.json RUN277_DIR DS278.json LABEL OUT.json [fixed|own]"""
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import spill_dist_278 as SD  # noqa: E402

F = C.F
NEAR_MM = 10.0
FANOUT_PADS = 4
CLASSES = ('ic', 'net_over_4_pads', 'other')


def stats(xs):
    ds = sorted(x['distance_mm'] for x in xs)
    return {'count': len(ds), 'median_mm': round(statistics.median(ds), 3) if ds else None, 'max_mm': ds[-1] if ds else None}


def main(board, extract, run277, ds278_p, label, out, owners='fixed'):
    W = Path(run277) / board
    best = C.jload(W / 'best.json')['best_dir']
    plan = C.jload(W / best / 'plan.json')
    func = {r: v[0] for r, v in plan['part_function'].items()}
    after = {f['ref']: f for f in C.jload(W / 'after.json')['footprints'] if f['ref']}
    io = F.load_io()
    ics_of = {}
    for r in sorted(func):
        if r.startswith('U'):
            ics_of.setdefault(func[r], []).append(r)
    own = {x['ref']: (x['owner'], x['net']) for x in C.jload(ds278_p)['boards'][board]['rows'] if x['owner']}
    fps = {f['ref']: f for f in C.jload(extract)['footprints'] if f['ref']}
    if owners == 'own':
        own, after = {}, fps
    net_pads = {}
    for f in fps.values():
        for p in f['pads']:
            if p['net']:
                net_pads[p['net']] = net_pads.get(p['net'], 0) + 1
    jack = {}
    for f in fps.values():
        if C.pkg(f).startswith('Jack_'):
            for p in f['pads']:
                if p['net'] and F.sig(p['net']):
                    jack.setdefault(p['net'], []).append(p['wxy'])
    rows = []
    for r in sorted(fps):
        f = fps[r]
        if not C.movable(f) or r not in func:
            continue
        if r not in own:
            o = SD.owner(r, after, func, io, ics_of)
            own[r] = (o[1], o[2]) if o else (None, None)
        o, net = own[r]
        if not o:
            continue
        d = min((math.dist(p['wxy'], q['wxy']) for p in f['pads'] if p['net'] == net for q in fps[o]['pads'] if q['net'] == net),
                default=None)
        if d is None or d <= NEAR_MM + 1e-9:
            continue
        j = min((math.dist(p['wxy'], q) for p in f['pads'] if p['net'] for q in jack.get(p['net'], [])), default=None)
        if j is not None and j <= NEAR_MM + 1e-9:
            continue
        cls = 'ic' if r.startswith('U') else ('net_over_4_pads' if net_pads.get(net, 0) > FANOUT_PADS else 'other')
        rows.append({'ref': r, 'class': cls, 'function': func[r], 'face': 'rear' if f['back'] else 'front', 'owner': o, 'net': net,
                     'net_pads': net_pads.get(net, 0), 'distance_mm': round(d, 3)})
    split = {}
    for c in CLASSES:
        xs = [x for x in rows if x['class'] == c]
        split[c] = dict(stats(xs), by_face={fc: stats([x for x in xs if x['face'] == fc]) for fc in ('rear', 'front')})
    res = {'board': board, 'decision': 'DS-281', 'label': label, 'owners': owners, 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'measurement of a placement; no placement run', 'total': dict(stats(rows),
           by_face={fc: stats([x for x in rows if x['face'] == fc]) for fc in ('rear', 'front')}), 'split': split, 'parts': rows}
    C.write(out, res)
    print(board, label, owners, 'census', len(rows), {c: split[c]['count'] for c in CLASSES})


if __name__ == '__main__':
    main(*sys.argv[1:8])
