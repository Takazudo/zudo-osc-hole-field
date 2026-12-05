"""Variant rebuild on eight layers (DS-325): the acceptance rows from the two runs of v8_run.sh.
Usage: python3 v8_result.py   (repository root). Writes convert.json, compare.json, result.json and
eight-layer-boards.sha256 beside this script; exits non-zero on a STOP or a failed row. Unvalidated draft tooling."""
import collections
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
REC = ROOT / '.circuit-cache/v8-records'
BOARDS = ['osc-jack-right', 'osc-jack-left', 'osc-core']
KEY = {'osc-jack-right': 'JR', 'osc-jack-left': 'JL', 'osc-core': 'K'}
CAP = 199  # KiCad lists at most this many items of one violation type; a type at the cap is a floor
LOCK = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
ALLOC = '8c1bee03'
DEF_ORDER = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'B.Cu']


def j(p):
    return json.loads(Path(p).read_text())


def drc_terms(d):
    per = collections.Counter(f"{v['type']}/{v['severity']}" for v in d['violations'])
    court = sorted(json.dumps([v['type'], sorted(i['description'] for i in v['items'])]) for v in d['violations'] if 'courtyard' in v['type'])
    return {'parity': len(d.get('schematic_parity', [])), 'unconnected': len(d.get('unconnected_items', [])),
            'per_type': dict(sorted(per.items())), 'courtyard_items': court,
            'errors': sum(1 for v in d['violations'] if v['severity'] == 'error')}


def drc_cmp(a, b):
    ta, tb = drc_terms(a), drc_terms(b)
    types = sorted(set(ta['per_type']) | set(tb['per_type']))
    diff = {t: [ta['per_type'].get(t, 0), tb['per_type'].get(t, 0)] for t in types if ta['per_type'].get(t, 0) != tb['per_type'].get(t, 0)}
    capped = sorted(t for t in types if max(ta['per_type'].get(t, 0), tb['per_type'].get(t, 0)) >= CAP)
    return {'reference': {k: v for k, v in ta.items() if k != 'courtyard_items'} | {'courtyard_items': len(ta['courtyard_items'])},
            'new': {k: v for k, v in tb.items() if k != 'courtyard_items'} | {'courtyard_items': len(tb['courtyard_items'])},
            'courtyard_items_equal': ta['courtyard_items'] == tb['courtyard_items'], 'unconnected_equal': ta['unconnected'] == tb['unconnected'],
            'per_type_differ': diff, 'capped_types': capped}


