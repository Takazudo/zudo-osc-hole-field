#!/usr/bin/env python3
"""DS-377 (1): re-site K UNSELECTED-BULK-1 and -3 to the nearest free K site; they are not cut.

  python3 scripts/partition/k_bulk_resite.py           write the new rects into design/partition/partition-input.json
                                                       boards.K (reserves and board_bulk_reserve) and the receipt
  python3 scripts/partition/k_bulk_resite.py --check   exit 1 when the stored rects or the receipt differ

A site keeps the reservation's width, height, net, nominal value, maximum height and side. It is free when the
rectangle lies inside the K outline (so clear of the cut-out) and overlaps none of: the K connector, tail and slot of
a placed link in design/stack/geometry/links/link-gate.json grown by 0.3 mm; a support collar (hole centre +- 1.6 mm);
another K reserve on its side; any courtyard on its side of the synced K board (through-hole parts count on both
sides; a part without a courtyard counts by its pad box); and the gating terms of scripts/checks/partition35_mechanical.py
for a bulk reservation, each grown by its 0.25 mm gap: a K panel-hardware pad and a K load power pad. Under
fh12_flat_link (design/partition/link-family.json) the K service apertures serve the retained GH headers and are
report-only (DS-378 (2)): the receipt lists the apertures a new site meets, and they are no obstacle. The original site is the search start: centres on a
0.1 mm grid in rings of increasing distance, ties broken by (y, x); the first free site wins. Within 10 mm of the old
centre is the limit; a farther site is reported with its distance. Reserves are searched in order, each later one
avoiding the earlier new sites. The receipt is design/partition/k-bulk-resite.json.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
import kicad_extract  # noqa: E402

INPUT = ROOT / 'design/partition/partition-input.json'
GATE = ROOT / 'design/stack/geometry/links/link-gate.json'
BOARD = ROOT / 'boards/osc-core/osc-core.kicad_pcb'
LOCK = ROOT / 'design/grid/placements.lock.json'
RECEIPT = ROOT / 'design/partition/k-bulk-resite.json'
RESITE = ('UNSELECTED-BULK-1', 'UNSELECTED-BULK-3')
MARGIN_MM = 0.3
COLLAR_HALF_MM = 1.6
STEP_MM = 0.1
LIMIT_MM = 10.0
FIELDS = ('K_connector', 'K_tail', 'slot')
MECH_GAP_MM = 0.25  # rect_collision gap of scripts/checks/partition35_mechanical.py for bulk reservations
PORTS = ROOT / 'design/partition/connector-packing-candidate.json'
IO = ROOT / 'design/reports/io-partition.json'
FAMILY = ROOT / 'design/partition/link-family.json'


def flat_link():
    return json.loads(FAMILY.read_text())['family'] == 'fh12_flat_link'


def aperture_boxes():
    return [{'by': 'service ' + h['header_id'], 'rect': grown(h['box_mm'], MECH_GAP_MM)}
            for h in json.loads(PORTS.read_text())['K_service_apertures']]


def overlaps(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def point_in_poly(x, y, poly):
    hit = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def segments_cross_rect(rect, poly):
    """True when an outline edge passes through the open rectangle."""
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if x1 == x2 and rect[0] < x1 < rect[2] and max(min(y1, y2), rect[1]) < min(max(y1, y2), rect[3]):
            return True
        if y1 == y2 and rect[1] < y1 < rect[3] and max(min(x1, x2), rect[0]) < min(max(x1, x2), rect[2]):
            return True
    return False


def inside_outline(rect, poly):
    corners = [(rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3]), (rect[0], rect[3])]
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    shrink = [(x + (cx - x) * 1e-6, y + (cy - y) * 1e-6) for x, y in corners]
    return all(point_in_poly(x, y, poly) for x, y in shrink) and not segments_cross_rect(rect, poly)


def grown(r, m=MARGIN_MM):
    return [round(r[0] - m, 6), round(r[1] - m, 6), round(r[2] + m, 6), round(r[3] + m, 6)]


def courtyard_boxes(side):
    lock = json.loads(LOCK.read_text())
    t = lock['frame']['kicad_translation_mm']
    face = side[0]
    out = []
    for fp in kicad_extract.parse_board(BOARD, (t['x'], t['y'])):
        tht = any(p['type'] in ('thru_hole', 'np_thru_hole') for p in fp['pads'])
        if not tht and fp['side'] != face:
            continue
        box = fp['courtyard']
        if box is None:
            bxs = [p['bbox'] for p in fp['pads']]
            if not bxs:
                continue
            box = [min(b[0] for b in bxs), min(b[1] for b in bxs), max(b[2] for b in bxs), max(b[3] for b in bxs)]
        out.append({'by': fp['ref'], 'rect': box})
    return out


def obstacles(board, gate, side, own_ids, doc):
    obs = []
    for link in sorted(gate['links'], key=lambda l: l['id']):
        if not link.get('placed'):
            continue
        for field in FIELDS:
            r = (link.get('geometry') or {}).get(field)
            if r:
                obs.append({'by': f"{link['id']}:{field}", 'rect': grown(r)})
    for i, (x, y) in enumerate(board['supports_mm'], 1):
        obs.append({'by': f'COLLAR-K-SUP-{i}', 'rect': [x - COLLAR_HALF_MM, y - COLLAR_HALF_MM, x + COLLAR_HALF_MM, y + COLLAR_HALF_MM]})
    for r in board['reserves']:
        if r['id'] in own_ids or side not in r['sides']:
            continue
        obs.append({'by': 'zone ' + r['id'], 'rect': list(r['rect'])})
    obs += courtyard_boxes(side)
    obs += mechanical_boxes(doc)
    return obs


def search(rect, outline, obs):
    w, h = rect[2] - rect[0], rect[3] - rect[1]
    cx0, cy0 = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    n = 0
    while True:
        ring = []
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                if max(abs(i), abs(j)) != n:
                    continue
                ring.append((math.hypot(i, j) * STEP_MM, round(cy0 + j * STEP_MM, 6), round(cx0 + i * STEP_MM, 6)))
        # A square ring holds every point closer than n * STEP; points of later rings may still be closer than the
        # farthest corner of this one, so keep scanning until the ring's inner radius passes the best distance.
        best = None
        for d, cy, cx in sorted(ring):
            cand = [round(cx - w / 2, 6), round(cy - h / 2, 6), round(cx + w / 2, 6), round(cy + h / 2, 6)]
            if inside_outline(cand, outline) and not any(overlaps(cand, o['rect']) for o in obs):
                best = (d, cy, cx, cand)
                break
        if best is not None:
            m = n
            while (m + 1) * STEP_MM <= best[0]:
                m += 1
                for i in range(-m, m + 1):
                    for j in range(-m, m + 1):
                        if max(abs(i), abs(j)) != m:
                            continue
                        d = math.hypot(i, j) * STEP_MM
                        cy, cx = round(cy0 + j * STEP_MM, 6), round(cx0 + i * STEP_MM, 6)
                        if (d, cy, cx) >= best[:3]:
                            continue
                        cand = [round(cx - w / 2, 6), round(cy - h / 2, 6), round(cx + w / 2, 6), round(cy + h / 2, 6)]
                        if inside_outline(cand, outline) and not any(overlaps(cand, o['rect']) for o in obs):
                            best = (d, cy, cx, cand)
            return best
        n += 1
        if n * STEP_MM > 300:
            return None


def mechanical_boxes(doc):
    """The K terms partition35_mechanical gates a bulk reservation against (DS-377 (1)); the service apertures only
    when the family is not fh12_flat_link (DS-378 (2))."""
    sys.path.insert(0, str(ROOT))
    from scripts.checks.connector_packing35 import board_for, pads
    out = [] if flat_link() else aperture_boxes()
    lock = {p['uid']: p for p in json.loads(LOCK.read_text())['placements']}
    for p in json.loads(IO.read_text())['physical_packages']:
        if board_for(p) == 'K' and p['panel_uid']:
            for ref, q in pads(p, lock):
                out.append({'by': 'hardware pad ' + ref, 'rect': grown(q, MECH_GAP_MM)})
    d = doc['load_distribution']
    for destination, branch in sorted(d['branches'].items()):
        for index, x in enumerate(branch['x_mm'][:len(d['net_order'])]):
            y = branch['core_pad_y_mm'][index]
            out.append({'by': f'load pad {destination}:{index}', 'rect': grown([x - 2.5, y - 2.5, x + 2.5, y + 2.5], MECH_GAP_MM)})
    return out


def compute(doc, gate):
    board = doc['boards']['K']
    flat = flat_link()
    receipt = {'decision': 'DS-377 (1); DS-378 (2) service apertures report-only under fh12_flat_link',
               'service_apertures': 'report-only (fh12_flat_link)' if flat else 'gating',
               'board': str(BOARD.relative_to(ROOT)),
               # the courtyards it reads, not the file: re-syncing K moves its keep-outs and changes the file bytes
               'board_courtyards_sha256': hashlib.sha256(json.dumps(courtyard_boxes('B.Cu'), sort_keys=True).encode()).hexdigest(),
               'link_gate_sha256': hashlib.sha256(GATE.read_bytes()).hexdigest(),
               'grid_mm': STEP_MM, 'margin_mm': MARGIN_MM, 'limit_mm': LIMIT_MM, 'sites': [], 'stop': []}
    placed = {}
    reserves = {r['id']: r for r in board['reserves']}
    for rid in RESITE:
        old = reserves[rid]
        start = old.get('resited_from', old['rect'])
        view = json.loads(json.dumps(board))
        for r in view['reserves']:
            if r['id'] in placed:
                r['rect'] = placed[r['id']]
        obs = obstacles(view, gate, old['sides'][0], {rid}, doc)
        found = search(start, board['outline'], obs)
        if found is None:
            receipt['stop'].append(rid)
            continue
        d, cy, cx, rect = found
        placed[rid] = rect
        receipt['sites'].append({'id': rid, 'from_rect': start, 'to_rect': rect, 'distance_mm': round(d, 6),
                                 'within_limit': d <= LIMIT_MM, 'area_mm2': round((rect[2] - rect[0]) * (rect[3] - rect[1]), 6),
                                 'obstacles_checked': len(obs),
                                 'service_apertures_met_report_only': sorted(a['by'] for a in aperture_boxes()
                                                                            if overlaps(rect, a['rect'])) if flat else []})
    return placed, receipt


def apply(doc, placed):
    board = doc['boards']['K']
    for i, r in enumerate(board['reserves']):
        if r['id'] in placed:
            r.setdefault('resited_from', list(r['rect']))
            r['rect'] = placed[r['id']]
    named = [r for r in board['reserves'] if r['id'].startswith('UNSELECTED-BULK-')]
    for r, slot in zip(sorted(named, key=lambda r: r['id']), board['board_bulk_reserve']):
        slot['rect'] = list(r['rect'])
    return doc


def main(argv):
    raw = INPUT.read_text()
    doc = json.loads(raw)
    placed, receipt = compute(doc, json.loads(GATE.read_text()))
    new = json.dumps(apply(json.loads(raw), placed), indent=2) + '\n'
    rec = json.dumps(receipt, indent=1, sort_keys=True) + '\n'
    if argv == ['--check']:
        ok = new == raw and RECEIPT.exists() and RECEIPT.read_text() == rec
        print('k bulk re-site current' if ok else 'k bulk re-site STALE')
        return 0 if ok else 1
    if receipt['stop']:
        print('STOP: no free K site for', receipt['stop'])
        RECEIPT.write_text(rec)
        return 1
    INPUT.write_text(new)
    RECEIPT.write_text(rec)
    for s in receipt['sites']:
        print(s['id'], s['from_rect'], '->', s['to_rect'], s['distance_mm'], 'mm')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
