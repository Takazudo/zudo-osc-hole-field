"""SUB toggle source brief Revision 2 (DS-293), stage 0 inventory, read only. Reads the records and the oracle part
extracts of the stage 3 copies (.circuit-cache/stage0-cd/parts-<id>.json, written by
el_joint_parts/extract_parts.py) and writes the figures of stage 0 items 3, 4, 5 and 6, plus one SVG per SUB
oscillator for item 6. Panel (lock) frame: board frame minus (100, 50).
Usage: stage0.py OUT.json SVG_DIR   (needs shapely: /home/user/venv312/bin/python)"""
import hashlib
import json
import re
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
RADIUS = 25.0
SPEC = 'design/stack/sub-toggle/spec.json'
STACK = 'design/stack/geometry/stack-candidate.json'
LOCK = 'design/grid/placements.lock.json'
ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
INV = '.claude/skills/component-spec-audit/references/inventory.json'
TOKENS = 'design/reports/board-net-tokens.json'
CORE = {'O2': 12, 'O4': 14}


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def read(p):
    return json.loads((ROOT / p).read_text())


def parts(bid):
    return read(f'.circuit-cache/stage0-cd/parts-{bid}.json')


def lb(b):
    return box(b[0] - OFF[0], b[1] - OFF[1], b[2] - OFF[0], b[3] - OFF[1])


def outline(d):
    segs = [((round(e['start'][0] - OFF[0], 4), round(e['start'][1] - OFF[1], 4)),
             (round(e['end'][0] - OFF[0], 4), round(e['end'][1] - OFF[1], 4))) for e in d['edge_cuts']]
    return max(polygonize(segs), key=lambda p: p.area)


