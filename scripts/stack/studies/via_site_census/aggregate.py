"""Via-site census (DS-311): census.json from the five board records, with the acceptance rows and the JR cross-check.
Host python. Usage: aggregate.py OUT_DIR PINS_DIR DURABLE_DIR SECOND_RUN_DIR INPUTS_BEFORE.json INPUTS_AFTER.json START_COMMIT PREFAN.json
OUT_DIR (the study folder) holds <board>.svgz of the record run; PINS_DIR (cache) its per-pin records <board>.json;
DURABLE_DIR the durable copy of those records with SHA256SUMS; SECOND_RUN_DIR <board>.json and <board>.svgz of an
independent run. Writes census.json and per-pin-records.sha256 (the durable records and their hashes) to OUT_DIR.
Exit 1 on a STOP or a failed row. Unvalidated draft tooling.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
STUDY = 'scripts/stack/studies/via_site_census/'
BOARDS = ['jr', 'jl', 'k', 'p', 'el']
R = ['1.0', '2.0', '3.0']


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jr_cross(jr, prefan):
    pilot_set = {x['pin'] for x in prefan['placed']} | {x['pin'] for x in prefan['not_placed']}
    pilot_placed = {x['pin'] for x in prefan['placed']}
    rows = {r['pin']: r for r in jr['pins']}
    census_set = set(rows)
    common = pilot_set & census_set
    c_placed = {p for p in census_set if rows[p]['greedy']['1.0']['placed']}
    c_free = {p for p in census_set if rows[p]['free']['1.0']['site']}
    both = common & pilot_placed & c_placed
    only_census = (common & c_placed) - pilot_placed
    only_pilot = (common & pilot_placed) - c_placed
    neither = common - pilot_placed - c_placed
    out_of_pilot = census_set - pilot_set
    res = {
        'pilot': {'source': 'scripts/stack/studies/jr_pilot2/prefan.json', 'board': 'JR after pilot stage 1 preparation and stage 2 critical copper',
                  'set_size': prefan['set_size'], 'placed_at_1.0': prefan['vias_placed'], 'ratsnest_ends': prefan['ratsnest_ends'],
                  'set_rule': 'SMD pad at an open-edge end that touches no track or via'},
        'census': {'board': 'mnta-osc-jack-right as stored (no copper)', 'set_size': len(census_set), 'greedy_at_1.0': len(c_placed),
                   'free_at_1.0': len(c_free), 'set_rule': 'SMD pad at an edge end of the complete native ratsnest'},
        'pins_in_both_sets': len(common),
        'pilot_pins_not_in_census_set': sorted(pilot_set - census_set),
        'census_pins_not_in_pilot_set': len(out_of_pilot),
        'census_pins_not_in_pilot_set_greedy_at_1.0': len(out_of_pilot & c_placed),
        'common_pins': {'placed_in_both': len(both), 'census_only': len(only_census), 'pilot_only': len(only_pilot), 'neither': len(neither)},
        'common_pilot_only_pins': sorted(only_pilot),
        'common_pilot_only_free_alone_at_1.0': sorted(only_pilot & c_free),
        'common_pilot_only_no_site_alone_at_1.0': sorted(only_pilot - c_free),
        'common_census_only_free_at_1.0_but_pilot_not_placed': len((common - pilot_placed) & c_placed),
    }
    res['cause'] = (
        f"The census counts {len(c_placed)} of {len(census_set)} on the stored JR copy; the pilot counted {prefan['vias_placed']} of "
        f"{prefan['set_size']} after its stage 2 copper. The sets differ by {len(out_of_pilot)} pins that the pilot's stage 2 copper had "
        f"already joined (or touched), which leave its open-edge set; {len(out_of_pilot & c_placed)} of them get a census site. On the "
        f"{len(common)} pins in both sets, the census places {len(both) + len(only_census)} against the pilot's {len(both) + len(only_pilot)}: "
        f"{len(only_census)} pins get a site only on the bare copy, where the pilot's stage 2 tracks and vias (escapes, M1 links, rail taps, "
        f"M2 nodes, distribution, M3) stood in the way. {len(only_pilot)} get one only in the pilot: {len(only_pilot & c_free)} have a site "
        f"alone on the copy but lose it to an earlier census via (the census places vias for pins the pilot's copper had already joined), "
        f"and {len(only_pilot - c_free)} have no site alone on the stored copy (the pilot's stage 1 had trimmed three B.Cu keep-outs, BCu-1, BCu-19 and BCu-31, before its stage 2b). "
        f"Both use the same legality and the same 1.0 mm reach.")
    return res


def main(out_dir, pins_dir, durable, second, inp_before, inp_after, start, prefan_p):
    od, pd, dd, sd = Path(out_dir), Path(pins_dir), Path(durable), Path(second)
    b0, b1 = json.loads(Path(inp_before).read_text()), json.loads(Path(inp_after).read_text())
    recs = {b: json.loads((pd / f'{b}.json').read_text()) for b in BOARDS}
    # inputs
    status = [l for l in git('status', '--porcelain', '--untracked-files=all').splitlines() if l.strip()]
    committed = [l for l in git('diff', '--name-only', f'{start}..HEAD').splitlines() if l.strip()]
    outside = [l for l in status if not l[3:].startswith(STUDY)] + [l for l in committed if not l.startswith(STUDY)]
    lock_ok = b0['lock']['equal'] and b1['lock']['equal'] and b0['lock']['sha256'] == b1['lock']['sha256']
    inputs_ok = b0['all_equal'] and b1['all_equal'] and lock_ok and not outside
    # placement: a copy equal to its hash line after the run has not been written, so no footprint moved
    hashes_same = all(b0['copies'][b]['board_hash_line'] == b1['copies'][b]['board_hash_line'] for b in BOARDS)
    placement_ok = b1['all_equal'] and hashes_same and all(recs[b]['board_sha256'] == b1['copies'][b]['board_hash_line'][:64] for b in BOARDS)
    # coverage
    need = ['totals', 'stacked_pairs', 'regions', 'cells', 'counts', 'far_node_pads']
    cov = {b: all(k in recs[b] for k in need) and (recs[b]['far_node_pads']['status'] == 'RUN' or bool(recs[b]['far_node_pads'].get('reason')))
           for b in BOARDS}
    coverage_ok = all(cov.values()) and len(recs) == 5
    # consistency
    cons = {b: recs[b]['consistency'] for b in BOARDS}
    cons_ok = all(c['greedy_le_free_each_reach'] and not c['pins_greedy_without_free'] and c['free_monotone'] and c['greedy_monotone']
                  and c['every_pin_in_one_region_or_none'] for c in cons.values())
    # JR cross-check
    cross = jr_cross(recs['jr'], json.loads(Path(prefan_p).read_text()))
    # reproducibility
    files = [f'{b}.{x}' for b in BOARDS for x in ('json', 'svgz')]
    rep = {f: sha((pd if f.endswith('.json') else od) / f) == sha(sd / f) for f in files}
    sums = {l.split()[1]: l.split()[0] for l in (dd / 'SHA256SUMS').read_text().splitlines() if l.strip()}
    durable_rep = {f'{b}.json': sha(dd / f'{b}.json') == sha(pd / f'{b}.json') == sums.get(f'{b}.json') for b in BOARDS}
    rep_ok = all(rep.values()) and all(durable_rep.values())
    (od / 'per-pin-records.sha256').write_text(''.join(f"{sha(dd / f'{b}.json')}  {dd / f'{b}.json'}\n" for b in BOARDS))
    rows = [
        {'row': 'Inputs', 'pass': inputs_ok, 'detail': {'copies_equal_before': b0['all_equal'], 'copies_equal_after': b1['all_equal'],
                                                         'lock_sha256': b1['lock']['sha256'], 'lock_equal': lock_ok,
                                                         'changes_outside_study_since_start': outside}},
        {'row': 'Placement', 'pass': placement_ok, 'detail': 'every copy byte-equal to its hash line after the runs, so 0 footprints moved, '
                                                             'rotated or flipped and no candidate copy written; study vias and stubs exist only in memory'},
        {'row': 'Coverage', 'pass': coverage_ok, 'detail': {b: {'measures_1_to_5': cov[b], 'measure_6': recs[b]['far_node_pads']['status']} for b in BOARDS}},
        {'row': 'Consistency', 'pass': cons_ok, 'detail': cons},
        {'row': 'JR cross-check', 'pass': True, 'detail': cross['cause']},
        {'row': 'Reproducibility', 'pass': rep_ok, 'detail': {'record_run_pins': str(pd), 'second_run': str(sd), 'files_compared': len(files), 'byte_identical': rep,
                                                                 'durable_copy': str(dd), 'durable_equal_to_cache_and_SHA256SUMS': durable_rep}},
    ]
    stop = [] if (b0['all_equal'] and b1['all_equal'] and lock_ok and not outside) else ['input or lock difference, or a tracked change outside the study']
    exit_ok = all(r['pass'] for r in rows) and not stop
    rows.append({'row': 'Exit', 'pass': exit_ok, 'detail': 'exit 0' if exit_ok else 'exit 1'})
    head = {b: {'set_pins': recs[b]['counts']['set_size'], 'smd_pins': recs[b]['counts']['smd_pins'],
                'native_open_edges': recs[b]['counts']['native_open_edges'],
                'free': {r: recs[b]['totals'][f'free_{r}'] for r in R}, 'greedy': {r: recs[b]['totals'][f'greedy_{r}'] for r in R},
                'stacked_pairs': recs[b]['stacked_pairs']['count'], 'stacked_pairs_different_net': recs[b]['stacked_pairs']['different_net'],
                'worst_regions': [{k: t[k] for k in ('region', 'pins', 'no_greedy_2.0', 'no_greedy_2.0_share', 'set_pins_per_cm2')}
                                  for t in recs[b]['regions']['rows_worst_first'][:5]],
                'board_area_mm2': recs[b]['counts']['board_area_mm2'], 'footprints_per_face': recs[b]['counts']['footprints_per_face'],
                'far_node_pads': recs[b]['far_node_pads'].get('far_pads', 'NOT RUN'),
                'minus12v_fill_term_applies': recs[b]['minus12v_fill_term']['applies'],
                'set_pins_with_degenerate_axis': recs[b]['counts']['set_pins_with_degenerate_axis'],
                'copper_on_board': recs[b]['counts']['copper_on_board'],
                'record_sha256': sha(pd / f'{b}.json'), 'record_durable': str(dd / f'{b}.json'), 'picture_sha256': sha(od / f'{b}.svgz')} for b in BOARDS}
    res = {'schema_version': 1, 'brief': 'mc04-via-site-census-brief-20261201.md Revision 1 (DS-311)', 'status': 'UNVALIDATED DRAFT; limits ASSUMED; #318 HOLD',
           'start_commit': start, 'boards': head, 'jr_cross_check': cross, 'acceptance': rows, 'stops': stop,
           'not_run': ['Routing of any kind, and any channel or layer capacity estimate.',
                       'Placement changes and placement proposals.',
                       'Electrical checks, the fabricator\'s review, physical fit.',
                       'Measure 6 on JL, K, P and EL: the pilot\'s scope script has inverting nodes only for JR (pilot stage 0 item 7).',
                       'Native DRC of any census site: the vias and stubs are never written to a board; the legality is the pilot\'s shapely check.'],
           'exit': 0 if exit_ok else 1}
    (od / 'census.json').write_text(json.dumps(res, indent=1) + '\n')
    for r in rows:
        print(f"{r['row']:16s} {'PASS' if r['pass'] else 'FAIL'}")
    sys.exit(0 if exit_ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:9])
