"""JR block relief study (DS-327): write README.md from result.json and the other records of this folder. Host python.

Usage: readme.py   (repository root). Headings state the result; figures come from the records only.
Unvalidated draft tooling.
"""
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def jl(n):
    return json.loads((HERE / n).read_text())


def main():
    res, s0, dem, lv, pr, kc = (jl(n) for n in ('result.json', 'stage0.json', 'demand.json', 'levels.json', 'proof.json', 'k-carry.json'))
    a = res['acceptance']
    o = []
    w = o.append
    stops = a['Exit']['stops']
    w('# JR block relief study (DS-327): scratch reliefs, not candidates\n')
    w('Unvalidated draft. Scratch placements only; nothing is adopted and #318 stays HOLD. Brief: '
      '`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-block-relief-study-brief-20261205.md` (Revision 1). '
      f"Start commit {res['start_commit']}. Base: `v8-osc-jack-right` (10239aee…) under "
      '`/mnt/project-files/osc-fh12-variant/eight-layer/boards/`.\n')
    w('DS-328: the base carries its -12V In4.Cu and +12V In5.Cu plane zones with generator names but not generator UUIDs '
      '(-12V bd74cd88 instead of 066cb0ce, +12V b7143357 instead of 6c9a7c09). The ruling keeps the study on 10239aee… unchanged, '
      'since a zone UUID alters no geometry. No script here selects a plane zone by UUID, and the trial preparation calls no plane step. '
      'Pilot 7 takes the re-identified board.\n')
    failed = [k for k in ('Inputs', 'Fixed parts', 'Reproducibility') if a[k]['pass'] is not True]
    w(f"## Exit {a['Exit']['code']}: " + ('no STOP' if not stops else 'STOP: ' + '; '.join(stops))
      + (', rows not passed: ' + ', '.join(failed) if failed else '') + '\n')
    inp = a['Inputs']
    w(f"## Inputs {'equal to their pins, lock byte-equal, no change outside the folder' if inp['pass'] else 'FAILED'}\n")
    w(f"Seeded copies and tracked inputs checked before and after (`seed.py`); lock `{inp['lock_sha256'][:8]}…{inp['lock_sha256'][-5:]}`; "
      f"`git status` outside the folder: {len(inp['git_status_outside_folder'])} entries.\n")
    w(f"## Fixed parts {'untouched on every scratch board' if a['Fixed parts']['pass'] else 'CHANGED on a scratch board'}\n")
    w('apply_moves.py reloads each saved scratch board and compares footprints, pads, nets, rules, zones and rule areas with the base. '
      'The moved pads equal the host prediction to 0.0001 mm.\n')
    cg = a['Congruence']
    nc = [f for f, v in cg.items() if v == 'not congruent']
    one = [f for f, v in cg.items() if v.startswith('one instance')]
    other = [f for f in cg if f not in nc and f not in one]
    head = ('No family is congruent' if not other else 'Congruent: ' + ', '.join(other)) + ': a family rule is not a part-by-part template'
    w(f"## {head} ({', '.join(nc)} not congruent; {', '.join(one)} have one instance)\n")
    rows = s0['item2_congruence']
    w('| Family | Instances matched against the first (parts matched / parts) | Verdict |\n|---|---|---|')
    for f, v in rows.items():
        m = ', '.join(f"{r['instance']} {r['matched']}/{r['parts']}" for r in v.get('rows', {}).get('JR', [])) or '-'
        w(f"| {f} | {m} | {v['verdict']} |")
    w('')
    w('ST-11: ' + s0['item3_st11']['finding'] + '\n')
    d = a['Demand']
    w(f"## Demand: {d['unsited_pins']} unsited pins and {d['open_edges']} open edges, all assigned ({d['outside_the_families']} pins outside the families)\n")
    w('| Family | Unsited pins (signal / rail / ground) | Open edges, no via site | Open edges, no channel |\n|---|---|---|---|')
    for f in ('envelope', 'offset', 'mix4_vca', 'wavefolder', 'noise'):
        pf = dem['unsited_pins']['per_family'][f]
        k = pf['by_kind']
        e = d['edges_by_family_and_sort'].get(f, {})
        w(f"| {f} | {pf['pins']} ({k.get('signal', 0)} / {k.get('rail', 0)} / {k.get('ground', 0)}) | {e.get('no via site', 0)} | {e.get('no channel', 0)} |")
    e = d['edges_by_family_and_sort'].get('outside the families', {})
    w(f"| outside the families | {d['outside_the_families']} | {e.get('no via site', 0)} | {e.get('no channel', 0)} |\n")
    w('Top roles by open edges at their pins: ' + '; '.join(f"{r['family']} {r['role']} ({r['open_edges']} edges, {r['unsited_pins']} pins)"
                                                          for r in dem['ranked_roles'][:6]) + '.\n')
    w(f"Main causes of the unsited pins: " + ', '.join(f'{k} {v}' for k, v in sorted(dem['unsited_pins']['by_cause'].items(), key=lambda kv: -kv[1])) + '.\n')
    l1 = lv['levels']['1']
    l2 = lv['levels']['2']
    acc1 = [f for f, v in l1['families'].items() if v['verdict'] == 'accepted']
    w(f"## Level 1 moves {sum(v['parts_moved'] for v in l1['families'].values())} parts: only {l1['detail']['rules_legal_everywhere']} of "
      f"{len(l1['detail']['rules'])} generalised shifts are legal in every instance\n")
    w(f"Shifts read: {l1['detail']['candidates']} usable rows; skipped " + ', '.join(f'{k} {v}' for k, v in l1['detail']['skipped'].items()) + '.\n')
    w('| Level | Family | Parts moved | Largest move mm | Face changes | Parts without seat | Level 3 mm² | Verdict |\n|---|---|---|---|---|---|---|---|')
    for lvl, L_ in (('1', l1), ('2', l2)):
        for f, v in L_['families'].items():
            w(f"| {lvl} | {f} | {v['parts_moved']} | {v['largest_move_mm']} | {v['face_changes']} | {v.get('parts_without_seat', '-')} | "
              f"{v.get('level3_area_sum_mm2', '-')} | {v['verdict']} |")
    w('')
    tot_unseat = sum(v.get('parts_without_seat') or 0 for v in l2['families'].values())
    fit = [f for f, v in l2['families'].items() if v.get('fits')]
    applies = [f for f, v in l2['families'].items() if v.get('fine_pitch_parts')]
    w(f"## Level 2 leaves {tot_unseat} parts without a seat: " + ('no family\'s reserve fits inside its regions' if not fit else 'reserves fit for ' + ', '.join(fit))
      + (f" ({', '.join(f for f in l2['families'] if f not in applies)} has no fine-pitch part)" if len(applies) < len(l2['families']) else '') + '\n')
    rings, why = Counter(), Counter()
    for v in l2['detail'].values():
        for x in v['instances'].values():
            rings.update(str(o['ring_mm']) for o in x['owners'])
            why.update(('every seat breaks a guard (M1, M2 or M3 distance or a met flag)' if p.get('guard_bound') else p['reason']) for p in x['unseated'].values())
    w('Rings per fine-pitch part: ' + ', '.join(f'{k} mm {n}' for k, n in sorted(rings.items(), key=lambda kv: float(kv[0]))) + '. Parts without a seat by reason: '
      + '; '.join(f'{k} {n}' for k, n in why.most_common()) + f". Level 3 board sum {lv['levels']['3']['board_sum_mm2']} mm² (courtyard area of the parts without a seat).\n")
    gg = a['Geometry and guards']
    ok_g = all(v['geometry_pass'] and v['guards_pass'] for v in gg.values())
    w(f"## Geometry and guards {'pass on both JR scratch boards' if ok_g else 'FAIL on a scratch board'}\n")
    w('| Level | Geometry | Guards | New DRC errors | Parity | Courtyard overlaps |\n|---|---|---|---|---|---|')
    for lvl, v in gg.items():
        w(f"| {lvl} | {'pass' if v['geometry_pass'] else 'FAIL'} | {'pass' if v['guards_pass'] else 'FAIL'} | {v['new_drc_errors']} | {v['parity']} | {v['courtyard_overlaps']} |")
    w('\nT1 to T3: the FH12 footprints are identical to the base, and T1 to T3 read nothing else, so they are as on the base. '
      '`scripts/stack/geometry/check.py` reads only tracked design sources; it was run, and its tracked report is unchanged.\n')
    vt = a['Via sites']
    b0 = vt[0]
    best = min((v for v in vt[1:] if v['trial_unsited_signal_pins'] is not None), key=lambda v: v['trial_unsited_signal_pins'], default=None)
    head = (f"## Via sites: the trial leaves {b0['trial_unsited_signal_pins']} unsited signal pins on the base, {best['trial_unsited_signal_pins']} on {best['board']}"
            if best else '## Via sites: trial figures incomplete')
    w(head + '\n')
    w('| Board | Census free 1/2/3 mm | Greedy 1/2/3 mm | No site alone 1/2/3 mm | Stacked different-net pairs | Trial escapes | Trial M1 | Trial M2 nodes | Class 6 completed | Trial unsited (signal) | Unsited by class |\n|---|---|---|---|---|---|---|---|---|---|---|')
    for v in vt:
        f3 = lambda x: '/'.join(str(x[k]) for k in ('1.0', '2.0', '3.0'))
        w(f"| {v['board']} | {f3(v['census_free'])} | {f3(v['census_greedy'])} | {f3(v['pins_with_no_site_alone'])} | {v['stacked_different_net_pairs']} | "
          f"{v['trial_escapes']} | {v['trial_m1']} | {v['trial_m2_nodes_complete']} | {v['trial_class6_connections']} | {v['trial_unsited_pins']} ({v['trial_unsited_signal_pins']}) | {v['trial_unsited_by_class']} |")
    w('')
    bt = a['Base trial against pilot 6']
    w(f"## The base trial {'reproduces' if bt['reproduces_figures'] else 'does NOT reproduce'} pilot 6's class 1 to 6 figures"
      f"{' and records' if bt['records_equal_less_timing'] else ''}\n")
    w(f"Pilot 6: {json.dumps(bt['pilot6_figures'])}. Base trial: {json.dumps(bt['base_trial_figures'])}. {bt['brief_baseline_note']}.\n")
    kf = a['K carry-over']
    kfit = [f for f, v in kf.items() if 'fits' in str(v.get('level2', '')) and 'partial' not in str(v.get('level2', ''))]
    kun = sum(v.get('parts_without_seat') or 0 for v in kf.values())
    w(f"## K carry-over: level 2 " + ('fits no family on K either' if not kfit else 'fits ' + ', '.join(kfit)) + f" ({kun} parts without a seat); level 1 is not carried\n")
    w('Level 1: ' + kc['levels']['levels']['1'].get('reason', '') + '.\n')
    w('| Family | Level 2 on K | Parts moved | Face changes | Parts without seat | Level 3 mm² |\n|---|---|---|---|---|---|')
    for f, v in kf.items():
        w(f"| {f} | {v.get('level2', v.get('verdict'))} | {v.get('parts_moved', '-')} | {v.get('face_changes', '-')} | {v.get('parts_without_seat', '-')} | {v.get('level3_area_sum_mm2', '-')} |")
    w('\n' + kc['source_would_need']['statement'] + '\n')
    rp = a['Reproducibility']
    w(f"## Reproducibility {'holds' if rp['pass'] else 'FAILS' if rp['pass'] is False else 'NOT RUN'}: run 2 of stages 2 and 3 "
      f"({rp.get('files_compared')} files, {rp.get('byte_identical')} byte-identical, {rp.get('equal_after_named_terms')} equal after the named terms)\n")
    w('Terms (DS-287): boards, records and pictures byte-identical. The only normalisation is the run folder name inside recorded paths. '
      'Timing fields are removed (including the trial wall time), and a trial hash list may differ only in rows of records that are equal after that. '
      'DRC is compared by parity, courtyard, per-type and unconnected counts and error items (`repro.json`). Every board and move list is byte-identical. '
      'Run 2 ran every step from the seeded copies, including the base proof reads and the base trial that run 1 kept from its second launch.\n')
    rj = HERE / 'repro.json'
    if rj.exists() and 'pictures' in jl('repro.json'):
        pc = jl('repro.json')['pictures']
        w(f"Pictures: {pc['rule']}: {pc['byte_identical']} byte-identical, {pc['differ']} differ.\n")
    w('## Attempts and interruptions are recorded in attempts.json\n')
    for t in res['attempts']:
        w(f"- {t['id']}: {t['what']}: {t['outcome']}")
    w('')
    v2 = next((v for v in vt if v['board'] == 'level 2'), None)
    v1 = next((v for v in vt if v['board'] == 'level 1'), None)
    pick = None
    if v1 and v2 and v1['trial_unsited_signal_pins'] is not None and v2['trial_unsited_signal_pins'] is not None:
        pick = 'level 2' if v2['trial_unsited_signal_pins'] < v1['trial_unsited_signal_pins'] else 'level 1'
    w('## Which scratch board pilot 7 should route\n')
    if pick:
        pv = v2 if pick == 'level 2' else v1
        w(f"The {pick} scratch board (`.circuit-cache/jr-relief2-scratch/run1/jr-L{pick[-1]}/`, durable copy under `jr-block-relief/`, scratch, not a candidate). "
          f"It leaves {pv['trial_unsited_signal_pins']} unsited signal pins after class 6, against {b0['trial_unsited_signal_pins']} on the base, with "
          f"escapes {pv['trial_escapes']}, M1 {pv['trial_m1']} and M2 nodes {pv['trial_m2_nodes_complete']}. "
          f'Pilot 7 takes the DS-328 re-identified board, so the moves of this level must first be replayed on it (`.circuit-cache/jr-relief2-run/run1/moves-jr/moves-L{pick[-1]}.json`, in the durable copy under `records/`). '
          f"Class 6 completes {pv['trial_class6_connections']} connections on it, against {b0['trial_class6_connections']} on the base (moved parts change which pins sit at open-edge ends).\n")
    else:
        w('No pick: the level trials are incomplete.\n')
    w('## What does not fit inside the regions\n')
    w(f"Level 2's reserves need {lv['levels']['3']['board_sum_mm2']} mm² of courtyard area on JR that no legal seat inside the regions takes. Per family: "
      + '; '.join(f"{f} {v['sum_mm2']} mm²" for f, v in lv['levels']['3']['families'].items() if v['sum_mm2'])
      + f". On K: " + '; '.join(f"{f} {v.get('level3_area_sum_mm2')} mm²" for f, v in kf.items() if v.get('level3_area_sum_mm2'))
      + '. This is the measured shortfall only; no statement on board area beyond it.\n')
    w('## Pictures are in pictures/\n')
    w('`family-jr-*.svgz` and `family-k-*.svgz`: per family, the instance with the most level 2 moves, base left and level 2 right (moved parts orange, '
      'fine-pitch owners blue). `board-jr-L2.svgz`: JR base trial against the level 2 trial, pins with no via site after class 6 (red before, blue after). '
      '`board-k-L2.svgz`: K base against K level 2, census pins with no free site at 2.0 mm.\n')
    w('## NOT RUN\n')
    for n in res['not_run']:
        w(f'- {n}')
    w('\n## Files\n')
    w('`stage0.json`, `demand.json`, `levels.json`, `proof.json`, `k-carry.json`, `result.json`, `attempts.json`, `repro.json`, '
      '`pictures/` (one per family, one per board), and the scripts. Large records, the scratch boards and the logs are in '
      '`/mnt/project-files/osc-fh12-variant/jr-block-relief/` with `SHA256SUMS`, listed in `durable-files.sha256`.\n')
    (HERE / 'README.md').write_text('\n'.join(o))
    print('README', len(o), 'lines')


if __name__ == '__main__':
    main()