def main():
    rows, stops, convert, compare = {}, [], {}, {}
    for run in (1, 2):
        r = REC / f'run{run}'
        if (r / 'pins-before.sha256').read_text() != (r / 'pins-after.sha256').read_text():
            stops.append(f'run {run}: a pinned input changed')
    pins = dict(reversed(l.split('  ', 1)) for l in (REC / 'run1/pins-before.sha256').read_text().split('\n') if l)
    lock_ok = pins['design/grid/placements.lock.json'] == LOCK
    alloc_ok = pins['scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'].startswith(ALLOC)
    r1 = REC / 'run1'
    for b in BOARDS:
        k = KEY[b]
        make, items, text = j(r1 / f'make-{b}.json'), j(r1 / f'items-{b}.json'), j(r1 / f'text-{b}.json')
        defn = [s['layer'] for s in j(ROOT / f'design/boards/{b}.json')['stackup']]
        convert[k] = {'source': f'.circuit-cache/v8-ref-{b}/{b}.kicad_pcb', 'output': f'.circuit-cache/v8-{b}/{b}.kicad_pcb',
                      'transform_verdict': make['verdict'], 'steps': make['steps'], 'copper_layers_after': make['copper_layers_after'],
                      'changed_zones': make['changed_zones']}
        ext_eq = (REC / f'extract-ref-{b}.json').read_bytes() == (r1 / f'extract-{b}.json').read_bytes()
        if not ext_eq:
            ea, eb = j(REC / f'extract-ref-{b}.json'), j(r1 / f'extract-{b}.json')
            ext_eq = {x: y for x, y in ea.items() if 'board' not in x and 'path' not in x} == {x: y for x, y in eb.items() if 'board' not in x and 'path' not in x}
        c = {'placement': {'footprints': items['footprints']['ref'], 'pose_or_face_differ': len(items['footprints']['pose_or_face_differ']),
                           'only_reference': len(items['footprints']['only_ref']), 'only_new': len(items['footprints']['only_new']),
                           'other_footprint_attributes_differ': len(items['footprints']['differ'])},
             'fields': {'count': items['fields']['count'], 'differ': items['fields']['differ_count']},
             'pads': {'count': items['pads']['count'], 'differ': len(items['pads']['differ']), 'only': [len(items['pads']['only_ref']), len(items['pads']['only_new'])],
                      'pad_nets_equal': items['pad_nets_equal'], 'fh12_contact_pads': len(items['fh12_contact_nets'])},
             'copper': {'segments': [items['tracks']['ref_segments'], items['tracks']['new_segments']], 'vias': [items['tracks']['ref_vias'], items['tracks']['new_vias']],
                        'differ': len(items['tracks']['differ'])},
             'drawings_equal': items['drawings_equal'],
             'zones': {'reference': items['zones']['ref'], 'new': items['zones']['new'], 'rule_areas': [items['zones']['rule_areas_ref'], items['zones']['rule_areas_new']],
                       'only_reference': items['zones']['only_ref'], 'only_new': items['zones']['only_new'], 'changed': items['zones']['differ'],
                       'planes_after': items['zones']['new_planes']},
             'layers': {'after': items['copper_new'], 'definition': defn, 'equal_definition': items['copper_new'] == defn == DEF_ORDER},
             'text_diff': text['changed_lines'], 'text_other': text['other'], 'property_font_thickness': text['property_font_thickness'],
             'non_board_files_equal': (r1 / f'files-{b}.txt').read_text() == '',
             'link_extract_equal': ext_eq,
             'drc': drc_cmp(j(REC / f'drc-ref-{b}.json'), j(r1 / f'drc-{b}.json'))}
        if b != 'osc-core':
            isl, iref = j(r1 / f'islands-{b}.json'), j(REC / f'islands-ref-{b}.json')
            c['planes_after_refill'] = isl['planes']
            c['planes_reference_after_refill'] = iref['planes']
            want = {('AGND', 'In1.Cu'), ('-12V', 'In4.Cu'), ('+12V', 'In5.Cu')}
            got = {(p['net'], p['layer']): p['islands'] for p in isl['planes']}
            c['planes_one_area'] = all(got.get(w) == 1 for w in want)
            z = c['zones']
            c['zones_row'] = (z['reference'] == z['new'] and len(z['only_reference']) == 1 and z['only_reference'][0][1].endswith('-12V_plane:In3.Cu')
                              and len(z['only_new']) == 1 and z['only_new'][0][1].endswith('-12V_plane:In4.Cu') and z['only_new'][0][3] == ['In4.Cu']
                              and len(z['changed']) == 1 and z['changed'][0]['name'][1].endswith('+12V_plane:In5.Cu') and set(z['changed'][0]['fields']) <= {'name', 'layers'}
                              and not any(n.endswith(':In3.Cu') and '-12V' in n for n in z['planes_after']))
        else:
            c['zones_row'] = c['zones']['reference'] == c['zones']['new'] == 0
            st = (r1 / 'kprep-status.txt').read_text().strip()
            kp = j(r1 / 'islands-kprep.json')
            c['k_prepare'] = {'status': st, 'log_tail': (r1 / 'kprep.log').read_text().strip().split('\n')[-1][:300],
                              'planes_in_written_output_after_refill': [p for p in kp['planes'] if p['layer'] in ('In1.Cu', 'In4.Cu', 'In5.Cu')]}
        compare[k] = c
    p4 = j(r1 / 'pilot4-jr.json')
    compare['JR_against_pilot4'] = {'layers_equal': p4['copper_ref'] == p4['copper_new'],
        # a plane zone is equal when it is in neither only-list nor in the changed list (zones compared by UUID, every field)
        'plane_zones_equal': {n: not any(n in json.dumps(x) for x in p4['zones']['only_ref'] + p4['zones']['only_new'] + p4['zones']['differ'])
                              for n in p4['zones']['new_planes']},
        'zones': {'pilot4': p4['zones']['ref'], 'new': p4['zones']['new'], 'only_pilot4': p4['zones']['only_ref'], 'only_new': p4['zones']['only_new'],
                  'changed': p4['zones']['differ']},
        'footprints_pose_differ': len(p4['footprints']['pose_or_face_differ']), 'pads_differ': len(p4['pads']['differ'])}
    # repro: board trees byte-identical, DRC by DS-287 terms
    def tree(p, pfx):
        return {l.split('  ', 1)[1].replace(pfx, 'v8-', 1): l.split('  ', 1)[0] for l in p.read_text().split('\n') if l}
    p2 = (REC / 'run2/boards.sha256').read_text().split('  ', 1)[1].split('-osc', 1)[0] + '-'   # v8r2- (before DS-328) or v8run2-
    t1, t2 = tree(REC / 'run1/boards.sha256', 'v8-'), tree(REC / 'run2/boards.sha256', p2)
    rep = {'trees_byte_identical': t1 == t2, 'files': len(t1),
           'drc_ds287_equal': {KEY[b]: (lambda x, y: x['parity'] == y['parity'] and x['unconnected'] == y['unconnected'] and x['per_type'] == y['per_type']
                                        and x['courtyard_items'] == y['courtyard_items'])(drc_terms(j(REC / f'run1/drc-{b}.json')), drc_terms(j(REC / f'run2/drc-{b}.json'))) for b in BOARDS},
           'text_and_items_equal': all((REC / f'run1/{n}-{b}.json').read_bytes().replace(b'v8-osc', b'X') == (REC / f'run2/{n}-{b}.json').read_bytes().replace(p2.encode() + b'osc', b'X')
                                       for b in BOARDS for n in ('items', 'text'))}
    g = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n')
    outside = [l for l in g if l and 'scripts/stack/studies/variant_rebuild_8l/' not in l]
    C = [compare[k] for k in ('JR', 'JL', 'K')]
    rows = {
        'Inputs': not stops and lock_ok and alloc_ok and not outside,
        'Placement': all(c['placement']['pose_or_face_differ'] == 0 and c['placement']['only_reference'] == 0 and c['placement']['only_new'] == 0 for c in C),
        'Nets and pads': all(c['pads']['differ'] == 0 and c['pads']['pad_nets_equal'] and c['fields']['differ'] == 0 for c in C),
        'Copper': all(c['copper']['segments'][0] == c['copper']['segments'][1] and c['copper']['vias'][0] == c['copper']['vias'][1] and c['copper']['differ'] == 0 for c in C),
        'Rules and areas': all(c['non_board_files_equal'] and c['zones']['rule_areas'][0] == c['zones']['rule_areas'][1] for c in C),
        'Layers': all(c['layers']['equal_definition'] for c in C),
        'Zones': all(c['zones_row'] for c in C),
        'Only-layers difference': all(not c['text_other'] for c in C),
        'Planes': all(c['planes_one_area'] for c in C[:2]),
        'Against the scratch copy': compare['JR_against_pilot4']['layers_equal'] and all(compare['JR_against_pilot4']['plane_zones_equal'].values()),
        'DRC and parity': all(c['drc']['new']['parity'] == 0 for c in C),
        'Links': all(c['link_extract_equal'] for c in C),
        # DS-326: after the plane step fix (psf_check.sh), the row takes the fixed step's outcome on the scratch copy
        'K prepare check': (j(HERE / 'psf.json')['osc-core']['pass'] if (HERE / 'psf.json').exists()
                            else compare['K']['k_prepare']['status'] == 'accepted'),
        'Reproducibility': rep['trees_byte_identical'] and all(rep['drc_ds287_equal'].values()) and rep['text_and_items_equal'],
    }
    if not rows['K prepare check']:
        stops.append('the prepare step refuses to add K\'s planes on a scratch copy: ' + compare['K']['k_prepare']['log_tail'])
    for k in ('JR', 'JL', 'K'):
        if compare[k]['drc']['new']['parity']:
            stops.append(f'{k}: parity not 0')
    Path(HERE / 'convert.json').write_text(json.dumps(convert, indent=1) + '\n')
    Path(HERE / 'compare.json').write_text(json.dumps(compare | {'reproducibility': rep}, indent=1) + '\n')
    res = {'brief': 'mc04-variant-rebuild-8l-brief-20261204.md Revision 2 (DS-325)', 'status': 'unvalidated draft',
           'rows': rows, 'failed_rows': [r for r, ok in rows.items() if not ok], 'stops': stops,
           'pins': {'lock_equal': lock_ok, 'allocation_8c1bee03': alloc_ok, 'outside_output_folder': outside},
           'reproducibility': rep}
    res['rows_passed'] = f"{sum(rows.values())} of {len(rows)}"
    psf = j(HERE / 'psf.json') if (HERE / 'psf.json').exists() else None
    if psf:
        res['k_prepare_row_after_fix'] = {'status': 'PASS' if psf['osc-core']['pass'] else 'FAILED', 'fix': 'scripts/pcbgen/prepare_source_planes.py writes and normalises only its zones (DS-326)',
                                          'osc-core': psf['osc-core'], 'record': 'psf.json (psf_check.sh)'}
        res['jr_jl_scratch_check_after_fix'] = {b: psf[b] for b in ('osc-jack-right', 'osc-jack-left')}
        res['jr_jl_scratch_check_after_fix']['status'] = 'FAILED' if not all(psf[b]['pass'] for b in ('osc-jack-right', 'osc-jack-left')) else 'PASS'
        res['jr_jl_scratch_check_after_fix']['cause'] = ('the plane step refuses "unowned zone name conflict": the -12V In4.Cu and +12V In5.Cu plane zones of the '
            'converted JR and JL copies carry the generator names but not the generator UUIDs stable_uuid(board, "pour", name) '
            '(-12V: the pilot 4 namespace UUID; +12V: the UUID of +12V_plane:In4.Cu); the step wrote no output, so the planes and footprints measured are the converted copies\' own')
    if True:
        res['k_prepare_row'] = {'status': 'FAILED (before the fix, 74e6bfae)', 'ruling': 'DS-326: K accepted as a layer-table conversion only',
            'cause': 'scripts/pcbgen/prepare_source_planes.py normalize_file rewrote child UUID lines in '
                     f"{j(HERE / 'kprep-analysis.json')['footprints_changed']} of {j(HERE / 'kprep-analysis.json')['footprints']} K footprints "
                     '(only those lines); its own footprint byte guard then refused the output'}
    proof = j(HERE / 'resave-proof.json')['changed_lines']
    res['save_normalisation_class'] = {'ruling': 'DS-326: permitted by exact pattern and count',
        'pattern': "an added line of exactly five tabs and '(thickness 0.15)', right after '(size ...)' in '(effects (font ...))' of a "
                   'hidden user property of a footprint (not Reference, Value, Footprint, Datasheet or Description); anything else is other',
        'count': {KEY[b]: compare[KEY[b]]['text_diff']['property_font_thickness'] for b in BOARDS},
        'plain_resave_of_reference': {KEY[b]: proof[b]['property_font_thickness'] for b in BOARDS},
        'other_in_plain_resave': {KEY[b]: proof[b]['other'] for b in BOARDS}, 'proof': 'resave-proof.json (resave_proof.sh)'}
    if res['save_normalisation_class']['count'] != res['save_normalisation_class']['plain_resave_of_reference'] or \
            res['save_normalisation_class']['count'] != {'JR': 98, 'JL': 140, 'K': 490}:
        stops.append('the save-normalisation count differs from the ruled count or from the plain resave')
    res['exit_code'] = 1 if res['failed_rows'] or stops else 0
    Path(HERE / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'rows': rows, 'stops': stops}, indent=1))
    sys.exit(res['exit_code'])


if __name__ == '__main__':
    main()
