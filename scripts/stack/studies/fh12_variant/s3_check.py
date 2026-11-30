"""FH12 source task, stage 3 check (DS-285, DS-286): reads the run_s3.sh outputs and writes result-ds285-s3.json.

Acceptance row "Boards with connectors": schematic parity 0 on every board (variant schematic beside the board copy),
0 courtyard overlaps, no existing footprint moved, removed set equal to the GH header list, lock byte-equal.
STOP: an FH12 courtyard overlap with a fixed or placed part.

Usage: s3_check.py OUT_DIR VARIANT_RUN STUDY_DIR"""
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

KEYS = ['K', 'JL', 'JR', 'P', 'EL', 'O1', 'O3', 'O5']
LOCK = 'design/grid/placements.lock.json'


def load(p):
    return json.loads(Path(p).read_text())


def drc(p):
    d = load(p)
    v = d['violations']
    cy = [[i['description'] for i in x['items']] for x in v if x['type'] == 'courtyards_overlap']
    return {'parity': len(d['schematic_parity']), 'parity_types': dict(Counter(x['type'] for x in d['schematic_parity'])),
            'violations': dict(sorted(Counter(x['type'] for x in v).items())), 'unconnected': len(d['unconnected_items']),
            'courtyards_overlap': cy}


def refs_in(items):
    return [m[1] for s in items for m in [re.match(r'Footprint (\S+)', s)] if m]


