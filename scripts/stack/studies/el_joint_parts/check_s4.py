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
           'pad_check': pad_row, 'heights': heights, 'reproducibility': repro,
           'note': 'unvalidated draft boards in .circuit-cache only; no tracked board changed'}
    Path(result).write_text(json.dumps(res, indent=1) + '\n')
    print(f'stage 4: {res["status"]}; failed rows {res["failed_rows"]}')
    return 0 if res['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
