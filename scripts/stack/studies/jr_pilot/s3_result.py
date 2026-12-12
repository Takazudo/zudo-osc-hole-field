"""JR pilot result.json: every acceptance row of the brief (Revision 3, DS-299) from the stage records. Host python.

Usage: s3_result.py RESULT_DIR REPLAY_DIR OUT.json
RESULT_DIR is the stage 3 result copy (.circuit-cache/jr-pilot-r<n>/, or jr-pilot-r0 when no attempt produced a
session file); REPLAY_DIR its second run. Reads the attempt records .circuit-cache/jr-pilot-a<n>/attempt.json, the
DSN checks, prep.json and critical.json of the study, and checks the inputs against their pins.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
PINS = {'.circuit-cache/fh12-variant/run/netlists/osc-jack-right.net': '045508fa',
        'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json': '8c1bee03',
        'design/grid/placements.lock.json': '297300b0'}
LOCK_TAIL = '5b88dbe8'


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def norm_sha(p):
    """Board: raw bytes. JSON record: without the fields that only name the copy's folder."""
    if not p.exists():
        return None
    if p.suffix != '.json':
        return hashlib.sha256(p.read_bytes()).hexdigest()
    d = json.loads(p.read_text())
    for k in ('board', 'dump'):
        d.pop(k, None)
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def main(res_dir, rep_dir, out):
    prep, crit = load(D / 'prep.json'), load(D / 'critical.json')
    st0 = load(D / 'stage0.json')['item7_critical_nets']
    attempts = [a for a in (load(f'.circuit-cache/jr-pilot-a{n}/attempt.json') for n in (1, 2, 3)) if a]
    pre_dsn = load('.circuit-cache/jr-pilot-dsncheck/dsn-check.json')
    att_dsn = [load(f"{a['dir']}/dsn-check.json") for a in attempts]
    mp, drc = load(f'{res_dir}/mp.json'), load(f'{res_dir}/final/drc-summary.json')
    rat = load(f'{res_dir}/final/ratsnest.json')
    poses = load(f'{res_dir}/poses.json')
    ci, cf = load(f'{res_dir}/critical-import.json'), load(f'{res_dir}/critical-finish.json')
    finishing = (ROOT / res_dir / 'finishing.txt').read_text().strip()
    session = finishing != 'not run: no session file'
    rows = {}
    # Inputs
    pins = {p: sha(p) for p in PINS}
    pins_ok = all(pins[p].startswith(v) for p, v in PINS.items()) and pins['design/grid/placements.lock.json'].endswith(LOCK_TAIL)
    hl = (ROOT / '.circuit-cache/fh12s3r-boards.sha256').read_text().split('\n')
    hl_bad = []
    for line in filter(None, hl):
        h, f = line.split(None, 1)
        f = f.strip().lstrip('*')
        fp = ROOT / '.circuit-cache' / f if not f.startswith('/') else Path(f)
        if not fp.exists() or hashlib.sha256(fp.read_bytes()).hexdigest() != h:
            hl_bad.append(f)
    status = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    outside = [s for s in status if not s[3:].startswith('scripts/stack/studies/jr_pilot/')]
    rows['Inputs'] = row('PASS' if pins_ok and not hl_bad and not outside else 'FAIL',
                         {'pins_sha256': pins, 'rule_copy_hash_list_entries': len([l for l in hl if l]), 'rule_copy_mismatches': hl_bad,
                          'git_status_outside_study': outside})
    rows['Placement'] = row('PASS' if poses and not (poses['moved_rotated_or_flipped'] or poses['missing'] or poses['added']) else 'FAIL',
                            {k: poses[k] for k in ('footprints', 'moved_rotated_or_flipped', 'missing', 'added', 'uuid_changed', 'lock_changed')} if poses else None)
    kt = prep['step2_keepout_trim']
    items_not_allowed = drc['per_type'].get('items_not_allowed/error', 0) + drc['per_type'].get('items_not_allowed/warning', 0)
    rows['Keep-outs'] = row('PASS' if abs(kt['debit_mm2'] - 53.55) < 0.01 and 54 <= kt['replacement']['area_mm2'] <= 60
                            and prep['step3_neckdown_removed']['count'] == 44 and items_not_allowed == 0 else 'FAIL',
                            {'debit_mm2': kt['debit_mm2'], 'replacement_mm2': kt['replacement']['area_mm2'], 'neckdown_removed': prep['step3_neckdown_removed']['count'],
                             'no_signal_areas': [a['name'] for a in prep['step5_no_signal_areas']['added']], 'items_not_allowed_final': items_not_allowed,
                             'dsn_check_before_first_attempt': {k: pre_dsn[k] for k in ('structure_keepouts', 'matched_by_group', 'unmatched', 'stop')}})
    dru = [sha(f'{a["dir"]}/osc-jack-right.kicad_dru') for a in attempts] + [sha(f'{res_dir}/osc-jack-right.kicad_dru')]
    rule_ref = sha('.circuit-cache/fh12s3r-osc-jack-right/osc-jack-right.kicad_dru')
    rows['Rule file'] = row('PASS' if all(h == rule_ref for h in dru) else 'FAIL', {'rule_copy_sha256': rule_ref, 'copies': dru})
    s2d = crit['drc_after_each_class']['5 m3']
    rows['Prepared board'] = row('PASS' if not prep['drc_end_of_stage1']['rule_errors'] and not prep['drc_end_of_stage1']['schematic_parity_issues']
                                 and not s2d['rule_errors'] and not s2d['schematic_parity_issues'] else 'FAIL',
                                 {'end_of_stage1': {k: prep['drc_end_of_stage1'][k] for k in ('rule_errors', 'schematic_parity_issues')},
                                  'end_of_stage2': {k: s2d[k] for k in ('rule_errors', 'schematic_parity_issues')}})
    rows['Critical nets, stage 2'] = row('PASS' if all(crit['scope_complete'].values()) else 'FAIL',
                                         {'complete_by_class': crit['scope_complete'], 'm2_open': [n['net'] for n in crit['scope']['m2']['open']]})
    # critical nets on the final board, from the complete native ratsnest
    nets = set()
    nets |= {n['net'] for n in st0['link_nets']['nets']}
    nets |= set(st0['rails']['nets']) | {n['net'] for n in st0['rails']['local_reference_nets']['nets']}
    nets |= {p['net'] for p in st0['bypass_pairs_M1']['pairs']} | {s['net'] for s in st0['inverting_nodes_M2']['pad_sets']}
    nets |= {n['net'] for n in st0['jack_pot_nets_M3']['nets']}
    open_crit = {n: e for n, e in rat['native_open_edges_by_net'].items() if n in nets}
    tokens = {r['native_net_name']: r['source_net_name'] for r in rat['native_open_edge_source_identities']}
    rows['Critical nets, final'] = row('PASS' if not open_crit else 'FAIL',
                                       {'critical_nets': len(nets), 'open': len(open_crit),
                                        'open_list': [{'net': n, 'source_net': tokens.get(n), 'open_edges': e,
                                                       'class': ('link (FH12)' if n in {x['net'] for x in st0['link_nets']['nets']} else '')
                                                       + (' M2' if n in {s['net'] for s in st0['inverting_nodes_M2']['pad_sets']} else '')
                                                       + (' rail' if n in st0['rails']['nets'] else '')} for n, e in sorted(open_crit.items())]})
    pres = ci and ci['preserved'] and (cf is None or cf['preserved'] or finishing == 'dropped')
    rows['Critical copper preserved'] = row(('PASS' if pres else 'FAIL') if session else 'NOT RUN',
                                            {'after_import': ci and {k: ci[k] for k in ('critical', 'present_unchanged', 'preserved')},
                                             'after_finishing': cf and {k: cf[k] for k in ('critical', 'present_unchanged', 'preserved')}, 'finishing': finishing,
                                             'note': None if session else 'no session file: no import or finishing; the stage 2 copper is checked on the prepared stage 2 board'
                                             + (f" ({ci['present_unchanged']}/{ci['critical']} present unchanged)" if ci else '')})
    esc = crit['scope']['escapes']
    rows['FH12 escapes'] = row('PASS' if esc['complete'] and drc['fh12_clearance_items'] == [] and not drc['per_type'].get('clearance/error') else 'FAIL',
                               {'lands': esc['lands'], 'escaped': esc['escaped'], 'vias_in_lands': len(esc['vias_overlapping_a_land']),
                                'wider_than_0_25': len(esc['segments_wider_than_0_25']), 'fh12_clearance_items_final': len(drc['fh12_clearance_items']),
                                'by_escape': esc['by_escape'], 'relaxations': 'rule 1 and rule 2 only (rule file byte-equal; no neck-down area on the board)'})
    zones = {(z['name'].split(':')[-2], z['layer']): z for z in mp['zones']}
    agnd, p12, m12 = zones[('agnd_plane', 'In1.Cu')], zones[('+12V_plane', 'In4.Cu')], zones[('-12V_plane', 'In3.Cu')]
    rows['Planes'] = row('PASS' if not mp['copper']['tracks_on_In1_In4'] and agnd['islands'] == 1 and p12['islands'] == 1 else 'FAIL',
                         {'tracks_on_In1_In4': len(mp['copper']['tracks_on_In1_In4']), 'agnd_plane_islands': agnd['islands'], '+12V_plane_islands': p12['islands'],
                          '-12V_fill_In3_islands': m12['island_list'], 'agnd_surface_islands': {l: zones[('agnd_surface', l)]['islands'] for l in ('F.Cu', 'B.Cu')}})
    rows['Mounting pads'] = row('PASS' if len(mp['mounting_pads']) == 14 and all(r['connected'] and r['net_after'] == 'AGND' for r in mp['mounting_pads']) else 'FAIL',
                                [{k: r.get(k) for k in ('pad', 'net_before', 'net_after', 'method', 'connected')} for r in mp['mounting_pads']])
    bad_types = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
    bad = {k: v for k, v in drc['per_type'].items() if k.split('/')[0] in bad_types}
    causes = {'silk_over_copper': 'footprint silkscreen over pads (library artwork, not copper)', 'silk_overlap': 'footprint silkscreen overlaps (library artwork)',
              'silk_edge_clearance': 'silkscreen near the board edge (placement, not copper)', 'text_height': 'footprint text below the minimum height (library)',
              'track_dangling': 'FH12 outward escape stubs and stage 2 copper left for the router to continue (no session imported)' if not session else 'track ends not reached by the router',
              'via_dangling': 'stage 2 vias whose onward route the router did not supply', 'lib_footprint_mismatch': 'library comparison', 'lib_footprint_issues': 'library comparison'}
    rows['DRC, new copper'] = row('PASS' if not bad else 'FAIL', {'forbidden_types': bad, 'other_types': {k: {'count': v, 'cause': causes.get(k.split('/')[0], 'see drc.json')}
                                                                                                         for k, v in drc['per_type'].items() if k not in bad},
                                                                  'rule_errors': drc['rule_errors']})
    par = drc['parity']
    par_items = par if isinstance(par, list) else []
    mp_par = [p for p in par_items if re.search(r'J7\d{5}', json.dumps(p)) and 'MP' in json.dumps(p)]
    rows['Parity, final'] = row('PASS' if drc['schematic_parity_issues'] == 14 and len(mp_par) == 14 else 'FAIL',
                                {'parity_items': drc['schematic_parity_issues'], 'mounting_pad_items': len(mp_par)})
    rows['Completion'] = row('FAIL' if rat['native_unconnected_edges'] else 'PASS',
                             {'native_unconnected_edges': rat['native_unconnected_edges'], 'open_nets': rat['native_open_net_count'],
                              'basis': 'complete native ratsnest (ratsnest.py) of the final board', 'session_imported': session,
                              'cause_if_no_session': None if session else 'time limit: no attempt produced a session file, so the board is the stage 2 board',
                              'open_by_net': [{'net': n, 'source_net': tokens.get(n), 'open_edges': e, 'cause': 'time limit' if not session else 'see router log'}
                                              for n, e in sorted(rat['native_open_edges_by_net'].items())],
                              'places': 'not extracted: every open connection shares one cause (no routed session), per-net counts only'})
    narrow = len(mp['copper']['segments_under_0_20_mm'])
    rows['Figures'] = row('PASS' if narrow == 0 else 'FAIL',
                          {'open_nets': rat['native_open_net_count'], 'nets_with_pads_on_board': rat['multi_pad_candidate_net_count'],
                           'vias': mp['copper']['vias'], 'track_length_mm_by_layer': mp['copper']['track_length_mm_by_layer'], 'segments_under_0_20_mm': narrow,
                           'attempts': [{k: a.get(k) for k in ('dir', 'threads', 'time_limit_sec', 'heap_mb', 'nproc', 'exit_code', 'wall_sec', 'passes_seen_in_log')}
                                        | {'status': a['route_py'].get('status'), 'router_runtime_sec': a['route_py'].get('router_runtime_sec'),
                                           'sampled_peak_memory_mb': a['route_py'].get('sampled_peak_memory_mb'), 'unrouted_net_count': a['route_py'].get('unrouted_net_count'),
                                           'dsn_sha256': a['dsn_sha256'], 'ses_sha256': a['ses_sha256'], 'log_sha256': a['log_sha256']} for a in attempts]})
    rep = {}
    for f in ('osc-jack-right.kicad_pcb', 'mp.json', 'final/drc-summary.json', 'final/ratsnest.json', 'critical-import.json'):
        a, b = ROOT / res_dir / f, ROOT / rep_dir / f
        rep[f] = {'result': norm_sha(a), 'replay': norm_sha(b), 'basis': 'raw bytes' if f.endswith('.kicad_pcb') else 'JSON without the copy path fields'}
    rd, rr = load(f'{res_dir}/final/drc-summary.json'), load(f'{rep_dir}/final/drc-summary.json')
    same_drc = rr is not None and all(rd[k] == rr[k] for k in ('schematic_parity_issues', 'per_type', 'unconnected_items', 'rule_errors'))
    board_same = rep['osc-jack-right.kicad_pcb']['result'] == rep['osc-jack-right.kicad_pcb']['replay']
    rows['Reproducibility'] = row(('PASS' if session else 'PASS, router part NOT RUN') if prep['reproducibility']['board_byte_identical'] and crit['replay_byte_identical'] and (board_same and same_drc) else 'FAIL',
                                  {'stage1_byte_identical': prep['reproducibility']['board_byte_identical'], 'stage2_byte_identical': crit['replay_byte_identical'],
                                   'router_part': 'compared from the kept session file' if session else 'NOT RUN: no attempt produced a session file',
                                   'steps_6_7_second_run': rep, 'drc_compared_by_parity_per_type_unconnected': same_drc,
                                   'second_router_run_from_same_dsn': 'all attempts share one DSN body; their counts are in Figures'})
    fails = [k for k, v in rows.items() if v['status'] == 'FAIL' and k != 'Completion']
    rows['Exit'] = row('FAIL' if fails else 'PASS', {'failed_rows_other_than_completion': fails, 'stops': []})
    rows['Durable copy'] = row('NOT RUN', 'written after this record; see the hash list in the durable folder')
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot-routing-brief-20261201.md Revision 3 (DS-299)', 'status': 'UNVALIDATED DRAFT',
           'result_copy': res_dir, 'replay_copy': rep_dir, 'board_sha256': sha(f'{res_dir}/osc-jack-right.kicad_pcb'), 'acceptance': rows,
           'not_run': ['electrical checks of the routed copper (current capacity, voltage drop, return paths, crosstalk, stability)',
                       'plane and stitching review beyond the island count', "the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging",
                       'the mounting-pad assignment in the variant source (248 pads), after tasks C and D merge',
                       'neck-down routing (areas for the current placement, router with neck-down keep-outs filtered)', '#59 output-protection reserve geometry',
                       "via sites for 'M1 by via' as a qualified decoupling path (distances only are reported)", 'physical fit; a first article', 'JL, K, P and EL routing']}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))


if __name__ == '__main__':
    main(*sys.argv[1:4])
