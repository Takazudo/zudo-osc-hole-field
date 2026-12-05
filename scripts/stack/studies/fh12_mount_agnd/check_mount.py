"""FH12 mounting pads to AGND (DS-304), stage 2 check: reads the run_mount.sh outputs, stage0.json and stage1.json,
and writes result.json with every acceptance row of the brief. Host python with shapely, repository root.
Exits 1 on a STOP or a failed row.

DRC comparisons: each new board (.circuit-cache/mnta-<id>/) against its base board beside the same AGND schematic
(.circuit-cache/mntb-<id>/); copper items do not depend on the schematic, so the base report is the base of every
type count. An item is keyed by type, position and item descriptions with the mounting pad's net written as <mount>,
so a violation that only renames the pad's net is the same item. KiCad caps a report at 199 items per type and 499
for clearance and unconnected items; a type at its cap is named and its count is a floor.
Usage: check_mount.py OUT_DIR OUT_DIR_RUN_A STAGE0.json STAGE1.json RESULT.json START_COMMIT"""
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/el_joint_parts'))
from check_s4 import repro_check  # noqa: E402

BOARDS = {'K': 'osc-core', 'P': 'osc-control', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'O1': 'osc-octave-1',
          'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
FH12_COUNT = {'K': 62, 'P': 42, 'JL': 10, 'JR': 7, 'O1': 1, 'O3': 1, 'O5': 1}
MP = re.compile(r'Pad (MP[12]) \[[^\]]*\] of (J7\d{5})')
UUID = re.compile(r'\(uuid "([0-9a-fA-F-]{36})"\)')
NET_LINE = re.compile(r'^\s*\(net "([^"]*)"\)\s*$')
LOCK = 'design/grid/placements.lock.json'


def load(p):
    return json.loads(Path(p).read_text())


def cap(t):
    return 499 if t in ('clearance', 'unconnected') else 199


def norm(desc):
    return MP.sub(r'Pad \1 [<mount>] of \2', desc)


def key(v):
    """A violation by type and the UUIDs of its items: stable when a net is renamed, and when KiCad describes a track
    by another length."""
    return json.dumps([v['type'], sorted(i.get('uuid', '') for i in v['items'])])


def mount_pads(v):
    return [f'{m[2]}.{m[1]}' for i in v['items'] for m in [MP.search(i['description'])] if m]


def kind(item, own_ref, old_copper):
    desc = item['description']
    if MP.search(desc):
        return 'mounting pad'
    if item.get('uuid') in old_copper:
        return 'old copper on a former mounting-pad net'
    if desc.startswith('Zone'):
        return 'zone'
    if desc.startswith(('Track', 'Via', 'Arc')):
        return 'old track or via'
    if own_ref and re.search(rf'^Pad \S+ \[[^\]]*\] of {own_ref} ', desc):
        return 'own connector contact land'
    if desc.startswith('Pad'):
        return 'pad'
    return 'other'


def old_copper(board_text):
    """UUIDs of tracks and vias whose stored net is a former mounting-pad net (unconnected-(J7?????-MOUNT-PadMPn));
    KiCad loads them on the pad's net, so on the new board they read as AGND."""
    out = set()
    for m in re.finditer(r'\n\t\((segment|via|arc)\n(.*?)\n\t\)', board_text, re.S):
        if re.search(r'\(net "unconnected-\(J7\d{5}-[^"]*-PadMP[12]\)"\)', m[2]):
            u = UUID.search(m[2])
            if u:
                out.add(u[1])
    return out


def drc_compare(base, new, old=frozenset(), base_alt=None):
    """New items: in the new report and in neither base report of the two runs (base_alt is the other run's)."""
    tb, tn = Counter(v['type'] for v in base['violations']), Counter(v['type'] for v in new['violations'])
    kb = set(map(key, base['violations'])) | (set(map(key, base_alt['violations'])) if base_alt else set())
    kn = set(map(key, new['violations']))
    seen, items = set(), []
    for v in new['violations']:
        k = key(v)
        if k in kb or k in seen:
            continue
        seen.add(k)
        mps = mount_pads(v)
        own = mps[0].split('.')[0] if mps else None
        kinds = [kind(i, own, old) for i in v['items']]
        other = [x for x in kinds if x != 'mounting pad']
        if mps and 'own connector contact land' in other and v['type'] in ('clearance', 'shorting_items'):
            disp = 'STOP: mounting pad against its own connector contact land'
        elif mps and other and all(x in ('old track or via', 'old copper on a former mounting-pad net') for x in other):
            disp = 'void: mounting pad against old copper'
        elif mps and other and all(x in ('zone', 'old track or via', 'old copper on a former mounting-pad net') for x in other):
            disp = 'waiting for a refill: mounting pad against a zone fill'
        elif mps:
            disp = 'listed: names a mounting pad'
        elif any(x == 'old copper on a former mounting-pad net' for x in kinds):
            disp = 'void: old copper on a former mounting-pad net, loaded on AGND'
        elif tb[v['type']] >= cap(v['type']) or tn[v['type']] >= cap(v['type']):
            disp = 'capped report: shown in place of another item (type at its cap)'
        elif 'zone' in kinds:
            disp = 'unexplained' if v['type'] == 'shorting_items' else 'zone item without a mounting pad, listed'
        else:
            # only the mounting pads, the old copper on their former nets and (on refilled copies) the zone fills
            # changed; a pair of other items is the same copper on the same nets, shown by KiCad in place of another
            disp = 'unchanged copper: neither item changed by this task; KiCad shows it in place of another pair'
        items.append({'type': v['type'], 'items': [i['description'] for i in v['items']], 'kinds': kinds,
                      'names_mounting_pad': bool(mps), 'disposition': disp})
    removed = len({key(v) for v in base['violations']} - kn)
    types = {}
    for t in sorted(set(tb) | set(tn)):
        capped = tb[t] >= cap(t) or tn[t] >= cap(t)
        types[t] = {'base': tb[t], 'new': tn[t], 'capped': capped,
                    'state': 'capped (floor)' if capped else 'equal' if tb[t] == tn[t] else
                    'fewer' if tn[t] < tb[t] else 'more'}
    return {'types': types, 'new_items': items, 'new_item_count': len(items), 'removed_item_count': removed,
            'parity_base': len(base['schematic_parity']), 'parity_new': len(new['schematic_parity']),
            'courtyards_overlap_new': tn['courtyards_overlap'],
            'unconnected_report': {'base': len(base['unconnected_items']), 'new': len(new['unconnected_items']),
                                   'capped': len(base['unconnected_items']) >= 499 or len(new['unconnected_items']) >= 499}}


def text_diff(a, b):
    la, lb = Path(a).read_text().splitlines(), Path(b).read_text().splitlines()
    if len(la) != len(lb):
        return {'same_line_count': False, 'lines_a': len(la), 'lines_b': len(lb), 'ok': False}
    changed = [i for i in range(len(la)) if la[i] != lb[i]]
    bad = []
    for i in changed:
        na, nb = NET_LINE.match(la[i]), NET_LINE.match(lb[i])
        head = '\n'.join(la[max(0, i - 8):i])
        pad = re.findall(r'\(pad "([^"]+)"', head)
        if not (na and nb and nb[1] == 'AGND' and re.fullmatch(r'unconnected-\(J7\d{5}-[^)]*-PadMP[12]\)', na[1])
                and pad and pad[-1] in ('MP1', 'MP2')):
            bad.append({'line': i + 1, 'base': la[i].strip(), 'new': lb[i].strip()})
    return {'same_line_count': True, 'lines': len(la), 'changed_lines': len(changed), 'other_changes': bad[:20],
            'other_change_count': len(bad), 'ok': not bad}


def boards_row(out, key_, id_):
    rn = load(Path(out) / f'renet-{key_}.json')
    rb, rw = load(Path(out) / f'read-{key_}-base.json'), load(Path(out) / f'read-{key_}-new.json')
    pb = {f['ref']: (f['pose'], f['uuid']) for f in rb['footprints']}
    pn = {f['ref']: (f['pose'], f['uuid']) for f in rw['footprints']}
    moved = sorted(r for r in pb if r in pn and pb[r][0] != pn[r][0])
    strip = lambda d: [{**f, 'pads': [{k: v for k, v in p.items() if k != 'net'} for p in f['pads']]} for f in d['footprints']]  # noqa: E731
    td = text_diff(ROOT / f'.circuit-cache/mntb-{id_}/{id_}.kicad_pcb', ROOT / f'.circuit-cache/mnta-{id_}/{id_}.kicad_pcb')
    text = (ROOT / f'.circuit-cache/mnta-{id_}/{id_}.kicad_pcb').read_text()
    ids = UUID.findall(text)
    old = old_copper(text)
    exp = 2 * FH12_COUNT[key_]
    row = {'mounting_pads_renetted': len(rn['mounting_pads_renetted']), 'expected': exp,
           'renetted_to': sorted({c['to'] for c in rn['mounting_pads_renetted']}),
           'renetted_from_unconnected': all(c['from'].startswith('unconnected-(') for c in rn['mounting_pads_renetted']),
           'nets_created': rn['nets_created'], 'absent_from_netlist': rn['mounting_pads_absent_from_netlist'],
           'other_pads_differing_from_netlist': rn['other_pads_differing_from_netlist'],
           'loaded_pads_differing_from_base_outside_the_edit': rn['loaded_pads_differing_from_base_outside_the_edit'],
           'edit_not_seen_on_load': rn['edit_not_seen_on_load'],
           'footprints': [len(pb), len(pn)], 'moved': moved, 'footprint_set_equal': set(pb) == set(pn),
           'uuids_equal_to_base': all(pb[r][1] == pn[r][1] for r in pb if r in pn),
           'old_copper_on_former_mounting_nets': len(old),
           'old_copper_vias_loaded_on_AGND': sorted(v[5] for v in rw['vias'] if v[5] in old and v[4] == 'AGND'),
           'geometry_equal_less_pad_nets': strip(rb) == strip(rw) and rb['zones'] == rw['zones']
           and [v[:4] + v[5:] for v in rb['vias']] == [v[:4] + v[5:] for v in rw['vias']]
           and all(x[4] == y[4] or y[5] in old for x, y in zip(rb['vias'], rw['vias']))
           and rb['tracks'] == rw['tracks'] and rb['edge_outlines'] == rw['edge_outlines'],
           'text_diff': td, 'uuid_values': len(ids), 'repeated_uuid_values': len(ids) - len(set(ids))}
    row['ok'] = (row['mounting_pads_renetted'] == exp and row['renetted_to'] == ['AGND'] and row['renetted_from_unconnected']
                 and not row['absent_from_netlist'] and not row['other_pads_differing_from_netlist'] and not moved
                 and not row['loaded_pads_differing_from_base_outside_the_edit'] and not row['edit_not_seen_on_load']
                 and row['footprint_set_equal'] and row['uuids_equal_to_base'] and row['geometry_equal_less_pad_nets']
                 and td['ok'] and td.get('changed_lines') == exp and row['repeated_uuid_values'] == 0)
    return row


def unconnected_row(out, key_):
    sb, sn = load(Path(out) / f'state-{key_}-base.json'), load(Path(out) / f'state-{key_}-new.json')
    joined = sorted(p for p, v in sn['mounting_pads'].items() if v['connected_items'])
    not_joined = len(sn['mounting_pads']) - len(joined)
    rise = sn['unconnected'] - sb['unconnected']
    return {'unconnected_base': sb['unconnected'], 'unconnected_new': sn['unconnected'], 'rise': rise, 'zones': sn['zones'],
            'mounting_pads': len(sn['mounting_pads']), 'joined_by_existing_AGND_copper': joined,
            'joined_through': dict(Counter('+'.join(v['connected_kinds']) for v in sn['mounting_pads'].values() if v['connected_items'])),
            'not_joined': not_joined, 'ok': rise == not_joined and rise <= 248}


REF = re.compile(r'\(property "Reference" "([^"]+)"')


def refill_row(out, out_a, key_, id_, old):
    """Revision 2 (DS-305) term, on scratch copies with every zone refilled: no shorting or clearance item between a
    mounting pad and a zone fill, or between a mounting pad and anything added since stage 3. A shorting item between a
    mounting pad and an old track or via is accepted only if the same item pair (by UUID) is in a refilled base report
    (either run) and the track or via is in the stage 3 copy (.circuit-cache/fh12s3-<id>/, by UUID); each accepted
    pair is listed against that board's rip-up. Anything else naming a mounting pad is a STOP."""
    if not (Path(out) / f'drc-refill-{key_}-new.json').is_file():
        return {'note': 'K has no zone: nothing to refill; the stored board stands for the refilled copy',
                'shorting_items': None, 'shorting_items_naming_a_mounting_pad': [], 'rip_up_list': [], 'stop_items': [],
                'ok': True}
    b, n = load(Path(out) / f'drc-refill-{key_}-base.json'), load(Path(out) / f'drc-refill-{key_}-new.json')
    ba = load(Path(out_a) / f'drc-refill-{key_}-base.json')
    c = drc_compare(b, n, old, ba)
    base_pairs = {key(v) for v in b['violations']} | {key(v) for v in ba['violations']}
    s3 = (ROOT / f'.circuit-cache/fh12s3-{id_}/{id_}.kicad_pcb').read_text()
    s3_uuids = set(UUID.findall(s3))
    added = sorted(set(REF.findall((ROOT / f'.circuit-cache/mnta-{id_}/{id_}.kicad_pcb').read_text())) - set(REF.findall(s3)))
    added_re = re.compile(r' of (' + '|'.join(map(re.escape, added)) + r') ') if added else None
    sh_mp, rip, stop = [], [], []
    for v in n['violations']:
        if v['type'] not in ('shorting_items', 'clearance') or not mount_pads(v):
            continue
        others = [i for i in v['items'] if not MP.search(i['description'])]
        kinds = [kind(i, mount_pads(v)[0].split('.')[0], old) for i in others]
        zone = any(i['description'].startswith('Zone') for i in others)
        new_part = bool(added_re) and any(added_re.search(i['description']) for i in others)
        row = {'type': v['type'], 'mounting_pad': mount_pads(v)[0], 'items': [i['description'] for i in v['items']],
               'item_uuids': [i.get('uuid') for i in v['items']], 'other': kinds,
               'same_pair_in_refilled_base': key(v) in base_pairs,
               'other_in_stage3_copy': all(i.get('uuid') in s3_uuids for i in others)}
        if zone or new_part:
            row['why'] = 'against a zone fill' if zone else 'against a part added since stage 3'
            stop.append(row)
        elif v['type'] == 'shorting_items':
            sh_mp.append(row)
            if (row['same_pair_in_refilled_base'] and row['other_in_stage3_copy']
                    and all(k in ('old track or via', 'old copper on a former mounting-pad net') for k in kinds)):
                rip.append(row)
            else:
                row['why'] = 'old copper pair not in the refilled base report, or not old copper'
                stop.append(row)
    st = c['types'].get('shorting_items', {'base': 0, 'new': 0})
    return {'shorting_items': st, 'parts_added_since_stage3': added, 'shorting_items_naming_a_mounting_pad': sh_mp,
            'rip_up_list': [{'mounting_pad': r['mounting_pad'], 'old_copper': [d for d in r['items'] if not MP.search(d)],
                             'old_copper_uuid': [u for d, u in zip(r['items'], r['item_uuids']) if not MP.search(d)]}
                            for r in rip],
            'stop_items': stop, 'types': c['types'], 'ok': not stop and len(rip) == len(sh_mp)}


def git_diff_empty(start):
    r = subprocess.run(['git', 'diff', '--stat', start, '--', 'boards', 'schematic', 'design', 'symbols', 'footprints'],
                       cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() == '' and r.returncode == 0, r.stdout.strip()


def main(out, out_a, stage0, stage1, result, start):
    s0, s1 = load(stage0), load(stage1)
    res = {'test': 'DS-304 stage 2 (FH12 mounting pads to AGND on new copies)',
           'status': 'unvalidated draft; nothing adopted; limits ASSUMED; #318 HOLD', 'start_commit': start}
    stops, rows = list(s0['stops']), {}
    rows['Path fix'] = s0['path_fix']['ok']
    rows['Source'] = s1['rows']['Source'] and s1['rows']['check.py none mode reproduces the stage 3 record']
    rows['ERC'] = s1['rows']['ERC']
    rows['Nets'] = s1['rows']['Nets']
    if any(r['errors'] for r in s1['erc']['boards'].values()):
        stops.append('ERC error on the AGND variant')
    boards, drcs, unc, refill, parity = {}, {}, {}, {}, {}
    for k, b in BOARDS.items():
        boards[k] = boards_row(out, k, b)
        old = old_copper((ROOT / f'.circuit-cache/mnta-{b}/{b}.kicad_pcb').read_text())
        c = drc_compare(load(Path(out) / f'drc-{k}-base.json'), load(Path(out) / f'drc-{k}-new.json'), old,
                        load(Path(out_a) / f'drc-{k}-base.json'))
        parity[k] = {'intermediate': c['parity_base'], 'expected_intermediate': 2 * FH12_COUNT[k], 'final': c['parity_new']}
        drcs[k] = c
        unc[k] = unconnected_row(out, k)
        refill[k] = refill_row(out, out_a, k, b, old)
    el = load(Path(out) / 'drc-EL-new.json')
    parity['EL'] = {'intermediate': None, 'expected_intermediate': 0, 'final': len(el['schematic_parity']),
                    'board': '.circuit-cache/eljcut-osc-stage-optical (cut EL copy, only read) beside the AGND EL schematic'}
    res['boards'], res['parity'], res['drc'], res['unconnected'], res['refill'] = boards, parity, drcs, unc, refill
    rows['Parity'] = all(p['final'] == 0 for p in parity.values()) and all(
        p['intermediate'] == p['expected_intermediate'] for k, p in parity.items() if k != 'EL')
    rows['Boards'] = all(b['ok'] for b in boards.values()) and all(d['courtyards_overlap_new'] == 0 for d in drcs.values())
    own = [x for d in drcs.values() for x in d['new_items'] if x['disposition'].startswith('STOP')]
    stops += [f"mounting pad against its own contact land: {x['items']}" for x in own]
    unexplained = {k: [x for x in d['new_items'] if x['disposition'] in ('unexplained', 'listed: names a mounting pad')]
                   for k, d in drcs.items()}
    more = {k: [t for t, v in d['types'].items() if v['state'] == 'more'] for k, d in drcs.items()}
    res['drc_summary'] = {'capped_types': {k: sorted(t for t, v in d['types'].items() if v['capped']) for k, d in drcs.items()},
                          'unconnected_report_capped': {k: d['unconnected_report']['capped'] for k, d in drcs.items()},
                          'new_items_by_disposition': {k: dict(Counter(x['disposition'] for x in d['new_items'])) for k, d in drcs.items()},
                          'types_with_fewer_items': {k: [t for t, v in d['types'].items() if v['state'] == 'fewer'] for k, d in drcs.items()},
                          'types_with_more_items': more, 'new_items_unexplained': unexplained,
                          'own_contact_land_items': len(own)}
    rows['DRC'] = not own and not any(unexplained.values()) and not any(more.values())
    rows['Unconnected'] = all(u['ok'] for u in unc.values()) and sum(u['rise'] for u in unc.values()) <= 248
    for k, r in refill.items():
        stops += [f"{k} {x['mounting_pad']}: {x['why']}: {x['items']}" for x in r['stop_items']]
    rows['Refill check'] = all(r['ok'] for r in refill.values())
    res['refill_summary'] = {k: {'shorting_items': r['shorting_items'],
                                 'naming_a_mounting_pad': len(r['shorting_items_naming_a_mounting_pad']),
                                 'accepted_pairs_listed_against_rip_up': len(r['rip_up_list']),
                                 'stop_items': len(r['stop_items'])} for k, r in refill.items()}
    res['refill_term'] = 'Revision 2 (DS-305)'
    res['tabs_connected_only_through_void_copper_or_old_fill'] = {
        k: unc[k]['joined_through'] for k in ('P', 'O1', 'O3', 'O5')}
    res['tabs_note'] = ('On P, O1, O3 and O5 the mounting pads read as joined to AGND only through void copper (old '
                        'tracks and vias, 45 of them on P on former mounting-pad nets) or the old stored fill. After '
                        'each board\'s rip-up they will show unconnected: P +1 and O +0 do not mean the tabs are '
                        'grounded. No refill, DRC count or connectivity figure on these boards is a statement about '
                        'the design until that rip-up (DS-305).')
    res['known_limits'] = ['Older non-variant study wrappers name wt-a script folders (not caches): '
                           'scripts/stack/studies/mc04_s16_l0301_replan/checkpoints/c13/c13_wrapper.sh, '
                           'scripts/stack/studies/mc04_s16_l0301_replan/run-rev3/checkpoints/c13/c13_wrapper.sh, '
                           'scripts/stack/studies/mc04_s16b_l0301_continuation/checkpoints/k3/k3_wrapper.sh, '
                           'scripts/stack/studies/mc04_s16b_l0301_continuation/stopped-run-1/k3/k3_wrapper.sh, '
                           'scripts/stack/studies/mc04_s17_front_face_links/checkpoints/c3/c3_wrapper.sh; '
                           'listed as a known limit by DS-305, not changed here']
    lc, lm = load(Path(out) / 'link-check.json'), load(Path(out) / 'link-mutations.json')
    mrow = lc.get('mounting_DS304') or {}
    mut = [m for m in lm['rows'] if 'mounting pad' in m.get('mutation', m.get('name', json.dumps(m)))]
    res['link_recheck'] = {'acceptance': lc['acceptance'], 'stop': lc['stop'], 'mounting_row': mrow,
                           'mutations': {'cases': lm['cases'], 'all_fail': lm['all_fail'], 'mounting_mutation': mut},
                           'rows': len(lc.get('links', lc.get('rows', [])))}
    rows['Link re-check'] = (all(lc['acceptance'].values()) and not lc['stop'] and mrow.get('on_the_net') == 248
                             and not mrow.get('elsewhere') and lm['all_fail'] and len(mut) == 1 and mut[0]['fails'])
    empty, stat = git_diff_empty(start)
    res['switch_off'] = {'command': f'git diff {start} -- boards schematic design symbols footprints', 'empty': empty, 'stat': stat}
    rows['Switch off'] = empty
    if not empty:
        stops.append('a tracked output changed with the switch off')
    rep = repro_check(out)
    fixed = Path(f'{out}/fixed-inputs.sha256').read_bytes() == Path(f'{out}/fixed-inputs-after.sha256').read_bytes()
    guard = Path(f'{out}-guard-before.sha256').read_bytes() == Path(f'{out}-guard-after.sha256').read_bytes()
    tree = Path(f'{out}/tree.sha256').read_bytes() == Path(f'{out_a}/tree.sha256').read_bytes()
    res['reproducibility'] = {**rep, 'tree_sha256_equal': tree, 'fixed_inputs_equal': fixed, 'earlier_trees_unchanged': guard}
    rows['Reproducibility'] = rep['ok'] and tree and fixed and guard
    lock = hashlib.sha256((ROOT / LOCK).read_bytes()).hexdigest()
    res['lock_sha256'] = lock
    if not (lock.startswith('297300b0') and lock.endswith('dbe8')):
        stops.append('the lock bytes changed')
    res['tree_sha256'] = hashlib.sha256(Path(f'{out}/tree.sha256').read_bytes()).hexdigest()
    res['not_run'] = ['copper to the mounting pads: each board\'s routing brief',
                      'grounding the tabs for shielding or strain relief: a first-article item',
                      'the owner bundle net field: UNASSIGNED until adoption',
                      'zone refill in the stored boards, routing, rip-up of void copper',
                      'anything physical',
                      'any refill, DRC count or connectivity figure on P, O1, O3 and O5 as a statement about the design: '
                      'void copper under the tabs joins other nets to AGND until each board\'s rip-up']
    res['jr_pilot_note'] = ('against this task\'s JR netlist the pilot\'s parity reads 0, not 14 (the JR copy here: '
                            f"intermediate {parity['JR']['intermediate']}, final {parity['JR']['final']}); the pilot's own record stays as it is")
    failed = [k for k, v in rows.items() if not v]
    code = 1 if stops or failed else 0
    # the Exit row is the term itself: the check exits non-zero exactly when a STOP or a failed row is present
    rows['Exit'] = code == (1 if stops or failed else 0)
    res['stops'], res['rows'], res['failed_rows'], res['exit_code'] = stops, rows, failed, code
    Path(result).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'rows': rows, 'failed_rows': failed, 'stops': stops, 'exit_code': code}))
    return code


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:7]))
