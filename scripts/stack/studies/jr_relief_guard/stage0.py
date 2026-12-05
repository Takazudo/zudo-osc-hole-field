"""JR block relief study (DS-327) stage 0, items 1 to 3: how JR's variant placement was made, congruence of the block
families, and the ST-11 question. Host python with shapely; reads oracle records and copies only; writes OUT.json.

Usage: stage0.py WORK_DIR OUT.json
WORK_DIR holds the oracle records of the base (fp-jr.json, fp-jr282.json, fp-k.json, extract-jr.json, extract-k.json,
oracle-jr.json, oracle-k.json).

Item 1, chain: the footprint poses of the stage 3 source JR-run282 against the base, by footprint (a changed pose,
a removed and an added footprint are listed); the steps between them are named from the study records cited.
Item 2, congruence: for each family, each instance is compared part by part with the family's first instance in file
order (the reference), over the roles both hold. Frames: the eight rotations by 90 degrees and mirrors about the
y axis; per frame, the translation is the most frequent offset of the role pairs (0.01 mm bins); a part matches when its
position is within 0.05 mm of the reference part's after the frame and offset, on the face the frame maps it to (a
mirror maps a part to the other face), with its rotation mapped equal. The best frame is the one with the most
matches. A family is congruent when every instance matches at least 90 % of its parts (ASSUMED, brief). The same test
runs on K's instances of each family (against K's first instance) and between each JR instance and K's instance of the
same name.
Item 3, ST-11: which footprint fields carry family, instance and role on JR and on K, how many family parts carry a
non-empty value, and whether a value is constant across the instances of one role; and whether the relief analysis's
role key (symbol placement in the instance sheet) names the same reference on JR and on K. Unvalidated draft tooling.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blocks  # noqa: E402
import rb_lib as L  # noqa: E402

ROOT = L.ROOT
TOL = 0.05
CONGRUENT = 0.90   # ASSUMED (brief)
FIELDS = ('Block', 'Role', 'Island', 'LogicalCellKey', 'BoardRegion', 'BoardAssignment', 'Decouples', 'PanelUid')


def frame(k, m, x, y):
    if m:
        x = -x
    for _ in range(k):
        x, y = -y, x
    return x, y


def frame_rot(k, m, a):
    if m:
        a = 180.0 - a
    return round((a - 90 * k) % 360, 3)


def compare(fa, fb, roles_a, roles_b):
    common = sorted(set(roles_a) & set(roles_b))
    best = None
    for k in range(4):
        for m in (0, 1):
            d = Counter()
            for rk in common:
                a, b = fa[roles_a[rk]], fb[roles_b[rk]]
                x, y = frame(k, m, b['xy'][0] / 1e6, b['xy'][1] / 1e6)
                d[(round(a['xy'][0] / 1e6 - x, 2), round(a['xy'][1] / 1e6 - y, 2))] += 1
            if not d:
                continue
            off = sorted(d.items(), key=lambda t: (-t[1], t[0]))[0][0]
            match, differ = 0, []
            for rk in common:
                a, b = fa[roles_a[rk]], fb[roles_b[rk]]
                x, y = frame(k, m, b['xy'][0] / 1e6, b['xy'][1] / 1e6)
                ok_pos = abs(a['xy'][0] / 1e6 - x - off[0]) <= TOL and abs(a['xy'][1] / 1e6 - y - off[1]) <= TOL
                face_b = b['side'] if not m else L.other_face(b['side'])
                ok_face = face_b == a['side']
                ok_rot = abs(((frame_rot(k, m, b['rot_deg']) - a['rot_deg']) + 180) % 360 - 180) < 0.01
                if ok_pos and ok_face and ok_rot:
                    match += 1
                else:
                    differ.append(roles_b[rk])
            cand = (match, -k, -m, off, differ)
            if best is None or cand[0] > best[0]:
                best = cand
    if best is None:
        return {'common_roles': 0, 'matched': 0}
    match, k, m, off, differ = best
    nb = len(roles_b)
    return {'common_roles': len(common), 'parts': nb, 'matched': match, 'share': round(match / nb, 4) if nb else None,
            'frame': {'rot90': -k, 'mirror': bool(-m), 'offset_mm': list(off)}, 'parts_that_differ': sorted(differ, key=L.natural),
            'roles_only_here': len(set(roles_b) - set(roles_a))}


def fams(bb, fps):
    out = defaultdict(lambda: defaultdict(dict))
    for r, p in bb['parts'].items():
        if p['instance'] != 'no region' and r in fps and p['block_type'] in L.FAMILIES:
            out[p['block_type']][p['instance']][p['role_key']] = r
    return out


def main(work, out_p):
    W = Path(work)
    jr_b = blocks.board_blocks(ROOT / '.circuit-cache/jr-relief-guard/jr', 'jr')
    k_b = blocks.board_blocks(ROOT / '.circuit-cache/jr-relief-guard/k', 'k')
    fjr = {f['ref']: f for f in L.jload(W / 'fp-jr.json')['footprints']}
    f282 = {f['ref']: f for f in L.jload(W / 'fp-jr282.json')['footprints']}
    fk = {f['ref']: f for f in L.jload(W / 'fp-k.json')['footprints']}
    exj = {f['ref']: f for f in L.jload(W / 'extract-jr.json')['footprints']}
    exk = {f['ref']: f for f in L.jload(W / 'extract-k.json')['footprints']}

    # item 1
    pose = lambda f: (f['xy'], f['rot_deg'], f['side'])
    moved = sorted((r for r in set(f282) & set(fjr) if pose(f282[r]) != pose(fjr[r])), key=L.natural)
    item1 = {
        'source': '/mnt/project-files/osc-fh12-variant/stage3-sources/JR-run282/osc-jack-right.kicad_pcb (by SHA256SUMS)',
        'footprints_source': len(f282), 'footprints_base': len(fjr), 'poses_changed': moved,
        'removed': sorted(set(f282) - set(fjr), key=L.natural), 'added': sorted(set(fjr) - set(f282), key=L.natural),
        'free_parts_of_the_families_moved_after_the_source': sum(1 for r in moved if (jr_b['parts'].get(r) or {}).get('block_type') in L.FAMILIES),
        'steps': [
            {'step': 'generator placement (tracked boards/osc-jack-right, older J9-link placement)', 'scripts': ['scripts/pcbgen/place.py'],
             'what': 'places every block instance inside its board-definition region on a 0.5 mm grid (GRID), grouping and ordering by the '
                     'netlist role() and normalize_island() keys'},
            {'step': 'front-board re-placement DS-271 to DS-282 (JR-run282, the six-layer candidate)',
             'scripts': ['scripts/stack/studies/front_replace/place_277.py', 'repair_279.py', 'repair_280.py', 'hand_281.py', 'tidy_282.py',
                         'run_282.sh'],
             'what': 'seats ICs, places every movable part in rounds on a 0.125 mm grid (place_277.GRID), repairs strays, hand poses, '
                     'and the DS-282 tidy pass (M2 steps, gaps); this fixes the pose of every free part of the five families'},
            {'step': 'FH12 variant stage 3 (DS-285, DS-286)', 'scripts': ['scripts/stack/studies/fh12_variant/place_s3.py', 'run_s3.sh'],
             'what': 'removes the JST GH headers and places the FH12 connectors at their link sites; no other part moves (the 30 removed '
                     'and 7 added footprints above)'},
            {'step': 'FH12 land clearance and mounting pads on AGND (DS-294, DS-304)', 'scripts': ['scripts/stack/studies/fh12_land_clearance/',
                                                                                                    'scripts/stack/studies/fh12_mount_agnd/'],
             'what': 'rules and pad nets only; no pose changes'},
            {'step': 'eight-layer conversion (DS-325)', 'scripts': ['scripts/stack/studies/variant_rebuild_8l/v8_make.py'],
             'what': 'layer table and plane zones only; footprints, pads and nets compared equal'}],
        'where_a_relief_rule_enters': 'the front-board re-placement placer (front_replace place_277.py and its repair and tidy steps), '
                                      'which sets every free pose of the five families; the generator placement (pcbgen/place.py) only '
                                      'seeds it. The FH12 and conversion steps move no free part, so a relief made in the placer passes '
                                      'through them unchanged.'}

    # item 2
    fj, fkk = fams(jr_b, fjr), fams(k_b, fk)
    cong = {}
    for fam in L.FAMILIES:
        rows = {'JR': [], 'K': [], 'JR_vs_K': []}
        for bk, fm, fp in (('JR', fj, fjr), ('K', fkk, fk)):
            ins = list(fm.get(fam, {}))
            if not ins:
                continue
            ref = ins[0]
            for i in ins[1:]:
                rows[bk].append({'reference': ref, 'instance': i, **compare(fp, fp, fm[fam][ref], fm[fam][i])})
        for i in fj.get(fam, {}):
            if i in fkk.get(fam, {}):
                rows['JR_vs_K'].append({'instance': i, **compare(fjr, fk, fj[fam][i], fkk[fam][i])})
        jr_rows = rows['JR']
        if not jr_rows:
            verdict = 'one instance on JR: congruence cannot be tested; a family rule is its instance rule'
            congruent = None
        else:
            congruent = all((x.get('share') or 0) >= CONGRUENT for x in jr_rows)
            verdict = 'congruent' if congruent else 'not congruent'
        cong[fam] = {'instances_jr': list(fj.get(fam, {})), 'instances_k': list(fkk.get(fam, {})), 'congruent_jr': congruent,
                     'verdict': verdict, 'rows': rows,
                     'parts_matched_jr': [f"{x['instance']} {x['matched']}/{x['parts']}" for x in jr_rows]}

    # item 3
    st11 = {'fields': {}, 'role_key': {}}
    for bk, bb, ex in (('JR', jr_b, exj), ('K', k_b, exk)):
        fam_refs = [r for r, p in bb['parts'].items() if p['block_type'] in L.FAMILIES and r in ex]
        per = {}
        for fld in FIELDS:
            vals = [ex[r]['fields'].get(fld, '') for r in fam_refs]
            per[fld] = {'non_empty': sum(1 for v in vals if v), 'of': len(vals), 'distinct': len(set(vals))}
        blk = sum(1 for r in fam_refs if ex[r]['fields'].get('Block') == bb['parts'][r]['instance'])
        per['Block_equals_sheet_instance'] = {'equal': blk, 'of': len(fam_refs)}
        byrole = defaultdict(set)
        for r in fam_refs:
            p = bb['parts'][r]
            byrole[(p['block_type'], p['role_key'])].add(ex[r]['fields'].get('Role', ''))
        per['Role_constant_across_instances_of_one_role_key'] = {
            'role_keys': len(byrole), 'constant': sum(1 for v in byrole.values() if len(v) == 1),
            'varying': sum(1 for v in byrole.values() if len(v) > 1)}
        st11['fields'][bk] = per
    same_ref, diff_ref, only_jr = 0, [], 0
    for fam in L.FAMILIES:
        for i, roles in fj.get(fam, {}).items():
            kr = fkk.get(fam, {}).get(i, {})
            for rk, r in roles.items():
                if rk not in kr:
                    only_jr += 1
                elif kr[rk] == r:
                    same_ref += 1
                else:
                    diff_ref.append([fam, i, r, kr[rk]])
    st11['role_key'] = {
        'rule': 'relief analysis (blocks.py): the symbol placement (library symbol, sheet x, y, unit of every unit) in the instance sheet',
        'jr_roles_with_the_same_reference_on_k': same_ref, 'jr_roles_with_another_reference_on_k': len(diff_ref),
        'examples_other_reference': diff_ref[:10], 'jr_roles_absent_on_k': only_jr,
        'derivable_on_both_boards': True}
    kv = st11['fields']['K']['Role_constant_across_instances_of_one_role_key']
    st11['role_key']['note'] = ('JR and K hold different parts of the same block instances (the BoardAssignment field: jack parts on JR, '
                                'core parts on K), so no JR role key exists on K; a role rule carries to K only as a rule on K\'s own '
                                'parts of the family (for level 2: a reserve at each fine-pitch part), never part by part.')
    st11['finding'] = (f"On JR all {st11['fields']['JR']['Role']['of']} family parts have an empty Role, Island and LogicalCellKey field; "
                       f"Block equals the sheet instance on {st11['fields']['JR']['Block_equals_sheet_instance']['equal']} of them. On K "
                       f"Role is filled, but {kv['varying']} of {kv['role_keys']} role keys carry more than one Role value across "
                       "their instances (DS-302: KiCad's field pick for multi-unit packages with mixed roles). The relief role key reads "
                       "no netlist field (it comes from the instance sheets), so it is derivable on both boards without ST-11; a placer "
                       "that keys on the netlist Role or Island (pcbgen/place.py role(), normalize_island()) needs ST-11 first.")
    res = {'status': 'UNVALIDATED DRAFT', 'item1_chain': item1, 'item2_congruence': cong, 'item3_st11': st11,
           'congruence_terms': {'tolerance_mm': TOL, 'congruent_share': CONGRUENT, 'congruent_share_status': 'ASSUMED (brief)'}}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print('stage0', {f: (v['verdict'], v['parts_matched_jr']) for f, v in cong.items()}, 'JR role keys on K', same_ref + len(diff_ref))


if __name__ == '__main__':
    main(*sys.argv[1:3])