def main(out, var, study):
    out, var, study = Path(out), Path(var), Path(study)
    part = load('design/partition/partition.json')
    gate = {l['id']: l for l in load(var / 'link-gate-variant.json')['links']}
    order = {r['id']: r for r in load(study / 'pin-order-test.json')['rows']}
    boards, stops, placed_all = {}, [], {}
    for key in KEYS:
        pl = load(out / f'place-{key}.json')
        after = load(out / f'poses-{key}.json')
        new, base = drc(out / f'drc-{key}.json'), drc(out / f'drc-base-{key}.json')
        before = pl['poses_before']
        gh = set(pl['gh_removed'])
        placed = {p['ref'] for p in pl['fh12_placed']}
        moved = sorted(r for r in before if r not in gh and after.get(r) != before[r])
        unexpected = sorted(set(after) - set(before) - placed)
        listed = {tuple(c['footprint_origin_mm']): c['id'] for c in part['connectors'] if c['board'] == key}
        got = {}
        for g in pl['gh_removed_detail']:
            o = tuple(float(x) for x in g['origin_field'].split(',')) if g['origin_field'] else None
            got[g['ref']] = listed.get(o)
        removed_ok = sorted(got.values(), key=str) == sorted(listed.values()) and None not in got.values()
        fh12_cy = [x for x in new['courtyards_overlap'] if any(re.fullmatch(r'J7\d{5}', r) for r in refs_in(x))]
        for x in fh12_cy:
            stops.append(f'{key}: FH12 courtyard overlap {x}')
        for p in pl['fh12_placed']:
            placed_all[(p['link'], p['end'])] = p
        boards[key] = {
            'board_in': pl['board_in'], 'footprints_before': pl['footprints_before'], 'footprints_after': len(after),
            'gh_on_board_removed': len(gh), 'gh_listed_in_partition': len(listed),
            'gh_removed_equals_list': removed_ok, 'gh_unmatched': sorted(r for r, c in got.items() if c is None),
            'gh_listed_not_on_board': sorted(set(listed.values()) - set(got.values())),
            'fh12_placed': len(placed), 'fh12_missing': pl['fh12_missing'], 'placement_problems': pl['problems'],
            'moved_existing': moved, 'unexpected_new': unexpected,
            'fields_synced': len(pl['fields_synced']),
            'fields_synced_kinds': sorted({f"{f['field']}: {f['board']} -> {f['variant']}" for f in pl['fields_synced']}),
            'parity': new['parity'], 'parity_types': new['parity_types'], 'parity_baseline': base['parity'],
            'courtyards_overlap': len(new['courtyards_overlap']), 'courtyards_overlap_fh12': len(fh12_cy),
            'courtyards_overlap_baseline': len(base['courtyards_overlap']),
            'drc_violations': new['violations'], 'drc_violations_baseline': base['violations'],
            'unconnected': new['unconnected'], 'unconnected_baseline': base['unconnected']}
    # pin order: with the cable along the link direction and its transverse coordinate kept (cable path ASSUMED),
    # front contact 1 meets the K contact on the same transverse side of the site centre
    pins = []
    for lid, g in sorted(gate.items()):
        f, k = placed_all.get((lid, 'front')), placed_all.get((lid, 'K'))
        if not f or not k:
            pins.append({'id': lid, 'agrees': False, 'why': 'end not placed'})
            continue
        t = 1 if g['cable_entry']['front'] in ('+x', '-x') else 0

        def side(p):
            b = p['site_box_panel']
            return (p['pad1_panel'][t] - (b[t] + b[t + 2]) / 2) > 0
        meets = '1' if side(f) == side(k) else str(g['circuits'])
        pins.append({'id': lid, 'front_contact_1_meets_K': meets,
                     'agrees': meets == order[lid]['front_contact_1_meets_K']})
    head_lock = subprocess.run(['git', 'show', f'HEAD:{LOCK}'], capture_output=True, check=True).stdout
    lock = {'head_sha256': hashlib.sha256(head_lock).hexdigest(),
            'worktree_sha256': hashlib.sha256(Path(LOCK).read_bytes()).hexdigest()}
    lock['byte_equal'] = lock['head_sha256'] == lock['worktree_sha256'] and Path(LOCK).read_bytes() == head_lock
    fixed = (out / 'fixed-inputs.sha256').read_text() == (out / 'fixed-inputs-after.sha256').read_text()
    # reproducibility: run_s3.sh compares the two runs with only the run-date line left out (DS-286 (4))
    differ = re.findall(r'Files (\S+) and (\S+) differ', Path(f'{out}-repro.txt').read_text())
    repro = []
    for a, b in differ:
        row = {'file': Path(b).name}
        if Path(b).name.startswith('drc'):
            ja, jb = load(a), load(b)

            def canon(v):
                v = json.loads(json.dumps(v))
                v.pop('uuid', None)
                for i in v.get('items', []):
                    i.pop('uuid', None)
                return json.dumps(v, sort_keys=True)
            for k in ('violations', 'unconnected_items', 'schematic_parity'):
                row[k] = {'count_a': len(ja[k]), 'count_b': len(jb[k]),
                          'counts_by_type_equal': Counter(x['type'] for x in ja[k]) == Counter(x['type'] for x in jb[k]),
                          'same_items_ignoring_order': sorted(map(canon, ja[k])) == sorted(map(canon, jb[k]))}
        repro.append(row)
    rows = {
        'schematic_parity_0_every_board': all(b['parity'] == 0 for b in boards.values()),
        'courtyard_overlaps_0': all(b['courtyards_overlap'] == 0 for b in boards.values()),
        'no_existing_footprint_moved': all(not b['moved_existing'] and not b['unexpected_new'] for b in boards.values()),
        'removed_set_equals_gh_list': all(b['gh_removed_equals_list'] for b in boards.values() if b['gh_on_board_removed']),
        'lock_byte_equal': lock['byte_equal'],
        'fh12_all_placed': sum(b['fh12_placed'] for b in boards.values()) == 2 * len(gate)
        and not any(b['fh12_missing'] or b['placement_problems'] for b in boards.values()),
        'pin_order_agrees': all(p['agrees'] for p in pins),
        'fixed_inputs_unchanged': fixed,
        'two_runs_identical': not differ}
    res = {'decision': 'DS-285 FH12 source task stage 3 (DS-286 terms)',
           'status': 'candidate; unvalidated draft; limits ASSUMED; nothing adopted; #318 HOLD',
           'stop': stops or None, 'acceptance': rows, 'lock': lock, 'links': len(gate),
           'fh12_placed_total': sum(b['fh12_placed'] for b in boards.values()),
           'gh_removed_total': sum(b['gh_on_board_removed'] for b in boards.values()),
           'boards': boards, 'pin_order_geometric': {'agree': sum(p['agrees'] for p in pins), 'of': len(pins),
                                                     'failures': [p for p in pins if not p['agrees']]}}
    res['reproducibility_differences'] = repro
    res['fields_synced_total'] = sum(b['fields_synced'] for b in boards.values())
    (study / 'result-ds285-s3.json').write_text(json.dumps(res, indent=1) + '\n')
    for k, b in boards.items():
        print(f"{k}: parity {b['parity']} (base {b['parity_baseline']}), courtyard {b['courtyards_overlap']} "
              f"(base {b['courtyards_overlap_baseline']}), moved {len(b['moved_existing'])}, GH removed "
              f"{b['gh_on_board_removed']}/{b['gh_listed_in_partition']} match {b['gh_removed_equals_list']}, "
              f"FH12 {b['fh12_placed']}, fields synced {b['fields_synced']}")
    print(json.dumps(rows), 'STOP' if stops else 'no STOP')


if __name__ == '__main__':
    main(*sys.argv[1:4])
