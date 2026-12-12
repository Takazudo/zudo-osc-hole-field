#!/usr/bin/env python3
"""DS-376 (1): cut the K definition reserves back around the K-side link fields and the support collars.

  python3 scripts/partition/k_reserve_cuts.py           write the `cuts` of the four reserves into
                                                        design/partition/partition-input.json boards.K
  python3 scripts/partition/k_reserve_cuts.py --check   exit 1 when the stored cuts differ

A cut is the K-side connector, tail or slot rectangle of a placed link in design/stack/geometry/links/link-gate.json,
or a support collar (hole centre +- 1.6 mm, as partition35 writes COLLAR-*), each grown by 0.3 mm. A reserve keeps
its `rect`; partition35 writes the reserve minus its cuts as keep-out pieces. A reserve whose cuts would remove more
than half its area is not cut: it is listed under `stop` in the receipt and keeps no `cuts` field (DS-376 STOP).
The receipt is design/partition/k-reserve-cuts.json (area per reserve, links and collars cut, stops). A reserve that
no cut overlaps (UNSELECTED-BULK-1 and -3 after their DS-377 re-site, scripts/partition/k_bulk_resite.py) is clear.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.checks.partition35 import subtract_rect  # noqa: E402

INPUT = ROOT / 'design/partition/partition-input.json'
GATE = ROOT / 'design/stack/geometry/links/link-gate.json'
RECEIPT = ROOT / 'design/partition/k-reserve-cuts.json'
RESERVES = ('future-rail-and-octave-protection', 'UNSELECTED-BULK-1', 'UNSELECTED-BULK-2', 'UNSELECTED-BULK-3')
MARGIN_MM = 0.3
COLLAR_HALF_MM = 1.6
FIELDS = ('K_connector', 'K_tail', 'slot')


def area(rects):
    return sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)


def overlaps(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def grown(r, m=MARGIN_MM):
    return [round(r[0] - m, 6), round(r[1] - m, 6), round(r[2] + m, 6), round(r[3] + m, 6)]


def candidates(board, gate):
    out = []
    for link in sorted(gate['links'], key=lambda l: l['id']):
        if not link.get('placed'):
            continue
        for field in FIELDS:
            r = (link.get('geometry') or {}).get(field)
            if r:
                out.append({'by': f"{link['id']}:{field}", 'rect': grown(r)})
    for i, (x, y) in enumerate(board['supports_mm'], 1):
        out.append({'by': f'COLLAR-K-SUP-{i}',
                    'rect': grown([x - COLLAR_HALF_MM, y - COLLAR_HALF_MM, x + COLLAR_HALF_MM, y + COLLAR_HALF_MM])})
    return out


def compute(doc, gate):
    board = doc['boards']['K']
    cands = candidates(board, gate)
    reserves, receipt = {}, {'decision': 'DS-376 (1)', 'margin_mm': MARGIN_MM, 'reserves': [], 'stop': []}
    for r in board['reserves']:
        if r['id'] not in RESERVES:
            continue
        rect = tuple(r['rect'])
        cuts = [c for c in cands if overlaps(rect, c['rect'])]
        pieces = [rect]
        for c in cuts:
            pieces = [p for q in pieces for p in subtract_rect(q, tuple(c['rect']))]
        a0, a1 = area([rect]), area(pieces)
        row = {'id': r['id'], 'rect': list(rect), 'area_mm2': round(a0, 6), 'remaining_mm2': round(a1, 6),
               'lost_mm2': round(a0 - a1, 6), 'lost_fraction': round((a0 - a1) / a0, 6),
               'links': sorted({c['by'].split(':')[0] for c in cuts if not c['by'].startswith('COLLAR-')}),
               'collars': sorted(c['by'] for c in cuts if c['by'].startswith('COLLAR-')), 'pieces': len(pieces)}
        if (a0 - a1) > a0 / 2:
            row['status'] = 'STOP: more than half the area would be lost (DS-376); not cut'
            receipt['stop'].append(r['id'])
        elif not cuts:
            row['status'] = 'clear: no link field or collar overlaps it'
        else:
            row['status'] = 'cut'
            reserves[r['id']] = [{'by': c['by'], 'rect': c['rect']} for c in cuts]
        receipt['reserves'].append(row)
    return reserves, receipt


def apply(doc, reserves):
    for r in doc['boards']['K']['reserves']:
        if r['id'] in RESERVES:
            r.pop('cuts', None)
            if r['id'] in reserves:
                r['cuts'] = reserves[r['id']]
    return doc


def main(argv):
    raw = INPUT.read_text()
    doc = json.loads(raw)
    reserves, receipt = compute(doc, json.loads(GATE.read_text()))
    new = json.dumps(apply(json.loads(raw), reserves), indent=2) + '\n'
    rec = json.dumps(receipt, indent=1, sort_keys=True) + '\n'
    if argv == ['--check']:
        ok = new == raw and RECEIPT.exists() and RECEIPT.read_text() == rec
        print('k reserve cuts current' if ok else 'k reserve cuts STALE')
        return 0 if ok else 1
    INPUT.write_text(new)
    RECEIPT.write_text(rec)
    for row in receipt['reserves']:
        print(row['id'], row['status'], row['lost_mm2'], row['lost_fraction'], len(row['links']), 'links')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
