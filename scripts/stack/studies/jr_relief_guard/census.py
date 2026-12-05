"""Via-site census (DS-311) of one board. Host python with shapely; reads the oracle record (census_oracle.py), never a
board file, and writes nothing but OUT.json and the picture.

Usage: census.py KEY SUFFIX ORACLE.json KICAD_PRO KICAD_DRU BOARD_DEF.json PINS_OUT.json PICTURE.svgz [JOBS] [STAGE0_JR.json]
PINS_OUT.json is the board record with its per-pin rows; it is a large intermediate and is kept out of the repository
(run_census.sh writes it to a cache directory; the durable copy lives under /mnt/project-files/osc-fh12-variant/via-census/).
KEY is jr, jl, k, p or el; SUFFIX the board suffix of its sheet files (JR, JL, K, P, EL). STAGE0_JR is JR pilot 2's
stage0.json, read only for JR (measure 6).

Set: every SMD pad (copper on one face, no hole) that is an end of an edge of the complete native ratsnest (the board
refilled in memory). Order: by reference, then pad number.
  1 Free sites: each pin alone on the board as read; a legal site within 1.0, 2.0 and 3.0 mm of the pad edge.
  2 Greedy sites: the pins in order, each placed stub and via kept (in memory only); the three reaches run separately.
  3 Stacked pairs: SMD pads on opposite faces whose copper overlaps in plan view.
  4 By place: per regions instance of the board definition (a footprint belongs to the instance named in its schematic
    sheet file <family>_<instance>_<SUFFIX>[-pN].kicad_sch, the pilot's rule; a pin belongs to its footprint's
    instance, or to "no region") and per 5 mm cell (floor of the pad centre over 5 mm); the picture marks the pins with
    no free site at 2.0 mm (red) and those with a free site but no greedy site at 2.0 mm (orange).
  5 Counts: SMD pins, native open edges, footprints per face, board area, pins per cm2 by region.
  6 Far node pads: inverting-node pads more than 10 mm from their amplifier pin, where the pilot's scope script has
    the inverting nodes of the board (JR pilot 2 stage 0 item 7, JR only).
Unvalidated draft tooling.
"""
import gzip
import io
import json
import math
import multiprocessing as mp
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import via_legality as V  # noqa: E402

REACHES = (1.0, 2.0, 3.0)
CELL_MM = 5.0
FAR_MM = 10.0
DEF_OFFSET = (100.0, 50.0)   # board = definition + (100, 50) mm, scripts/pcbgen/place.py
_G = {}


def _init(oracle_p, pro_p, dru_p):
    dump = json.loads(Path(oracle_p).read_text())
    _G['site'] = V.Site(dump, V.Rules.load(pro_p, dru_p))
    _G['pins'] = _G['site'].set_pins()[1]


def _free(idx):
    s = _G['site']
    out = []
    for i in idx:
        best, why = s.free(_G['pins'][i], REACHES)
        out.append((i, best, why))
    return out


def _greedy(reach):
    return reach, _G['site'].greedy(_G['pins'], reach)


def key(r):
    return f'{r:.1f}'


def regions_of(defn_p, sheets, suffix):
    d = json.loads(Path(defn_p).read_text())
    regs = d.get('regions') or []
    inst = []
    for r in regs:
        if r['instance'] not in inst:
            inst.append(r['instance'])
    of = {}
    for ref, sf in sheets.items():
        m = [i for i in inst if re.search(rf'_{re.escape(i)}_{re.escape(suffix)}(-p\d+)?\.kicad_sch$', Path(sf).name)]
        of[ref] = m[0] if len(m) == 1 else None
    rects = {i: [{**r, 'rect': [r['rect'][0] + DEF_OFFSET[0], r['rect'][1] + DEF_OFFSET[1], r['rect'][2] + DEF_OFFSET[0],
                                r['rect'][3] + DEF_OFFSET[1]]} for r in regs if r['instance'] == i] for i in inst}
    return d.get('board_id'), inst, rects, of


