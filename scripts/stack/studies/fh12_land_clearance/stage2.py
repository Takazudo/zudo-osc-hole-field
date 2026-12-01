"""FH12 land clearance stage 2 (DS-287, brief Revision 2, DS-290): result record, read only.

Collects the rule copies (fh12_variant/rules_s3.py), the negative and positive tests (run_negative.sh), the JR keep-out
report, the P project-file hash difference and the open items, and applies the STOP terms. The stage 3 copies are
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
    'track_outside': ('negative', 'Ground track 0.20 mm from a land, centreline outside the courtyard', 'Track'),
    'two_fh12-isolated': ('negative', 'lands of two FH12 footprints 0.20 mm apart (scratch K, other FH12 parts off)',
                          'J799998'),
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
        'status': 'DS-287 FH12 land clearance stage 2 (brief Revision 2, DS-290) on unvalidated drafts; Limits ASSUMED; '
                  'nothing adopted; #318 HOLD',
        'stop': stops or None,
        'record': RECORD,
        'rules': {'written_by': 'scripts/stack/studies/fh12_variant/rules_s3.py --stage3',
                  'where': '.circuit-cache/fh12s3r-<id>/<id>.kicad_dru, copies of the stage 3 trees; the stage 3 '
                           'copies themselves stay byte-equal to boards.sha256',
                  **rules},
        'rule2_scope': {
            'ruled': '0.20 mm between an FH12 land and a track segment that lies inside that same footprint courtyard',
            'oracle': "B.intersectsCourtyard('<ref>'), one rule per reference; KiCad 10.0.6 offers no enclosed-by-"
                      'courtyard test (enclosedByArea takes rule areas only)',
            'geometry': 'every FH12 land lies 0.25 mm inside its courtyard line (footprint: lands end at y -2.5 and '
                        'x +/-4.55, courtyard at y -2.75 and x +/-4.80), so any copper 0.20 mm from a land is inside '
                        'the courtyard; a track wholly outside the courtyard is at least 0.25 mm from every land',
            'finding': 'the track whose centreline lies outside the courtyard and whose copper reaches 0.20 mm from '
                       'the land is relaxed by the rule: the oracle scopes "intersects the courtyard", not "lies '
                       'inside it"'},
        'tests': tests,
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
    print('STOP: ' + '; '.join(stops) if stops else 'no STOP')
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
