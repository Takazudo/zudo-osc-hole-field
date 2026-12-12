"""K link slots (DS-339 part B) step B1: census of the 62 link slots against the K candidate.

Usage: b1_census.py OUT.json   (repository root; study venv python with shapely)
Slots: the effective slot rectangles of b0-slots.json (link-gate.json with the run 2e re-sites), panel frame.
K candidate: the run 2h fixed board's oracle extract .circuit-cache/mc04-k-replace/run2h/fixed/board/k-after.json and its
Edge.Cuts (the one light oracle read the brief allows; KiCad frame, panel = KiCad - (100, 50)). Footprint courtyards and
pad boxes go to the board by xy + rot(local, angle), checked against every pad's oracle world position.
Per slot:
  parts     candidate footprints whose courtyard overlaps the slot, per face (a slot goes through both faces), and the pads
            (copper) inside the slot or within the fabricator copper clearance of 0.2 mm from a routed slot;
  links     K connector rectangles of other links (link-gate.json) the slot overlaps; the gap from the slot to its own
            K connector; and candidate B.Cu courtyards the own K connector rectangle overlaps (the FH12 sits on B.Cu);
  holes     plated or plain holes of candidate pads and definition mounting holes (design/boards/osc-core.json) within
            the slot or within 0.2 mm; a definition hole with no candidate hole within 0.5 mm of its centre is marked
            not in the candidate (the run 2h candidate dropped the K-SERVICE holes, mc04_k_replace apply_k.py Ruling 3);
            and definition keep-outs the slot meets;
  planes    every continuous plane of the osc-core.json stackup is cut (the slot is a through cut); the candidate holds no
            zones, so no filled copper is measured; the slot's area per plane, and the web to the nearest other slot;
  edge      distance from the slot to the candidate outline (Edge.Cuts with the DS-256 cut-out); inside or not;
  width     the JLCPCB capability capture of 2026-12-01 (circuit-dev-resources distributor-captures/jlcpcb-web/
            zudo-osc-hole-field-pcb-capabilities-20261201, main html dd1c1999...): non-plated slot width at least 1.0 mm,
            non-plated slot tolerance +/-0.2 mm, rectangular slots without rounded corners not supported, copper clearance
            from routed slots at least 0.2 mm; the project slot rule (flex-land-patterns.json slot_rule, ASSUMED) and the
            search web 2.0 mm (link-candidate.json search_parameters).
Unvalidated draft tooling.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box as sbox
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
K = ROOT / '.circuit-cache/mc04-k-replace/run2h/fixed/board'
OFF = (100.0, 50.0)
CU_CLEAR = 0.2      # capture: copper clearance from routed slots
NPTH_MIN_W = 1.0    # capture: minimum non-plated slot width
NPTH_TOL = 0.2      # capture: non-plated slot hole size tolerance
WEB = 2.0           # link-candidate.json search_parameters slot_web_mm
CAPTURE = {'path': 'circuit-dev-resources/distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/'
                   'jlcpcb-pcb-capabilities-owner-browser-save-20261201.zip',
           'archive_sha256': 'abbf2c1e99547294cbdac0ddf2817495741b7e57c6fbfceff9310c5fa3521f55',
           'main_html_sha256': 'dd1c1999962631f40303100913a76e5ce677448083b07609d5e471dafa8d6242',
           'rows': {'Min. Non-Plated Slots': '1.0mm; draw the slot outline in the mechanical layer (GM1 or GKO)',
                    'Slot Hole size Tolerance': 'Plated +0.13/-0.08 mm; Non-plated +/-0.2mm; non-plated slot is made by CNC',
                    'Rectangular Holes / Slots': 'Not supported: rectangular holes and slots without rounded corners',
                    'Outline, Routed': 'copper clearance from routed board edges >= 0.2 mm; from routed slots >= 0.2 mm; '
                                       'routed edge tolerance +/-0.2 mm regular, +/-0.1 mm high precision',
                    'Min. Plated Slots Width': 'slot length at least 2 x width (stated for plated slots)'},
           'not_stated': 'router tool diameter, hence the inside corner radius of a non-plated slot'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rot(x, y, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c + y * s, -x * s + y * c


def world_box(f, b):
    pts = [rot(x, y, f['angle']) for x in (b[0], b[2]) for y in (b[1], b[3])]
    pts = [(f['xy'][0] + x - OFF[0], f['xy'][1] + y - OFF[1]) for x, y in pts]
    return Polygon([pts[0], pts[1], pts[3], pts[2]])


def outline(edges):
    segs = [((round(e['start'][0] - OFF[0], 4), round(e['start'][1] - OFF[1], 4)),
             (round(e['end'][0] - OFF[0], 4), round(e['end'][1] - OFF[1], 4))) for e in edges]
    assert all(e['shape'] == 'Line' for e in edges)
    loop = list(segs.pop(0))
    while segs:
        i = next(i for i, (a, b) in enumerate(segs) if loop[-1] in (a, b))
        a, b = segs.pop(i)
        loop.append(b if a == loop[-1] else a)
    assert loop[0] == loop[-1]
    return Polygon(loop[:-1]), loop[:-1]


def main(out):
    ext = json.loads((K / 'k-after.json').read_text())
    b0 = json.loads((HERE / 'b0-slots.json').read_text())
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    dfn = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
    # transform check: every pad's oracle world position equals xy + rot(local, angle)
    worst = max(math.dist((f['xy'][0] + rot(*p['xy'], f['angle'])[0], f['xy'][1] + rot(*p['xy'], f['angle'])[1]), p['wxy'])
                for f in ext['footprints'] for p in f['pads'])
    assert worst < 1e-3, worst
    board, ring = outline(ext['edge_cuts'])
    # the extract's Edge.Cuts against the board file itself (stdlib reader of the instrument preview)
    sys.path.insert(0, str(ROOT / 'project/osc-hole-field/instrument-preview'))
    from kicad_pcb import read_board, outline_loops
    loops = outline_loops(read_board(K / 'k-candidate.kicad_pcb').edges)
    file_ring = Polygon([(x - OFF[0], y - OFF[1]) for x, y in loops[0]]) if len(loops) == 1 else None
    edge_check = {'file_loops': len(loops), 'equal_to_extract': file_ring is not None and file_ring.normalize().equals_exact(board.normalize(), 1e-6)}
    dfn_board = Polygon(dfn['outline'])
    cy = {'F': [], 'B': []}
    pads, holes = [], []
    for f in ext['footprints']:
        face = 'B' if f['back'] else 'F'
        if f['courtyard']:
            cy[face].append((f['ref'], world_box(f, f['courtyard'])))
        for p in f['pads']:
            g = world_box(f, p['bbox'])
            layer = 'all' if (p['th'] or p['npth']) else face
            pads.append((f'{f["ref"]}.{p["num"]}', layer, p['net'], g))
            if p['th'] or p['npth']:
                holes.append((f'{f["ref"]}.{p["num"]}', 'plain' if p['npth'] else 'plated', g))
    cand_holes = [g.centroid for _, _, g in holes]
    dfn_only = set()
    for h in dfn['mounting_holes']:
        if not any(c.distance(Point(h['center'])) < 0.5 for c in cand_holes):
            dfn_only.add(h['id'])
        holes.append((h['id'], 'definition mounting hole', Point(h['center']).buffer(h['diameter_mm'] / 2, 32)))
    keep = [(k['id'], k['layers'], Polygon(k['polygon'])) for k in dfn['keepouts']]
    planes = [s['layer'] for s in dfn['stackup'] if 'continuous' in s['role']]
    fills = [s['layer'] for s in dfn['stackup'] if 'fill' in s['role']]
    trees = {k: STRtree([g for _, g in v]) for k, v in cy.items()}
    ptree = STRtree([g for *_, g in pads])
    conn = {l['id']: sbox(*(l['geometry']['K_connector'])) for l in gate['links'] if l['placed']}
    for r in b0['slots']:
        conn[r['link']] = sbox(*r['K_connector'])
    slots = {r['link']: sbox(*r['slot']) for r in b0['slots']}
    rows = []
    for r in b0['slots']:
        s = slots[r['link']]
        sc = s.buffer(CU_CLEAR, join_style=2)
        row = {'link': r['link'], 'joint': r['joint'], 'size': r['size'], 'slot': r['slot'],
               'w_mm': r['slot_w_mm'], 'h_mm': r['slot_h_mm'], 'narrow_mm': min(r['slot_w_mm'], r['slot_h_mm']),
               'long_mm': max(r['slot_w_mm'], r['slot_h_mm'])}
        for face in ('F', 'B'):
            row[f'courtyards_{face}'] = sorted({cy[face][i][0] for i in trees[face].query(s) if cy[face][i][1].intersection(s).area > 1e-9})
        inside, near = set(), set()
        for i in ptree.query(sc):
            n, lay, net, g = pads[i]
            if g.intersects(s):
                inside.add(n)
            elif g.distance(s) < CU_CLEAR:
                near.add(n)
        row['pads_in_slot'] = sorted(inside)
        row['pads_within_0p2'] = sorted(near)
        hs = [(n, round(g.distance(s), 3)) for n, k, g in holes if g.distance(s) < CU_CLEAR]
        row['holes_within_0p2'] = [{'hole': n, 'distance_mm': d, 'in_candidate': n not in dfn_only} for n, d in sorted(hs)]
        row['keepouts_met'] = sorted(n for n, _, g in keep if g.intersects(s))
        row['other_link_connectors'] = sorted(k for k, g in conn.items() if k != r['link'] and g.intersection(s).area > 1e-9)
        row['own_connector_gap_mm'] = round(conn[r['link']].distance(s), 3)
        row['own_connector_B_courtyards'] = sorted({cy['B'][i][0] for i in trees['B'].query(conn[r['link']])
                                                    if cy['B'][i][1].intersection(conn[r['link']]).area > 1e-9})
        row['inside_candidate_outline'] = board.contains(s)
        row['edge_mm'] = round(board.exterior.distance(s), 3)
        row['inside_definition_outline'] = dfn_board.contains(s)
        others = [(k, g.distance(s)) for k, g in slots.items() if k != r['link']]
        k, d = min(others, key=lambda t: t[1])
        row['nearest_slot'] = k
        row['web_mm'] = round(d, 3)
        row['planes_cut'] = planes
        row['plane_area_cut_mm2'] = round(s.area, 3)
        row['width_rule'] = {'npth_min_1p0': row['narrow_mm'] >= NPTH_MIN_W,
                             'narrow_at_minus_tol_mm': round(row['narrow_mm'] - NPTH_TOL, 3),
                             'npth_min_at_minus_tol': row['narrow_mm'] - NPTH_TOL >= NPTH_MIN_W - 1e-9,
                             'length_ge_2x_width': row['long_mm'] >= 2 * row['narrow_mm'],
                             'record_corners': 'sharp rectangle; the capture does not support it as drawn'}
        conflicts = []
        if row['courtyards_F'] or row['courtyards_B']:
            conflicts.append('courtyard')
        if row['pads_in_slot'] or row['pads_within_0p2']:
            conflicts.append('copper within 0.2 mm')
        if any(h['in_candidate'] for h in row['holes_within_0p2']):
            conflicts.append('hole')
        if any(not h['in_candidate'] for h in row['holes_within_0p2']):
            conflicts.append('definition hole not in candidate')
        if row['keepouts_met']:
            conflicts.append('keep-out')
        if row['other_link_connectors']:
            conflicts.append('other link connector')
        if not row['inside_candidate_outline'] or row['edge_mm'] < WEB:
            conflicts.append('edge')
        if row['web_mm'] < WEB:
            conflicts.append('web')
        if not row['width_rule']['npth_min_1p0']:
            conflicts.append('width')
        row['conflicts'] = conflicts
        rows.append(row)
    n = len(rows)
    summary = {
        'slots': n,
        'with_courtyard_F': sum(1 for r in rows if r['courtyards_F']),
        'with_courtyard_B': sum(1 for r in rows if r['courtyards_B']),
        'with_courtyard_any': sum(1 for r in rows if r['courtyards_F'] or r['courtyards_B']),
        'courtyard_parts': len({p for r in rows for p in r['courtyards_F'] + r['courtyards_B']}),
        'with_pads_in_slot': sum(1 for r in rows if r['pads_in_slot']),
        'with_copper_within_0p2': sum(1 for r in rows if r['pads_in_slot'] or r['pads_within_0p2']),
        'with_candidate_hole_within_0p2': sum(1 for r in rows if any(h['in_candidate'] for h in r['holes_within_0p2'])),
        'with_definition_only_hole_within_0p2': sum(1 for r in rows if any(not h['in_candidate'] for h in r['holes_within_0p2'])),
        'definition_holes_not_in_candidate': len(dfn_only),
        'definition_holes_not_in_candidate_kinds': sorted({h.rsplit('-', 1)[0] for h in dfn_only}),
        'with_keepout': sum(1 for r in rows if r['keepouts_met']),
        'own_connector_meets_B_courtyard': sum(1 for r in rows if r['own_connector_B_courtyards']),
        'with_other_link_connector': sum(1 for r in rows if r['other_link_connectors']),
        'outside_candidate_outline': sum(1 for r in rows if not r['inside_candidate_outline']),
        'outside_definition_outline': sum(1 for r in rows if not r['inside_definition_outline']),
        'edge_under_2p0': sum(1 for r in rows if r['edge_mm'] < WEB),
        'min_edge_mm': min(r['edge_mm'] for r in rows),
        'web_under_2p0': sum(1 for r in rows if r['web_mm'] < WEB),
        'min_web_mm': min(r['web_mm'] for r in rows),
        'width_npth_min_pass': sum(1 for r in rows if r['width_rule']['npth_min_1p0']),
        'width_at_minus_tol_pass': sum(1 for r in rows if r['width_rule']['npth_min_at_minus_tol']),
        'length_ge_2x_width': sum(1 for r in rows if r['width_rule']['length_ge_2x_width']),
        'planes_cut_by_every_slot': planes,
        'local_fills_cut_by_every_slot': fills,
        'plane_area_cut_mm2_total': round(sum(r['plane_area_cut_mm2'] for r in rows), 2),
        'without_conflict': sum(1 for r in rows if not r['conflicts']),
        'conflict_counts': {c: sum(1 for r in rows if c in r['conflicts']) for c in
                            ('courtyard', 'copper within 0.2 mm', 'hole', 'definition hole not in candidate', 'keep-out', 'other link connector', 'edge', 'web', 'width')},
    }
    res = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'inputs': {'k_candidate_extract': {'path': str((K / 'k-after.json').relative_to(ROOT)), 'sha256': sha(K / 'k-after.json')},
                      'k_candidate_board': {'path': str((K / 'k-candidate.kicad_pcb').relative_to(ROOT)), 'sha256': sha(K / 'k-candidate.kicad_pcb')},
                      'b0': {'path': 'scripts/stack/studies/k_link_slots/b0-slots.json', 'sha256': sha(HERE / 'b0-slots.json')},
                      'definition': {'path': 'design/boards/osc-core.json', 'sha256': sha(ROOT / 'design/boards/osc-core.json')},
                      'capture': CAPTURE},
           'transform_check_worst_pad_mm': round(worst, 6), 'edge_cuts_file_check': edge_check,
           'candidate': {'footprints': len(ext['footprints']), 'counts': ext['counts'], 'outline_panel': [list(p) for p in ring],
                         'outline_area_mm2': round(board.area, 1), 'definition_outline': dfn['outline'],
                         'definition_outline_area_mm2': round(dfn_board.area, 1),
                         'outline_differs_from_definition': not board.equals(dfn_board),
                         'cut_out_vs_definition': [round(v, 3) for v in dfn_board.difference(board).bounds] if not board.equals(dfn_board) else None},
           'summary': summary, 'slots': rows}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(summary))


if __name__ == '__main__':
    main(sys.argv[1])
