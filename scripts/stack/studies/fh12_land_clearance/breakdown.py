"""FH12 land clearance (DS-287, brief Revision 2, DS-289), stages 0 and 1: inventory and DRC breakdown, read only.

Reads the existing stage 3 copies (.circuit-cache/fh12s3-*/), their unmodified copies (.circuit-cache/fh12s3base-*/), the
stage 3 native DRC reports (.circuit-cache/fh12-stage3/run/drc-*.json, drc-base-*.json) and the oracle land extracts
written by extract_lands.py. Checks every copy against boards.sha256 and every DRC report against the durable copy.
No rule is written (stage 2 waits for the design authority).

Usage: breakdown.py LANDS_DIR BREAKDOWN.json RESULT.json   (exit 1 on a STOP)"""
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
KEYS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control',
        'EL': 'osc-stage-optical', 'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
DURABLE = Path('/mnt/project-files/osc-fh12-variant/stage3')
DRC = ROOT / '.circuit-cache/fh12-stage3/run'
VGATE = ROOT / '.circuit-cache/fh12-variant/run/link-gate-variant.json'
LAND_GAP = 0.20         # brief: FH12 lands 0.3 mm wide at 0.5 mm pitch
CAP = 499               # the native report lists at most this many items of one type (a capped type is a floor)
EPS = 1e-6
RECORD = {
    'path': 'circuit-dev-resources/distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz',
    'sha256': 'e968a533fbf4aaadd2ac86f1db320a09eda3b1f86ed8fd20b95a42e81267a2bb',
    'url': 'https://jlcpcb.com/capabilities/pcb-capabilities', 'retrieved_at': '2026-11-22T06:17:04Z',
    'page': 'web page capture, no page numbers; section "Traces" and section "Soldermask"'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def board_dir(key, base=False):
    return ROOT / '.circuit-cache' / f'fh12s3{"base" if base else ""}-{KEYS[key]}'


def classes_of(key):
    pro = json.loads((board_dir(key) / f'{KEYS[key]}.kicad_pro').read_text())
    ns = pro['net_settings']
    clr = {c['name']: c['clearance'] for c in ns['classes']}
    pat = {p['pattern']: p['netclass'] for p in ns.get('netclass_patterns', [])}
    return clr, pat, pro['board']['design_settings']['rules'].get('min_clearance')


PAD = re.compile(r'^Pad (\S+) \[(.*?)\] of (\S+) on (\S+)$')
TRACK = re.compile(r'^(Track|Via) \[(.*?)\]')
ZONE = re.compile(r"^Zone '(.*?)' \[(.*?)\]")
FOOT = re.compile(r'^Footprint (\S+)$')
MEASURE = re.compile(r"\((?:netclass|rule) '(.*?)' clearance ([\d.]+) mm; actual ([\d.]+) mm\)")


def item_of(it):
    d = it['description']
    m = PAD.match(d)
    if m:
        return {'what': 'pad', 'pad': m[1], 'net': m[2], 'ref': m[3], 'fh12': bool(re.fullmatch(r'J7\d{5}', m[3])),
                'uuid': it.get('uuid')}
    m = TRACK.match(d)
    if m:
        return {'what': m[1].lower(), 'net': m[2], 'fh12': False, 'uuid': it.get('uuid')}
    m = ZONE.match(d)
    if m:
        return {'what': 'zone', 'name': m[1], 'net': m[2], 'fh12': False, 'uuid': it.get('uuid')}
    m = FOOT.match(d)
    if m:
        return {'what': 'footprint', 'ref': m[1], 'fh12': bool(re.fullmatch(r'J7\d{5}', m[1])), 'uuid': it.get('uuid')}
    return {'what': 'other', 'description': d, 'fh12': False, 'uuid': it.get('uuid')}


def kind_of(a, b):
    fa = [x for x in (a, b) if x['what'] == 'pad' and x['fh12']]
    if len(fa) == 2:
        return 'two pads of one FH12' if a['ref'] == b['ref'] else 'pads of two FH12 footprints'
    if len(fa) == 1:
        o = b if fa[0] is a else a
        if o['what'] in ('track', 'via'):
            return 'FH12 pad against an old track or via'
        if o['what'] == 'zone':
            return 'FH12 pad against a zone'
        return 'FH12 pad against a pad of another footprint'
    return 'no FH12 item'


def net_class(net, pat, lands_class=None):
    if lands_class:
        return lands_class
    return pat.get(net, 'Default')


def key_of(v):
    return (v['type'], tuple(sorted(i['description'] for i in v['items'])))


def own_pairs(key, lands, clr):
    """Same-footprint FH12 pad pairs on different nets under the clearance of their net classes (pad bounding boxes;
    every FH12 pad is an axis-aligned rectangle)."""
    out, gaps = [], []
    for ref, fp in sorted(lands['fh12'].items()):
        pads = fp['pads']
        for (na, a), (nb, b) in combinations(sorted(pads.items()), 2):
            ba, bb = a['bbox'], b['bbox']
            dx = max(bb[0] - ba[2], ba[0] - bb[2], 0)
            dy = max(bb[1] - ba[3], ba[1] - bb[3], 0)
            gap = (dx * dx + dy * dy) ** 0.5
            if na.isdigit() and nb.isdigit() and abs(int(na) - int(nb)) == 1:
                gaps.append(round(gap, 6))
            if not a['net'] or not b['net'] or a['net'] == b['net']:
                continue
            req = max(clr[a['netclass']], clr[b['netclass']])
            if gap < req - EPS:
                out.append({'ref': ref, 'pads': [na, nb], 'nets': [a['net'], b['net']],
                            'classes': sorted([a['netclass'], b['netclass']]), 'gap_mm': round(gap, 4),
                            'required_mm': req})
    return out, gaps


def escapes(lands, clr):
    """Straight escape: a track up to 0.3 mm wide on a land's axis lies 0.20 mm from the neighbour land. Positions whose
    class clearance to a neighbour on another net is above 0.20 mm."""
    pos, pairs = set(), 0
    by_class = Counter()
    for ref, fp in lands['fh12'].items():
        p = fp['pads']
        nums = sorted(int(n) for n in p if n.isdigit())
        for n in nums:
            for m in (n - 1, n + 1):
                if str(m) not in p:
                    continue
                a, b = p[str(n)], p[str(m)]
                if a['net'] == b['net']:
                    continue
                req = max(clr[a['netclass']], clr[b['netclass']])
                if req > LAND_GAP + EPS:
                    pos.add((ref, n))
                    pairs += 1
                    by_class['/'.join(sorted([a['netclass'], b['netclass']]))] += 1
    return {'positions': len(pos), 'land_to_neighbour_pairs_counted_from_each_side': pairs,
            'by_class_pair_counted_from_each_side': dict(sorted(by_class.items()))}


SOURCES = {  # where run_s3.sh copied each copy's .kicad_pro and .kicad_dru from (its BOARDS table)
    'K': '.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate',
    'JL': '.circuit-cache/front-replace/run282/JL/board/osc-jack-left',
    'JR': '.circuit-cache/front-replace/run282/JR/board/osc-jack-right',
    'P': '.circuit-cache/front-replace/run282/P/board/osc-control-routed-draft',
    'EL': 'boards/osc-stage-optical/osc-stage-optical', 'O1': 'boards/osc-octave-1/osc-octave-1',
    'O3': 'boards/osc-octave-3/osc-octave-3', 'O5': 'boards/osc-octave-5/osc-octave-5'}
PRODUCERS = {
    'K': {'kicad_dru': 'scripts/pcbgen/neckdown_areas.py (design/partition/neckdown-areas.json): neck-down rule areas',
          'kicad_pro_net_classes': 'scripts/pcbgen/route.py project_settings() from design/boards/osc-core.json routing'},
    'JL': {'kicad_dru': 'scripts/pcbgen/neckdown_areas.py (design/partition/neckdown-areas.json)',
           'kicad_pro_net_classes': 'scripts/pcbgen/route.py project_settings() from design/boards/osc-jack-left.json'},
    'JR': {'kicad_dru': 'scripts/pcbgen/neckdown_areas.py (design/partition/neckdown-areas.json)',
           'kicad_pro_net_classes': 'scripts/pcbgen/route.py project_settings() from design/boards/osc-jack-right.json'},
    'P': {'kicad_dru': 'scripts/pcbgen/generate_control_ground_feasibility.py writes design/partition/control-ground-'
                       'feasibility/osc-control.kicad_dru (byte-equal to design/partition/control-layout/osc-control.kicad_dru),'
                       ' carried into the routed draft by check_control_layout.py / control_copper_draft.py',
          'kicad_pro_net_classes': 'scripts/pcbgen/control_project_source.py from design/partition/control-layout/'
                                   'osc-control.json, carried by control_copper_draft.py into the routed draft'},
    'EL': {'kicad_dru': 'none: the copy has no .kicad_dru (not generated next to the board)',
           'kicad_pro_net_classes': 'scripts/pcbgen/route.py project_settings() from design/boards/osc-stage-optical.json'},
    **{k: {'kicad_dru': 'none: the copy has no .kicad_dru (not generated next to the board)',
           'kicad_pro_net_classes': f'scripts/pcbgen/route.py project_settings() from design/boards/osc-octave-{k[1]}.json; '
                                    'verified by scripts/pcbgen/octave_project.py'} for k in ('O1', 'O3', 'O5')}}
TRACKED_MATCH = {'P': {'kicad_dru': 'design/partition/control-layout/osc-control.kicad_dru'}}


def stage0():
    rows = {}
    for key, kid in KEYS.items():
        r = {'producer': PRODUCERS[key], 'source_of_copy': SOURCES[key]}
        for ext in ('kicad_pro', 'kicad_dru'):
            c = board_dir(key) / f'{kid}.{ext}'
            t = ROOT / 'boards' / kid / f'{kid}.{ext}'
            src = ROOT / f'{SOURCES[key]}.{ext}'
            other = TRACKED_MATCH.get(key, {}).get(ext)
            r[ext] = {'copy_sha256': sha(c) if c.exists() else None,
                      'tracked_boards_file': str(t.relative_to(ROOT)) if t.exists() else None,
                      'equal_to_tracked_boards_file': (sha(c) == sha(t)) if c.exists() and t.exists() else None,
                      'equal_to_source_of_copy': (sha(c) == sha(src)) if c.exists() and src.exists() else None}
            if other:
                r[ext]['equal_to_tracked'] = {other: sha(c) == sha(ROOT / other)}
        clr, _, minc = classes_of(key)
        r['rules.min_clearance'] = minc
        r['class_clearance_mm'] = clr
        rows[key] = r
    probe = []
    pd = ROOT / '.circuit-cache/fh12-land/probe-rule'
    for d in sorted(pd.glob('c*')):
        rep = json.loads((d / 'drc.json').read_text())
        probe.append({'condition': (d / 'condition.txt').read_text().strip() or '(no rule file)',
                      'types': dict(sorted(Counter(v['type'] for v in rep['violations']).items())),
                      'same_footprint_clearance_items': sum(
                          1 for v in rep['violations'] if v['type'] == 'clearance' and len(v['items']) == 2
                          and all(' of J702001 ' in i['description'] for i in v['items']))})
    return {'rule_files': rows, 'fabricator_record': {
        **RECORD, 'stack': {'K, JL, JR': '6 layers, 2 oz on all copper (design/boards/*.json stackup)',
                            'P': '4 layers, 2 oz', 'O1, O3, O5, EL': '2 layers, 1 oz'},
        'figures': {
            'min_track_width_and_spacing_2oz_multilayer_mm': 0.15, 'min_track_width_and_spacing_1oz_multilayer_mm': 0.09,
            'min_track_width_and_spacing_1oz_1_2_layer_mm': 0.10, 'smd_pad_to_pad_clearance_different_nets_mm': 0.15,
            'pad_to_track_clearance_1oz_mm': 0.10, 'soldermask_bridge_min_pad_spacing_2oz_mm': 0.20,
            'soldermask_bridge_min_pad_spacing_1oz_green_mm': 0.10, 'soldermask_bridge_min_pad_spacing_1oz_black_white_mm': 0.13,
            'soldermask_expansion': '1:1 (pad size to opening)'},
        'conditions': 'finished outer copper; multilayer outer copper 1 oz or 2 oz; inner 0.5 oz by default; the page '
                      'states no conditions beyond copper weight and layer count for the spacing rows',
        'standing': 'a rigid multilayer capability page retained in circuit-dev-resources (captured for the zudo-led-'
                    'block A7 factory-capability review, a listing observation, not a quote); the brief review found only '
                    'the flex page. Whether it counts as the retained record is for the design authority'},
        'rule_expression_probe': {
            'board': 'scratch copies of the O1 stage 3 copy (one FH12, J702001), .circuit-cache/fh12-land/probe-rule/',
            'note': 'the scratch copies also report 2 lib_footprint_issues (their ${KIPRJMOD}-relative library path does '
                    'not resolve at that depth); every other type equals the stage 3 report of O1',
            'probes': probe}}


def main(lands_dir, out_b, out_r):
    stops = []
    # inputs against the durable copy
    rows = [ln.split(None, 1) for ln in (DURABLE / 'boards.sha256').read_text().splitlines() if ln.strip()]
    bad = [p for h, p in rows if sha(ROOT / '.circuit-cache' / p) != h]
    drc_bad = [f.name for f in sorted((DURABLE / 'run').glob('drc-*.json')) if sha(f) != sha(DRC / f.name)]
    if len(rows) != 175 or bad:
        stops.append(f'a stage 3 copy differs from boards.sha256: {bad[:3]}')
    if drc_bad:
        stops.append(f'a stage 3 DRC report differs from the durable copy: {drc_bad}')
    vg = json.loads(VGATE.read_text())['links']
    owner = {**{l['front_ref']: l['id'] for l in vg}, **{l['K_ref']: l['id'] for l in vg}}
    boards = {}
    for key in KEYS:
        clr, pat, minc = classes_of(key)
        lands = json.loads((Path(lands_dir) / f'lands-{key}.json').read_text())
        drc = json.loads((DRC / f'drc-{key}.json').read_text())
        base = json.loads((DRC / f'drc-base-{key}.json').read_text())
        base_keys = Counter(key_of(v) for v in base['violations'])
        base_uuids = Counter((v['type'], tuple(sorted(i.get('uuid') or '' for i in v['items']))) for v in base['violations'])
        base_pcb = (board_dir(key, True) / f'{KEYS[key]}.kicad_pcb').read_text()
        land_class = {(ref, n): p['netclass'] for ref, fp in lands['fh12'].items() for n, p in fp['pads'].items()}
        types = Counter(v['type'] for v in drc['violations'])
        btypes = Counter(v['type'] for v in base['violations'])
        own, gaps = own_pairs(key, lands, clr)
        if gaps and min(gaps) < LAND_GAP - EPS:
            stops.append(f'{key}: the oracle measures a land gap of {min(gaps)} mm, under {LAND_GAP} mm')
        items = defaultdict(list)
        for v in drc['violations']:
            if v['type'] not in ('clearance', 'shorting_items', 'items_not_allowed'):
                continue
            its = [item_of(i) for i in v['items']]
            for x in its:
                if x['what'] == 'pad':
                    x['class'] = net_class(x['net'], pat, land_class.get((x['ref'], x['pad'])))
                elif 'net' in x:
                    x['class'] = net_class(x['net'], pat)
                if x['what'] in ('track', 'via', 'zone'):
                    x['old_copper'] = bool(x['uuid']) and x['uuid'] in base_pcb and x['uuid'] in lands['track_via_zone_uuids']
            kind = kind_of(its[0], its[1]) if len(its) == 2 else (
                'FH12 item in a rule area' if any(x['fh12'] for x in its) else 'no FH12 item')
            m = MEASURE.search(v['description'])
            row = {'kind': kind, 'description': v['description'],
                   'items': [{k: x[k] for k in ('what', 'ref', 'pad', 'net', 'class', 'name', 'old_copper') if k in x}
                             for x in its],
                   'new': base_keys[key_of(v)] == 0,
                   'same_items_in_unmodified': base_uuids[(v['type'], tuple(sorted(i.get('uuid') or '' for i in v['items'])))] > 0}
            if m:
                row.update({'constraint': m[1], 'required_mm': float(m[2]), 'actual_mm': float(m[3])})
            if v['type'] == 'items_not_allowed':
                ra = re.search(r"\((?:keepout area|rule area|rule) '(.*?)'\)", v['description'])
                ref = next((x['ref'] for x in its if 'ref' in x), None)
                row.update({'rule_area': ra[1] if ra else None, 'owner_part': ref, 'owner_link': owner.get(ref)})
            if any(x.get('old_copper') for x in its) and any(x['fh12'] for x in its):
                row['void_old_copper'] = 'FH12 pad against void old copper (track, via or zone of the unmodified board)'
            items[v['type']].append(row)
        listed_same = [r for r in items['clearance'] if r['kind'] == 'two pads of one FH12']
        own_keys = sorted((p['ref'], *sorted(p['pads'])) for p in own)
        listed_keys = sorted((r['items'][0]['ref'], *sorted([r['items'][0]['pad'], r['items'][1]['pad']]))
                             for r in listed_same)
        capped = types['clearance'] >= CAP
        per_class = Counter('/'.join(p['classes']) for p in own)
        b = {
            'board': KEYS[key], 'class_clearance_mm': clr, 'project_min_clearance': minc,
            'fh12_parts': len(lands['fh12']),
            'land_gap_mm': {'min': min(gaps) if gaps else None, 'max': max(gaps) if gaps else None},
            'drc_types': dict(sorted(types.items())), 'drc_types_unmodified': dict(sorted(btypes.items())),
            'clearance_capped': capped,
            'same_footprint_pairs_own_count': len(own), 'same_footprint_pairs_by_class_pair': dict(sorted(per_class.items())),
            'same_footprint_pairs_listed': len(listed_same),
            'own_count_equals_listed': None if capped else own_keys == listed_keys,
            'listed_same_footprint_pairs_all_in_own_count': set(map(tuple, listed_keys)) <= set(map(tuple, own_keys)),
            'kinds': {t: dict(sorted(Counter(r['kind'] for r in rs).items())) for t, rs in sorted(items.items())},
            'new_items': {t: sum(r['new'] for r in rs) for t, rs in sorted(items.items())},
            'void_old_copper_items': {t: sum('void_old_copper' in r for r in rs) for t, rs in sorted(items.items())},
            'escape': escapes(lands, clr),
            'mask': {'board_mask_expansion_mm': lands['solder_mask_expansion_mm'],
                     'board_min_web_mm': lands['solder_mask_min_web_mm'],
                     'pad_mask_expansion_mm': sorted({p['mask_expansion'] for fp in lands['fh12'].values()
                                                      for p in fp['pads'].values()}),
                     'web_between_lands_mm': round(LAND_GAP - 2 * max([p['mask_expansion'] for fp in lands['fh12'].values()
                                                                        for p in fp['pads'].values()] or [0]), 4)
                     if lands['fh12'] else None},
            'items': dict(sorted(items.items())), 'same_footprint_pairs': own}
        if not capped and own_keys != listed_keys:
            stops.append(f'{key}: own count of same-footprint pairs {len(own)} differs from the listed {len(listed_same)}')
        if key in ('JL', 'JR'):
            for t in ('clearance', 'items_not_allowed'):
                for r in items[t]:
                    if r['new'] and not any(x.get('what') in ('pad', 'footprint') and x.get('ref', '').startswith('J7')
                                            for x in r['items']) and 'void_old_copper' not in r:
                        stops.append(f'{key}: new {t} item without an FH12 pad or void copper: {r["description"]}')
        boards[key] = b
    summary = {k: {x: b[x] for x in ('class_clearance_mm', 'project_min_clearance', 'fh12_parts', 'land_gap_mm', 'drc_types',
                                     'drc_types_unmodified', 'clearance_capped', 'same_footprint_pairs_own_count',
                                     'same_footprint_pairs_by_class_pair', 'same_footprint_pairs_listed',
                                     'own_count_equals_listed', 'listed_same_footprint_pairs_all_in_own_count', 'kinds',
                                     'new_items', 'void_old_copper_items', 'escape', 'mask')}
               for k, b in boards.items()}
    status = ('DS-287 FH12 land clearance, stages 0 and 1 (brief Revision 2, DS-289): inventory and DRC breakdown, read '
              'only, on unvalidated drafts; no rule written; Limits ASSUMED; nothing adopted; #318 HOLD')
    Path(out_b).write_text(json.dumps({'status': status, 'boards': boards}, indent=1) + '\n')
    result = {'status': status, 'stop': stops or None, 'inputs': {
        'boards_sha256_entries': len(rows), 'copies_differing': bad, 'drc_reports_differing_from_durable': drc_bad,
        'drc_reports_sha256': {f.name: sha(f) for f in sorted(DRC.glob('drc-*.json'))}},
        'stage0': stage0(),
        'stage2': 'NOT RUN: waits for the design authority reading of this stage 0 and 1 report (brief Revision 2)',
        'summary': summary}
    Path(out_r).write_text(json.dumps(result, indent=1) + '\n')
    for k, s in summary.items():
        print(k, s['drc_types'].get('clearance'), 'own', s['same_footprint_pairs_own_count'], 'listed',
              s['same_footprint_pairs_listed'], s['own_count_equals_listed'], s['kinds'].get('clearance'))
    print('STOP: ' + '; '.join(stops) if stops else 'no STOP')
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
