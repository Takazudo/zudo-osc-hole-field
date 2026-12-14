#!/usr/bin/env python3
"""Addendum 11 T3 gates G2 and G6 (DS-345): the K definition's slots against its keep-outs, and K area per face.

Inputs: design/boards/osc-core.json (outline, holes, keep-outs, the slots field written by scripts/checks/partition35.py),
design/stack/geometry/links/link-gate.json (K-side connector boxes), and an oracle extract of the tracked K board
(scripts/stack/studies/k_link_slots_prep/k_extract.py through scripts/kicad/run.sh, KiCad 10.0.6) for courtyards and
through-hole pads. Areas are counted on a 0.05 mm raster (cell centres), the method stated beside each figure.

- G2: every keep-out a slot meets is a listed exception of that slot; the keep-out area each slot removes.
- G6: K area lost to the slots and the notch, and the free area per face (outline less courtyards, through-hole pads,
  definition keep-outs, holes with their collars, slots and, on B.Cu, the K-side link connector boxes), beside the
  k_capacity_s3 figures (scripts/stack/studies/k_capacity_s3/records/census.json, slots as now).

    bash scripts/kicad/run.sh python3 scripts/stack/studies/k_link_slots_prep/k_extract.py \\
        boards/osc-core/osc-core.kicad_pcb .circuit-cache/a11-t3/k-extract.json
    python3 scripts/stack/studies/a11_t3_5b/k_area.py
Unvalidated draft; courtyard level; nothing adopted; #318 HOLD.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.geometry import segments_polyline, slot_segments  # noqa: E402

DEF = ROOT / 'design/boards/osc-core.json'
GATE = ROOT / 'design/stack/geometry/links/link-gate.json'
EXTRACT = ROOT / '.circuit-cache/a11-t3/k-extract.json'
BOARD = ROOT / 'boards/osc-core/osc-core.kicad_pcb'
S3 = ROOT / 'scripts/stack/studies/k_capacity_s3/records/census.json'
OUT = HERE / 'records/k-area.json'
STEP = 0.05


class Raster:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = x0, y0
        self.nx, self.ny = int(np.ceil((x1 - x0) / STEP)), int(np.ceil((y1 - y0) / STEP))
        self.xs = x0 + (np.arange(self.nx) + 0.5) * STEP
        self.ys = y0 + (np.arange(self.ny) + 0.5) * STEP

    def polygon(self, pts):
        """Even-odd fill of a closed polygon at the cell centres."""
        m = np.zeros((self.ny, self.nx), bool)
        p = np.asarray(pts, float)
        q = np.roll(p, -1, axis=0)
        ylo, yhi = max(0, int((p[:, 1].min() - self.y0) / STEP) - 1), min(self.ny, int((p[:, 1].max() - self.y0) / STEP) + 2)
        for j in range(ylo, yhi):
            y = self.ys[j]
            c = (p[:, 1] <= y) != (q[:, 1] <= y)
            if not c.any():
                continue
            xc = np.sort(p[c, 0] + (y - p[c, 1]) * (q[c, 0] - p[c, 0]) / (q[c, 1] - p[c, 1]))
            for a, b in zip(xc[0::2], xc[1::2]):
                i0, i1 = np.searchsorted(self.xs, a), np.searchsorted(self.xs, b)
                m[j, i0:i1] = ~m[j, i0:i1]
        return m

    def rect(self, r):
        m = np.zeros((self.ny, self.nx), bool)
        i0, i1 = np.searchsorted(self.xs, r[0]), np.searchsorted(self.xs, r[2])
        j0, j1 = np.searchsorted(self.ys, r[1]), np.searchsorted(self.ys, r[3])
        m[j0:j1, i0:i1] = True
        return m

    def disk(self, c, rad):
        X, Y = np.meshgrid(self.xs, self.ys)
        return (X - c[0]) ** 2 + (Y - c[1]) ** 2 <= rad * rad

    def area(self, m):
        return round(float(m.sum()) * STEP * STEP, 1)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    d = json.loads(DEF.read_text())
    ex = json.loads(EXTRACT.read_text())
    if ex['board'].split('/')[-1] != BOARD.name:
        raise SystemExit('extract is not of %s' % BOARD)
    gate = json.loads(GATE.read_text())
    slots = d['slots']
    r, form = slots['end_radius_mm'], slots.get('form', 'full_round')
    xs = [p[0] for p in d['outline']]
    ys = [p[1] for p in d['outline']]
    R = Raster(min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
    board = R.polygon(d['outline'])
    slot_masks = {}
    for it in slots['items']:
        if it['kind'] == 'slot':
            m = R.polygon(segments_polyline(slot_segments(it, r, form), 32))
        else:
            a, b = it['start'], it['end']
            w = it['width_mm'] / 2
            x0, x1 = min(a[0], b[0]) - w, max(a[0], b[0]) + w
            y0, y1 = min(a[1], b[1]), max(a[1], b[1])
            m = R.polygon(segments_polyline(slot_segments(dict(it, kind='slot'), r, form), 32))
            m |= R.rect([min(xs), y0, (x0 + x1) / 2, y1])
        slot_masks[it['id']] = m & board
    slot_union = np.zeros_like(board)
    for m in slot_masks.values():
        slot_union |= m
    # G2
    g2 = []
    for it in slots['items']:
        listed = it.get('keepout_exceptions', [])
        for k in d['keepouts']:
            km = R.polygon(k['polygon'])
            a = R.area(km & slot_masks[it['id']])
            if a > 0 and k['id'] not in listed:
                raise SystemExit('STOP: slot %s cuts keep-out %s, not a listed exception' % (it['id'], k['id']))
            if k['id'] in listed:
                g2.append({'slot': it['id'], 'keepout': k['id'], 'area_mm2': a})
    # G6
    faces = {}
    hole_mask = np.zeros_like(board)
    for h in d['mounting_holes']:
        hole_mask |= R.disk(h['center'], h['diameter_mm'] / 2)
    for face in ('F.Cu', 'B.Cu'):
        crt = np.zeros_like(board)
        for fp in ex['footprints']:
            for poly in fp['courtyard'].get(face[0], []):
                crt |= R.polygon(poly['outer'])
        tht = np.zeros_like(board)
        for fp in ex['footprints']:
            for pd in fp['pads']:
                if pd['poly'] and pd.get('drill_mm'):
                    for poly in pd['poly']:
                        tht |= R.polygon(poly['outer'])
        ko = np.zeros_like(board)
        for k in d['keepouts']:
            if face in k['layers']:
                ko |= R.polygon(k['polygon'])
        conn = np.zeros_like(board)
        if face == 'B.Cu':
            for l in gate['links']:
                if l.get('placed') and not l.get('gone'):
                    conn |= R.rect(l['geometry']['K_connector'])
        used = (crt | tht | ko | slot_union | conn | hole_mask) & board
        faces[face] = {'free_mm2': R.area(board & ~used), 'courtyards_mm2': R.area(crt & board),
                       'through_hole_pads_mm2': R.area(tht & board), 'keepouts_mm2': R.area(ko & board),
                       'slots_mm2': R.area(slot_union), 'k_link_connectors_mm2': R.area(conn & board),
                       'holes_mm2': R.area(hole_mask & board)}
    s3 = json.loads(S3.read_text())['free_area']['slots_now']
    doc = {
        'record': 'Addendum 11 T3 gates G2 and G6 (DS-345, DS-389)', 'tool': str(Path(__file__).relative_to(ROOT)),
        'status': 'unvalidated draft; courtyard level; raster areas; nothing adopted; #318 HOLD',
        'method': 'raster of %.2f mm, cell centres; filleted slots as 32-chord arcs; the notch as its slot plus the open '
                  'box to the cut-out edge' % STEP,
        'inputs': {str(p.relative_to(ROOT)): sha(p) for p in (DEF, GATE, BOARD, S3)},
        'k_outline_mm2': R.area(board),
        'g2': {'rule': 'every keep-out cut is a listed exception; lost keep-out area per cut',
               'cuts': g2, 'keepout_area_lost_mm2': round(sum(x['area_mm2'] for x in g2), 1),
               'slots': sum(i['kind'] == 'slot' for i in slots['items']),
               'notches': sum(i['kind'] == 'notch' for i in slots['items'])},
        'g6': {'k_area_lost_to_slots_mm2': R.area(slot_union),
               'k_area_lost_to_notch_mm2': round(sum(R.area(m) for i, m in slot_masks.items()
                                                     if next(x for x in slots['items'] if x['id'] == i)['kind'] == 'notch'), 1),
               'free_area': faces,
               'beside_k_capacity_s3_slots_now': {f: {k: s3[f][k] for k in ('free_mm2', 'courtyards_mm2', 'keepouts_mm2',
                                                                             'slots_mm2', 'k_link_connectors_mm2')}
                                                  for f in ('F.Cu', 'B.Cu')},
               'note': 'k_capacity_s3 counted the run 2h K candidate with the 357 S3 parts not on K and the b0 slots; '
                       'this count reads the tracked K board, where the S3 parts are staged without K poses (T2, '
                       'DS-387 (4)) and the slots of the T3 rebind'},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=1) + '\n')
    print(json.dumps({'g2': doc['g2']['keepout_area_lost_mm2'], 'lost': doc['g6']['k_area_lost_to_slots_mm2'],
                      'free': {f: v['free_mm2'] for f, v in faces.items()}}))


if __name__ == '__main__':
    main()
