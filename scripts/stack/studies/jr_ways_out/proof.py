"""JR block relief study (DS-327) stage 3 (and stage 4 items 1 to 3 for K): proof per level against the unchanged base.

Usage: proof.py KEY BASE_PROOF_DIR LEVELS.json DEMAND.json|- OUT.json LEVEL:PROOF_DIR:APPLY_RECORD|-[:TRIAL_DIR] ...
(level 0 with APPLY_RECORD - is the base itself, which carries the base trial)
KEY jr or k. BASE_PROOF_DIR and each PROOF_DIR hold proof_oracle.sh's records of one board folder (fp.json,
oracle.json, extract.json, metrics.json, drc/drc-summary.json, census.json). Host python (study venv). Per level:
 1 Geometry. Courtyard overlaps between parts on one face (KiCad's courtyards of the scratch board, shapely; and the
   native DRC courtyards_overlap count); every moved part's courtyard area outside its region instance not larger than on
   the base; every footprint not in the move list at the base pose, and no fixed part (lock, FH12, joint parts, holes,
   terminals, parts outside the five families) in the list; apply_moves.py's comparison (nets, pads, rules, zones and rule
   areas identical); the FH12 footprints identical to the base in pose, courtyard and pads, so that T1 to T3 (which read
   only FH12 courtyards and pads between FH12 parts) are as on the base; native DRC with 0 parity items and no
   error-severity item that the base does not have (type and item descriptions).
 2 Guards (rb_lib.guards on KiCad's own extracts of the scratch board and the base), per instance.
 3 Via sites: the census totals (free and greedy at 1.0, 2.0 and 3.0 mm), the set pins with no site alone (no free site)
   at each reach, stacked different-net pairs.
 4 Free area: per 5 mm cell (board frame, floor) and face, inside the regions that hold "no channel" edges (stage 1), the
   share of the cell-and-region area not covered by a courtyard or a pad of that face.
 5 The fan-out trial figures (trial_figures in proof): escapes, M1 pairs, M2 nodes, class 6 connections and the pins left
   unsited by class and cause.
Unvalidated draft tooling.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import box
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import levels as LV  # noqa: E402

ROOT = L.ROOT
C = ROOT / '.circuit-cache'
CELL = 5.0
NAMES = LV.NAMES


def board(key, d):
    name, copy = NAMES[key]
    d = Path(d)
    return L.Board(name, C / copy, d / 'fp.json', d / 'oracle.json', d / 'extract.json', ROOT / 'design/grid/placements.lock.json')


def overlaps(B):
    out = []
    for side in ('F.Cu', 'B.Cu'):
        refs = sorted(r for r, p in B.parts.items() if side in p['cy'])
        gs = [B.parts[r]['cy'][side] for r in refs]
        t = STRtree(gs)
        for i, r in enumerate(refs):
            for j in t.query(gs[i]):
                if j <= i:
                    continue
                if L.touch(gs[i], gs[j]):   # KiCad counts a shared courtyard edge as an overlap
                    out.append({'face': side, 'a': r, 'b': refs[j], 'area_mm2': round(gs[i].intersection(gs[j]).area, 6)})
    return out


def outside(B, r):
    p = B.parts[r]
    reg = B.regions.get(p['instance'], {})
    return sum(g.area if reg.get(s) is None else g.difference(reg[s]).area for s, g in p['cy'].items())


def fh12_sig(B):
    out = {}
    for r, p in B.parts.items():
        if r.startswith('J7') and len(r) == 7:
            out[r] = (p['side'], [round(v, 4) for v in p['xy']], p['rot'],
                      {s: round(g.area, 6) for s, g in p['cy'].items()}, {s: [round(v, 4) for v in g.bounds] for s, g in p['cy'].items()},
                      sorted((q['pad'], q['net'], [round(v, 4) for v in q['c']], q['layers']) for q in p['pads']))
    return out


def drc(d):
    s = json.loads((Path(d) / 'drc/drc-summary.json').read_text())
    errs = Counter(json.dumps([e['type'], e['description'], sorted(e['items'])]) for e in s['errors'])
    return s, errs


def census_fig(d):
    c = json.loads((Path(d) / 'census.json').read_text())
    t = c['totals']
    n = c['counts']['set_size']
    return {'set_pins': n, 'free': {k: t[f'free_{k}'] for k in ('1.0', '2.0', '3.0')}, 'greedy': {k: t[f'greedy_{k}'] for k in ('1.0', '2.0', '3.0')},
            'no_site_alone': {k: n - t[f'free_{k}'] for k in ('1.0', '2.0', '3.0')},
            'stacked_pairs': c['stacked_pairs']['count'], 'stacked_different_net': c['stacked_pairs']['different_net'],
            'board_sha256': c['board_sha256'], 'consistency': c['consistency']}, c


def free_area(B, regions):
    out = []
    for inst in sorted(regions, key=L.natural):
        for side in ('F.Cu', 'B.Cu'):
            reg = B.regions.get(inst, {}).get(side)
            if reg is None or reg.is_empty:
                continue
            cov = [p['cy'][side] for p in B.parts.values() if side in p['cy']]
            cov += [q['g'] for p in B.parts.values() for q in p['pads'] if q['g'] is not None and side in q['layers']]
            covered = unary_union([g for g in cov if g.intersects(reg)])
            x0, y0, x1, y1 = reg.bounds
            for i in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
                for j in range(int(math.floor(y0 / CELL)), int(math.floor(y1 / CELL)) + 1):
                    cell = box(i * CELL, j * CELL, (i + 1) * CELL, (j + 1) * CELL).intersection(reg)
                    if cell.area < 1e-6:
                        continue
                    fr = cell.difference(covered).area
                    out.append({'region': inst, 'face': side, 'cell_mm': [i * CELL, j * CELL], 'area_mm2': round(cell.area, 4),
                                'free_mm2': round(fr, 4), 'free_share': round(fr / cell.area, 4)})
    return out


def trial_figures(t):
    t = Path(t)
    s = t / 'route/stage2'
    out = {'trial_dir': str(t)}
    if Path(str(t) + '.skipped').exists():
        out['status'] = 'NOT RUN: ' + Path(str(t) + '.skipped').read_text().strip()
        return out
    if not (s / 'rec-6-fanout.json').exists():
        out['status'] = 'NOT COMPLETE'
        out['classes_present'] = sorted(p.name for p in s.glob('rec-*.json')) if s.exists() else []
        return out
    r1 = json.loads((s / 'rec-1-escapes.json').read_text())
    r2 = json.loads((s / 'rec-2-m1.json').read_text())
    r3 = json.loads((s / 'rec-3-m2.json').read_text())
    r6 = json.loads((s / 'rec-6-fanout.json').read_text())
    un = [p for p in r6['pins'] if p.get('sited') is False and 'skipped' not in p]
    out.update({'status': 'COMPLETE', 'escapes': f"{len(r1['lands']) - len(r1['failed'])} of {len(r1['lands'])}",
                'escape_signal_vias': sum(1 for l in r1['lands'] if l['kind'] == 'signal' and l.get('via')),
                'm1': f"{len(r2['pairs']) - len(r2['link_failed'])} of {len(r2['pairs'])}", 'm1_via_failed': len(r2['via_failed']),
                'm2_nodes': len(r3['nodes']), 'm2_nodes_complete': sum(1 for x in r3['nodes'] if x['complete']),
                'class6_connections': r6['connections'], 'class6_completed': r6['completed'], 'class6_open_by_cause': r6['open_by_cause'],
                'unsited_pins': len(un), 'unsited_by_class': dict(sorted(Counter(p['class'] for p in un).items())),
                'unsited_signal_pins': sum(1 for p in un if p['class'] == 'Default'),
                'unsited_by_cause': dict(sorted(Counter((p['cause']['main_cause']['kind'] + (' (own part)' if p['cause']['main_cause'].get('own_part') else ''))
                                                         for p in un).items())),
                'drc_after_class': {}})
    for n in range(1, 7):
        d = json.loads((s / f'drc-{n}/drc-summary.json').read_text())
        out['drc_after_class'][str(n)] = {'error_items': d['rule_errors'], 'parity_items': d['schematic_parity_issues'],
                                          'unconnected': d.get('unconnected_items'), 'per_type': d['per_type']}
    if (t / 'wall.txt').exists():
        out['wall'] = (t / 'wall.txt').read_text().strip()
    return out


def main(key, base_d, levels_p, demand_p, out_p, *specs):
    B0 = board(key, base_d)
    lv = json.loads(Path(levels_p).read_text())
    demand = json.loads(Path(demand_p).read_text()) if demand_p != '-' else None
    nc_regions = sorted({r['region'] for r in demand['no_channel_by_region'] if r['region'] in B0.regions}, key=L.natural) if demand else \
        sorted(B0.regions, key=L.natural)
    ov0 = overlaps(B0)
    d0, e0 = drc(base_d)
    cf0, _ = census_fig(base_d)
    fh0 = fh12_sig(B0)
    fa0 = free_area(B0, nc_regions)
    res = {'schema_version': 1, 'brief': 'DS-327 Revision 1, JR block relief study, stage 3' if key == 'jr' else 'DS-327 stage 4, K carry-over',
           'status': 'UNVALIDATED DRAFT; scratch boards, not candidates', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'base': {'board_sha256': cf0['board_sha256'], 'courtyard_overlaps': len(ov0), 'drc': {k: d0[k] for k in ('rule_errors', 'schematic_parity_issues', 'per_type')},
                    'census': cf0, 'metrics': None,
                    'free_area_regions': nc_regions, 'free_area': fa0},
           'levels': {}}
    m0 = json.loads((Path(base_d) / 'metrics.json').read_text())
    res['base']['metrics'] = {'M1': f"{m0['M1']['met']} of {m0['M1']['pairs']}", 'M2': f"{m0['M2']['met']} of {m0['M2']['pads']}",
                              'M3': f"{m0['M3']['met_movable']} of {m0['M3']['counted_movable']}"}
    for spec in specs:
        parts = spec.split(':')
        level, d, apply_p = parts[0], parts[1], parts[2]
        trial = parts[3] if len(parts) > 3 else None
        Bx = board(key, d)
        if apply_p == '-':   # the unchanged base itself (level 0): no move list
            ap = {'verdict': 'PASS', 'unchanged': 'the base itself'}
            mv = {}
        else:
            ap = json.loads(Path(apply_p).read_text())
            mv = json.loads(Path(ap['moves'] if Path(ap['moves']).is_absolute() else ROOT / ap['moves']).read_text())['moves']
        ovx = overlaps(Bx)
        base_pairs = {(o['face'], o['a'], o['b']) for o in ov0}
        new_ov = [o for o in ovx if (o['face'], o['a'], o['b']) not in base_pairs]
        region_worse = [{'ref': r, 'base_mm2': round(outside(B0, r), 4), 'now_mm2': round(outside(Bx, r), 4)} for r in sorted(mv, key=L.natural)
                        if outside(Bx, r) > outside(B0, r) + 1e-6]
        fixed_in_list = [r for r in mv if not B0.movable(r)[0]]
        unmoved_changed = [r for r in B0.parts if r not in mv and (B0.parts[r]['xy'] != Bx.parts[r]['xy'] or B0.parts[r]['side'] != Bx.parts[r]['side']
                                                                     or B0.parts[r]['rot'] != Bx.parts[r]['rot'])]
        fhx = fh12_sig(Bx)
        dx, ex = drc(d)
        new_err = sorted((ex - e0).elements())
        dc = dx.get('per_type', {}).get('courtyards_overlap/error', 0) + dx.get('per_type', {}).get('courtyards_overlap/warning', 0)
        dc0 = d0.get('per_type', {}).get('courtyards_overlap/error', 0) + d0.get('per_type', {}).get('courtyards_overlap/warning', 0)
        geo = {'courtyard_overlaps': len(ovx), 'new_courtyard_overlaps': new_ov, 'drc_courtyards_overlap': dc, 'base_drc_courtyards_overlap': dc0,
               'moved_parts': len(mv), 'face_changes': sum(1 for m in mv.values() if m.get('flip')),
               'moved_parts_region_worse': region_worse, 'fixed_parts_in_move_list': fixed_in_list,
               'unmoved_parts_changed': unmoved_changed, 'apply_record_verdict': ap['verdict'], 'apply_unchanged': ap['unchanged'],
               'fh12_identical_to_base': fhx == fh0, 'fh12_parts': len(fh0),
               'T1_T3': 'as on the base: T1 to T3 read only FH12 courtyards and pads between FH12 parts, identical to the base' if fhx == fh0 else 'CHANGED',
               'drc': {'parity_items': dx['schematic_parity_issues'], 'error_items': dx['rule_errors'], 'base_error_items': d0['rule_errors'],
                       'new_error_items': [json.loads(x) for x in new_err], 'per_type': dx['per_type']}}
        geo['pass'] = (not new_ov and not region_worse and not fixed_in_list and not unmoved_changed and ap['verdict'] == 'PASS' and fhx == fh0
                       and dx['schematic_parity_issues'] == 0 and not new_err and dc <= dc0 and len(ovx) == 0)
        io = LV.FE.load_io()
        ok, fails, fig, per = LV.guards_by_instance(B0, None, B0.extract, Bx.extract, io)
        cfx, _ = census_fig(d)
        row = {'geometry': geo, 'guards': {'pass': ok, 'figures': fig, 'failures_by_instance': per, 'failures': fails},
               'census': cfx, 'census_delta': {'free': {k: cfx['free'][k] - cf0['free'][k] for k in cfx['free']},
                                               'greedy': {k: cfx['greedy'][k] - cf0['greedy'][k] for k in cfx['greedy']},
                                               'no_site_alone': {k: cfx['no_site_alone'][k] - cf0['no_site_alone'][k] for k in cfx['no_site_alone']},
                                               'stacked_different_net': cfx['stacked_different_net'] - cf0['stacked_different_net']},
               'free_area': free_area(Bx, nc_regions)}
        fa_b = {(x['region'], x['face'], tuple(x['cell_mm'])): x['free_share'] for x in fa0}
        row['free_area_cells_changed'] = sum(1 for x in row['free_area'] if abs(x['free_share'] - fa_b.get((x['region'], x['face'], tuple(x['cell_mm'])), 0)) > 1e-4)
        if trial:
            row['trial'] = trial_figures(trial)
        res['levels'][level] = row
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(key, {lvl: {'geometry': r['geometry']['pass'], 'guards': r['guards']['pass'], 'free2': r['census']['free']['2.0'],
                      'trial_unsited_signal': r.get('trial', {}).get('unsited_signal_pins')} for lvl, r in res['levels'].items()})


if __name__ == '__main__':
    main(*sys.argv[1:])
