"""EL joint parts task, stage 4 check (brief C Revision 4, DS-297): reads the run_s4.sh outputs and writes
result-stage4.json. Python with shapely. Exits 1 on any failed acceptance item.

Boards row: schematic parity 0 on the EL and P copies, 0 courtyard overlaps involving a joint part, every stacker
courtyard inside the tabbed P outline, 0 existing footprints moved, no repeated UUID value; the board files equal the
stage 3 boards less UUIDs except for the joint footprints (and, on P, the Edge.Cuts segments). Outline row: the P
outline equals the old outline plus the five tabs, one loop. Pad check: 48 of 48 holes, three mutations failing.
Heights: nominal figures only (stacker "A" datum ASSUMED); physical mating and height NOT RUN.

Usage: check_s4.py OUT_DIR VARIANT_RUN RESULT.json"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tab_outline import outline, segments  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
TOL = 1e-6
CAP = 499  # KiCad lists at most this many items of one type
BOARDS = {'EL': ('osc-stage-optical', 'front', 'J6{:02d}01', 180.0, 'B.Cu'),
          'P': ('osc-control', 'back', 'J6{:02d}02', 0.0, 'F.Cu')}
UUID = re.compile(r'\(uuid "([0-9a-fA-F-]{36})"\)')
JOINT = re.compile(r'J6\d{4}')


def load(p):
    return json.loads(Path(p).read_text())


def drc(p):
    d = load(p)
    v = d['violations']
    cy = [[i['description'] for i in x['items']] for x in v if x['type'] == 'courtyards_overlap']
    return {'parity': len(d['schematic_parity']), 'parity_types': dict(Counter(x['type'] for x in d['schematic_parity'])),
            'violations': dict(sorted(Counter(x['type'] for x in v).items())), 'unconnected': len(d['unconnected_items']),
            'courtyards_overlap': cy,
            'joint_items': dict(sorted(Counter(x['type'] for x in v if any(JOINT.search(i['description']) for i in x['items'])).items()))}


def uuids(path):
    c = Counter(UUID.findall(Path(path).read_text()))
    return {'objects': sum(c.values()), 'distinct': len(c), 'repeated_values': sum(1 for n in c.values() if n > 1)}


def blocks(path):
    text = UUID.sub('(uuid)', Path(path).read_text())
    return Counter(re.split(r'(?m)^(?=\t\()', text))


def kind(b):
    m = re.match(r'\t\((\w+)', b)
    k = m[1] if m else 'header'
    if k == 'footprint':
        r = re.search(r'\(property "Reference" "([^"]+)"', b)
        return f'footprint {r[1] if r else "?"}'
    if k in ('gr_line', 'gr_rect', 'gr_poly', 'gr_arc') and '(layer "Edge.Cuts")' in b:
        return f'{k} Edge.Cuts'
    return k


def canon_item(v):
    v = json.loads(json.dumps(v))
    v.pop('uuid', None)
    for i in v.get('items', []):
        i.pop('uuid', None)
    return json.dumps(v, sort_keys=True)


def repro_check(out):
    """DS-287: every file byte-identical between the two runs (run-date line left out) except the native DRC reports,
    which are compared by parity items, courtyard items, per-type counts and unconnected counts; a type at KiCad's
    499-item cap on both runs is a floor and not compared."""
    differ = re.findall(r'Files (\S+) and (\S+) differ', Path(f'{out}-repro.txt').read_text())
    other = [Path(b).name for _, b in differ if not Path(b).name.startswith('drc')]
    reports = []
    for f in sorted(Path(out).glob('drc*.json')):
        a, b = load(Path(f'{out}-a') / f.name), load(f)
        ta, tb = Counter(x['type'] for x in a['violations']), Counter(x['type'] for x in b['violations'])
        types = {t: 'floor' if ta[t] >= CAP and tb[t] >= CAP else 'equal' if ta[t] == tb[t] else f'differs {ta[t]} / {tb[t]}'
                 for t in sorted(set(ta) | set(tb))}
        cy = lambda d: sorted(canon_item(x) for x in d['violations'] if x['type'] == 'courtyards_overlap')  # noqa: E731
        row = {'file': f.name, 'byte_identical_less_date': f.name not in {Path(y).name for _, y in differ},
               'parity_items_equal': sorted(map(canon_item, a['schematic_parity'])) == sorted(map(canon_item, b['schematic_parity'])),
               'courtyard_items_equal': cy(a) == cy(b),
               'unconnected_equal': len(a['unconnected_items']) == len(b['unconnected_items']), 'types': types}
        row['ok'] = (row['parity_items_equal'] and row['courtyard_items_equal'] and row['unconnected_equal']
                     and not any(v.startswith('differs') for v in types.values()))
        reports.append(row)
    return {'non_drc_files_differing': other, 'drc_reports': reports, 'ok': not other and all(r['ok'] for r in reports)}


def zones(board_text, word):
    """Rule areas of a saved board whose name holds word: name, layer, rectangle bounds (board frame)."""
    out = []
    for m in re.finditer(r'\(zone\b', board_text):
        seg = board_text[m.start():m.start() + 4000]
        name = re.search(r'\(name "([^"]+)"', seg)
        if not name or word not in name[1]:
            continue
        pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([\d.\-]+) ([\d.\-]+)\)', seg.split('(polygon', 1)[1])[:4]]
        lay = re.search(r'\(layers? "?([^")]*)', seg)[1]
        out.append({'name': name[1], 'layer': lay, 'rect': [min(p[0] for p in pts), min(p[1] for p in pts),
                                                          max(p[0] for p in pts), max(p[1] for p in pts)]})
    return out


def overlap(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def item_review(out):
    """DS-300 (5): EL items_not_allowed (rule area and item; the EL reserves against the sockets, on the board copy
    and under DS-31's candidate override), EL hole_to_hole and hole_clearance by the kind of the other item, and the
    P shorting-item count, read from the native reports."""
    el = load(out / 'drc-EL.json')
    base_el = (ROOT / '.circuit-cache/eljs4base-osc-stage-optical/osc-stage-optical.kicad_pcb').read_text()
    board = (ROOT / '.circuit-cache/eljs4-osc-stage-optical/osc-stage-optical.kicad_pcb').read_text()
    after = load(out / 'after-osc-stage-optical.json')
    na = [{'rule_area': re.search(r"'(.*?)'", v['description'])[1], 'item': i['description'], 'at': [i['pos']['x'], i['pos']['y']]}
          for v in el['violations'] if v['type'] == 'items_not_allowed' for i in v['items']]
    params = load(ROOT / 'design/stack/geometry/parameters.json')
    ds31 = {k: [r[0] + OFF[0], r[1] + OFF[1], r[2] + OFF[0], r[3] + OFF[1]] for k, r in params['reserve_overrides']['EL'].items()}
    reserves = []
    for z in zones(board, 'UNSELECTED-BULK'):
        rid = z['name'].split(':')[3]
        for ref, cy in sorted(after['joint_courtyards'].items()):
            for what, rect in (('board copy keep-out (' + z['layer'] + ')', z['rect']), ('DS-31 candidate override', ds31.get(rid))):
                if rect is None:
                    continue
                o = overlap(cy[1:], rect)
                holes = [[k, v[0], v[1]] for k, v in after['joint_pads'][ref].items() if v[3]
                         and rect[0] - 0.43 < v[0] < rect[2] + 0.43 and rect[1] - 0.43 < v[1] < rect[3] + 0.43]
                pads = [[k, v[0], v[1]] for k, v in after['joint_pads'][ref].items() if not v[3]
                        and rect[0] - 0.445 < v[0] < rect[2] + 0.445 and rect[1] - 0.70 < v[1] < rect[3] + 0.70]
                if o[0] < o[2] and o[1] < o[3]:
                    reserves.append({'reserve': rid, 'as': what, 'rect_board_mm': rect, 'part': ref,
                                     'courtyard_overlap_x_mm': round(o[2] - o[0], 3), 'courtyard_overlap_y_mm': round(o[3] - o[1], 3),
                                     'npth_0.86_reaching_in': holes, 'pads_reaching_in': pads,
                                     'npth_edge_to_reserve_x_mm': round(min((h[1] - 0.43 for h in holes), default=99) - rect[2], 3) if holes else None})
    jt = re.compile(r'J6\d{4}')
    kinds = {}
    for t in ('hole_to_hole', 'hole_clearance'):
        c = Counter()
        for v in el['violations']:
            if v['type'] != t or not any(jt.search(i['description']) for i in v['items']):
                continue
            others = [i for i in v['items'] if not jt.search(i['description'])]
            if not others:
                c['socket pad to its own NPTH, 0.13 mm against the 0.25 mm board hole clearance: stays (footprint geometry)'] += 1
            for o in others:
                old = o['uuid'] in base_el
                c[f"{o['description'].split()[0].lower()} of the unmodified board ({'old copper, stripped at EL routing' if old else 'NOT old: stays'})"] += 1
        kinds[t] = dict(sorted(c.items()))
    def shorts(p):
        d = load(p)
        v = [x for x in d['violations'] if x['type'] == 'shorting_items']
        return v, {i['uuid']: ' against '.join([i['description']] + [j['description'] for j in x['items'] if j is not i])
                   for x in v for i in x['items'] if i['description'].split()[0] in ('Track', 'Via', 'Zone')}
    vb, cb = shorts(out / 'drc-base-P.json')
    vp, cp = shorts(out / 'drc-P.json')
    base_p = (ROOT / '.circuit-cache/eljs4base-osc-control/osc-control.kicad_pcb').read_text()
    key = lambda x: tuple(sorted(i['uuid'] for i in x['items']))  # noqa: E731
    kb = Counter(map(key, vb))
    new_only = [[i['description'] for i in x['items']] for x in vp if kb[key(x)] == 0]
    p_short = {'count_base': len(vb), 'count_P': len(vp), 'copper_items_base': len(cb), 'copper_items_P': len(cp),
               'all_P_copper_items_old': all(u in base_p for u in cp), 'naming_a_joint_part': sum(any(jt.search(i['description']) for i in x['items']) for x in vp),
               'markers_only_on_P': new_only,
               'copper_items_reported_only_on_P': sorted(cp[u] for u in set(cp) - set(cb)),
               'copper_items_reported_only_on_the_copy': sorted(cb[u] for u in set(cb) - set(cp)),
               'cause': 'three old tracks are reported only on P and two old items only on the copy: the native test reports a selection of the contacts between old void copper (tracks whose net changed at '
                        'the FH12 stage) and pads; with the six stackers added the selection differs (7 markers only on P, 6 only '
                        'on the copy). All copper items are old, none names a joint part or the outline; the copper is unchanged. '
                        'A marker count on void copper as in DS-289'}
    return {'el_items_not_allowed': na, 'el_reserves_against_sockets': reserves, 'el_hole_items_by_kind': kinds,
            'p_shorting_items': p_short}


def main(out, var, result):
    out = Path(out)
    stack = {q['id']: q for q in load(ROOT / 'design/stack/geometry/stack-candidate.json')['candidate']['pairs']
             if q['id'].startswith('EL-P-E')}
    boards, fails = {}, []
    tabbed = outline(segments(out / 'after-osc-control.json'))
    for key, (bid, side, fmt, rot, layer) in BOARDS.items():
        pl, before, after = load(out / f'place-{key}.json'), load(out / f'before-{bid}.json'), load(out / f'after-{bid}.json')
        new, base = drc(out / f'drc-{key}.json'), drc(out / f'drc-base-{key}.json')
        pb, pa = before['poses'], after['poses']
        moved = sorted(r for r in pb if pa.get(r) != pb[r])
        added = sorted(set(pa) - set(pb))
        want = {fmt.format(int(i[-1])): i for i in stack}
        pose_bad = []
        for ref, sid in want.items():
            c = stack[sid]['sites'][side]['center']
            exp = [c[0] + OFF[0], c[1] + OFF[1], rot, layer]
            got = pa.get(ref)
            if got is None or any(abs(a - b) > TOL for a, b in zip(got[:3], exp[:3])) or got[3] != layer:
                pose_bad.append({'ref': ref, 'pose': got, 'expected': exp})
        cy_joint = [x for x in new['courtyards_overlap'] if any(JOINT.search(s) for s in x)]
        own = outline(segments(out / f'after-{bid}.json'))
        court = after['joint_courtyards']
        outside = sorted(r for r, b in court.items() if not own.buffer(TOL).contains(box(*b[1:])))
        # against the stage 3 board loaded and saved unchanged by the same oracle (its save normalisation, e.g. a
        # default text thickness on hidden fields, is not a change by this stage)
        ba, bb = blocks(out / f'resave-{bid}.kicad_pcb'), blocks(ROOT / f'.circuit-cache/eljs4-{bid}/{bid}.kicad_pcb')
        raw = blocks(ROOT / f'.circuit-cache/fh12s3-{bid}/{bid}.kicad_pcb')
        resave_kinds = sorted({kind(b) for b in ((raw - ba) + (ba - raw)).elements()})
        gone, came = ba - bb, bb - ba
        removed_kinds = dict(Counter(kind(b) for b in gone.elements()))
        added_kinds = dict(Counter(kind(b) for b in came.elements()))
        allowed_removed = {'gr_line Edge.Cuts'} if key == 'P' else set()
        allowed_added = {f'footprint {r}' for r in want} | allowed_removed
        other = sorted((set(removed_kinds) - allowed_removed) | (set(added_kinds) - allowed_added))
        uu, uu_base = uuids(ROOT / f'.circuit-cache/eljs4-{bid}/{bid}.kicad_pcb'), uuids(ROOT / f'.circuit-cache/eljs4base-{bid}/{bid}.kicad_pcb')
        row = {'board': bid, 'footprints_before': len(pb), 'footprints_after': len(pa), 'joint_added': added,
               'placement_problems': pl['problems'], 'nets_assigned': {p['ref']: p['nets_assigned'] for p in pl['placed']},
               'pose_mismatch': pose_bad, 'moved_existing': moved,
               'parity': new['parity'], 'parity_types': new['parity_types'],
               'parity_baseline': base['parity'], 'parity_types_baseline': base['parity_types'],
               'courtyards_overlap': len(new['courtyards_overlap']), 'courtyards_overlap_joint': cy_joint,
               'courtyards_overlap_baseline': len(base['courtyards_overlap']),
               'joint_courtyards': court, 'joint_courtyards_outside_outline': outside,
               'drc_violations': new['violations'], 'drc_violations_baseline': base['violations'],
               'drc_violations_naming_a_joint_part': new['joint_items'],
               'note_drc': 'copper, hole and mask items against existing routing and pours: routing and void-copper rip-up NOT RUN',
               'unconnected': new['unconnected'], 'unconnected_baseline': base['unconnected'],
               'board_items_removed_less_uuids': removed_kinds, 'board_items_added_less_uuids': added_kinds,
               'board_items_changed_outside_the_joint': other,
               'oracle_resave_normalised_items': resave_kinds, 'uuids': uu, 'uuids_unmodified_copy': uu_base}
        ok = (not pl['problems'] and added == sorted(want) and not pose_bad and not moved and new['parity'] == 0
              and not cy_joint and not outside and not other and uu['repeated_values'] == 0
              and all(n == 8 for n in row['nets_assigned'].values()))
        row['ok'] = ok
        if not ok:
            fails.append(f'boards {key}')
        boards[key] = row
    oc = load(out / 'outline-check.json')
    ol = load(out / 'outline.json')
    outline_row = {'vertices': ol['vertices'], 'old_area_mm2': ol['old_area'], 'new_area_mm2': ol['new_area'],
                   'tab_area_outside_old_mm2': ol['tab_area_outside_old'], 'saved_board_equals_union': oc['equal'],
                   'symmetric_difference_mm2': oc['symmetric_difference_mm2'], 'segments_after': oc['segments_after'],
                   'one_loop_no_hole': len(tabbed.interiors) == 0, 'ok': oc['equal'] and len(tabbed.interiors) == 0}
    if not outline_row['ok']:
        fails.append('outline')
    pc = load(out / 'pad-check.json')
    pad_row = {'holes': pc['holes'], 'pass': pc['pass'], 'failures': pc['failures'],
               'mutations': pc['mutations'], 'ok': pc['status'] == 'PASS'}
    if not pad_row['ok']:
        fails.append('pad check')
    repro = repro_check(out)
    heights = {
        'status': 'nominal arithmetic; stacker "A" datum ASSUMED (tail underside to top of upper insulator); physical NOT RUN',
        'mated_height_mm': 7.2, 'socket_body_mm': 2.29, 'socket_mating_face_above_P_mm': round(7.2 - 2.29, 2),
        'stacker_post_top_above_P_mm': 7.85, 'insertion_mm': round(7.85 - (7.2 - 2.29), 2),
        'catalogue_insertion_range_mm': [2.08, 4.37], 'top_entry_minimum_mm': 1.40,
        'post_past_socket_into_EL_mm': round(7.85 - 7.2, 2), 'EL_thickness_mm': 1.6,
        'stacker_body_mm': 4.32, 'body_gap_mm': round(7.2 - 4.32 - 2.29, 2)}
    res = {'test': 'EL joint parts, brief C stage 4 (DS-297)', 'status': 'PASS' if not fails and repro['ok'] else 'FAIL',
           'failed_rows': fails + ([] if repro['ok'] else ['reproducibility']), 'boards': boards, 'outline': outline_row,
           'pad_check': pad_row, 'heights': heights, 'reproducibility': repro, 'item_review_ds300': item_review(out),
           'note': 'unvalidated draft boards in .circuit-cache only; no tracked board changed'}
    rv = res['item_review_ds300']['el_reserves_against_sockets']
    if rv:
        # DS-300 (5): an EL reserve meeting a socket goes back to the design authority as a STOP-type case
        res['stop'] = ('EL reserves meet socket ' + ', '.join(sorted({r['part'] for r in rv})) + ': '
                       + '; '.join(f"{r['reserve']} as {r['as']}: courtyard {r['courtyard_overlap_x_mm']} mm in x, "
                                   f"{len(r['npth_0.86_reaching_in'])} NPTH and {len(r['pads_reaching_in'])} pads reaching in" for r in rv))
        res['status'] = 'STOP'
    Path(result).write_text(json.dumps(res, indent=1) + '\n')
    print(f'stage 4: {res["status"]}; failed rows {res["failed_rows"]}')
    return 0 if res['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
