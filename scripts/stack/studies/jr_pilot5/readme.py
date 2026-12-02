"""JR pilot 5 (DS-315): write README.md from result.json, route-<b>.json and fanout-<b>.json. Host python.

Usage: readme.py STUDY_DIR
Headings state results. The README ends with "What the corrected fan-out changed and what is still open", from the
comparison table, with no recommendation and no cost statement. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

B = ('6l', '8l')


def fmt(v):
    if v is None:
        return 'n/a'
    if isinstance(v, float):
        return f'{v:,.1f}' if abs(v) >= 100 else f'{v:g}'
    if isinstance(v, int):
        return f'{v:,}'
    return str(v)


def main(study):
    S = Path(study)
    res = json.loads((S / 'result.json').read_text())
    acc = res['acceptance']
    fan = {b: json.loads((S / f'fanout-{b}.json').read_text()) for b in B}
    route = {b: json.loads((S / f'route-{b}.json').read_text()) for b in B}
    comp = acc['Comparison']['evidence']['table']
    L = []
    w = L.append
    p4 = {b: comp[f'pilot4 {b}'] for b in B}
    p5 = {b: comp[f'pilot5 {b}'] for b in B}
    s1 = {b: fan[b]['share1_pins_of_the_analysis'] for b in B}
    sited190 = {b: sum(v for k, v in s1[b]['by_outcome'].items() if k.startswith('sited') or k.startswith('skipped')) for b in B}
    w(f"# JR pilot 5 (brief Revision 1, DS-315): 6L left {fmt(p5['6l']['open_edges'])} open edges and 8L left {fmt(p5['8l']['open_edges'])} "
      f"(pilot 4: {fmt(p4['6l']['open_edges'])} and {fmt(p4['8l']['open_edges'])}); neither board is finished")
    w('')
    w('This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`). It follows '
      '`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot5-ground-fanout-brief-20261202.md` Revision 1 '
      f"(start commit {res['start_commit']}). It repeats JR pilot 4 (ac4c326b) with one term changed: class 6 for +12V, −12V and AGND "
      'pins is a ladder of four rungs. Nothing here is adopted, validated or ready for fabrication; #318 stays HOLD. Every limit '
      'the brief marks ASSUMED stays ASSUMED. The eight-layer board is a scratch study copy, not a proposal. No part moved, no '
      'via size changed and no rule file changed; the placement lock is byte-equal. Only the study router was used; Freerouting was not. '
      'Three commits by the manager lie between the start commit and this record, all outside the study and none a pilot 5 change: '
      'ab730b8c appends DS-316 to decisions.md, 84cc5643 restores decisions.md rows DS-1 to DS-314 lost in 5439411b, and 05c390d9 adds '
      'the result review of this study, after which only its record fixes were made (no rerun).')
    w('')
    w('`result.json` holds every acceptance row and the comparison table. `route-<b>.json` gives the figures per class, '
      '`fanout-<b>.json` every class 6 pin with its rung, width, length and via (or its cause), `open-edges-<b>.json` sorts '
      'every open edge and `copper-use-<b>.json` gives copper use per 5 mm cell. Pictures per copper layer are in `pictures/6l/` '
      'and `pictures/8l/`. Large records, boards and logs are in `/mnt/project-files/osc-fh12-variant/jr-pilot5/`, listed by hash '
      'in `durable-files.sha256`.')
    w('')
    w('| Row | Status |')
    w('| --- | --- |')
    for k, v in acc.items():
        st = v['status']
        w(f'| {k} | {st} |')
    w('')
    # fan-out
    w(f"## The ladder sited or served {sited190['6l']} of the analysis's 190 share-1.0 pins on 6L and {sited190['8l']} on 8L")
    w('')
    w('The relief analysis (c01732d1) found 190 AGND pins per branch whose own package blocked the whole 3.0 mm ring under the '
      '0.50 mm Ground stub. Their outcome here ("skipped" means an earlier pin of the same island already took a via):')
    w('')
    outs = sorted({k for b in B for k in s1[b]['by_outcome']})
    w('| Outcome | 6L | 8L |')
    w('| --- | ---: | ---: |')
    for o in outs:
        w(f"| {o} | {s1['6l']['by_outcome'].get(o, 0)} | {s1['8l']['by_outcome'].get(o, 0)} |")
    w(f"| total | {s1['6l']['pins']} | {s1['8l']['pins']} |")
    w('')
    w('Every pin is listed in `fanout-<b>.json` (`share1_pins_of_the_analysis`), with its rung, width, length and via.')
    w('')
    rg = {b: fan[b]['rail_and_ground'] for b in B}
    w(f"## Rail and ground pins: rung a {rg['6l']['sited_by_rung']['a']}, b {rg['6l']['sited_by_rung']['b']}, c {rg['6l']['sited_by_rung']['c']}, "
      f"d {rg['6l']['sited_by_rung']['d']} on 6L; {rg['6l']['no_legal_rung'] + len(rg['6l']['rung_c_joined_not_connected'])} and "
      f"{rg['8l']['no_legal_rung'] + len(rg['8l']['rung_c_joined_not_connected'])} pins stay unsited")
    w('')
    w('| Fan-out of +12V, −12V and AGND pins | 6L | 8L |')
    w('| --- | ---: | ---: |')
    for lab, key in (('pins at open-edge ends', 'pins_at_open_edge_ends'), ('skipped: island already holds a via or plated hole', 'skipped_island_already_served'),
                     ('handled', 'handled')):
        w(f"| {lab} | {rg['6l'][key]} | {rg['8l'][key]} |")
    for r, lab in (('a', 'a, class stub'), ('b', 'b, necked stub'), ('c', 'c, same-face join, connected at the end of the class'), ('d', 'd, via in the exposed pad')):
        w(f"| sited by rung {lab} | {rg['6l']['sited_by_rung'][r]} | {rg['8l']['sited_by_rung'][r]} |")
    w(f"| of rung a: via in the pad of TP990013/15/17 | {rg['6l']['rung_a_via_in_pad_TP']} | {rg['8l']['rung_a_via_in_pad_TP']} |")
    w(f"| rung c join, joined copper not connected (listed) | {len(rg['6l']['rung_c_joined_not_connected'])} | {len(rg['8l']['rung_c_joined_not_connected'])} |")
    w(f"| no legal rung | {rg['6l']['no_legal_rung']} | {rg['8l']['no_legal_rung']} |")
    w('')
    w('| By class | 6L Ground | 6L Rails | 8L Ground | 8L Rails |')
    w('| --- | ---: | ---: | ---: | ---: |')
    for key in ('handled', 'rung a', 'rung b', 'rung c', 'rung d', 'unsited'):
        w(f"| {key} | " + ' | '.join(str(rg[b]['by_class'][k][key]) for b in B for k in ('Ground', 'Rails')) + ' |')
    w('')
    sg = {b: fan[b]['signal_pins'] for b in B}
    w('Signal pins are fanned out as in pilot 4: ' + '; '.join(
        f"{b.upper()} {sg[b]['pilot5']['sited']} of {sg[b]['pilot5']['pins']} sited (pilot 4: {sg[b]['pilot4']['sited']} of {sg[b]['pilot4']['pins']}), "
        f"{len(sg[b]['differences'])} pins differ" for b in B) + '. Each difference is listed in `fanout-<b>.json` (`signal_pins.differences`): '
      + sg['6l']['explanation'] + '.')
    w('')
    ng = acc['Neck geometry']['evidence']
    w(f"## Neck geometry: {acc['Neck geometry']['status']}")
    w('')
    w('| Term | 6L | 8L |')
    w('| --- | --- | --- |')
    for k in ('segments_under_0.20_mm', 'necks_over_1.5_mm', 'joins_over_1.5_mm', 'rung_d_vias_not_in_an_exposed_pad', 'rung_d_vias_less_than_0.25_mm_inside',
              'neck_length_max_mm', 'join_length_max_mm', 'neck_widths_mm', 'join_targets'):
        w(f"| {k.replace('_', ' ')} | {fmt(ng['6l'].get(k)) if not isinstance(ng['6l'].get(k), dict) else json.dumps(ng['6l'][k])} | "
          f"{fmt(ng['8l'].get(k)) if not isinstance(ng['8l'].get(k), dict) else json.dumps(ng['8l'][k])} |")
    w('')
    # causes
    un = {b: fan[b]['unsited'] for b in B}
    w(f"## Causes of the pins still unsited: {un['6l']['pins']} on 6L and {un['8l']['pins']} on 8L (pilot 4: 555 and 558)")
    w('')
    w('Main cause by the relief analysis\'s cause script: the obstacle removing the largest share of pilot 4\'s 3.0 mm ring, at '
      'the time the pin was handled. A rung c pin whose join ended unconnected carries the cause from before its join.')
    w('')
    labs = []
    for b in B:
        for k in un[b]['by_cause_and_class']:
            if k not in labs:
                labs.append(k)
    w('| Main cause | 6L Ground | 6L Rails | 6L Signal | 8L Ground | 8L Rails | 8L Signal |')
    w('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for k in labs:
        w(f"| {k} | " + ' | '.join(str(un[b]['by_cause_and_class'].get(k, {}).get(c, 0)) for b in B for c in ('Ground', 'Rails', 'Signal')) + ' |')
    w('| total | ' + ' | '.join(str(un[b]['by_class'][c]) for b in B for c in ('Ground', 'Rails', 'Signal')) + ' |')
    w('')
    # classes
    cr = acc['Classes, per branch']['evidence']
    w(f"## Every class on both branches passed its DRC gate and left earlier copper unchanged" if all(cr[b]['gate_after_every_class'] for b in B)
      else '## A class gate failed (see result.json)')
    w('')
    w('| Class | 6L | 8L |')
    w('| --- | --- | --- |')
    pcs = {b: {c['label']: c for c in cr[b]['per_class']} for b in B}
    labels = list(dict.fromkeys(list(pcs['6l']) + list(pcs['8l'])))
    for lab in labels:
        cells = []
        for b in B:
            c = pcs[b].get(lab)
            if not c:
                cells.append('—')
                continue
            ps = c.get('process_sec')
            t = f" ({fmt(ps)} s)" if isinstance(ps, (int, float)) else ''
            if c['class'] == 'dist':
                cells.append(f"{c['deferred_pins']} deferred pins; {len(c['failed'])} left open{t}")
            elif c.get('connections') is not None:
                ob = ', '.join(f'{v} {k}' for k, v in (c.get('open_by_cause') or {}).items() if v)
                cells.append(f"{fmt(c['completed'])} of {fmt(c['connections'])}{'; ' + ob if ob else ''}{t}")
            else:
                cells.append(t)
        w(f"| {lab} {pcs['6l'].get(lab, pcs['8l'].get(lab))['title']} | {cells[0]} | {cells[1]} |")
    w(f"| Router process time | {fmt(route['6l']['process_sec_total'])} s | {fmt(route['8l']['process_sec_total'])} s |")
    w('')
    f6 = {b: next(c for c in cr[b]['per_class'] if c['class'] == 'fanout') for b in B}
    w('Class 6 process time is the fan-out alone; the cause record of the pins with no legal rung took '
      + ' and '.join(f"{fmt(f6[b].get('cause_record_process_sec'))} s ({b.upper()})" for b in B) + ' more and is not in the router total.')
    w('')
    ln = {b: cr[b].get('link_against_pilot4') for b in B}
    w('## Class 7 had ' + ' and '.join(f"{ln[b]['pilot5_connections']} link connections on {b.upper()}" for b in B if ln[b])
      + ' against 184 in pilot 4: class 6 already joined two pads of the nets listed')
    w('')
    for b in B:
        if ln[b]:
            for d_ in ln[b]['nets_that_differ']:
                w(f"- {b.upper()} `{d_['net']}`: {d_['pilot4']} connections in pilot 4, {d_['pilot5']} here; islands after class 5 "
                  f"{d_['islands_after_class5']}, after class 6 {d_['islands_after_class6']}.")
    w('')
    w(ln['8l']['why'] + '.' if ln['8l'] else '')
    w('')
    ex = acc['Scripts']['evidence']['exact_clearance_fix']
    w('## Classes 7 to 9 ran with an exact clearance check after the first 6L class 9 stopped on one router clearance error')
    w('')
    w(f"Defect: {ex['defect']}. Fix: {ex['fix']}. Test: the STOP track is "
      f"{'refused' if ex['test']['stop_case']['stop_track_rejected'] else 'NOT refused'}; pilot 4's class 7 to 9 rows that would fail: "
      f"{json.dumps(ex['test']['pilot4_rows_that_would_fail'])}. {ex['stricter_than_native_drc'][0].upper() + ex['stricter_than_native_drc'][1:]}. "
      f"Paths refused in this run: {json.dumps(ex['paths_rejected_in_this_run'])}. "
      "What the check leaves out (holes, the board edge, keep-out areas and zone fills) stays covered by the native DRC gate after "
      "every class: a raster undercut there would end the class with an error-severity item, a STOP, so it cannot pass unseen.")
    w('')
    # -12V
    m = acc['-12V, per branch']['evidence']
    w(f"## −12V: {m['6l']['status']} on 6L without the In3.Cu fill; 8L {m['8l']['status']}")
    w('')
    w(f"6L: {fmt(m['6l'].get('minus12v_open_edges_without_fill'))} −12V edges open on the ratsnest with the In3.Cu fill removed (target 0). "
      f"8L: the In4.Cu −12V plane after class 9: {json.dumps(m['8l'].get('minus12v_plane_In4'))}; pins with no tap: "
      f"{', '.join(m['8l']['pins_with_no_tap']['fanout_not_sited']) or 'none at fan-out'}.")
    w('')
    # DRC
    d = acc['DRC, new copper']['evidence']
    w(f"## Final DRC: {'0 items of the six forbidden types on both branches' if acc['DRC, new copper']['status'] == 'PASS' else 'FORBIDDEN TYPES PRESENT'}; capped counts named")
    w('')
    w('| Type | 6L | 8L |')
    w('| --- | ---: | ---: |')
    types = sorted(set(d['6l']['final']['per_type']) | set(d['8l']['final']['per_type']))
    for t in types:
        w(f"| {t} | {d['6l']['final']['per_type'].get(t, 0)} | {d['8l']['final']['per_type'].get(t, 0)} |")
    w('')
    w('kicad-cli reports at most 199 items per type, so a count of 199 is a floor. Capped on the final boards: '
      + '; '.join(f"{b.upper()} {', '.join(d[b]['capped_counts']['capped_types_final']) or 'none'}" for b in B)
      + '. The uncapped dangling-via count (native test on the refilled board, `stage3/dangling.json`): '
      + ', '.join(f"{b.upper()} {d[b]['capped_counts']['via_dangling_uncapped']}" for b in B)
      + '. `unconnected_items` is capped too; the complete count is the native ratsnest (the Completion row). `silk_over_copper` '
        'and `silk_overlap` are footprint artwork, already 199 on the stage 1 board, and are not counted further.')
    w('')
    # attempts
    at = res.get('attempts') or []
    w(f"## {len(at)} earlier or superseded attempts are disclosed with their cost" if at else '## No attempt was superseded or failed')
    w('')
    for a in at:
        w(f"- **{a['what']}:** {a['detail']} Cost: {a['cost']}.")
    if at:
        w('')
    # comparison
    w('## Comparison, refilled basis: pilot 4 and pilot 5 on both branches')
    w('')
    cols = ['pilot4 6l', 'pilot5 6l', 'pilot4 8l', 'pilot5 8l']
    w('| Figure | Pilot 4 6L | Pilot 5 6L | Pilot 4 8L | Pilot 5 8L |')
    w('| --- | ---: | ---: | ---: | ---: |')

    def line(label, fn):
        w(f'| {label} | ' + ' | '.join(fmt(fn(comp[c])) for c in cols) + ' |')
    line('open edges', lambda c: c['open_edges'])
    for s in ('no via site', 'no channel', 'other'):
        line(f'— {s}', lambda c, s=s: (c['sort'] or {}).get(s))
    for k in ('Ground', 'Rails', 'Signal'):
        line(f'unsited fan-out pins, {k}', lambda c, k=k: (c['unsited_by_class'] or {}).get(k))
    line('fan-out pins sited', lambda c: c['fanout'][0])
    line('M2 nodes after class 3 (of 56)', lambda c: c['m2_nodes']['class3'])
    line('M2 nodes final (of 56)', lambda c: c['m2_nodes']['final'])
    line('link connections completed', lambda c: c['link'][0])
    line('link connections given (brief: 184)', lambda c: c['link'][1])
    line('vias', lambda c: c['vias'])
    lays = sorted({l for c in cols for l in (comp[c]['track_length_mm_by_layer'] or {})}, key=lambda l: ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'B.Cu'].index(l))
    for l in lays:
        line(f'track length {l} (mm)', lambda c, l=l: (c['track_length_mm_by_layer'] or {}).get(l))
    for l in lays:
        line(f'copper use {l}, peak / mean', lambda c, l=l: None if not (c['copper_use'] or {}).get(l) else f"{c['copper_use'][l]['peak']:.3f} / {c['copper_use'][l]['mean']:.3f}")
    line('−12V edges open without the In3.Cu fill (6L)', lambda c: (c.get('minus12v') or {}).get('open_edges_without_in3_fill'))
    line('class 8a, −12V as a net: completed of 138 (6L)', lambda c: ((c.get('minus12v') or {}).get('class_8a') or [None])[0])
    line('−12V edges open at the end (8L)', lambda c: (c.get('minus12v') or {}).get('open_minus12v_edges_final'))
    line('router process time (s)', lambda c: c['router_process_sec'])
    w('| wall time (s) | ' + ' | '.join(fmt(comp[c]['wall_sec']) + (' (two runs combined)' if comp[c].get('wall_runs', 'one pass') != 'one pass' else '')
                                      for c in cols) + ' |')
    line('wall time, one pass (s)', lambda c: (c.get('wall_single_pass') or {}).get('wall_sec') if c.get('wall_single_pass') else c['wall_sec'])
    w('')
    w('Pilot 4\'s unsited pins by class are the relief analysis\'s replay of pilot 4 (c01732d1). Wall time: heavy-guard run time of '
      'the branch (pilot 5: classes 1 to 5, classes 6 to 9 resumed from the board after class 5, stage 3; 6L also counts the run of classes '
      '6 to 9 that the class 9 STOP ended, whose classes 7 to 9 were rerun with the exact clearance check: '
      + json.dumps(comp['pilot5 6l'].get('wall_parts_sec')) + '). The 6L one-pass figure is '
      + json.dumps((comp['pilot5 6l'].get('wall_single_pass') or {}).get('parts_sec')) + ': '
      + ((comp['pilot5 6l'].get('wall_single_pass') or {}).get('how') or 'n/a') + '.')
    w('')
    # NOT RUN
    w('## NOT RUN: electrical, thermal, fabricator, placement, stackup and finishing checks')
    w('')
    for x in res['not_run']:
        w(f'- {x[0].upper() + x[1:]}.')
    w('')
    # closing
    w('## What the corrected fan-out changed and what is still open')
    w('')
    for b in B:
        a4, a5 = p4[b], p5[b]
        w(f"- **{b.upper()}:** open edges {fmt(a4['open_edges'])} → {fmt(a5['open_edges'])}; \"no via site\" {fmt(a4['sort'].get('no via site'))} → "
          f"{fmt((a5['sort'] or {}).get('no via site'))}; \"no channel\" {fmt(a4['sort'].get('no channel'))} → {fmt((a5['sort'] or {}).get('no channel'))}; "
          f"unsited Ground pins {a4['unsited_by_class']['Ground']} → {(a5['unsited_by_class'] or {}).get('Ground')}, Rails "
          f"{a4['unsited_by_class']['Rails']} → {(a5['unsited_by_class'] or {}).get('Rails')}, Signal {a4['unsited_by_class']['Signal']} → "
          f"{(a5['unsited_by_class'] or {}).get('Signal')}; link connections {a4['link'][0]} of {a4['link'][1]} → {a5['link'][0]} of {a5['link'][1]}; vias {fmt(a4['vias'])} → {fmt(a5['vias'])}.")
    ex_ = acc['Comparison']['evidence']['why_unsited_pins_halved_while_open_edges_barely_moved']
    e6, e8 = ex_['6l'], ex_['8l']
    r6, r8 = e6['rail_pins_were_joined_later_in_pilot4'], e8['rail_pins_were_joined_later_in_pilot4']
    w(f"- **Why unsited pins halved while open edges barely moved: rail and ground pins were already joined later in pilot 4.** Its "
      f"class 8 took {r6['class8_deferred_pins']['pilot4']} (6L) and {r8['class8_deferred_pins']['pilot4']} (8L) deferred pins; here "
      f"{r6['class8_deferred_pins']['pilot5']} and {r8['class8_deferred_pins']['pilot5']}, and class 8 process time fell from "
      f"{fmt(r6['class8_process_sec']['pilot4'])} to {fmt(r6['class8_process_sec']['pilot5'])} s (6L) and from "
      f"{fmt(r8['class8_process_sec']['pilot4'])} to {fmt(r8['class8_process_sec']['pilot5'])} s (8L). \"No via site\" rail edges were "
      f"already few: {r6['no_via_site_rail_edges']['pilot4']} → {r6['no_via_site_rail_edges']['pilot5']} (6L), "
      f"{r8['no_via_site_rail_edges']['pilot4']} → {r8['no_via_site_rail_edges']['pilot5']} (8L).")
    s6, s8 = e6['no_via_site_edges_are_signal'], e8['no_via_site_edges_are_signal']
    w(f"- **\"No via site\" edges are almost all signal:** {s6['pilot5'][0]} of {s6['pilot5'][1]} on 6L (pilot 4: {s6['pilot4'][0]} of "
      f"{s6['pilot4'][1]}) and {s8['pilot5'][0]} of {s8['pilot5'][1]} on 8L (pilot 4: {s8['pilot4'][0]} of {s8['pilot4'][1]}).")
    l6, l8 = e6['ladder_copper_took_signal_sites'], e8['ladder_copper_took_signal_sites']
    w(f"- **The ladder copper took signal sites:** {l6['signal_pins_lost']} signal pins lost their site on 6L and {l8['signal_pins_lost']} "
      f"on 8L, none gained one; every lost pin has class 6 fan-out copper among its main obstacles (`signal_pins.differences`). "
      f"{l6['new_bare_pins_at_no_via_site_ends']} (6L) and {l8['new_bare_pins_at_no_via_site_ends']} (8L) bare pins are new at \"no via "
      f"site\" ends, {l6['of_them_unsited_signal_pins']} and {l8['of_them_unsited_signal_pins']} of them unsited signal pins.")
    w(f"- **\"No channel\" fell:** {e6['no_channel_fell']['pilot4']} → {e6['no_channel_fell']['pilot5']} (6L) and "
      f"{e8['no_channel_fell']['pilot4']} → {e8['no_channel_fell']['pilot5']} (8L), which roughly offsets the rise in \"no via site\".")
    m4, m5 = comp['pilot4 6l']['minus12v'], comp['pilot5 6l']['minus12v']
    w(f"- **−12V lost ground on 6L:** {m5['open_edges_without_in3_fill']} −12V edges open without the In3.Cu fill (pilot 4: "
      f"{m4['open_edges_without_in3_fill']}); class 8a completed {m5['class_8a'][0]} of {m5['class_8a'][1]} (pilot 4: {m4['class_8a'][0]}). "
      f"8L: {comp['pilot5 8l']['minus12v']['open_minus12v_edges_final']} −12V edge open at the end (pilot 4: "
      f"{comp['pilot4 8l']['minus12v']['open_minus12v_edges_final']}), on one In4.Cu plane area.")
    w('- Still open on both branches: the open edges listed per region in `open-edges-<b>.json` and the Requests row, the pins '
      'with no legal rung by cause above, and every check under NOT RUN.')
    w('')
    (S / 'README.md').write_text('\n'.join(L) + '\n')
    print('README written')


if __name__ == '__main__':
    main(sys.argv[1])
