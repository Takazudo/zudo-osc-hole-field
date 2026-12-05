"""JR block relief study (DS-327): assemble the tracked records and the README from run 1 (and run 2 for Reproducibility).

Usage: result.py START_COMMIT   (repository root; host python, the study venv)
Reads .circuit-cache/jr-relief2-work/ (stage 0 items 1 to 3, demand, seed checks), .circuit-cache/jr-relief2-run/run1/
(levels, proof), the run 1 trial folders, and repro.json; writes stage0.json, demand.json, levels.json, proof.json,
k-carry.json, result.json and README.md into this folder. The figures in the README come from those records only.
Exit 1 on a STOP or on a failed Inputs, Fixed parts or Reproducibility row. Unvalidated draft tooling.
"""
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
C = ROOT / '.circuit-cache'
W = C / 'jr-relief2-work'
R1 = C / 'jr-relief2-run/run1'
T1 = C / 'jr-relief2-trial/run1'
P6 = C / 'jr-relief2-p6'
TIMING = ('process_sec', 'cause_record_process_sec', 'process_sec_note')
LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
FAMS = ('envelope', 'offset', 'mix4_vca', 'wavefolder', 'noise')


def jl(p):
    return json.loads(Path(p).read_text())


def wr(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=1) + '\n')


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def strip(o):
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k not in TIMING and not k.endswith('_sec') and k != 'board_sha256'}
    if isinstance(o, list):
        return [strip(v) for v in o]
    return o


def p6_compare():
    """Base trial (run 1) against pilot 6's 8L class 1 to 6 records: whole records less timing and board hashes, and figures."""
    rows = {}
    names = {1: 'escapes', 2: 'm1', 3: 'm2', 4: 'm3', 5: 'local', 6: 'fanout'}
    s = T1 / 'base-jr/route/stage2'
    for n, c in names.items():
        a, b = P6 / f'rec-{n}-{c}.json', s / f'rec-{n}-{c}.json'
        if not b.exists():
            rows[str(n)] = {'class': c, 'status': 'NOT RUN or incomplete'}
            continue
        ja, jb = jl(a), jl(b)
        eq = strip(ja) == strip(jb)
        diff_keys = sorted(k for k in set(ja) | set(jb) if k not in TIMING and strip(ja.get(k)) != strip(jb.get(k)))
        da, db = jl(P6 / f'drc-{n}/drc-summary.json'), jl(s / f'drc-{n}/drc-summary.json')
        rows[str(n)] = {'class': c, 'record_equal_less_timing': eq, 'keys_differing': diff_keys[:20],
                        'pilot6': {'segments': ja.get('segments'), 'vias': ja.get('vias')}, 'base_trial': {'segments': jb.get('segments'), 'vias': jb.get('vias')},
                        'drc_pilot6': {'errors': da['rule_errors'], 'parity': da['schematic_parity_issues'], 'unconnected': da.get('unconnected_items')},
                        'drc_base_trial': {'errors': db['rule_errors'], 'parity': db['schematic_parity_issues'], 'unconnected': db.get('unconnected_items')}}
    r6a = jl(P6 / 'rec-6-fanout.json')
    un_a = [p for p in r6a['pins'] if p.get('sited') is False and 'skipped' not in p]
    fig_a = {'escapes': '280 of 280', 'm1': '194 of 194', 'class6_connections': r6a['connections'], 'class6_completed': r6a['completed'],
             'unsited_by_class': dict(sorted(Counter(p['class'] for p in un_a).items())), 'unsited_pins': len(un_a)}
    return rows, fig_a


def slim(proof, name):
    """Tracked copy of a proof record: the 5 mm free-area cells summed per region and face (the per-cell table stays in the
    durable copy, records/NAME, to keep tracked files under 1 MB)."""
    def summ(cells):
        out = {}
        for c in cells:
            r = out.setdefault(f"{c['region']} {c['face']}", {'cells': 0, 'area_mm2': 0.0, 'free_mm2': 0.0})
            r['cells'] += 1
            r['area_mm2'] += c['area_mm2']
            r['free_mm2'] += c['free_mm2']
        return {k: {'cells': v['cells'], 'area_mm2': round(v['area_mm2'], 3), 'free_mm2': round(v['free_mm2'], 3)} for k, v in sorted(out.items())}
    p = json.loads(json.dumps(proof))
    for row in [p['base']] + list(p['levels'].values()):
        if 'free_area' in row:
            row['free_area_by_region_and_face'] = summ(row.pop('free_area'))
            row['free_area_cells'] = f'per 5 mm cell in the durable copy, records/{name}'
    return p