def svg(dump, ex, pins, rows, rects, title):
    xs = [mm for e in dump['edges'] for mm in (e[0] / 1e6, e[2] / 1e6)]
    ys = [mm for e in dump['edges'] for mm in (e[1] / 1e6, e[3] / 1e6)]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 8
    s = 8.0
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(x1 - x0) * s:.0f}" height="{(y1 - y0) * s:.0f}" '
         f'viewBox="{x0:.3f} {y0:.3f} {x1 - x0:.3f} {y1 - y0:.3f}">',
         f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{x1 - x0:.3f}" height="{y1 - y0:.3f}" fill="#ffffff"/>']
    for e in dump['edges']:
        o.append(f'<line x1="{e[0] / 1e6:.4f}" y1="{e[1] / 1e6:.4f}" x2="{e[2] / 1e6:.4f}" y2="{e[3] / 1e6:.4f}" stroke="#000" stroke-width="0.2"/>')
    for i, rs in rects.items():
        for r in rs:
            a, b, c, d = r['rect']
            col = '#2a6fdb' if r['side'] == 'F.Cu' else '#8a2be2'
            o.append(f'<rect x="{a:.3f}" y="{b:.3f}" width="{c - a:.3f}" height="{d - b:.3f}" fill="none" stroke="{col}" stroke-width="0.12" stroke-dasharray="0.8 0.5"/>')
        a, b = rs[0]['rect'][0], rs[0]['rect'][1]
        o.append(f'<text x="{a + 0.5:.3f}" y="{b + 2:.3f}" font-size="1.6" fill="#2a6fdb" font-family="sans-serif">{i}</text>')
    for p in ex.cu_pads:
        if p['d'] or not V.face_layers(p):
            continue
        col = '#c8c8c8' if 'F.Cu' in p['layers'] else '#a8b8a8'
        pts = ' '.join(f'{x:.4f},{y:.4f}' for x, y in p['g'].exterior.coords)
        o.append(f'<polygon points="{pts}" fill="{col}"/>')
    for p, r in zip(pins, rows):
        if not r['free'][key(2.0)]['site']:
            col = '#d62728'
        elif not r['greedy'][key(2.0)]['placed']:
            col = '#ff9900'
        else:
            continue
        o.append(f'<circle cx="{p["c"][0]:.4f}" cy="{p["c"][1]:.4f}" r="0.45" fill="none" stroke="{col}" stroke-width="0.18"/>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 2.5:.3f}" font-size="2.2" font-family="sans-serif" fill="#000">{title}</text>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 0.4:.3f}" font-size="1.6" font-family="sans-serif" fill="#000">red: no free site at 2.0 mm; '
             f'orange: free site but no greedy site at 2.0 mm; dashed: regions (blue F.Cu, violet B.Cu); pads grey (F) and green-grey (B). '
             f'Unvalidated draft.</text>')
    o.append('</svg>\n')
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as g:
        g.write('\n'.join(o).encode())
    return buf.getvalue()


def tally(rows, members):
    t = {'pins': len(members)}
    for r in REACHES:
        t[f'free_{key(r)}'] = sum(rows[i]['free'][key(r)]['site'] for i in members)
        t[f'greedy_{key(r)}'] = sum(rows[i]['greedy'][key(r)]['placed'] for i in members)
    t['no_greedy_2.0'] = t['pins'] - t['greedy_2.0']
    t['no_greedy_2.0_share'] = round(t['no_greedy_2.0'] / t['pins'], 4) if t['pins'] else 0.0
    return t


