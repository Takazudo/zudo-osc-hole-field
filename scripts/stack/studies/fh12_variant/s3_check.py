"""FH12 source task, stage 3 check (DS-285, DS-286, DS-287): reads the run_s3.sh outputs and writes
result-ds285-s3.json. Exits 1 on a STOP or on any failed acceptance item.

Acceptance row "Boards with connectors": schematic parity 0 on every board (variant schematic beside the board copy),
0 courtyard overlaps, no existing footprint moved, removed set equal to the GH header list, lock byte-equal; and, per
DS-287, no repeated UUID value in any board file, and the board-level pin check on 62 of 62 links.
STOPs: an FH12 courtyard overlap with a fixed or placed part; a changed field outside the 36 listed Block fields.

Board-level pin check (DS-287). It does not import pin_order.py and does not assume the K entry is opposite the link
direction. Each connector's cable entry is the direction from its connector box to its tail box in the link record
(DS-269 record, else link-gate.json). The placed pads (read back from the saved boards) must show that entry, the
lateral offset between the two connector boxes is recorded, and every signal pad pair at the same lateral coordinate
must carry the same net with the pairing n + 1 - p. Cable path ASSUMED; contact numbering on UNSOURCED figures.

Usage: s3_check.py OUT_DIR VARIANT_RUN STUDY_DIR [REF_DIR]
REF_DIR (optional) holds an earlier run (REF_DIR/run, REF_DIR/boards); poses, placement records, board content less
UUIDs and DRC counts are compared with it."""
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

KEYS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control',
        'EL': 'osc-stage-optical', 'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
LOCK = 'design/grid/placements.lock.json'
GATE = 'design/stack/geometry/links/link-gate.json'
DS269 = '.circuit-cache/front-evict/run270/base/link-resite-ds269.json'
CACHE = Path('.circuit-cache')
CAP = 499  # KiCad lists at most this many items of one type; a type at the cap is a floor
TOL = 0.01
UUID = re.compile(r'\(uuid "([0-9a-fA-F-]{36})"\)')


def load(p):
    return json.loads(Path(p).read_text())


def canon_item(v):
    v = json.loads(json.dumps(v))
    v.pop('uuid', None)
    for i in v.get('items', []):
        i.pop('uuid', None)
    return json.dumps(v, sort_keys=True)


def drc(p):
    d = load(p)
    v = d['violations']
    cy = [[i['description'] for i in x['items']] for x in v if x['type'] == 'courtyards_overlap']
    return {'parity': len(d['schematic_parity']), 'parity_types': dict(Counter(x['type'] for x in d['schematic_parity'])),
            'violations': dict(sorted(Counter(x['type'] for x in v).items())), 'unconnected': len(d['unconnected_items']),
            'courtyards_overlap': cy}


def count_text(n):
    return f'at least {n}' if n >= CAP else n


def refs_in(items):
    return [m[1] for s in items for m in [re.match(r'Footprint (\S+)', s)] if m]


def repeated_uuids(path):
    c = Counter(UUID.findall(Path(path).read_text()))
    rep = {u: n for u, n in c.items() if n > 1}
    return {'objects': sum(c.values()), 'distinct': len(c), 'repeated_values': len(rep),
            'objects_sharing': sum(rep.values())}


def board_blocks(path):
    """Top-level items of a board file with UUIDs blanked, as a multiset (KiCad orders saved items by UUID)."""
    text = UUID.sub('(uuid)', Path(path).read_text())
    return Counter(re.split(r'(?m)^(?=\t\()', text))


def unit(v):
    if abs(v[0]) > abs(v[1]):
        return (1 if v[0] > 0 else -1, 0)
    return (0, 1 if v[1] > 0 else -1)