def figs(trial):
    if not trial or trial.get('status') != 'COMPLETE':
        return None
    return {k: trial[k] for k in ('escapes', 'escape_signal_vias', 'm1', 'm1_via_failed', 'm2_nodes', 'm2_nodes_complete', 'class6_connections',
                                  'class6_completed', 'unsited_pins', 'unsited_signal_pins', 'unsited_by_class', 'unsited_by_cause')}


def main(start):
    s0 = jl(W / 's0.json')
    demand = jl(W / 'demand.json')
    lv = jl(R1 / 'levels.json')
    klv = jl(R1 / 'k-levels.json')
    pj = jl(R1 / 'proof-jr.json')
    pk = jl(R1 / 'proof-k.json')
    rep = jl(W / 'repro.json') if (W / 'repro.json').exists() else {'pass': None, 'status': 'NOT RUN'}
    inb, ina = jl(C / 'jr-relief2-logs/inputs-before.json'), jl(W / 'inputs-after.json')
    stops = []
    # ---- stage 0 with item 4
    base = pj['levels']['0']
    s0['brief'] = 'DS-327 Revision 1, JR block relief study, stage 0'
    s0['item4_baseline'] = {'board_sha256': pj['base']['board_sha256'], 'courtyard_overlaps': pj['base']['courtyard_overlaps'],
                            'drc': pj['base']['drc'], 'census': pj['base']['census'], 'metrics': pj['base']['metrics'],
                            'trial': base.get('trial'), 'k': {'board_sha256': pk['base']['board_sha256'], 'census': pk['base']['census'],
                                                             'metrics': pk['base']['metrics'], 'drc': pk['base']['drc']}}
    s0['ds328'] = ('the base v8-osc-jack-right (10239aee...) carries its -12V In4.Cu and +12V In5.Cu plane zones with generator names but not '
                   'generator UUIDs; DS-328 rules that the study continues on 10239aee unchanged (a zone UUID alters no geometry). No script '
                   'of this study selects a plane zone by UUID (by name, or by net and layer); the trial preparation calls no plane step')
    wr('stage0.json', s0)
    # ---- demand, levels, proof, k-carry
    wr('demand.json', demand)
    wr('levels.json', lv)
    wr('proof.json', slim(pj, 'proof-jr.json'))
    src_need = {'where_the_rule_enters': s0['item1_chain'].get('where_a_relief_rule_enters'),
                'role_key': s0['item3_st11']['role_key']['rule'],
                'st11_first': s0['item3_st11']['finding'],
                'statement': ('A family rule cannot be a part-by-part template: no family is congruent on JR (stage 0 item 2) and JR and K hold '
                              'different parts of the same instances. What carries is the level 2 rule itself: a reserve ring around each '
                              'fine-pitch part (smallest ring that gives every pin a site), entered in the front-board placer '
                              '(front_replace place_277 seating and rounds) as a keep-out for other parts\' pads before free parts are '
                              'placed, with the guard filter (M1, M2, M3 not worse) as a seat condition. It keys on the fine-pitch part '
                              'itself (pad pitch) and on the instance named in the sheet file, so it needs neither the relief role key '
                              'nor ST-11; a role-keyed level 1 rule would need a role key read from the sheets (stable on both boards) or '
                              'ST-11 fixed first if it is read from the netlist Role field. No source is edited (NOT RUN).')}
    kc = {'schema_version': 1, 'brief': 'DS-327 Revision 1, stage 4 carry-over to K', 'status': 'UNVALIDATED DRAFT; scratch, not a candidate',
          'levels': klv, 'proof': slim(pk, 'proof-k.json'), 'source_would_need': src_need}
    fam_k = {}
    k2 = pk['levels'].get('2', {})
    for f in FAMS:
        r = klv['levels']['2']['families'].get(f)
        if r is None:
            fam_k[f] = {'verdict': 'family absent on K'}
            continue
        brs = (k2.get('guards') or {}).get('failures_by_instance') or {}
        fam_k[f] = {'level2': r['verdict'], 'parts_moved': r['parts_moved'], 'face_changes': r['face_changes'],
                    'parts_without_seat': r.get('parts_without_seat'), 'level3_area_sum_mm2': r.get('level3_area_sum_mm2'),
                    'instances_without_full_reserve': {i: len(v['unseated']) for i, v in klv['levels']['2']['detail'].get(f, {}).get('instances', {}).items() if v['unseated']},
                    'guard_breaches_by_instance': {i: v for i, v in brs.items()}}
    kc['per_family'] = fam_k
    wr('k-carry.json', kc)
    # ---- acceptance
    git_out = [l for l in git('status', '--porcelain', '--untracked-files=all').splitlines() if l.strip()]
    outside = [l for l in git_out if 'scripts/stack/studies/jr_block_relief/' not in l]
    lock = hashlib.sha256((ROOT / 'design/grid/placements.lock.json').read_bytes()).hexdigest()
    commits_outside = [l for l in git('log', '--format=%h %s', '--name-only', f'{start}..HEAD').split('\n\n') if l.strip()]
    inputs_ok = inb['all_equal'] and ina['all_equal'] and lock == LOCK_SHA and not outside
    fixed_rows = {lvl: {k: r['geometry'][k] for k in ('fixed_parts_in_move_list', 'unmoved_parts_changed', 'apply_record_verdict', 'apply_unchanged',
                                                        'fh12_identical_to_base')} for lvl, r in list(pj['levels'].items()) + [('K ' + k, v) for k, v in pk['levels'].items()] if lvl != '0'}
    fixed_ok = all(not v['fixed_parts_in_move_list'] and not v['unmoved_parts_changed'] and v['apply_record_verdict'] == 'PASS' and v['fh12_identical_to_base']
                   for v in fixed_rows.values())
    if not fixed_ok:
        stops.append('a scratch board changes a fixed part, a net, a pad, a rule or an area')
    cmp_rows, fig_p6 = p6_compare()
    base_fig = figs(base.get('trial'))
    repro_base = None
    if base_fig is None:
        stops.append('base trial not complete')
    else:
        repro_base = all(r.get('record_equal_less_timing') for r in cmp_rows.values())
        same_fig = (base_fig['escapes'] == fig_p6['escapes'] and base_fig['m1'] == fig_p6['m1'] and base_fig['class6_connections'] == fig_p6['class6_connections']
                    and base_fig['class6_completed'] == fig_p6['class6_completed'] and base_fig['unsited_by_class'] == fig_p6['unsited_by_class'])
        if not same_fig:
            stops.append('the base trial does not reproduce pilot 6 class 1 to 6 figures')
        for n, d in base['trial']['drc_after_class'].items():
            if d['error_items'] or d['parity_items']:
                stops.append(f'the base trial ends class {n} with a DRC error-severity or parity item')
    levels_rows = {}
    for lvl in ('1', '2'):
        for f in FAMS:
            r = lv['levels'][lvl]['families'].get(f, {})
            levels_rows[f'L{lvl} {f}'] = {k: r.get(k) for k in ('parts_moved', 'largest_move_mm', 'face_changes', 'verdict', 'parts_without_seat', 'level3_area_sum_mm2')}
    geo_rows = {lvl: {'geometry_pass': r['geometry']['pass'], 'guards_pass': r['guards']['pass'], 'new_drc_errors': len(r['geometry']['drc']['new_error_items']),
                      'parity': r['geometry']['drc']['parity_items'], 'courtyard_overlaps': r['geometry']['courtyard_overlaps'],
                      'guard_failures_by_instance': r['guards']['failures_by_instance']} for lvl, r in pj['levels'].items() if lvl != '0'}
    via_table = []
    for lvl, r in pj['levels'].items():
        t = figs(r.get('trial'))
        via_table.append({'board': 'base' if lvl == '0' else f'level {lvl}', 'census_free': r['census']['free'], 'census_greedy': r['census']['greedy'],
                          'pins_with_no_site_alone': r['census']['no_site_alone'], 'stacked_different_net_pairs': r['census']['stacked_different_net'],
                          'trial_unsited_signal_pins': t['unsited_signal_pins'] if t else None, 'trial_unsited_pins': t['unsited_pins'] if t else None,
                          'trial_unsited_by_class': t['unsited_by_class'] if t else None, 'trial_escapes': t['escapes'] if t else None,
                          'trial_m1': t['m1'] if t else None, 'trial_class6_connections': f"{t['class6_completed']} of {t['class6_connections']}" if t else None, 'trial_m2_nodes_complete': f"{t['m2_nodes_complete']} of {t['m2_nodes']}" if t else None,
                          'trial_status': (r.get('trial') or {}).get('status', 'NOT RUN')})
    acc = {
        'Inputs': {'pass': inputs_ok, 'inputs_before_all_equal': inb['all_equal'], 'inputs_after_all_equal': ina['all_equal'], 'lock_sha256': lock,
                   'lock_byte_equal': lock == LOCK_SHA, 'git_status_outside_folder': outside, 'start_commit': start},
        'Fixed parts': {'pass': fixed_ok, 'rows': fixed_rows},
        'Congruence': {fam: v.get('verdict') for fam, v in s0['item2_congruence'].items()},
        'Demand': {'unsited_pins': demand['unsited_pins']['total'], 'in_families': demand['unsited_pins']['in_families'],
                   'outside_the_families': demand['unsited_pins']['outside_the_families'], 'open_edges': demand['open_edges']['open_edges'],
                   'edges_by_family_and_sort': demand['open_edges']['by_family_and_sort'], 'all_assigned': demand['open_edges']['all_assigned'] and demand['unsited_pins']['all_assigned']},
        'Levels': levels_rows, 'Level 3 board sum mm2': lv['levels']['3']['board_sum_mm2'],
        'Geometry and guards': geo_rows,
        'Via sites': via_table,
        'K carry-over': fam_k,
        'Reproducibility': {'pass': rep.get('pass'), 'files_compared': rep.get('files_compared'), 'byte_identical': rep.get('byte_identical'),
                            'equal_after_named_terms': rep.get('equal_after_named_terms'), 'differences': rep.get('differences')},
        'Base trial against pilot 6': {'reproduces_figures': not any('reproduce' in s for s in stops), 'records_equal_less_timing': repro_base,
                                       'per_class': cmp_rows, 'pilot6_figures': fig_p6, 'base_trial_figures': base_fig,
                                       'brief_baseline_note': ("the brief's baseline of 234 unsited signal pins is pilot 5's figure; pilot 6's class 6 "
                                                               f"record gives {fig_p6['unsited_by_class'].get('Default')} unsited Default (signal) pins")},
    }
    exit_bad = bool(stops) or not inputs_ok or not fixed_ok or rep.get('pass') is not True
    acc['Exit'] = {'code': 1 if exit_bad else 0, 'stops': stops}
    acc['Durable copy'] = {'path': '/mnt/project-files/osc-fh12-variant/jr-block-relief/', 'hash_list': 'SHA256SUMS', 'status': 'see durable-files.sha256 and the README'}
    res = {'schema_version': 1, 'brief': 'DS-327 Revision 1, JR block relief study (mc04-jr-block-relief-study-brief-20261205.md)',
           'status': 'UNVALIDATED DRAFT; scratch placements only, nothing adopted; #318 stays HOLD', 'start_commit': start,
           'scratch_boards': {k: {'path': f'.circuit-cache/jr-relief2-scratch/run1/{k}/', 'label': 'scratch, not a candidate'} for k in ('jr-L1', 'jr-L2', 'k-L2')},
           'acceptance': acc, 'attempts': jl(HERE / 'attempts.json')['attempts'],
           'not_run': ['classes 7 to 9 and any estimate of channels gained (pilot 7 measures them)',
                       'changing the placement source, rerunning the variant chain, the link re-check on a new placement',
                       'any electrical check beyond the M1, M2 and M3 distance guards: loop areas, stability, crosstalk',
                       'a smaller signal via, via in the pad for signal pins, hand finishing',
                       'board outline or region changes (level 3 is a measurement only)',
                       'assembly effects of a face change, the fabricator\'s review, physical fit and any first article',
                       'JL, P and EL', 'the fan-out trial on K (brief: no trial on K)',
                       'FH12 terms T1 to T3 recomputed on the scratch boards: shown as on the base by identical FH12 footprints (the only inputs of T1 to T3)']}
    wr('result.json', res)
    if (W / 'repro.json').exists():
        wr('repro.json', rep)
    print('stops', stops, 'exit', acc['Exit']['code'])
    return res


if __name__ == '__main__':
    r = main(sys.argv[1])
    sys.exit(r['acceptance']['Exit']['code'])
