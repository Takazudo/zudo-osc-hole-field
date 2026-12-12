"""K capacity census for S3 (manager request after DS-343; owner choice pending): items 1, 2 and 4. Host python with
shapely (the study venv). Desk only; writes no board.

Usage: kc_census.py K_EXTRACT.json K_RULEAREAS.json S3_EXTRACT.json OUT.json   (repository root)
Inputs: the run 2h K candidate (c12c1616..., the board the K link slot preparation used; kc_extract.py), the footprint
keep-outs of the tracked K board (kc_extract.py on boards/osc-core/osc-core.kicad_pcb; the candidate carries no rule
areas), the 357 S3 parts at their JR base seats (kc_extract.py), the S3 plan (.circuit-cache/jr-ways-out/s3m/plan.json),
the C4 trial's class 6 pin record and stage 0 record, k_link_slots/b0-slots.json (the 62 slots as K has them now, panel
frame) and the K link slot preparation's b3-slots.json (lengthened: straight part = cable width + 1.0 mm, round ends
r 0.75 mm, the JL-K-JL-L05 notch), both shifted by (100, 50) to the KiCad frame.
1 Free placement area per face: the K outline less every courtyard on that face, every through-hole pad (both faces),
  every footprint keep-out of that face, the 62 K-side link connectors (B.Cu boxes from b0-slots.json; the candidate does
  not carry them), and the slots; for the slots as now and as lengthened. The locked hardware's
  courtyard area is given apart (it is part of the courtyards).
2 Need: the 357 parts' courtyard area per block and face; pins per kind; via sites: the C4 trial's class 6 fan-out
  pins of these parts (sited and not) and the M1 pairs of these parts (one plane via each).
4 The JR-K-JR-L08 slot: J702001 is a copy of J701301 (rotation 90), so its cable leaves towards -x as L01's does; the
  slot centre is J702001's centre less d in x, same y, and the K connector (6.1 x 25.6 mm box, B.Cu) 9.45 mm beyond the
  slot, as on all seven links. d runs from 9.75 mm (the smallest on the seven links) in 0.25 mm steps to 45 mm (the C26618 cable is 50 mm); the
  candidate is the smallest d whose lengthened slot and K connector box meet no courtyard, pad, keep-out, slot or the
  outline (2.0 mm web, ASSUMED as B3); conflicts are listed for d = 9.75 and for the candidate.
Unvalidated draft tooling.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
C4 = ROOT / '.circuit-cache/jr-relief-cap/trial/D/jr-L2'
B3 = Path('/mnt/project-files/osc-fh12-variant/k-link-slots-prep/records/b3-slots.json')
WEB = 2.0
J702001 = (408.0, 87.25)   # JR board frame (s3m/prep/site.json)


def pg(p):
    g = Polygon(p['outer'], p['holes']).buffer(0)
    return g


def mp(ps):
    g = [pg(p) for p in ps if len(p['outer']) >= 3]
    return unary_union(g) if g else Polygon()


def slots_now():
    b0 = json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())
    return {s['link']: box(s['slot'][0] + OFF[0], s['slot'][1] + OFF[1], s['slot'][2] + OFF[0], s['slot'][3] + OFF[1]) for s in b0['slots']}


def slots_long():
    b3 = json.loads(B3.read_text())
    out = {}
    for s in b3['slots']:
        core = [(x + OFF[0], y + OFF[1]) for x, y in s['core']]
        if s['kind'] == 'notch':
            # the notch: its stadium joined to the cut-out edge at x = 98.0 (panel frame), as B3 describes it
            ys = [p[1] for p in core]
            out[s['link']] = unary_union([LineString(core).buffer(0.75), box(98.0 + OFF[0], min(ys), core[0][0], max(ys))])
        else:
            out[s['link']] = LineString(core).buffer(s['width_mm'] / 2)
    return out, b3


def k_connectors():
    # the 62 K-side FH12 connectors (b0-slots.json boxes, all B.Cu on v8-osc-core); the candidate does not carry them
    b0 = json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())
    return {s['link']: box(s['K_connector'][0] + OFF[0], s['K_connector'][1] + OFF[1], s['K_connector'][2] + OFF[0], s['K_connector'][3] + OFF[1])
            for s in b0['slots']}


def main(kx_p, kr_p, sx_p, out_p):
    kx = json.loads(Path(kx_p).read_text())
    kr = json.loads(Path(kr_p).read_text())['rule_areas']
    sx = json.loads(Path(sx_p).read_text())
    plan = json.loads((ROOT / '.circuit-cache/jr-ways-out/s3m/plan.json').read_text())
    lock = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())
    lock_refs = {p['ref'] for p in lock['placements'] if p.get('ref')}
    outline = mp(kx['outline'])
    cy = {f: [] for f in 'FB'}
    locked_cy = {f: [] for f in 'FB'}
    th = []
    pads = []
    for fp in kx['footprints']:
        for f, ps in fp['cy'].items():
            g = mp(ps)
            cy[f].append(g)
            if fp['locked'] or fp['ref'] in lock_refs:
                locked_cy[f].append(g)
        for p in fp['pads']:
            g = mp(p['poly'])
            if p['th']:
                th.append(g)
            pads.append((fp['ref'], p['pad'], p['net'], set(p['layers']), g))
    keep = {f: unary_union([mp(r['poly']) for r in kr if r['footprints'] and f'{f}.Cu' in r['layers']]) for f in 'FB'}
    sn = slots_now()
    sl, b3 = slots_long()
    thu = unary_union(th)
    kcon = k_connectors()
    kcu = unary_union(list(kcon.values()))
    free = {}
    for variant, slots in (('slots_now', sn), ('slots_lengthened', sl)):
        su = unary_union(list(slots.values()))
        free[variant] = {}
        for f in 'FB':
            cu = unary_union(cy[f])
            occ = unary_union([cu, thu, keep[f], su] + ([kcu] if f == 'B' else []))
            fr = outline.difference(occ)
            free[variant][f'{f}.Cu'] = {'free_mm2': round(fr.area, 1), 'courtyards_mm2': round(outline.intersection(cu).area, 1),
                                        'locked_hardware_courtyards_mm2': round(outline.intersection(unary_union(locked_cy[f])).area, 1),
                                        'keepouts_mm2': round(outline.intersection(keep[f]).area, 1),
                                        'slots_mm2': round(outline.intersection(su).area, 1),
                                        'k_link_connectors_mm2': round(outline.intersection(kcu).area, 1) if f == 'B' else 0.0,
                                        'through_hole_pads_mm2': round(outline.intersection(thu).area, 3),
                                        'largest_free_piece_mm2': round(max((g.area for g in getattr(fr, 'geoms', [fr])), default=0), 1),
                                        'pieces_over_25_mm2': sum(1 for g in getattr(fr, 'geoms', [fr]) if g.area >= 25)}
    # item 2
    inst = {}
    import re
    pat = re.compile(r'_([A-Z0-9]+)_JR\.kicad_sch$')
    for fp in sx['footprints']:
        m = pat.search(fp['sheet'])
        inst[fp['ref']] = m.group(1) if m else 'none'
    need = defaultdict(lambda: {'parts': 0, 'F.Cu': 0.0, 'B.Cu': 0.0, 'pins': Counter()})
    rails = {'+12V', '-12V', '+5V'}
    for fp in sx['footprints']:
        n = need[inst[fp['ref']]]
        n['parts'] += 1
        for f, ps in fp['cy'].items():
            n[f'{f}.Cu'] += mp(ps).area
        for p in fp['pads']:
            k = 'no net' if not p['net'] or p['net'].startswith('unconnected') else 'ground' if p['net'] in ('AGND', 'GND') else 'rail' if p['net'] in rails else 'signal'
            n['pins'][('th ' if p['th'] else 'smd ') + k] += 1
    gone = set(plan['removed_refs'])
    c6 = json.loads((C4 / 'route/stage2/rec-6-fanout.json').read_text())
    st0 = json.loads((C4 / 'stage0.json').read_text())
    vs = defaultdict(Counter)
    for p in c6['pins']:
        if p['part'] in gone:
            vs[inst[p['part']]][('signal' if p['class'] == 'Default' else 'rail or ground') + (' sited' if p.get('sited') else ' not sited')] += 1
    for pr in st0['item7_critical_nets']['bypass_pairs_M1']['pairs']:
        if pr['cap'] in gone or pr['ic'] in gone:
            vs[inst[pr['cap']]]['M1 plane via'] += 1
    blocks = {}
    for b in sorted(need):
        n = need[b]
        blocks[b] = {'parts': n['parts'], 'courtyard_mm2': {'F.Cu': round(n['F.Cu'], 1), 'B.Cu': round(n['B.Cu'], 1)},
                     'pins': dict(sorted(n['pins'].items())), 'via_sites_C4': dict(sorted(vs[b].items()))}
    tot = {'parts': sum(v['parts'] for v in blocks.values()),
           'courtyard_mm2': {f: round(sum(v['courtyard_mm2'][f] for v in blocks.values()), 1) for f in ('F.Cu', 'B.Cu')},
           'via_sites_C4': dict(sum((Counter(v['via_sites_C4']) for v in blocks.values()), Counter()))}
    # item 4
    tree = STRtree([p[4] for p in pads])
    cys = [(fp['ref'], f, mp(ps)) for fp in kx['footprints'] for f, ps in fp['cy'].items()]
    ctree = STRtree([c[2] for c in cys])
    allslots = {**sl}
    ol_in = outline.buffer(-WEB)

    def conflicts(d):
        x = J702001[0] - d
        y = J702001[1]
        s = LineString([(x, y - 21.5 / 2), (x, y + 21.5 / 2)]).buffer(0.75)
        kc = box(x - 9.45 - 3.05, y - 12.8, x - 9.45 + 3.05, y + 12.8)
        out = []
        if not ol_in.contains(s):
            out.append('slot within 2.0 mm of the outline')
        if not outline.contains(kc):
            out.append('K connector box outside the outline')
        for k in ctree.query(s):
            if cys[k][2].intersects(s):
                out.append(f'slot meets {cys[k][1]} courtyard {cys[k][0]}')
        for k in tree.query(s.buffer(0.2)):
            if pads[k][4].distance(s) < 0.2:
                out.append(f'slot within 0.2 mm of pad {pads[k][0]}.{pads[k][1]}')
        for k in ctree.query(kc):
            if cys[k][1] == 'B' and cys[k][2].intersection(kc).area > 1e-6:
                out.append(f'K connector box meets B courtyard {cys[k][0]}')
        for f in 'FB':
            if keep[f].intersects(s):
                out.append(f'slot meets a {f}.Cu footprint keep-out')
        if keep['B'].intersects(kc):
            out.append('K connector box meets a B.Cu keep-out')
        for ln, g in allslots.items():
            if g.distance(s) < WEB:
                out.append(f'web under 2.0 mm to slot {ln}')
            if g.intersects(kc):
                out.append(f'K connector box meets slot {ln}')
        for ln, g in kcon.items():
            if g.intersection(kc).area > 1e-6:
                out.append(f'K connector box meets the K connector of {ln}')
            if g.intersects(s):
                out.append(f'slot meets the K connector of {ln}')
        web = min(g.distance(s) for g in allslots.values())
        return {'d_mm': d, 'web_to_nearest_slot_mm': round(web, 3), 'slot_centre': [round(x, 4), y], 'slot_core': [[round(x, 4), y - 10.75], [round(x, 4), y + 10.75]],
                'k_connector_box': [round(x - 12.5, 4), y - 12.8, round(x - 6.4, 4), y + 12.8], 'conflicts': sorted(set(out))}
    first = conflicts(9.75)
    cand = None
    d = 9.75
    while d <= 45.0:
        c = conflicts(d)
        if not c['conflicts']:
            cand = c
            break
        d = round(d + 0.25, 2)
    scan = [conflicts(round(9.75 + 0.25 * i, 2)) for i in range(int((45 - 9.75) / 0.25) + 1)]
    scan_rows = [{'d_mm': c['d_mm'], 'conflicts': len(c['conflicts']),
                  'with_other_links': sum(1 for x in c['conflicts'] if 'slot ' in x and 'JR-K' in x or 'K connector of' in x or 'web under' in x),
                  'with_parts_or_keepouts': sum(1 for x in c['conflicts'] if 'courtyard' in x or 'pad ' in x or 'keep-out' in x),
                  'outline': sum(1 for x in c['conflicts'] if 'outline' in x)} for c in scan]
    free_of_links = [c for c in scan if not any('K connector of' in x or 'web under' in x or ('slot meets' in x and 'JR-K' in x) for x in c['conflicts'])]
    best_part = min(free_of_links, key=lambda c: (len(c['conflicts']), c['d_mm'])) if free_of_links else None
    best = min((conflicts(round(9.75 + 0.25 * i, 2)) for i in range(int((45 - 9.75) / 0.25) + 1)), key=lambda c: (len(c['conflicts']), c['d_mm']))
    out = {'status': 'UNVALIDATED DRAFT; scratch census, not a proposal', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'k_board': kx['board'], 'k_outline_mm2': round(outline.area, 1), 'k_footprints': len(kx['footprints']),
           'free_area': free, 'need': {'per_block': blocks, 'total': tot},
           'need_against_free': {v: {f: round(tot['courtyard_mm2'][f] / free[v][f]['free_mm2'], 3) for f in ('F.Cu', 'B.Cu')} for v in free},
           'l08_slot': {'at_d_9_75': first, 'clear_candidate': cand, 'fewest_conflicts': best, 'fewest_conflicts_clear_of_other_links': best_part, 'scan': scan_rows,
                        'note': 'K panel frame = KiCad frame - (100, 50); the K connector is listed, not placed'}}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'free': free, 'need_total': tot, 'ratio': out['need_against_free'],
                      'l08': {'first': len(first['conflicts']), 'cand': cand and cand['d_mm'], 'best': [best['d_mm'], best['conflicts'][:6]]}}, indent=0)[:4000])


if __name__ == '__main__':
    main(*sys.argv[1:5])