def main(bkey, suffix, oracle_p, pro_p, dru_p, defn_p, out_p, pic_p, jobs='4', st0_p=None):
    jobs = int(jobs)
    dump = json.loads(Path(oracle_p).read_text())
    rules = V.Rules.load(pro_p, dru_p)
    site = V.Site(dump, rules)
    ex = site.ex
    if site.fh12_refs and rules.fh12_track is None:
        raise SystemExit('STOP: FH12 parts on the board but no "fh12 land to track" rule; the legality term cannot be applied')
    ends, pins = site.set_pins()
    n = len(pins)
    ctx = mp.get_context('fork')
    _G['site'], _G['pins'] = site, pins
    chunks = [list(range(i, n, jobs * 8)) for i in range(jobs * 8)]
    with ctx.Pool(jobs) as pool:
        free_res = {}
        for part in pool.map(_free, chunks):
            for i, best, why in part:
                free_res[i] = (best, why)
        greedy = dict(pool.map(_greedy, REACHES))
    rows = []
    for i, p in enumerate(pins):
        best, why = free_res[i]
        k, w, vd, dr = site.cls(p['net'])
        u = ex.out_axis(p)
        row = {'pin': f"{p['ref']}.{p['pad']}", 'net': p['net'], 'class': k, 'face': V.face_layers(p)[0],
               'xy_mm': [round(p['c'][0], 4), round(p['c'][1], 4)], 'degenerate_axis': math.hypot(*u) < 1e-9,
               'free_min_mm': best[0] if best else None, 'free_min_turn_deg': best[1] if best else None,
               'free': {}, 'greedy': {}}
        for r in REACHES:
            ok = best is not None and best[0] <= r + 1e-9
            row['free'][key(r)] = {'site': ok} if ok else {'site': False, 'reason': max(why[r], key=lambda q: (why[r][q], q)), 'rejections': why[r]}
            g = greedy[r][i]
            row['greedy'][key(r)] = g
        rows.append(row)
    # consistency
    bad_pin = [r['pin'] for r in rows for q in REACHES if r['greedy'][key(q)]['placed'] and not r['free'][key(q)]['site']]
    totals = tally(rows, range(n))
    mono_free = totals['free_1.0'] <= totals['free_2.0'] <= totals['free_3.0']
    mono_greedy = totals['greedy_1.0'] <= totals['greedy_2.0'] <= totals['greedy_3.0']
    g_le_f = all(totals[f'greedy_{key(r)}'] <= totals[f'free_{key(r)}'] for r in REACHES)
    # stacked pairs
    smd = [p for p in ex.cu_pads if not p['d'] and len(V.face_layers(p)) == 1]
    back = [p for p in smd if V.face_layers(p)[0] == 'B.Cu']
    front = [p for p in smd if V.face_layers(p)[0] == 'F.Cu']
    tree = STRtree([p['g'] for p in back])
    in_set = {r['pin'] for r in rows}
    stacked = []
    for a in front:
        for j in tree.query(a['g']):
            b = back[j]
            ov = a['g'].intersection(b['g']).area
            if ov > 1e-6:
                na, nb = f"{a['ref']}.{a['pad']}", f"{b['ref']}.{b['pad']}"
                stacked.append({'front': na, 'front_net': a['net'], 'back': nb, 'back_net': b['net'], 'overlap_mm2': round(ov, 4),
                                'same_net': a['net'] == b['net'], 'in_set': [x for x in (na, nb) if x in in_set]})
    stacked.sort(key=lambda s: (V.natural(s['front']), V.natural(s['back'])))
    # regions and cells
    board_id, inst, rects, of = regions_of(defn_p, dump['footprint_sheets'], suffix)
    outline = unary_union([Polygon([(x / 1e6, y / 1e6) for x, y in o['outline']], [[(x / 1e6, y / 1e6) for x, y in h] for h in o['holes']]).buffer(0)
                           for o in dump['outline']])
    members = defaultdict(list)
    for i, p in enumerate(pins):
        rows[i]['region'] = of.get(p['ref']) or 'no region'
        members[rows[i]['region']].append(i)
    smd_by = Counter((of.get(p['ref']) or 'no region') for p in dump['pads'] if p['smd_attr'])
    region_rows = []
    all_rect = []
    for i in inst:
        g = unary_union([box(*r['rect']) for r in rects[i]]).intersection(outline)
        all_rect.append(g)
        t = tally(rows, members.get(i, []))
        t.update({'region': i, 'area_mm2': round(g.area, 3), 'smd_pins': smd_by.get(i, 0),
                  'set_pins_per_cm2': round(t['pins'] / g.area * 100, 3) if g.area else None,
                  'smd_pins_per_cm2': round(smd_by.get(i, 0) / g.area * 100, 3) if g.area else None,
                  'footprints': sum(v == i for v in of.values())})
        region_rows.append(t)
    rest = outline.difference(unary_union(all_rect)) if all_rect else outline
    t = tally(rows, members.get('no region', []))
    t.update({'region': 'no region', 'area_mm2': round(rest.area, 3), 'area_basis': 'board area outside every region rectangle',
              'smd_pins': smd_by.get('no region', 0), 'set_pins_per_cm2': round(t['pins'] / rest.area * 100, 3) if rest.area else None,
              'smd_pins_per_cm2': round(smd_by.get('no region', 0) / rest.area * 100, 3) if rest.area else None,
              'footprints': sum(v is None for v in of.values())})
    region_rows.append(t)
    worst = sorted(region_rows, key=lambda t: (-t['no_greedy_2.0_share'], -t['no_greedy_2.0'], t['region']))
    cells = defaultdict(list)
    for i, r in enumerate(rows):
        c = (int(math.floor(r['xy_mm'][0] / CELL_MM)), int(math.floor(r['xy_mm'][1] / CELL_MM)))
        r['cell'] = [c[0] * CELL_MM, c[1] * CELL_MM]
        cells[c].append(i)
    cell_rows = []
    for c in sorted(cells):
        t = tally(rows, cells[c])
        t['cell_mm'] = [c[0] * CELL_MM, c[1] * CELL_MM, (c[0] + 1) * CELL_MM, (c[1] + 1) * CELL_MM]
        cell_rows.append(t)
    worst_cells = sorted(cell_rows, key=lambda t: (-t['no_greedy_2.0'], -t['pins'], t['cell_mm']))[:15]
    region_ok = all((r['region'] in inst) or r['region'] == 'no region' for r in rows) and sum(len(v) for v in members.values()) == n
    # far node pads
    far = {'status': 'NOT RUN', 'reason': "the pilot's scope script (jr_pilot2/s2_scope.py) takes its inverting nodes from JR pilot 2 "
                                         "stage 0 item 7 (front_replace/metrics.py M2 set on JR's extract); it derives none for this board"}
    if bkey == 'jr' and st0_p:
        st0 = json.loads(Path(st0_p).read_text())
        i7 = st0['item7_critical_nets']['inverting_nodes_M2']
        hashes = set()

        def walk(o):
            if isinstance(o, dict):
                for k2, v2 in o.items():
                    if k2 == 'base_board_sha256':
                        hashes.add(v2)
                    walk(v2)
            elif isinstance(o, list):
                for v2 in o:
                    walk(v2)
        walk(st0)
        sets = i7['pad_sets']
        far_rows = [{'amp_pin': f"{s['amp']}.{s['pin']}", 'net': s['net'], 'pad': f"{p['ref']}.{p['pad']}", 'distance_mm': p['distance_mm'],
                     'face': p['face'], 'amp_face': s['amp_face']} for s in sets for p in s['pads'] if p['distance_mm'] > FAR_MM]
        far = {'status': 'RUN', 'source': 'scripts/stack/studies/jr_pilot2/stage0.json item7_critical_nets.inverting_nodes_M2',
               'producer': i7['producer'], 'nodes': len(sets), 'node_pads': sum(len(s['pads']) for s in sets),
               'far_pads': len(far_rows), 'threshold_mm': FAR_MM, 'stage0_base_board_sha256': sorted(h for h in hashes if h),
               'same_board_as_census': sorted(h for h in hashes if h) == [dump['board_sha256']],
               'rows': sorted(far_rows, key=lambda r: (-r['distance_mm'], r['pad']))}
    pic = svg(dump, ex, pins, rows, rects, f'{board_id} via-site census (DS-311): {n} pins, '
                                          f'{n - totals["free_2.0"]} with no free site and {totals["free_2.0"] - totals["greedy_2.0"]} with no greedy site at 2.0 mm')
    Path(pic_p).write_bytes(pic)
    res = {'schema_version': 1, 'board': bkey, 'board_id': board_id, 'board_sha256': dump['board_sha256'], 'status': 'UNVALIDATED DRAFT',
           'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip(), 'legality': V.__doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'rules': rules.record(), 'turn_order_deg': V.TURNS, 'length_step_mm': V.STEP, 'reaches_mm': list(REACHES),
           'minus12v_fill_term': site.fill_term, 'fh12_parts': len(site.fh12_refs),
           'counts': {'smd_pins': dump['counts']['smd_pads'], 'smd_pins_on_a_net': dump['counts']['smd_pads_on_a_net'],
                      'native_open_edges': dump['ratsnest']['native_unconnected_edges'], 'ratsnest_pad_ends': len(ends), 'set_size': n,
                      'set_by_face': dict(sorted(Counter(r['face'] for r in rows).items())),
                      'set_by_class': dict(sorted(Counter(r['class'] for r in rows).items())),
                      'footprints': dump['counts']['footprints'], 'footprints_per_face': dump['counts']['footprints_per_face'],
                      'board_area_mm2': dump['board_area_mm2'], 'set_pins_per_cm2': round(n / dump['board_area_mm2'] * 100, 3),
                      'smd_pins_per_cm2': round(dump['counts']['smd_pads'] / dump['board_area_mm2'] * 100, 3),
                      'copper_on_board': {'tracks': len({t['uuid'] for t in dump['tracks']}), 'vias': len(dump['vias'])},
                      'set_pins_with_degenerate_axis': sum(r['degenerate_axis'] for r in rows)},
           'totals': totals,
           'greedy_not_placed_by_reason': {key(r): dict(sorted(Counter(x['reason'] for x in greedy[r] if not x['placed']).items())) for r in REACHES},
           'free_missing_by_reason': {key(r): dict(sorted(Counter(x['free'][key(r)]['reason'] for x in rows if not x['free'][key(r)]['site']).items())) for r in REACHES},
           'stacked_pairs': {'count': len(stacked), 'different_net': sum(not s['same_net'] for s in stacked),
                             'with_a_set_pin': sum(bool(s['in_set']) for s in stacked), 'pairs': stacked},
           'regions': {'present': bool(inst), 'instances': len(inst), 'rect_frame': 'definition rectangles moved by (100, 50) mm into board coordinates', 'membership_rule': 'a footprint belongs to the instance named in its schematic '
                       f'sheet file (<family>_<instance>_{suffix}[-pN].kicad_sch); a pin belongs to its footprint\'s instance or to "no region"',
                       'worst_first_rule': 'share of set pins with no greedy site at 2.0 mm, then their count', 'rows_worst_first': worst},
           'cells': {'cell_mm': CELL_MM, 'origin': 'board coordinates, floor of the pad centre over 5 mm', 'cells_with_pins': len(cell_rows),
                     'worst_15_by_no_greedy_2.0': worst_cells, 'rows': cell_rows},
           'far_node_pads': far,
           'consistency': {'greedy_le_free_each_reach': g_le_f, 'pins_greedy_without_free': bad_pin, 'free_monotone': mono_free,
                           'greedy_monotone': mono_greedy, 'every_pin_in_one_region_or_none': region_ok},
           'pins': rows}
    Path(out_p).write_text(json.dumps(res, indent=1, sort_keys=False) + '\n')
    print(bkey, 'set', n, 'free', [totals[f'free_{key(r)}'] for r in REACHES], 'greedy', [totals[f'greedy_{key(r)}'] for r in REACHES],
          'stacked', len(stacked), 'regions', len(inst))


if __name__ == '__main__':
    main(*sys.argv[1:])