def item3(spec):
    lines = {l['line_id']: l for l in read(INV)['lines']}
    syms = {p.stem for p in (ROOT / 'symbols/src').glob('*.kicad_sym')}
    fps = {p.stem for p in (ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty').glob('*.kicad_mod')}
    rows = []
    for side in ('added_K', 'added_P'):
        for p in spec['parts'][side]:
            l = lines.get(p['line'])
            exact = l is not None and l['mpn'] == p['mpn']
            rows.append({'board': side[-1], 'key': p['key'], 'line': p['line'], 'mpn': p['mpn'],
                         'value': p.get('value'), 'inventory_line': bool(l),
                         'line_mpn': l['mpn'] if l else None, 'exact_line': exact,
                         'series_line_unresolved': bool(l) and not exact and p['mpn'].startswith('UNRESOLVED'),
                         'owner_skill': l['owner_skill'] if l else None,
                         'identity_state': l['identity_state'] if l else None,
                         'source_state': l['source_state'] if l else None,
                         'symbol': (p['mpn'] in syms) if exact else None,
                         'footprint': p['footprint'], 'footprint_in_library': p['footprint'] in fps})
    return rows


def item4():
    link = next(l for l in read(ALLOC)['links'] if l['id'] == 'P-K-P-L08')
    pos = {p['pos']: p for p in link['positions']}
    rows = [pos[i] for i in range(24, 33)]
    runs = [(26, 27), (29, 30)]
    ds77 = [{'run': list(r), 'ground_before': pos[r[0] - 1]['kind'] == 'ground',
             'ground_after': pos[r[1] + 1]['kind'] == 'ground',
             'includes_end_position': 1 in r or link['circuits'] in r} for r in runs]
    return {'link': link['id'], 'circuits': link['circuits'], 'positions_24_to_32': rows, 'ds77': ds77,
            'ds77_holds_on_paper': all(x['ground_before'] and x['ground_after'] and not x['includes_end_position']
                                       for x in ds77)}


def item5():
    lock = {p['ref']: p for p in read(LOCK)['placements'] if p.get('ref') in ('SW201', 'SW401')}
    c = read(STACK)['candidate']
    tabs = {t['id']: t for t in c['tabs']}
    sel = {}
    for bid, ref in (('osc-octave-1', 'SW101'), ('osc-octave-3', 'SW301'), ('osc-octave-5', 'SW501')):
        f = next(x for x in parts(bid)['footprints'] if x['ref'] == ref)
        sel[ref] = lb(next(iter(f['courtyard'].values())))
    pcopy = outline(parts('osc-control'))
    pparts = parts('osc-control')['footprints']
    rows = []
    for st, tab in zip(c['sub_toggles'], ('TAB-CONTROL-O2', 'TAB-CONTROL-O4')):
        ref = 'SW201' if st['block'] == 'O2' else 'SW401'
        cy = box(*st['toggle_courtyard'])
        tr = box(*tabs[tab]['rect'])
        pt = Point(*st['toggle_centre'])
        near_p = sorted({f['ref'] for f in pparts for b in [*f['courtyard'].values(), f['bbox_no_text']]
                         if b and lb(b).distance(pt) <= 10.0})
        rows.append({'ref': ref, 'lock_row': lock[ref], 'toggle_courtyard_rot0': st['toggle_courtyard'],
                     'tab': tab, 'tab_rect': tabs[tab]['rect'], 'courtyard_inside_tab': tr.contains(cy),
                     'courtyard_margin_to_tab_edges_mm': [round(cy.bounds[0] - tr.bounds[0], 3),
                                                          round(cy.bounds[1] - tr.bounds[1], 3),
                                                          round(tr.bounds[2] - cy.bounds[2], 3),
                                                          round(tr.bounds[3] - cy.bounds[3], 3)],
                     'point_inside_P_candidate_outline': pcopy.contains(pt),
                     'point_to_P_candidate_outline_mm': round(pcopy.exterior.distance(pt), 3),
                     'courtyard_gap_to_selector_courtyards_mm': {k: round(cy.distance(v), 3) for k, v in sel.items()},
                     'point_to_selector_courtyards_mm': {k: round(pt.distance(v), 3) for k, v in sel.items()},
                     'P_parts_within_10_mm_of_point': near_p})
    return rows


def item6(svg_dir):
    tok = read(TOKENS)
    k = parts('osc-core')
    kout = outline(k)
    out = {}
    for blk, idx in CORE.items():
        cmp_ = next(f for f in k['footprints'] if f['value'] == 'LM393BIDR'
                    and any(tok.get(n, n) == f'/{blk}/PULSE_LOGIC' for _, n in f['pads']))
        centre = Point(cmp_['pos'][0] - OFF[0], cmp_['pos'][1] - OFF[1])
        disk = centre.buffer(RADIUS, 128).intersection(kout)
        core = [f for f in k['footprints'] if (m := re.match(r'^[A-Z]+(\d+)$', f['ref']))
                and int(m[1]) // 100 == idx]
        faces = {}
        for face in ('F', 'B'):
            cys = [lb(f['courtyard'][face]) for f in k['footprints'] if face in f['courtyard']]
            occ = unary_union([b for b in cys if b.intersects(disk)])
            free = disk.difference(occ)
            core_cy = [lb(f['courtyard'][face]) for f in core if face in f['courtyard']]
            hull = unary_union(core_cy).convex_hull if core_cy else None
            faces[face] = {'free_within_25mm_mm2': round(free.area, 1), 'disk_on_K_mm2': round(disk.area, 1),
                           'core_parts': len(core_cy),
                           'core_courtyard_mm2': round(sum(b.area for b in core_cy), 1),
                           'core_hull_bbox': [round(v, 2) for v in hull.bounds] if hull else None,
                           'core_hull_mm2': round(hull.area, 1) if hull else None,
                           'free_in_core_hull_mm2': round(hull.difference(occ).area, 1) if hull else None,
                           '_free': free, '_occ': occ, '_hull': hull}
        same = cmp_['layer']
        opp = 'F' if same == 'B' else 'B'
        out[blk] = {'PULSE_CMP': cmp_['ref'], 'face': same + '.Cu',
                    'centre_lock_frame': [round(centre.x, 2), round(centre.y, 2)],
                    'core_parts_on_K': len(core),
                    'same_face': {k2: v for k2, v in faces[same].items() if not k2.startswith('_')},
                    'opposite_face': {k2: v for k2, v in faces[opp].items() if not k2.startswith('_')},
                    'svg': f'{blk}-k-room.svg'}
        svg(Path(svg_dir) / f'{blk}-k-room.svg', blk, centre, disk, faces[same], faces[opp], same, opp, cmp_['ref'])
    return out


def svg(path, blk, centre, disk, same, opp, sf, of, ref):
    x0, y0, x1, y1 = centre.x - RADIUS - 2, centre.y - RADIUS - 2, centre.x + RADIUS + 2, centre.y + RADIUS + 2
    s = 8.0

    def poly(g, fill, op, stroke='none'):
        out = []
        for p in getattr(g, 'geoms', [g]):
            if p.is_empty or p.geom_type != 'Polygon':
                continue
            for ring in [p.exterior, *p.interiors]:
                pts = ' '.join(f'{(x - x0) * s:.1f},{(y - y0) * s:.1f}' for x, y in ring.coords)
                out.append(f'<polygon points="{pts}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" '
                           f'stroke-width="1"/>')
        return '\n'.join(out)
    w, h = (x1 - x0) * s, (y1 - y0) * s
    body = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h + 60:.0f}" '
            f'viewBox="0 0 {w:.0f} {h + 60:.0f}">', f'<rect width="100%" height="100%" fill="#ffffff"/>',
            poly(disk, '#e8e8e8', 1, '#888888'),
            poly(same['_free'].intersection(opp['_free']), '#7fc97f', 0.8),
            poly(same['_occ'].intersection(disk), '#d95f02', 0.55),
            poly(opp['_occ'].intersection(disk), '#7570b3', 0.35)]
    if same['_hull'] is not None:
        body.append(poly(same['_hull'], 'none', 0, '#000000'))
    body.append(f'<circle cx="{(centre.x - x0) * s:.1f}" cy="{(centre.y - y0) * s:.1f}" r="5" fill="#000"/>')
    body.append(f'<text x="8" y="{h + 20:.0f}" font-family="sans-serif" font-size="14">{blk} on K: {ref} '
                f'(PULSE_CMP, {sf}.Cu) at ({centre.x:.2f}, {centre.y:.2f}), 25 mm radius inside the K outline</text>')
    body.append(f'<text x="8" y="{h + 42:.0f}" font-family="sans-serif" font-size="12">orange: {sf}.Cu courtyards; '
                f'purple: {of}.Cu courtyards; green: free on both faces; black line: hull of the {blk} core '
                f'courtyards on {sf}.Cu; panel frame, 8 px/mm</text>')
    body.append('</svg>')
    path.write_text('\n'.join(body) + '\n')


def main(out, svg_dir):
    spec = read(SPEC)
    Path(svg_dir).mkdir(parents=True, exist_ok=True)
    i3 = item3(spec)
    res = {'status': 'SUB toggle source brief Revision 2, stage 0, read only; unvalidated drafts; nothing adopted; '
                     '#318 HOLD',
           'inputs_sha256': {p: sha(p) for p in (SPEC, STACK, LOCK, ALLOC, INV, TOKENS,
                                                 'design/spec/modules/oscillator.py', 'design/spec/instrument.py',
                                                 'design/spec/modules/io_partition.py')},
           'item3': {'parts': i3, 'per_oscillator': {'K': len(spec['parts']['added_K']),
                                                     'P': len(spec['parts']['added_P'])},
                     'area_K_record': spec['area_K']['proposed']},
           'item4': item4(), 'item5': item5(), 'item6': item6(svg_dir),
           'item7': [{**e, 'state': 'open'} for e in spec['evidence_needs']]}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'item3': [(r['key'], r['exact_line'], r['series_line_unresolved'], r['symbol'],
                                 r['footprint_in_library']) for r in i3],
                      'item4': res['item4']['ds77_holds_on_paper'],
                      'item5': [(r['ref'], r['courtyard_inside_tab'], r['courtyard_margin_to_tab_edges_mm'],
                                 r['courtyard_gap_to_selector_courtyards_mm'], r['point_to_selector_courtyards_mm'],
                                 r['point_inside_P_candidate_outline'], r['point_to_P_candidate_outline_mm'],
                                 r['P_parts_within_10_mm_of_point']) for r in res['item5']],
                      'item6': res['item6']}, indent=0))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
