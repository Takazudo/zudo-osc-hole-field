"""JR relief analysis (DS-314): write README.md from analysis.json, shifts.json and via-sizes.json. Host python.

Usage: readme.py STUDY_DIR
Headings state results, in the brief's order: causes, repeats, shifts, room, via sizes, shared blocks; then acceptance,
NOT RUN and files. Unvalidated draft tooling.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

B = ('6l', '8l')


def pct(x):
    return f'{100 * x:.0f}%'


def main(study):
    S = Path(study)
    an = json.loads((S / 'analysis.json').read_text())
    vs = json.loads((S / 'via-sizes.json').read_text())
    sh = json.loads((S / 'shifts.json').read_text())
    br = an['branches']
    m1 = {b: br[b]['measure1_causes'] for b in B}
    m2 = {b: br[b]['measure2_repeats'] for b in B}
    m3 = {b: br[b]['measure3_edges'] for b in B}
    m4 = {b: br[b]['measure4_shifts'] for b in B}
    n = {b: m1[b]['unsited_pins'] for b in B}
    own = {b: m1[b]['main_cause'].get('own part', 0) for b in B}
    L = []
    w = L.append
    w('# JR relief analysis (DS-314)')
    w('')
    w(f"Status: UNVALIDATED DRAFT, analysis only. Brief `mc04-jr-relief-analysis-brief-20261202.md` Revision 1. Start commit "
      f"`{an['start_commit'][:8]}` (regen-all.sh changed no tracked file). Inputs: JR pilot 4 at `ac4c326b` (boards after class 5, "
      f"their class 1 to 6 proposals and fan-out record, the final open edges), the via-site census at `26ceffbe` with its per-pin "
      f"records, the bare `mnta-` copies of JR, JL and K, and the three board definitions, all read only. No part moved, no rule "
      f"changed, no copper added to any board, nothing routed. Limits marked ASSUMED in the brief stay ASSUMED. Two earlier "
      f"attempts failed or were stopped before the recorded run; see the attempts section near the end. Record fixes after the "
      f"result review `reviews/mc04-jr-relief-analysis-result-review-20261202.md` (1e4fb4a6) were computed from the same run "
      f"outputs; no measure was rerun.")
    w('')
    w(f"An unsited pin is a pin of the class 6 fan-out set with no via site within 3.0 mm on the board after class 5: "
      f"{n['6l']} on 6L and {n['8l']} on 8L. The fan-out is replayed with pilot 4's own legality (its `s2_exact` and `s2_fanout` "
      f"modules, by path); the replay reproduces the pilot's record and proposal exactly on both branches before any figure is used.")
    w('')
    # 1 causes
    f1 = {b: br[b]['measure1_record_fix'] for b in B}
    g = {b: f1[b]['unsited_by_class'].get('Ground', 0) for b in B}
    s1 = {b: f1[b]['own_part_share_1.0'] for b in B}
    w(f"## Causes: {g['6l']} of {n['6l']} unsited pins (6L) and {g['8l']} of {n['8l']} (8L) are Ground class; {s1['6l']['pins']} and "
      f"{s1['8l']['pins']} AGND pins are blocked in the whole ring by their own package under the 0.50 mm Ground stub, "
      f"not by placement")
    w('')
    w('Main cause = the obstacle removing the largest share of the 3.0 mm ring (every candidate site of the search). '
      f"Ties: {f1['6l']['tie_rule']}. {f1['6l']['own_part_rows_tied_with_next_cause']} own-part rows (6L) and "
      f"{f1['8l']['own_part_rows_tied_with_next_cause']} (8L) tie with their next cause, "
      + ', '.join(f'{v} at share {"1.0" if k else "below 1.0"} with {c}' for k, c, v in f1['6l']['ties_by_share_1.0_and_next_cause'][:2])
      + ' (6L); the next cause is always recorded beside the main cause.')
    w('')
    w(f"The own part is a multi-pad IC for {f1['6l']['own_part_multi_pad_ics']} of the {own['6l']} own-part pins (6L). By net class and "
      "share of the ring:")
    w('')
    w('| Own part as main cause | 6L share 1.0 | 6L share below 1.0 | 8L share 1.0 | 8L share below 1.0 |')
    w('| --- | ---: | ---: | ---: | ---: |')
    for k in ('Ground', 'Rails', 'Default'):
        a, c = f1['6l']['own_part_by_class_and_share'].get(k, {}), f1['8l']['own_part_by_class_and_share'].get(k, {})
        w(f"| {k if k != 'Default' else 'signal (Default)'} | {a.get('share_1.0', 0)} | {a.get('share_below_1.0', 0)} | "
          f"{c.get('share_1.0', 0)} | {c.get('share_below_1.0', 0)} |")
    w('')
    o6 = s1['6l']
    w(f"Share 1.0 means the own package rejects every candidate. On 6L these {o6['pins']} pins are all AGND, on "
      + ', '.join(f'{k} {v}' for k, v in o6['parts'].items()) + '. The term is pilot 4\'s Ground stub, 0.50 mm wide with 0.25 mm '
      "clearance (`jr_pilot4/s2_fanout.py:11`). A stub starts at the pad centre, so it fails wherever an other-net pad of the "
      f"same part lies within 0.25 + 0.25 + 0.01 = 0.51 mm of that centre. That holds for {o6['stub_fails_at_its_origin']} of the "
      f"{o6['pins']} (nearest other-net pad 0.45 mm from the centre; a 0.20 mm Default stub would need 0.36 mm). The other "
      f"{o6['pins'] - o6['stub_fails_at_its_origin']} are the TMUX7412FRRPR exposed pad 17, ringed by its perimeter pads. No "
      "placement shift and no Default via size reaches these pins; only the Ground stub or a via-in-pad term would. That term "
      "is named, not judged here.")
    w('')
    w('| Main cause by net class | 6L Ground | 6L Rails | 6L signal | 8L Ground | 8L Rails | 8L signal |')
    w('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for k in sorted(set(f1['6l']['main_cause_by_class']) | set(f1['8l']['main_cause_by_class'])):
        a, c = f1['6l']['main_cause_by_class'].get(k, {}), f1['8l']['main_cause_by_class'].get(k, {})
        w(f"| {k} | {a.get('Ground', 0)} | {a.get('Rails', 0)} | {a.get('Default', 0)} | {c.get('Ground', 0)} | {c.get('Rails', 0)} | {c.get('Default', 0)} |")
    w('')
    w('| Main cause | 6L pins | 6L edges at stake | 8L pins | 8L edges at stake |')
    w('| --- | ---: | ---: | ---: | ---: |')
    keys = sorted(set(m3['6l']['by_main_cause']) | set(m3['8l']['by_main_cause']), key=lambda k: -(m3['6l']['by_main_cause'].get(k, {}).get('pins', 0)))
    for k in keys:
        a, b = m3['6l']['by_main_cause'].get(k, {}), m3['8l']['by_main_cause'].get(k, {})
        w(f"| {k} | {a.get('pins', 0)} | {a.get('edges_at_stake', 0)} | {b.get('pins', 0)} | {b.get('edges_at_stake', 0)} |")
    w('')
    w('| Main cause apart from the own part | 6L pins | 8L pins |')
    w('| --- | ---: | ---: |')
    ks = sorted(set(m1['6l']['main_cause_apart_from_own_part']) | set(m1['8l']['main_cause_apart_from_own_part']), key=lambda k: -m1['6l']['main_cause_apart_from_own_part'].get(k, 0))
    for k in ks:
        w(f"| {k if k != 'none' else 'none (only the own part blocks)'} | {m1['6l']['main_cause_apart_from_own_part'].get(k, 0)} | {m1['8l']['main_cause_apart_from_own_part'].get(k, 0)} |")
    w('')
    for b in B:
        e = m3[b]
        w(f"- {b.upper()} edges at stake: {e['edges_ending_at_an_unsited_pin']} of the {e['no_via_site_edges_final']} final \"no via site\" "
          f"edges end at an unsited pin; {e['unsited_pins_ending_a_no_via_site_edge']} unsited pins end one, and "
          f"{e['unsited_pins_joined_by_later_classes']} were joined by classes 7 to 9. "
          + (f"The other {e['difference']} edges end only at bare pins outside the unsited set: "
             + ', '.join(f'{v} {k}' for k, v in e['difference_explained']['their_bare_pins_by_fanout_state'].items()) + '.' if e['difference']
             else 'Every \"no via site\" edge is accounted for; no difference to explain.'))
    w('')
    f3 = {b: br[b]['measure3_record_fix'] for b in B}
    w(f"The edges-at-stake column adds to {f3['6l']['edges_by_main_cause_sum']} (6L) and {f3['8l']['edges_by_main_cause_sum']} (8L), "
      f"not {f3['6l']['edges_distinct']} and {f3['8l']['edges_distinct']}: {f3['6l']['edges_counted_under_two_causes']} and "
      f"{f3['8l']['edges_counted_under_two_causes']} edges end at two unsited pins with different main causes and are counted under both.")
    w('')
    w('| Edges at stake by block type | 6L pins | 6L edges | 8L pins | 8L edges |')
    w('| --- | ---: | ---: | ---: | ---: |')
    for k in sorted(set(m3['6l']['by_block_type']) | set(m3['8l']['by_block_type']), key=lambda k: -m3['6l']['by_block_type'].get(k, {}).get('edges_at_stake', 0)):
        a, c = m3['6l']['by_block_type'].get(k, {}), m3['8l']['by_block_type'].get(k, {})
        w(f"| {k} | {a.get('pins', 0)} | {a.get('edges_at_stake', 0)} | {c.get('pins', 0)} | {c.get('edges_at_stake', 0)} |")
    w(f"| total (each edge once) | {n['6l']} | {f3['6l']['edges_by_block_type_sum']} | {n['8l']} | {f3['8l']['edges_by_block_type_sum']} |")
    w('')
    w('Per-pin rows: `pins-6l.json`, `pins-8l.json` (main cause, next cause, shares by kind, the six largest obstacles, edges at '
      'stake). Every obstacle of every pin: the durable `obstacles-6l.json`, `obstacles-8l.json`.')
    w('')
    # 2 repeats
    rp = {b: m2[b] for b in B}
    w(f"## Repeats: {rp['6l']['repeating_roles']} pin roles (6L) and {rp['8l']['repeating_roles']} (8L) are unsited in at least half "
      f"of their block's instances")
    w('')
    w('Block type = the family of the schematic sheet that names the region instance; role = the part\'s symbol placement in '
      'that sheet (identical across instances of one template) and the pad number.')
    w('')
    w('| Branch | Repeating roles (pins) | Repeating roles by block type | Of these, unsited in every instance | Single roles (pins) | One-instance types: roles (pins) | No region: roles (pins) |')
    w('| --- | --- | --- | --- | --- | --- | --- |')
    for b in B:
        r = rp[b]
        w(f"| {b.upper()} | {r['repeating_roles']} ({r['repeating_pins']}) | "
          + ', '.join(f'{k} {v}' for k, v in r['repeating_roles_by_block_type'].items()) + ' | '
          + ', '.join(f'{k} {v}' for k, v in r['roles_unsited_in_every_instance_by_block_type'].items())
          + f" | {r['single_roles']} ({r['single_pins']}) | {r['one_instance_types']['roles']} ({r['one_instance_types']['pins']}; "
            f"{', '.join(r['one_instance_types']['types'])}) | {r['no_region']['roles']} ({r['no_region']['pins']}) |")
    w('')
    ip = rp['6l']['instances_per_block_type']
    w('Instances per block type on JR: ' + ', '.join(f'{k} {v}' for k, v in ip.items()) + '. With two instances (mix4_vca) one '
      'unsited instance is already half, so every unsited mix4_vca role counts as repeating; the column of roles unsited in '
      'every instance separates them. Every role is listed in `analysis.json` (`measure2_repeats`).')
    w('')
    f2 = {b: br[b]['measure2_record_fix'] for b in B}
    w('One-instance types (noise and wavefolder on JR) are set apart: a single instance cannot show a repeat. This is a '
      'reading of the brief, whose literal rule would count every such role as repeating. Package variants hold different '
      'roles, so a role may exist in fewer instances than its type has. Counted over the instances that hold the role (two '
      f"or more), {f2['6l']['repeating_by_holders']} roles repeat on 6L and {f2['8l']['repeating_by_holders']} on 8L; "
      f"{f2['6l']['every_holding_instance']} and {f2['8l']['every_holding_instance']} are unsited in every holding instance, the "
      f"same roles as the every-instance list below. {len(f2['6l']['single_holder_roles'])} roles (6L) and "
      f"{len(f2['8l']['single_holder_roles'])} (8L) are held by one instance only and are unsited there; they are listed after it.")
    w('')
    pins6 = json.loads((S / 'pins-6l.json').read_text())['pins']
    cls_of = defaultdict(set)
    for p in pins6:
        cls_of[(p['block_type'], p['role'])].add((p['class'], p['main_cause']['share'] == 1.0 and p['main_cause']['own_part']))
    w('Roles unsited in every instance of their block type (6L; 8L marks where it differs). The class column shows the '
      'Ground-stub term of the causes section: "Ground, own 1.0" means the pin\'s own package takes the whole ring.')
    w('')
    w('| Block type | Role (symbol@sheet position, pad) | Instances | Class, cause | 8L |')
    w('| --- | --- | --- | --- | --- |')
    e8 = {(e['block_type'], e['role']): e for e in rp['8l']['repeating']}
    for e in rp['6l']['repeating']:
        if len(e['unsited_in']) != e['instances_of_type']:
            continue
        o = e8.get((e['block_type'], e['role']))
        same = o is not None and o['unsited_in'] == e['unsited_in']
        cc = '; '.join(sorted(f"{c}{', own 1.0' if one else ''}" for c, one in cls_of[(e['block_type'], e['role'])]))
        w(f"| {e['block_type']} | {e['role']} | {', '.join(e['unsited_in'])} | {cc} | {'same' if same else ('repeating in ' + ', '.join(o['unsited_in']) if o else 'not repeating')} |")
    w('')
    w('Roles held by one instance only, unsited there (6L; 8L marks where it differs):')
    w('')
    w('| Block type | Role (symbol@sheet position, pad) | Holding instance | Class, cause | 8L |')
    w('| --- | --- | --- | --- | --- |')
    s8 = {(e['block_type'], e['role']) for e in f2['8l']['single_holder_roles']}
    for e in f2['6l']['single_holder_roles']:
        cc = '; '.join(sorted(f"{c}{', own 1.0' if one else ''}" for c, one in cls_of[(e['block_type'], e['role'])]))
        w(f"| {e['block_type']} | {e['role']} | {', '.join(e['holding_instances'])} | {cc} | {'same' if (e['block_type'], e['role']) in s8 else 'not unsited'} |")
    for k in sorted(s8 - {(e['block_type'], e['role']) for e in f2['6l']['single_holder_roles']}):
        w(f"| {k[0]} | {k[1]} | (8L only) | | unsited on 8L only |")
    w('')
    # 4 shifts
    tot_s = {b: m4[b]['brief_scope_pins'] for b in B}
    tot_f = {b: m4[b]['brief_found'] for b in B}
    clr = {b: sum(1 for s in sh['branches'][b]['brief'] if s['shift'] and s['shift']['clears_existing_copper']) for b in B}
    f4 = {b: br[b]['measure4_record_fix'] for b in B}
    clr_all = {b: sum(1 for sc in ('brief', 'extension') for s in sh['branches'][b].get(sc, []) if s['shift'] and s['shift']['clears_existing_copper']) for b in B}
    w(f"## Shifts: {tot_f['6l']} of {tot_s['6l']} pins (6L) and {tot_f['8l']} of {tot_s['8l']} (8L) in the brief's scope have a "
      f"one-part shift within 2.0 mm; only {clr['6l']} and {clr['8l']} of these also clear existing copper "
      f"({'; '.join(str(v) for v in dict.fromkeys(clr_all.values()))} per branch with the extension)")
    w('')
    w("Scope (brief): main cause a pad of another part. A shift keeps every courtyard clear (no new overlap), keeps the part "
      "inside its region, and keeps the moved part's other pins sited; parts in the lock, locked footprints, FH12 connectors and "
      "mounting holes never move. Whether the moved pads also keep their clearance to the existing copper of other nets is "
      "recorded, not required. Two interpretations, both mine:")
    w('')
    w(f"- {f4['6l']['sited_state_reading']}.")
    w(f"- {f4['6l']['extension']}. It is recorded apart. {f4['6l']['extension_share_1.0']} of its {f4['6l']['extension_pins']} pins (6L) "
      f"and {f4['8l']['extension_share_1.0']} of {f4['8l']['extension_pins']} (8L) have an own-part share of 1.0 (the Ground stub "
      f"term); no shift can free them and none was found ({f4['6l']['extension_share_1.0_found']} and {f4['8l']['extension_share_1.0_found']}).")
    w('')
    w('Clearing existing copper matters: a shift whose moved pads come within class clearance of another net\'s class 1 to 5 '
      'copper would need that copper rerouted, which this study does not assess.')
    w('')
    w('| Branch | Brief scope: found / pins | Extension: found / pins | Found clearing existing copper (both scopes) | Found by distance in mm (both scopes) | Pins with no shift search |')
    w('| --- | --- | --- | --- | --- | --- |')
    for b in B:
        m = m4[b]
        w(f"| {b.upper()} | {m['brief_found']} / {m['brief_scope_pins']} | {m['extension_found']} / {m['extension_pins']} | "
          f"{m['found_clearing_existing_copper']} | " + ', '.join(f'{k}: {v}' for k, v in m['found_by_distance_mm'].items())
          + f" | {m['pins_with_no_shift_search']['pins']} |")
    w('')
    w('Shifts found (the only placement content of this study; none is applied):')
    w('')
    w('| Branch | Scope | Pin | Moved part | Direction (deg) | Distance (mm) | Clears existing copper |')
    w('| --- | --- | --- | --- | ---: | ---: | --- |')
    for b in B:
        for sc in ('brief', 'extension'):
            for s in sh['branches'][b][sc]:
                if s['shift']:
                    x = s['shift']
                    w(f"| {b.upper()} | {sc} | {s['pin']} | {x['part']} ({x['role']}) | {x['direction_deg']} | {x['distance_mm']} | "
                      f"{'yes' if x['clears_existing_copper'] else 'no'} |")
    w('')
    w('Reasons the trials failed for pins with no shift: ' + '; '.join(
        f"{b.upper()}: " + ', '.join(f'{k} {v}' for k, v in sorted(m4[b]['not_found_reasons'].items(), key=lambda kv: -kv[1])[:6]) for b in B) + '.')
    w('')
    # 5 room
    room = an['measure5_room']
    sh_vals = [r['courtyard_share'] for r in room if r['courtyard_share'] is not None]
    w(f"## Room: courtyards cover {pct(min(sh_vals))} to {pct(max(sh_vals))} of the region areas; the largest free rectangle "
      f"is at most {max(r['largest_free_rect']['area_mm2'] for r in room):.1f} mm2")
    w('')
    w('All courtyards of the face inside the region rectangle (cut to the board), and the region instance\'s own parts; '
      'largest free axis-aligned rectangle on a 0.25 mm grid.')
    w('')
    w('| Region | Face | Region mm2 | Courtyard share | Own parts\' share | Largest free rectangle (w x h mm) |')
    w('| --- | --- | ---: | ---: | ---: | --- |')
    for r in room:
        f = r['largest_free_rect']
        w(f"| {r['region']} | {r['face']} | {r['region_area_mm2']:.0f} | {pct(r['courtyard_share'])} | {pct(r['own_parts_courtyard_share'])} | "
          f"{f.get('width_mm', 0)} x {f.get('height_mm', 0)} |")
    w('')
    # 6 via sizes
    fo = vs['fanout_after_class_5']
    d5 = {b: fo[b]['0.6/0.3']['unsited'] - fo[b]['0.5/0.25']['unsited'] for b in B}
    d4 = {b: fo[b]['0.6/0.3']['unsited'] - fo[b]['0.45/0.2']['unsited'] for b in B}
    w(f"## Via sizes: a 0.5/0.25 mm Default via cuts the unsited fan-out pins by {d5['6l']} (6L) and {d5['8l']} (8L); "
      f"0.45/0.20 mm by {d4['6l']} and {d4['8l']}")
    w('')
    f6 = {b: br[b]['measure6_record_fix'] for b in B}
    w(f"Only Default-class pins can change: at most {f6['6l']['pins_the_trial_default_via_can_change']} of {n['6l']} unsited pins (6L) "
      f"and {f6['8l']['pins_the_trial_default_via_can_change']} of {n['8l']} (8L). The other "
      + ' and '.join(f"{sum(f6[b]['pins_keeping_their_via'].values())} ({', '.join(f'{k} {v}' for k, v in f6[b]['pins_keeping_their_via'].items())}; {b.upper()})" for b in B)
      + ' keep the 0.7/0.3 mm Rails or Ground via and their stub, as the brief requires.')
    w('')
    w('Size-dependent terms: the via disk (diameter) in every pad, copper, hole, keep-out, FH12-row and -12V test; the drill in '
      'the 0.25 mm hole-to-hole test; and the search start, which is the via radius + 0.05 mm beyond the pad edge, so a smaller '
      'via is also tried closer to the pad. Every clearance value, the 0.20 mm Default stub, the reaches, the directions and the '
      'order are unchanged, so no legality term changes its meaning.')
    w('')
    w('| Fan-out on the board after class 5 | 0.6/0.3 sited (unsited) | 0.5/0.25 sited (unsited) | 0.45/0.20 sited (unsited) | freed / lost at 0.5 | freed / lost at 0.45 |')
    w('| --- | --- | --- | --- | --- | --- |')
    for b in B:
        f = fo[b]
        w(f"| {b.upper()} | {f['0.6/0.3']['sited']} ({f['0.6/0.3']['unsited']}) | {f['0.5/0.25']['sited']} ({f['0.5/0.25']['unsited']}) | "
          f"{f['0.45/0.2']['sited']} ({f['0.45/0.2']['unsited']}) | {len(f['0.5/0.25']['freed'])} / {len(f['0.5/0.25']['lost'])} | "
          f"{len(f['0.45/0.2']['freed'])} / {len(f['0.45/0.2']['lost'])} |")
    w('')
    w('| Census, bare board | Via | Free 1.0 / 2.0 / 3.0 mm | Greedy 1.0 / 2.0 / 3.0 mm |')
    w('| --- | --- | --- | --- |')
    for k, nm in (('jr', 'JR'), ('jl', 'JL'), ('k', 'K')):
        for s, v in vs['census_bare_boards'][k].items():
            w(f"| {nm} ({v['set_size']} pins) | {s} | {v['free']['1.0']} / {v['free']['2.0']} / {v['free']['3.0']} | "
              f"{v['greedy']['1.0']} / {v['greedy']['2.0']} / {v['greedy']['3.0']} |")
    w('')
    src = vs['fabricator_rows']['source']
    w(f"Fabricator rows, quoted from the retained capture `{src['repository']}:{src['path']}` (commit `{src['commit'][:7]}`, "
      f"SHA-256 `{src['sha256']}`; page SHA-256 `{src['page_sha256']}`; owner browser save of {src['captured']}, a planning basis):")
    w('')
    for r in vs['fabricator_rows']['rows']:
        w(f"- {r['row']}: " + (' / '.join(f'"{q}"' for q in r['quote']) if r['present'] else 'absent from the capture'))
    for a in vs['fabricator_rows']['absent_checks']:
        w(f"- {a['row'][0].upper() + a['row'][1:]}: {'present' if a['present'] else 'absent'}; the capture names an annular ring only for PTH "
          f"pads, NPTH pads and blind slots (the PTH row is quoted above).")
    w('')
    w('Annular ring by arithmetic, (diameter - drill) / 2: 0.15 mm at 0.6/0.3, 0.125 mm at 0.5/0.25 and at 0.45/0.20. Whether any '
      'size is acceptable at 2 oz is NOT RUN.')
    w('')
    # 7 shared
    shb = an['measure7_shared_blocks']
    on_k = [s['block_type'] for s in shb if s['k_instances']]
    on_jl = [s['block_type'] for s in shb if s['jl_instances']]
    w(f"## Shared blocks: {len(on_k)} of JR's {len(shb)} block types recur on K ({', '.join(on_k)}), "
      f"{len(on_jl)} on JL ({', '.join(on_jl) or 'none'})")
    w('')
    w('| Block type | JR instances | JL instances | K instances | Source-specification families |')
    w('| --- | ---: | ---: | ---: | --- |')
    for s in an['measure7_shared_blocks']:
        fams = '; '.join(f"{bk.upper()}: " + ', '.join(f'{i}={f}' for i, f in v.items()) for bk, v in s['source_families'].items() if v)
        w(f"| {s['block_type']} | {s['jr_instances']} | {s['jl_instances']} | {s['k_instances']} | {fams} |")
    w('')
    # acceptance
    acc = an['acceptance']
    ok = not acc['failures']
    w(f"## Acceptance: {'every row passes' if ok else 'FAILED: ' + '; '.join(acc['failures'])}")
    w('')
    c = acc['consistency']
    w('| Row | Result |')
    w('| --- | --- |')
    w(f"| Inputs | copies equal to their hash lines before ({acc['inputs']['copies_equal_before']}) and after ({acc['inputs']['copies_equal_after']}); "
      f"lock byte-equal ({acc['inputs']['lock_equal']}); changes since the start commit only under this folder ({acc['inputs']['changes_only_under_study']}) |")
    w(f"| Placement | 0 footprints moved, rotated or flipped; {len(acc['placement']['candidate_copies_written'])} board files written |")
    w(f"| Coverage | measures 1 to 7; unsited pins without a cause row: " + ', '.join(f'{b.upper()} {v}' for b, v in acc['coverage']['unsited_pins_without_cause_row'].items()) + ' |')
    w(f"| Consistency | unsited counts equal pilot 4's fan-out records (" + ', '.join(f'{b.upper()} {v}' for b, v in c['unsited_equal_pilot_record'].items())
      + '); edges at stake vs "no via site" edges: ' + ', '.join(f'{b.upper()} {v[0]} of {v[1]}' + (' (difference explained above)' if v[0] != v[1] else '') for b, v in c['edges_at_stake_vs_no_via_site'].items())
      + f"; 0.6/0.3 mm column equal to pilot 4 ({all(c['fanout_0.6/0.3_sited_equal_pilot4'].values())}) and to the census ({all(c['census_0.6/0.3_equal'].values())}) |")
    rp_p = S / 'reproducibility.json'
    if rp_p.exists():
        rp = json.loads(rp_p.read_text())
        w(f"| Reproducibility | a second run into `{rp['second_run_out']}` gave {'byte-identical' if rp['identical'] else 'DIFFERENT'} records "
          f"({len(rp['files'])} files compared: {', '.join(rp['files'])}) |")
    else:
        w('| Reproducibility | NOT RUN yet: the second run has not been compared |')
    ex = acc['exit']
    w(f"| Exit | {ex['rule']}; failed rows in this run: {len(ex['failed_rows_in_this_run'])}; this run exited 0 |")
    w('')
    w('## NOT RUN: routing, applying shifts, via acceptability, electrical effects and physical fit')
    w('')
    for x in an['not_run']:
        w(f'- {x[0].upper() + x[1:]}.')
    w('')
    w('## Two earlier attempts failed before the two complete runs; their logs are kept')
    w('')
    w('Neither attempt produced records; every figure here comes from the two later complete runs, each started from an '
      'empty folder. The logs are copied to `logs/` in the durable folder and listed in `durable-files.sha256`.')
    w('')
    w('| Attempt | What happened | Log |')
    w('| --- | --- | --- |')
    w('| 1: first full run (`run1.sh`) | every measure computed, then `analysis.py` stopped at the picture step with `KeyError: '
      '"another part\'s pad (opposite-face face)"` (a cause label with no picture colour); heavy-guard FAIL, exit 1 after 1,455 s; '
      'no records written | `logs/run1.log` |')
    w('| 2: separate via-size census (`sizes.sh`) | stopped on purpose with exit 143 after about 530 s, because the next full run '
      'repeats the same census; its partial rows were not used | `logs/sizes.log` |')
    w('| Dev runs | short runs with `RELIEF_DEV_LIMIT` to time the class 6 replay (6L: 555 unsited pins, 515 s); not records | `logs/dev-6l.log` |')
    w('')
    w('Scripts changed after these attempts, before the two complete runs:')
    w('')
    w('- `analysis.py`: an explicit same-face or opposite-face label for another part\'s pad (the attempt 1 fix), the repeat columns, '
      'and no copy of the trace into the study folder.')
    w('- `fanout_trace.py`: the dev limit hooks removed, and the class 6 rule written into its output.')
    w('- `readme.py`: written to match.')
    w('')
    w('The other logs in `logs/` are the start record, the regeneration, `pnpm circuit:check` before and after, the final '
      'log of both complete runs and the reproducibility compare, and the wrapper scripts.')
    w('')
    w('## Files: scripts, records and the durable per-pin folder')
    w('')
    w('| File | Content |')
    w('| --- | --- |')
    for f, d in (('run.sh', 'the whole run: inputs check, oracle reads, measures, inputs check, scope check, records'),
                 ('seed.py', 'seeds `.circuit-cache/jr-relief-<name>/` and checks every copy against its hash line and the lock'),
                 ('relief_oracle.py', 'footprints and courtyards of a board (KiCad oracle, read only)'),
                 ('relief_geom.py', "pilot 4's Exact tests with every obstacle named, the via drill as an argument and a moved-part view"),
                 ('fanout_trace.py', 'measures 1, 4 and the fan-out half of 6 (exact replay of class 6 first)'),
                 ('sizes_census.py', "measure 6 on the bare boards with the census's own legality"),
                 ('blocks.py', 'measures 2 (block types and roles), 5 and 7'),
                 ('fab_rows.py', 'fabricator rows from the retained capture'),
                 ('analysis.py', 'records, pictures; readme.py writes this file'),
                 ('analysis.json', 'every measure, acceptance and NOT RUN'),
                 ('pins-6l.json, pins-8l.json', 'one row per unsited pin'),
                 ('shifts.json', 'measure 4 per pin, found or not, with trial failure counts'),
                 ('via-sizes.json', 'measure 6 and the quoted fabricator rows'),
                 ('relief-6l.svgz, relief-8l.svgz', 'unsited pins by main cause; filled dot: shift found'),
                 ('durable-files.sha256', 'hash list of `/mnt/project-files/osc-fh12-variant/jr-relief/`')):
        w(f'| `{f}` | {d} |')
    w('')
    (S / 'README.md').write_text('\n'.join(L) + '\n')
    print('README written')


if __name__ == '__main__':
    main(sys.argv[1])