def centre(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def pin_check(gate, pads, recs):
    rows = []
    for lid, g in sorted(gate.items()):
        src, rec = recs[lid]
        geo = rec['geometry']
        ent = {e: unit((centre(geo[f'{e}_tail'])[0] - centre(geo[f'{e}_connector'])[0],
                        centre(geo[f'{e}_tail'])[1] - centre(geo[f'{e}_connector'])[1])) for e in ('front', 'K')}
        row = {'id': lid, 'record': src, 'entry_front': ent['front'], 'entry_K': ent['K']}
        fp, kp = pads.get(g['front_ref']), pads.get(g['K_ref'])
        if fp is None or kp is None:
            rows.append({**row, 'ok': False, 'why': 'connector not on the saved boards'})
            continue
        why = []
        for e, pp in (('front', fp), ('K', kp)):
            sig = [v for k, v in pp.items() if k.isdigit()]
            mp = [pp['MP1'], pp['MP2']]
            s = (sum(v[0] for v in sig) / len(sig), sum(v[1] for v in sig) / len(sig))
            m = ((mp[0][0] + mp[1][0]) / 2, (mp[0][1] + mp[1][1]) / 2)
            if unit((m[0] - s[0], m[1] - s[1])) != ent[e]:
                why.append(f'{e} connector entry differs from its connector-to-tail direction')
        if ent['front'][0] * ent['K'][1] - ent['front'][1] * ent['K'][0] != 0:
            why.append('the two entries are not parallel')
        lat = (-ent['front'][1], ent['front'][0])
        cf, ck = centre(geo['front_connector']), centre(geo['K_connector'])
        offset = (ck[0] - cf[0]) * lat[0] + (ck[1] - cf[1]) * lat[1]
        row['lateral_offset_mm'] = round(offset, 4)
        n = g['circuits']
        klat = {k: v[0] * lat[0] + v[1] * lat[1] for k, v in kp.items() if k.isdigit()}
        pairs, bad = {}, []
        for p, v in fp.items():
            if not p.isdigit():
                continue
            lp = v[0] * lat[0] + v[1] * lat[1]
            hit = [k for k, x in klat.items() if abs(x - lp) < TOL]
            if len(hit) != 1:
                bad.append(f'front {p}: {len(hit)} K pads at its lateral coordinate')
                continue
            pairs[p] = hit[0]
            if v[2] != kp[hit[0]][2]:
                bad.append(f'front {p} {v[2]} meets K {hit[0]} {kp[hit[0]][2]}')
            if int(hit[0]) != n + 1 - int(p):
                bad.append(f'front {p} meets K {hit[0]}, not {n + 1 - int(p)}')
        if len(pairs) != n:
            bad.append(f'{len(pairs)} of {n} pads paired')
        row.update({'pairs': len(pairs), 'front_contact_1_meets_K': pairs.get('1'), 'ok': not why and not bad,
                    'why': why + bad[:6]})
        rows.append(row)
    return rows


def repro_check(out):
    """DS-287: boards, records, poses and tree hashes byte-identical (run-date line left out); native DRC compared by
    parity items, courtyards_overlap items, per-type counts and unconnected counts, a type at the cap as a floor."""
    differ = re.findall(r'Files (\S+) and (\S+) differ', Path(f'{out}-repro.txt').read_text())
    other = [Path(b).name for a, b in differ if not Path(b).name.startswith('drc')]
    reports = []
    for f in sorted(Path(out).glob('drc*.json')):
        a, b = load(Path(f'{out}-a') / f.name), load(f)
        ta, tb = Counter(x['type'] for x in a['violations']), Counter(x['type'] for x in b['violations'])
        types = {}
        for t in sorted(set(ta) | set(tb)):
            if ta[t] >= CAP and tb[t] >= CAP:
                types[t] = {'run_a': count_text(ta[t]), 'run_b': count_text(tb[t]), 'result': 'floor, not compared'}
            else:
                types[t] = {'run_a': ta[t], 'run_b': tb[t], 'result': 'equal' if ta[t] == tb[t] else 'differs'}
        ua, ub = len(a['unconnected_items']), len(b['unconnected_items'])
        cy = lambda d: sorted(canon_item(x) for x in d['violations'] if x['type'] == 'courtyards_overlap')  # noqa: E731
        row = {'file': f.name, 'byte_identical_less_date': f.name not in {Path(y).name for _, y in differ},
               'parity_items_equal': sorted(map(canon_item, a['schematic_parity'])) == sorted(map(canon_item, b['schematic_parity'])),
               'courtyard_items_equal': cy(a) == cy(b),
               'unconnected': {'run_a': count_text(ua), 'run_b': count_text(ub),
                               'result': 'floor, not compared' if ua >= CAP and ub >= CAP else
                               'equal' if ua == ub else 'differs'},
               'types': types}
        row['ok'] = (row['parity_items_equal'] and row['courtyard_items_equal'] and row['unconnected']['result'] != 'differs'
                     and all(t['result'] != 'differs' for t in types.values()))
        reports.append(row)
    return {'non_drc_files_differing': other, 'drc_reports': reports,
            'ok': not other and all(r['ok'] for r in reports)}


def ref_check(ref, out):
    ref = Path(ref)
    rows = {}
    for key, bid in KEYS.items():
        a, b = load(ref / 'run' / f'place-{key}.json'), load(out / f'place-{key}.json')
        da, db = drc(ref / 'run' / f'drc-{key}.json'), drc(out / f'drc-{key}.json')
        ba, bb = board_blocks(ref / 'boards' / f'fh12s3-{bid}' / f'{bid}.kicad_pcb'), \
            board_blocks(CACHE / f'fh12s3-{bid}' / f'{bid}.kicad_pcb')
        rows[key] = {'poses_equal': load(ref / 'run' / f'poses-{key}.json') == load(out / f'poses-{key}.json'),
                     'placement_record_equal': a == b,
                     'board_equal_less_uuids': ba == bb,
                     'board_items_differing_less_uuids': sum(((ba - bb) + (bb - ba)).values()),
                     'drc_counts_equal': da['violations'] == db['violations'] and da['unconnected'] == db['unconnected']
                     and da['parity'] == db['parity'],
                     'drc_counts_ref': {**da['violations'], 'unconnected': da['unconnected']},
                     'drc_counts_now': {**db['violations'], 'unconnected': db['unconnected']}}
        if rows[key]['drc_counts_equal']:
            del rows[key]['drc_counts_ref'], rows[key]['drc_counts_now']
    return rows


def main(out, var, study, ref=None):
    out, var, study = Path(out), Path(var), Path(study)
    part = load('design/partition/partition.json')
    gate = {l['id']: l for l in load(var / 'link-gate-variant.json')['links']}
    expected_sync = {(r['board'], r['ref'], r['field'], r['board_value'], r['variant'])
                     for r in load(study / 'block-sync-expected.json')['fields']}
    boards, stops, pads = {}, [], {}
    synced_all = set()
    for key, bid in KEYS.items():
        pl = load(out / f'place-{key}.json')
        after = load(out / f'poses-{key}.json')
        pads.update(load(out / f'pads-{key}.json'))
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
        synced = {(key, f['ref'], f['field'], f['board'], f['variant']) for f in pl['fields_synced']}
        for f in sorted(synced - expected_sync):
            stops.append(f'{key}: field change outside the 36 listed Block fields: {f[1:]}')
        synced_all |= synced
        uu = repeated_uuids(CACHE / f'fh12s3-{bid}' / f'{bid}.kicad_pcb')
        boards[key] = {
            'board_in': pl['board_in'], 'footprints_before': pl['footprints_before'], 'footprints_after': len(after),
            'gh_on_board_removed': len(gh), 'gh_listed_in_partition': len(listed),
            'gh_removed_equals_list': removed_ok, 'gh_unmatched': sorted(r for r, c in got.items() if c is None),
            'gh_listed_not_on_board': sorted(set(listed.values()) - set(got.values())),
            'fh12_placed': len(placed), 'fh12_missing': pl['fh12_missing'], 'placement_problems': pl['problems'],
            'moved_existing': moved, 'unexpected_new': unexpected,
            'fields_synced': len(pl['fields_synced']),
            'fields_synced_kinds': sorted({f"{f['field']}: {f['board']} -> {f['variant']}" for f in pl['fields_synced']}),
            'uuids': uu, 'uuids_unmodified_copy': repeated_uuids(CACHE / f'fh12s3base-{bid}' / f'{bid}.kicad_pcb'),
            'parity': new['parity'], 'parity_types': new['parity_types'], 'parity_baseline': base['parity'],
            'courtyards_overlap': len(new['courtyards_overlap']), 'courtyards_overlap_fh12': len(fh12_cy),
            'courtyards_overlap_baseline': len(base['courtyards_overlap']),
            'drc_violations': {t: count_text(n) for t, n in new['violations'].items()},
            'drc_violations_baseline': {t: count_text(n) for t, n in base['violations'].items()},
            'unconnected': count_text(new['unconnected']), 'unconnected_baseline': count_text(base['unconnected'])}
    gate_rec = {l['id']: l for l in load(GATE)['links']}
    r269 = {l['id']: l for l in load(DS269)['links']}
    recs = {lid: ('DS-269', r269[lid]) if lid in r269 else ('link-gate', gate_rec[lid]) for lid in gate}
    pins = pin_check(gate, pads, recs)
    head_lock = subprocess.run(['git', 'show', f'HEAD:{LOCK}'], capture_output=True, check=True).stdout
    lock = {'head_sha256': hashlib.sha256(head_lock).hexdigest(),
            'worktree_sha256': hashlib.sha256(Path(LOCK).read_bytes()).hexdigest()}
    lock['byte_equal'] = lock['head_sha256'] == lock['worktree_sha256'] and Path(LOCK).read_bytes() == head_lock
    fixed = (out / 'fixed-inputs.sha256').read_text() == (out / 'fixed-inputs-after.sha256').read_text()
    repro = repro_check(out)
    rows = {
        'schematic_parity_0_every_board': all(b['parity'] == 0 for b in boards.values()),
        'courtyard_overlaps_0': all(b['courtyards_overlap'] == 0 for b in boards.values()),
        'no_existing_footprint_moved': all(not b['moved_existing'] and not b['unexpected_new'] for b in boards.values()),
        'removed_set_equals_gh_list': all(b['gh_removed_equals_list'] for b in boards.values() if b['gh_on_board_removed']),
        'lock_byte_equal': lock['byte_equal'],
        'no_repeated_uuid_in_any_board_file': all(b['uuids']['repeated_values'] == 0 for b in boards.values()),
        'block_sync_equals_the_36_listed': synced_all == expected_sync and len(expected_sync) == 36,
        'fh12_all_placed': sum(b['fh12_placed'] for b in boards.values()) == 2 * len(gate)
        and not any(b['fh12_missing'] or b['placement_problems'] for b in boards.values()),
        'board_level_pin_check_62_of_62': len(pins) == 62 and all(p['ok'] for p in pins),
        'fixed_inputs_unchanged': fixed,
        'reproducible_ds287': repro['ok']}
    res = {'decision': 'DS-285 FH12 source task stage 3 (DS-286 and DS-287 terms)',
           'status': 'candidate; unvalidated draft; limits ASSUMED; nothing adopted; #318 HOLD',
           'stop': stops or None, 'acceptance': rows, 'lock': lock, 'links': len(gate),
           'fh12_placed_total': sum(b['fh12_placed'] for b in boards.values()),
           'gh_removed_total': sum(b['gh_on_board_removed'] for b in boards.values()),
           'fields_synced_total': len(synced_all),
           'boards': boards,
           'board_level_pin_check': {'status': 'cable path ASSUMED; contact numbering on UNSOURCED figures',
                                     'ok': sum(p['ok'] for p in pins), 'of': len(pins),
                                     'records': dict(Counter(p['record'] for p in pins)),
                                     'lateral_offsets_mm': sorted({p.get('lateral_offset_mm') for p in pins}, key=str),
                                     'rows': pins},
           'reproducibility': repro}
    if ref:
        res['against_reference_run'] = ref_check(ref, out)
    (study / 'result-ds285-s3.json').write_text(json.dumps(res, indent=1) + '\n')
    for k, b in boards.items():
        print(f"{k}: parity {b['parity']} (base {b['parity_baseline']}), courtyard {b['courtyards_overlap']} "
              f"(base {b['courtyards_overlap_baseline']}), moved {len(b['moved_existing'])}, GH removed "
              f"{b['gh_on_board_removed']}/{b['gh_listed_in_partition']} match {b['gh_removed_equals_list']}, "
              f"FH12 {b['fh12_placed']}, fields synced {b['fields_synced']}, repeated UUIDs {b['uuids']['repeated_values']}")
    print(json.dumps(rows), 'STOP: ' + '; '.join(stops[:4]) if stops else 'no STOP')
    return 1 if stops or not all(rows.values()) else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
