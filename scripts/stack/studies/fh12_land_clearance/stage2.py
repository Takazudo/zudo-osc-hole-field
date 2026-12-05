"""FH12 land clearance stage 2 (DS-287, brief Revision 2, DS-290, DS-291): result record, read only.

Collects the rule copies (fh12_variant/rules_s3.py), the negative and positive tests (run_negative.sh), the full-board
DRC of the eight rule copies (run_full_drc.sh, brief B Revision 2 acceptance with the DS-290 references, DS-287
reproducibility), the durable copy, the JR keep-out report, the P project-file hash difference and the open items,
and applies the STOP terms. The stage 3 copies are
checked against boards.sha256 (they are never written; the rules live in .circuit-cache/fh12s3r-*/).
Usage: stage2.py OUT.json   (exit 1 on a STOP)"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
S2 = ROOT / '.circuit-cache/fh12-land/stage2'
NEG = S2 / 'negative'
DURABLE = Path('/mnt/project-files/osc-fh12-variant/stage3/boards.sha256')
DURABLE_RULES = Path('/mnt/project-files/osc-fh12-variant/stage3-rules')
FULL = S2 / 'full'
STAGE3_DRC = ROOT / '.circuit-cache/fh12-stage3/run'
KEYS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control',
        'EL': 'osc-stage-optical', 'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
CAP = {'error': 499, 'warning': 199}
# DS-290 references: exact clearance drop where the type is not capped; K and P on the listed-items term
EXACT_DROP = {'JL': 222, 'JR': 229, 'O1': 2, 'O3': 2, 'O5': 2, 'EL': 0}
LISTED_TERM = {'K': 749, 'P': 389}
OFFSET = (100.0, 50.0)   # board frame = panel frame + (100, 50)
RECORD = {
    'path': 'circuit-dev-resources:distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz',
    'sha256': 'e968a533fbf4aaadd2ac86f1db320a09eda3b1f86ed8fd20b95a42e81267a2bb', 'captured': '2026-11-22T06:17:04Z',
    'url': 'https://jlcpcb.com/capabilities/pcb-capabilities', 'page': 'web capture, no page numbers',
    'rows': ['Traces: "Min. track width and spacing (2 oz)" "0.16 / 0.16 mm (6.5 / 6.5 mil)" "2-layer: 0.16 / 0.16 mm '
             '(6.5 / 6.5 mil)" "Multilayer: 0.15 / 0.15 mm (6 / 6 mil)"',
             'Traces: "SMD pad to pad clearance (different nets)" "0.15mm"',
             'Traces: "Min. track width and spacing (1 oz)" "1- and 2-layer: 0.10 / 0.10 mm (4 / 4 mil)"',
             'Soldermask: "Soldermask bridge" "0.10mm" "2oz:" "Min. pad spacing: 0.20 mm (any color)"'],
    'figure_mm': 0.15, 'rule_mm': 0.20, 'margin_mm': 0.05,
    'conditions': 'finished outer copper 2 oz, multilayer (K, JL, JR 6 layers; P 4 layers); O boards 2 layers 1 oz: '
                  '0.10 mm',
    'standing': 'a planning basis, not a qualification: no fabricator is selected for this project and nothing is '
                'ordered (DS-290)'}
NEG_TESTS = {
    'via': ('negative', 'Ground via 0.20 mm from a land', 'Via'),
    'zone-isolated': ('negative', 'Ground zone 0.20 mm from a land (scratch K with the other 61 FH12 parts taken off)',
                      'Zone'),
    'two_fh12-isolated': ('negative', "another footprint's pad 0.20 mm from a land: a second FH12 beside it (scratch "
                          'K, other FH12 parts off)', 'J799998'),
    'track_019': ('negative', 'Ground track 0.19 mm from a land, past the end of the land row', 'Track'),
    'track_outside': ('positive', 'Ground track 0.20 mm from a land, past the end of the land row (DS-291 stated '
                      'effect: also allowed)', 'Track'),
    'track_inside': ('positive', 'Ground track 0.20 mm from a land, wholly inside the courtyard', 'Track'),
    'escape': ('positive', '0.30 mm escape track on a land axis, neighbour land on AGND 0.20 mm away', 'Track'),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_item(rep, test, key):
    """The clearance items that involve the test item (and, for two_fh12, the cross-footprint land pair)."""
    out = []
    for v in rep['violations']:
        if v['type'] != 'clearance':
            continue
        d = [i['description'] for i in v['items']]
        if test.startswith('two_fh12'):
            if any('of J799998' in x for x in d) and any('of J700102' in x for x in d):
                out.append(v['description'])
        elif any(x.startswith(key) for x in d) and any('of J700102' in x for x in d):
            if key == 'Track' and test != 'escape' and not any('[AGND]' in x for x in d if x.startswith('Track')):
                continue
            out.append(v['description'])
    return out


def canon(v):
    # the items, not the description: the description names the governing constraint, which a rule renames
    return (v['type'], tuple(sorted(i['description'] for i in v['items'])))


def same_footprint(v):
    refs = [i['description'].split(' of ')[-1].split()[0] for i in v['items']
            if i['description'].startswith('Pad ') and ' of J7' in i['description']]
    return v['type'] == 'clearance' and len(v['items']) == 2 and len(refs) == 2 and refs[0] == refs[1]


def cap_of(rep, t):
    sev = next((v['severity'] for v in rep['violations'] if v['type'] == t), 'error')
    return CAP.get(sev, 499)


def counts(rep):
    c = {}
    for v in rep['violations']:
        c[v['type']] = c.get(v['type'], 0) + 1
    return c


def full_board():
    """Brief B Revision 2 acceptance on the eight rule copies against the stage 3 reports, and DS-287 reproducibility
    between the two runs (parity items, courtyard items, per-type and unconnected counts; a type at the cap is a
    floor)."""
    rows, stops = {}, []
    for key in KEYS:
        base = json.loads((STAGE3_DRC / f'drc-{key}.json').read_text())
        r1 = json.loads((FULL / 'run1' / f'drc-{key}.json').read_text())
        r2 = json.loads((FULL / 'run2' / f'drc-{key}.json').read_text())
        cb, c1, c2 = counts(base), counts(r1), counts(r2)
        floor = lambda rep, c, t: c.get(t, 0) >= cap_of(rep, t)  # noqa: E731
        types = {}
        for t in sorted(set(cb) | set(c1)):
            types[t] = {'stage3': cb.get(t, 0), 'rules': c1.get(t, 0),
                        'stage3_at_cap': floor(base, cb, t), 'rules_at_cap': floor(r1, c1, t)}
        other_types_unchanged = all(v['stage3'] == v['rules'] for t, v in types.items() if t != 'clearance')
        changed = {}
        for t, v in types.items():
            if t != 'clearance' and v['stage3'] != v['rules']:
                a = {canon(x) for x in base['violations'] if x['type'] == t}
                b = {canon(x) for x in r1['violations'] if x['type'] == t}
                changed[t] = {'new': [' / '.join(x[1]) for x in sorted(b - a)],
                              'gone': [' / '.join(x[1]) for x in sorted(a - b)]}
        bset = {canon(v) for v in base['violations'] if v['type'] == 'clearance'}
        rset = {canon(v) for v in r1['violations'] if v['type'] == 'clearance'}
        removed = [v for v in base['violations'] if v['type'] == 'clearance' and canon(v) not in rset]
        added = sorted(rset - bset)
        renamed = sum(1 for v in r1['violations'] if v['type'] == 'clearance' and "rule 'fh12" in v['description'])
        same_fp_rules = sum(1 for v in r1['violations'] if same_footprint(v))
        removed_same = sum(1 for v in removed if same_footprint(v))
        removed_other = [v['description'] + ' | ' + ' / '.join(i['description'] for i in v['items'])
                         for v in removed if not same_footprint(v)]
        clr_capped_rules = floor(r1, c1, 'clearance')
        row = {'types': types, 'other_types_unchanged': other_types_unchanged, 'other_types_changed': changed,
               'clearance_stage3': cb.get('clearance', 0), 'clearance_rules': c1.get('clearance', 0),
               'clearance_drop': cb.get('clearance', 0) - c1.get('clearance', 0),
               'same_footprint_items_rules': same_fp_rules,
               'remaining_items_now_under_an_fh12_rule': renamed, 'removed_same_footprint_listed': removed_same,
               'removed_not_same_footprint': removed_other, 'clearance_items_new_with_rules': [] if types.get('clearance', {}).get('stage3_at_cap') else
               [list(x) for x in added],
               'clearance_items_newly_listed_under_the_cap': len(added) if types.get('clearance', {})
               .get('stage3_at_cap') else 0,
               'clearance_all_listed_with_rules': not clr_capped_rules,
               'parity_items': {'stage3': len(base['schematic_parity']), 'rules': len(r1['schematic_parity'])},
               'courtyards_overlap': {'stage3': cb.get('courtyards_overlap', 0), 'rules': c1.get('courtyards_overlap', 0)},
               'unconnected': {'stage3': len(base['unconnected_items']), 'rules': len(r1['unconnected_items'])}}
        if key in EXACT_DROP:
            row['reference'] = f'clearance falls by exactly {EXACT_DROP[key]}'
            row['reference_met'] = (row['clearance_drop'] == EXACT_DROP[key] and not types.get('clearance', {})
                                    .get('stage3_at_cap'))
        else:
            row['reference'] = (f'listed-items term: own count {LISTED_TERM[key]} same-footprint pairs; every '
                                'remaining clearance item listed and none a same-footprint pair')
            row['reference_met'] = not clr_capped_rules
        row['acceptance'] = (row['reference_met'] and same_fp_rules == 0 and not row['clearance_items_new_with_rules']
                             and other_types_unchanged
                             and row['parity_items']['rules'] == row['parity_items']['stage3'] == 0
                             and row['courtyards_overlap']['rules'] == row['courtyards_overlap']['stage3'] == 0
                             and row['unconnected']['rules'] == row['unconnected']['stage3'])
        # DS-287 reproducibility, run 1 against run 2
        rep_types = {}
        for t in sorted(set(c1) | set(c2)):
            if floor(r1, c1, t) and floor(r2, c2, t):
                rep_types[t] = 'floor, not compared'
            else:
                rep_types[t] = 'equal' if c1.get(t, 0) == c2.get(t, 0) else 'differs'
        cy = lambda d: sorted(canon(x) for x in d['violations'] if x['type'] == 'courtyards_overlap')  # noqa: E731
        pa = lambda d: sorted(json.dumps(x, sort_keys=True) for x in d['schematic_parity'])  # noqa: E731
        repro = {'parity_items_equal': pa(r1) == pa(r2), 'courtyard_items_equal': cy(r1) == cy(r2),
                 'unconnected_equal': len(r1['unconnected_items']) == len(r2['unconnected_items']),
                 'types': rep_types}
        repro['ok'] = (repro['parity_items_equal'] and repro['courtyard_items_equal'] and repro['unconnected_equal']
                       and 'differs' not in rep_types.values())
        row['reproducibility_ds287'] = repro
        if not row['acceptance']:
            stops.append(f'full-board DRC {key}: acceptance not met')
        if not repro['ok']:
            stops.append(f'full-board DRC {key}: not reproducible under the DS-287 term')
        rows[key] = row
    return rows, stops


def durable_rules():
    """The durable copy beside stage 3: every hash-list entry present there and equal; each board file byte-equal to
    its stage 3 copy."""
    hl = DURABLE_RULES / 'fh12s3r-boards.sha256'
    if not hl.exists():
        return {'path': str(DURABLE_RULES) + '/', 'present': False}
    rows = [ln.split(None, 1) for ln in hl.read_text().splitlines() if ln.strip()]
    bad = [p for h, p in rows if not (DURABLE_RULES / 'boards' / p).exists() or sha(DURABLE_RULES / 'boards' / p) != h]
    local = (ROOT / '.circuit-cache/fh12s3r-boards.sha256').read_text() == hl.read_text()
    s3 = dict((p, h) for h, p in (ln.split(None, 1) for ln in DURABLE.read_text().splitlines() if ln.strip()))
    pcb = {}
    for h, p in rows:
        if p.endswith('.kicad_pcb'):
            q = p.replace('fh12s3r-', 'fh12s3-', 1)
            pcb[p] = s3.get(q) == h
    nondru = all(s3.get(p.replace('fh12s3r-', 'fh12s3-', 1)) == h for h, p in rows if not p.endswith('.kicad_dru'))
    return {'path': str(DURABLE_RULES) + '/', 'present': True, 'entries': len(rows), 'differing': bad,
            'hash_list_equal_to_local': local, 'board_files_byte_equal_to_stage3': pcb,
            'every_file_but_kicad_dru_equal_to_stage3_hash': nondru,
            'ok': not bad and local and all(pcb.values()) and nondru}


def keepouts():
    t = (ROOT / '.circuit-cache/fh12s3-osc-jack-right/osc-jack-right.kicad_pcb').read_text()
    ex = json.loads((ROOT / '.circuit-cache/link-recheck/run1/extract-JR.json').read_text())['fh12']
    src = json.loads((ROOT / 'design/boards/osc-jack-right.json').read_text())
    part = json.loads((ROOT / 'design/partition/partition.json').read_text())
    jr = next(b for b in part['boards'] if b['id'] == 'osc-jack-right') if 'boards' in part else None
    reserve = next((r for r in (jr or {}).get('reserves', []) if r['id'] == 'future-output-protection'), None)
    allk = [k for k in src['keepouts'] if k['id'].startswith('future-output-protection')]
    total = sum((max(p[0] for p in k['polygon']) - min(p[0] for p in k['polygon'])) *
                (max(p[1] for p in k['polygon']) - min(p[1] for p in k['polygon'])) for k in allk)
    rows = []
    for kid, ref, link in (('BCu-19', 'J701901', 'JR-K-JR-L07'), ('BCu-31', 'J701701', 'JR-K-JR-L05'),
                           ('BCu-1', 'J701801', 'JR-K-JR-L06')):
        k = next(x for x in src['keepouts'] if x['id'] == f'future-output-protection-{kid}')
        xs = [p[0] + OFFSET[0] for p in k['polygon']]
        ys = [p[1] + OFFSET[1] for p in k['polygon']]
        kr = [min(xs), min(ys), max(xs), max(ys)]
        name = f'pcbgen:osc-jack-right:keepout:future-output-protection-{kid}:B.Cu'
        i = t.find(f'"{name}"')
        blk = t[t.rfind('(zone', 0, i):t.find('(zone', i + 1)]
        forbids = sorted(w for w in ('tracks', 'vias', 'pads', 'copperpour', 'footprints') if f'({w} not_allowed)' in blk)
        cb = ex[ref]['courtyard_bbox']
        c = [cb[0] + 0.025, cb[1] + 0.025, cb[2] - 0.025, cb[3] - 0.025]   # courtyard line centres (0.05 mm line)
        ox = max(0.0, min(kr[2], c[2]) - max(kr[0], c[0]))
        oy = max(0.0, min(kr[3], c[3]) - max(kr[1], c[1]))
        rows.append({'keepout': name, 'source': f'design/boards/osc-jack-right.json keepouts id '
                                                f'future-output-protection-{kid} (panel frame)',
                     'rect_board_frame_mm': [round(v, 3) for v in kr],
                     'area_mm2': round((kr[2] - kr[0]) * (kr[3] - kr[1]), 3), 'forbids_on_B.Cu': forbids,
                     'fh12': ref, 'link': link, 'fh12_courtyard_board_frame_mm': [round(v, 3) for v in c],
                     'overlap_mm2': round(ox * oy, 3), 'overlap_share_of_keepout': round(ox * oy / ((kr[2] - kr[0]) *
                                                                                                    (kr[3] - kr[1])), 3)})
    return {'producer': 'scripts/pcbgen/sync.py writes each design/boards/osc-jack-right.json keepout as a rule area '
                        '"pcbgen:osc-jack-right:keepout:<id>:B.Cu" that disallows tracks, vias, pads, zone fills and '
                        'footprints; the keepouts are the remaining allowance of the partition reserve '
                        '"future-output-protection" (design/partition/partition.json)',
            'reserve': {'rect_panel_mm': reserve['rect'] if reserve else None,
                        'status': reserve['status'] if reserve else None,
                        'keepouts': len(allk), 'keepout_area_total_mm2': round(total, 2),
                        'receipt_remaining_area_mm2': 494.28,
                        'needs': 'the exact protection geometry of #59 is OPEN ("PROPOSAL #59 unknown geometry; physical '
                                 'exclusions subtracted in receipt"); the reserve records an area allowance, not a '
                                 'part, so what it needs at each keep-out is not fixed by any record'},
            'rows': rows, 'overlap_total_mm2': round(sum(r['overlap_mm2'] for r in rows), 3),
            'note': 'read only; no site moves; the design authority rules before the JR pilot routing brief'}


def main(out):
    stops = []
    rules = json.loads((S2 / 'rules.json').read_text())
    rows = [ln.split(None, 1) for ln in DURABLE.read_text().splitlines() if ln.strip()]
    bad = [p for h, p in rows if sha(ROOT / '.circuit-cache' / p) != h]
    if bad:
        stops.append(f'a stage 3 copy differs from boards.sha256: {bad[:3]}')
    if not rules['pattern_matches_exactly_the_fh12_parts']:
        stops.append('the pattern does not match exactly the 124 FH12 references')
    hl = ROOT / '.circuit-cache/fh12s3r-boards.sha256'
    hrows = [ln.split(None, 1) for ln in hl.read_text().splitlines() if ln.strip()]
    hbad = [p for h, p in hrows if sha(ROOT / '.circuit-cache' / p) != h]
    if hbad:
        stops.append(f'a rule copy differs from fh12s3r-boards.sha256: {hbad[:3]}')
    if not all(b['other_files_byte_equal'] and b['kicad_pcb_byte_equal_to_stage3'] for b in rules['boards'].values()):
        stops.append('a rule copy differs from its stage 3 copy outside the .kicad_dru')
    full, fstops = full_board()
    stops += fstops
    dur = durable_rules()
    if not dur.get('ok'):
        stops.append('the durable copy of the rule copies is missing or differs')
    tests = {}
    for t, (kind, what, key) in NEG_TESTS.items():
        rec = json.loads((NEG / f'{t}-without.json').read_text())
        w = test_item(json.loads((NEG / f'drc-{t}-without.json').read_text()), t, key)
        r = test_item(json.loads((NEG / f'drc-{t}-with.json').read_text()), t, key)
        same_fp_with = sum(1 for v in json.loads((NEG / f'drc-{t}-with.json').read_text())['violations']
                           if v['type'] == 'clearance' and len(v['items']) == 2
                           and len({i['description'].split(' of ')[-1].split()[0] for i in v['items']
                                    if ' of J7' in i['description']}) == 1
                           and all(' of J7' in i['description'] for i in v['items']))
        ok = bool(w) and (bool(r) if kind == 'negative' else not r)
        row = {'kind': kind, 'what': what, 'placed': rec['item'], 'land': rec['land'], 'land_net': rec['land_net'],
               'reported_without_rules': w, 'reported_with_rules': r, 'as_required': ok,
               'same_footprint_land_items_with_rules': same_fp_with}
        if not w:
            row['faulty_test'] = 'not reported without the rules'
            stops.append(f'test {t} is not reported without the rules (a faulty test)')
        elif kind == 'negative' and not r:
            stops.append(f'negative test {t} ({what}) is no longer reported with the rules')
        tests[t] = row
    result = {
        'status': 'DS-287 FH12 land clearance stage 2 (brief Revision 2, DS-290, DS-291) on unvalidated drafts; Limits ASSUMED; '
                  'nothing adopted; #318 HOLD',
        'stop': stops or None,
        'record': RECORD,
        'rules': {'written_by': 'scripts/stack/studies/fh12_variant/rules_s3.py --stage3',
                  'where': '.circuit-cache/fh12s3r-<id>/<id>.kicad_dru, copies of the stage 3 trees; the stage 3 '
                           'copies themselves stay byte-equal to boards.sha256',
                  **rules},
        'rule2_scope': {
            'ruled': 'DS-291: 0.20 mm between an FH12 pad (J7?????) and a track segment or arc, with no courtyard '
                     'condition; not covered: vias, zones, other footprints\' pads, track to track',
            'stated_effect': 'a Ground track passing the end of a land row at 0.20 mm is also allowed (test '
                             'track_outside, positive)',
            'withdrawn': 'the DS-290 negative test "track outside the courtyard" (DS-291)'},
        'tests': tests,
        'rule_copies_hash_list': {'path': '.circuit-cache/fh12s3r-boards.sha256', 'entries': len(hrows),
                                  'sha256': sha(hl), 'differing': hbad},
        'durable_copy': dur,
        'full_board_drc': full,
        'acceptance': {
            'same_footprint_clearance_items_0': all(r['same_footprint_items_rules'] == 0 for r in full.values()),
            'other_types_unchanged': all(r['other_types_unchanged'] for r in full.values()),
            'references_DS290': {k: r['reference_met'] for k, r in full.items()},
            'no_new_clearance_items': all(not r['clearance_items_new_with_rules'] for r in full.values()),
            'parity_0': all(r['parity_items']['rules'] == 0 for r in full.values()),
            'courtyards_0': all(r['courtyards_overlap']['rules'] == 0 for r in full.values()),
            'unconnected_unchanged': all(r['unconnected']['rules'] == r['unconnected']['stage3'] for r in full.values()),
            'reproducible_ds287': all(r['reproducibility_ds287']['ok'] for r in full.values()),
            'negative_tests_reported_without_and_with': all(v['as_required'] for v in tests.values()
                                                            if v['kind'] == 'negative'),
            'positive_tests_relaxed': all(v['as_required'] for v in tests.values() if v['kind'] == 'positive'),
            'durable_copy': bool(dur.get('ok'))},
        'jr_keepout_trim': 'NOT RUN: belongs to the JR pilot routing brief (DS-291)',
        'keepout_report_JR': keepouts(),
        'P_project_file': {'copy': '.circuit-cache/fh12s3-osc-control/osc-control.kicad_pro',
                           'copy_sha256': sha(ROOT / '.circuit-cache/fh12s3-osc-control/osc-control.kicad_pro'),
                           'tracked': 'boards/osc-control/osc-control.kicad_pro',
                           'tracked_sha256': sha(ROOT / 'boards/osc-control/osc-control.kicad_pro'),
                           'source_of_copy': '.circuit-cache/front-replace/run282/P/board/osc-control-routed-draft.'
                                             'kicad_pro', 'changed': False},
        'open_items': [{'item': 'mask web', 'figure': '0.200 mm web between lands (1:1 openings) against the 2 oz '
                                                      'soldermask-bridge minimum pad spacing 0.20 mm: zero margin',
                        'options': 'accept at the limit, a ganged opening, or other outer copper (DS-290)',
                        'status': 'open fabrication-preparation item; the footprint is not changed'},
                       {'item': "P's 5 new non-FH12 items", 'status': 'void old copper whose net changed; goes with the '
                                                                      'rip-up at the start of the P routing brief'}],
        'stage3_copies': {'boards_sha256_entries': len(rows), 'differing': bad}}
    Path(out).write_text(json.dumps(result, indent=1) + '\n')
    for t, r in tests.items():
        print(t, r['kind'], 'without', len(r['reported_without_rules']), 'with', len(r['reported_with_rules']),
              'ok' if r['as_required'] else 'NOT AS REQUIRED')
    for k, r in full.items():
        print(k, 'clearance', r['clearance_stage3'], '->', r['clearance_rules'], 'same-fp', r['same_footprint_items_rules'],
              'other', len(r['removed_not_same_footprint']), 'accept', r['acceptance'],
              'repro', r['reproducibility_ds287']['ok'])
    print('STOP: ' + '; '.join(stops) if stops else 'no STOP')
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
