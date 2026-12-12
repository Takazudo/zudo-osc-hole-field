"""DS-372: compare the full DS-76 fixing list (18 posts, four sleeves: fixing-sites.json fixings with active true)
with the target boards (retained-placement-sources.json targets; EL has none).

  bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1b/ds76_holes.py HOLES.json K=... JL=... JR=... P=...
  python3 scripts/stack/studies/fa_stage1b/ds76_compare.py HOLES.json

A post is a load-side power post (DS-43, DS-44) on LoadWireTerminal lands, so it is matched to the land of its net
on each board it joins (the target numbers each branch's lands in net order); a sleeve is matched to an MH_ mounting
hole. Per board: present (within 0.01 mm), displaced (its land at any distance, or the nearest MH_ hole within 20 mm,
with dx, dy) or absent. Target boards
are in KiCad coordinates; every target board carries the (100, 50) offset of the panel datum (K-SUP-1 at (15.5, 121)
reads (115.5, 171.0))."""
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent / 'records/ds76-comparison.json'
OFFSET = (100.0, 50.0)
NET = {'+12V': '+12V', '-12V': '-12V', '+5V': '+5V', 'AGND1': 'AGND', 'AGND2': 'AGND', 'AGND3': 'AGND'}
TOL, NEAR = 0.01, 20.0
ORDER = ('+12V', '-12V', '+5V', 'AGND1', 'AGND2', 'AGND3')
BASE = {'JL': 0, 'JR': 12, 'P': 24}


def classify(xy, cands):
    best = min(((math.hypot(c[0] - xy[0], c[1] - xy[1]), c) for c in cands), default=None)
    if best is None or (best[0] > NEAR and not best[1][2].startswith('TP99')):
        return {'state': 'absent'}
    d, c = best
    out = {'state': 'present' if d <= TOL else 'displaced', 'target_xy': [round(c[0], 4), round(c[1], 4)], 'target_ref': c[2]}
    if d > TOL:
        out.update({'dx_mm': round(c[0] - xy[0], 4), 'dy_mm': round(c[1] - xy[1], 4), 'distance_mm': round(d, 4)})
    return out


def build(holes_path):
    holes = json.loads(Path(holes_path).read_text())
    src = json.loads((ROOT / 'design/partition/retained-placement-sources.json').read_text())['boards']
    keys = {'osc-core': 'K', 'osc-jack-left': 'JL', 'osc-jack-right': 'JR', 'osc-control': 'P'}
    fix = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
    rows = []
    for f in fix['fixings']:
        if not f.get('active'):
            continue
        row = {'id': f['id'], 'kind': f['kind'], 'xy': f['xy'], 'boards': f['boards'], 'decision': f['decision'],
               'per_board': {}}
        for b in f['boards']:
            if b not in holes:
                row['per_board'][b] = {'state': 'no target board (retained-placement-sources.json has none)'}
                continue
            if f['kind'] == 'post':
                # the target numbers each branch's lands in net order: front TP9900(2i+1+base), K TP9900(2i+2+base)
                branch, net = f['id'].split('-', 2)[1:]
                i = BASE[branch] + 2 * ORDER.index(net) + (2 if b == 'K' else 1)
                cands = [(r['xy'][0] - OFFSET[0], r['xy'][1] - OFFSET[1], r['ref']) for r in holes[b]['power_lands']
                         if r['ref'] == 'TP99%04d' % i and r['nets'] == [NET[net]]]
            else:
                cands = [(h['xy'][0] - OFFSET[0], h['xy'][1] - OFFSET[1], h['ref']) for h in holes[b]['holes']
                         if h['ref'].startswith('MH_')]
            row['per_board'][b] = classify(f['xy'], cands)
        states = {v['state'] for v in row['per_board'].values()}
        row['verdict'] = 'absent' if 'absent' in states else 'displaced' if 'displaced' in states else \
            'present' if states == {'present'} else 'partly unchecked: ' + ', '.join(sorted(states))
        rows.append(row)
    posts_bad = [r['id'] for r in rows if r['kind'] == 'post' and r['verdict'] != 'present']
    return {'record': 'DS-372 DS-76 comparison: 18 posts and four sleeves against the target boards',
            'status': 'unvalidated drafts; nothing moved',
            'targets': {keys[k]: v['target'] for k, v in src.items()},
            'oracle': 'KiCad ' + sorted({v['kicad_version'] for v in holes.values()})[0] +
                      ' through scripts/kicad/run.sh (ds76_holes.py)',
            'holes_sha256': hashlib.sha256(Path(holes_path).read_bytes()).hexdigest(),
            'fixing_sites_sha256': hashlib.sha256((ROOT / 'design/stack/fixings/fixing-sites.json').read_bytes()).hexdigest(),
            'rule': 'post: its numbered LoadWireTerminal land on each joined board; sleeve: an MH_ hole; present within '
                    '%g mm; a sleeve is displaced when an MH_ hole is within %g mm' % (TOL, NEAR),
            'counts': {v: sum(r['verdict'] == v for r in rows) for v in ('present', 'displaced', 'absent')},
            'posts_absent_or_displaced': posts_bad,
            'sleeves_absent': [r['id'] for r in rows if r['kind'] != 'post' and r['verdict'] == 'absent'],
            'rows': rows}


if __name__ == '__main__':
    doc = build(sys.argv[1])
    OUT.write_text(json.dumps(doc, indent=1) + '\n')
    print(doc['counts'], doc['posts_absent_or_displaced'], doc['sleeves_absent'])
