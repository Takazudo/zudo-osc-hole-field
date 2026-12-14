"""FA stage 1b step 4 (DS-350): the FH12 flat-link family as a transform of design/partition/partition.json.

Tracked port of scripts/stack/studies/fh12_variant/variant.py build() and pin_order.py (DS-285). It reads only
tracked inputs: the allocation and site records copied in FA stage 1a (design/stack/geometry/links/fh12-*.json,
listed with hashes in fh12-inputs.json), link-gate.json, stack-candidate.json, partition.json and the FH12 owner
bundle. Not yet consumed by a generator.

Pin order rule (DERIVED on UNSOURCED figures, ASSUMED cable path): both connectors sit on a rear face (front board
B.Cu, K B.Cu; DS-61); the K connector is the front connector turned 180 degrees on the same face, so front contact
p meets K contact n + 1 - p. The allocation position number is the front contact number.
"""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOC = 'design/stack/geometry/links/fh12-allocation-candidate.json'
ALLOC_SUB = 'design/stack/geometry/links/fh12-allocation-candidate-sub.json'
# Addendum 11 T2 (DS-387 (2)): the S3 state, written by scripts/stack/geometry/link_net_allocation.py --fh12-s3
ALLOC_S3 = 'design/stack/geometry/links/fh12-allocation-candidate-s3.json'
GATE = 'design/stack/geometry/links/link-gate.json'
RUN2E = 'design/stack/geometry/links/fh12-site-run2e.json'
STACK = 'design/stack/geometry/stack-candidate.json'
PARTITION = 'design/partition/partition.json'
BUNDLE = '.claude/skills/component-hirose-fh12-0-5sh/manifest.json'
RETIRED_BOARDS = ('O2', 'O4')
RAILS = {'AGND', '+12V', '-12V', '+5V'}
JOINT_VALUE = 'joint placeholder; parts per DS-14 and DS-28; no footprint'
WAITING_SUB = 'waiting for the SUB toggle source task'
MOUNT_PADS = ('MP1', 'MP2')
MOUNT_NET = 'AGND'   # DS-304: the FH12 mounting tabs take AGND
JOINT_RECORD = 'design/connectors/samtec-el-joint.json'
RECORD = JOINT_RECORD
LIB = 'zudo-osc-hole-field'
TABLE_STATUS = 'DERIVED from SOURCED prints with an ASSUMED mating orientation, until the coupon'
FH12_SYMBOLS = tuple(f'Hirose_FH12-{n}S-0.5SH' for n in (8, 14, 26, 40))


class Stop(ValueError):
    """A STOP of the brief: reported, never worked around."""


def fh12_pins(pm):
    """Pin map and mechanical pads of one FH12 end: the mounting tabs join the pin map on AGND (DS-304)."""
    pins = dict(sorted(pm.items(), key=lambda kv: int(kv[0])))
    return {'pin_map': {**pins, **{m: MOUNT_NET for m in MOUNT_PADS}}, 'mechanical_pads': [], 'mounting_net': MOUNT_NET}


SIDE = {'front': 'B.Cu', 'K': 'B.Cu'}
STATUS = 'DERIVED on UNSOURCED figures (FH12 catalogue and LX drawing, LCSC-hosted copies); cable path ASSUMED (DS-61)'


def opposite(direction):
    return ('-' if direction[0] == '+' else '+') + direction[1]


def k_contact(front_contact, circuits):
    return circuits + 1 - front_contact


def link_order(circuits, direction):
    """Front contact -> K contact, with the end records the variant attaches to each connector."""
    return {'front_entry': direction, 'K_entry': opposite(direction), 'faces': dict(SIDE), 'status': STATUS,
            'pin_order': {str(p): str(k_contact(p, circuits)) for p in range(1, circuits + 1)}}


def read(rel, root=ROOT):
    return json.loads((root / rel).read_text())


def sha(rel, root=ROOT):
    return hashlib.sha256((root / rel).read_bytes()).hexdigest()


INPUTS = (GATE, RUN2E, STACK, PARTITION, BUNDLE, JOINT_RECORD, 'scripts/partition/flat_links.py')


def inputs(alloc_path=ALLOC):
    """Every tracked file build_with_joint() reads, for freshness records."""
    return (alloc_path, *INPUTS)


def directions(gate, root=ROOT):
    run2e = {x['id']: x for x in read(RUN2E, root)['links']}
    return {l['id']: (run2e.get(l['id']) or l)['direction'] for l in gate['links'] if l['placed']}


def build(alloc_path=ALLOC, root=ROOT):
    part = read(PARTITION, root)
    alloc = read(alloc_path, root)
    gate = read(GATE, root)
    stack = {q['id']: q for q in read(STACK, root)['candidate']['pairs']}
    fh12 = {int(re.search(r'FH12-(\d+)S', r['mpn'])[1]): r for r in read(BUNDLE, root)['records']}
    direction = directions(gate, root)
    placed = {l['id']: l for l in gate['links'] if l['placed']}
    links = sorted(alloc['links'], key=lambda x: x['id'])
    if len(links) != 62 or {x['id'] for x in links} != set(placed):
        raise Stop('the allocation candidate does not hold the 62 placed links')
    conn, link_rec = [], []
    ref = {}
    for i, x in enumerate(links, 1):
        n = x['circuits']
        if x['size'] != placed[x['id']]['size'] or n not in fh12 or len(x['positions']) != n:
            raise Stop(f'{x["id"]}: size or circuit count differs from link-gate or the bundle')
        o = link_order(n, direction[x['id']])
        if o['faces'] != {'front': 'B.Cu', 'K': 'B.Cu'} or o['front_entry'] != opposite(o['K_entry']):
            raise Stop(f'{x["id"]}: connector orientations cannot take a same-side cable on the ruled path')
        rec = fh12[n]
        front_map, k_map = {}, {}
        for p in x['positions']:
            if p.get('kind') == 'signal' and ('net' not in p or not p['net']):
                raise Stop(f'{x["id"]}.{p["pos"]}: signal position without a net')
            net = p['net'] if p['kind'] == 'signal' else 'AGND'
            front_map[str(p['pos'])] = net
            k_map[o['pin_order'][str(p['pos'])]] = net
        fr, kr = f'J7{i:03d}01', f'J7{i:03d}02'
        ref[x['id']] = (fr, kr)
        for end, board, r, pm, entry in (('front', x['front_board'], fr, front_map, o['front_entry']),
                                          ('K', 'K', kr, k_map, o['K_entry'])):
            conn.append({'id': f'{x["id"]}:{end}', 'kind': 'fh12', 'board': board, 'pcb_reference': r, 'contacts': n,
                         **fh12_pins(pm),
                         'mpn': rec['mpn'], 'lcsc': rec['lcsc'],
                         'symbol': f'zudo-osc-hole-field:Hirose_FH12-{n}S-0.5SH',
                         'footprint': f'zudo-osc-hole-field:{rec["package"]}', 'side': 'B.Cu', 'cable_entry': entry,
                         'link_id': x['id'], 'link_end': end, 'cable': x['cable']})
        link_rec.append({'id': x['id'], 'joint': x['joint'], 'front_board': x['front_board'], 'circuits': n,
                         'front_ref': fr, 'K_ref': kr, **o})
    # EL-to-P joint
    pt_el = defaultdict(set)
    for e in alloc.get('el_pass_through_via_P', []):
        pt_el[re.match(r'/(E\d)/', e['net'])[1]].add(e['net'])
    joint = []
    for i in range(1, 7):
        sid = f'EL-P-E{i}'
        q = stack.get(sid)
        if not q or q['positions'] != 8 or q['rows'] != 2 or q['boards'] != ['EL', 'P']:
            raise Stop(f'{sid}: pin map missing from stack-candidate.json')
        signals = {n for n in q['pin_map'] if n not in RAILS}
        if signals != pt_el[f'E{i}']:
            raise Stop(f'{sid}: pin map disagrees with the allocation candidate')
        pm = {str(k + 1): n for k, n in enumerate(q['pin_map'])}
        er, prf = f'J6{i:02d}01', f'J6{i:02d}02'
        for board, r in (('EL', er), ('P', prf)):
            conn.append({'id': f'{sid}:{board}', 'kind': 'joint', 'board': board, 'pcb_reference': r, 'contacts': 8,
                         'pin_map': pm, 'mechanical_pads': [], 'value': JOINT_VALUE, 'site': sid,
                         'side': q['sites']['front' if board == 'EL' else 'back']['side']})
        joint.append({'id': sid, 'EL_ref': er, 'P_ref': prf, 'contacts': 8, 'pin_map': pm,
                      'source_harness': q['source_harness']})
    # pass-throughs
    order = {r['id']: r['pin_order'] for r in link_rec}
    pts = []
    for pr in alloc['pass_through_pairs']:
        pts.append({'class': 'K pass-through (JL to P)', 'board': 'K', 'net': pr['net'],
                    'pins': sorted([[ref[pr['JL_link']][1], order[pr['JL_link']][str(pr['JL_position'])]],
                                    [ref[pr['P_link']][1], order[pr['P_link']][str(pr['P_position'])]]])})
    jpin = {(j['P_ref'], n): p for j in joint for p, n in j['pin_map'].items() if n not in RAILS}
    p_ref = {n: r for (r, n) in jpin}
    for e in alloc.get('el_pass_through_via_P', []):
        pts.append({'class': 'P pass-through (EL to K)', 'board': 'P', 'net': e['net'],
                    'pins': sorted([[ref[e['link']][0], str(e['pos'])], [p_ref[e['net']], jpin[(p_ref[e['net']], e['net'])]]])})
    # retired
    comps = part['assignment']['components']
    retired_comp = {c['ref']: c['board'] for c in comps if c['board'] in RETIRED_BOARDS}
    retired_h = [h for h in part['harnesses'] if set(h['boards']) & set(RETIRED_BOARDS)]
    retired_nets = defaultdict(list)
    # A retired board that holds no package keeps no net (under SUB, DS-354, O2 and O4 hold none: the toggle is on P).
    held = set(retired_comp.values())
    for h in retired_h:
        b = next(x for x in h['boards'] if x in RETIRED_BOARDS)
        if b in held:
            retired_nets[b] += [s['net'] for s in h['signals']]
    retired = {'boards': list(RETIRED_BOARDS), 'basis': 'DS-02, DS-40, DS-285 (3)', 'components': sorted(retired_comp),
               'component_boards': retired_comp, 'harnesses': [h['id'] for h in retired_h],
               'nets': {b: sorted(v) for b, v in sorted(retired_nets.items())},
               'open_ends_on_K': {n: WAITING_SUB for n in ('/O2/OCT_SELECTED', '/O4/OCT_SELECTED') if n.split('/')[1] in held}}
    # GH disposition
    carried = defaultdict(set)
    for x in links:
        for p in x['positions']:
            if p['kind'] == 'signal':
                carried[('EL' if p.get('pass_through') else x['front_board'], p['net'])].add(x['id'])
    jl_p = {pr['net'] for pr in alloc['pass_through_pairs']}
    # DS-387 (2): a retained GH harness net the allocation freed (it no longer crosses: all its parts are on K after the
    # S3 move) is listed as ending on K, not as a gap
    ended = defaultdict(set)
    for f in alloc.get('s3', {}).get('freed', []):
        ended[next(x['front_board'] for x in links if x['id'] == f['link'])].add(f['net'])
    disposition, stops = [], []
    for h in part['harnesses']:
        nets = [s['net'] for s in h['signals']]
        other = next((b for b in h['boards'] if b != 'K'), None)
        if h in retired_h:
            d, by = 'retired', ['O2 and O4 retired (DS-02, DS-40)']
        elif 'K' not in h['boards']:
            d = 'replaced by the K pass-through links'
            by = sorted({l for n in nets for l in carried[('JL', n)] | carried[('P', n)]})
            stops += [f'{h["id"]}: {n}' for n in nets if n not in jl_p]
        elif other == 'EL':
            site = next(j for j in joint if j['source_harness'] == h['id'])
            d = 'replaced by the P pass-through and the joint'
            by = sorted({l for n in nets for l in carried[('EL', n)]}) + [site['id']]
            hdr = next(c for c in part['connectors'] if c['id'] == h['header_ids'][0])
            rails = Counter(n for n in hdr['pin_map'].values() if n in RAILS)
            have = Counter(n for n in site['pin_map'].values() if n in RAILS)
            if any(have[n] < k for n, k in rails.items()):
                raise Stop(f'{h["id"]}: a rail or AGND contact has no path through the joint')
            stops += [f'{h["id"]}: {n}' for n in nets if not carried[('EL', n)]]
        else:
            d = 'replaced by a named link'
            by = sorted({l for n in nets for l in carried[(other, n)]})
            stops += [f'{h["id"]}: {n}' for n in nets if not carried[(other, n)] and n not in ended[other]]
        row = {'harness': h['id'], 'boards': h['boards'], 'signal_nets': nets, 'disposition': d, 'by': by}
        gone = sorted(n for n in nets if n in ended[other] and not carried[(other, n)])
        if gone:
            row['ends_on_K_after_the_S3_move'] = gone
        disposition.append(row)
    if stops:
        raise Stop('a GH harness carries a signal net that no link or pass-through carries: ' + '; '.join(stops[:6]))
    variant = {'variant': 'FH12 flat links (DS-285)', 'status': 'candidate; unvalidated draft; nothing adopted',
               'boards': [b for b in part['boards'] if b['board_key'] not in RETIRED_BOARDS],
               'assignment': {'components': [c for c in comps if c['ref'] not in retired_comp],
                              'abstract_boundaries': part['assignment']['abstract_boundaries']},
               'connectors': conn, 'harnesses': [], 'load_side_terminals': part['load_side_terminals'],
               'load_side_wires': part['load_side_wires'], 'links': link_rec, 'joint': joint, 'pass_throughs': pts,
               'retired': retired}
    gate_v = {'decision': 'DS-285; the variant gate file (brief item 8); link-gate.json is not rewritten',
              'source': {'allocation': alloc_path, 'allocation_sha256': sha(alloc_path, root), 'link_gate_sha256': sha(GATE, root)},
              'links': [{**{k: v for k, v in x.items()}, 'front_ref': ref[x['id']][0], 'K_ref': ref[x['id']][1],
                         'pin_order': order[x['id']], 'cable_entry': {'front': direction[x['id']],
                                                                      'K': opposite(direction[x['id']])}}
                        for x in links]}
    return variant, disposition, gate_v


def fh12_style(c):
    """Symbol, footprint and fields of one FH12 end. The tracked projection draws no joint placeholder (DS-297)."""
    if c['kind'] != 'fh12':
        raise Stop(f'{c["id"]}: fh12_style takes an FH12 end, not a {c["kind"]} connector')
    return {'symbol': c['symbol'], 'footprint': c['footprint'], 'value': c['mpn'], 'in_bom': True, 'on_board': True,
            'attributes': {'MPN': c['mpn'], 'Manufacturer': 'Hirose', 'LCSC': c['lcsc'], 'BoardSide': c['side'],
                           'LinkId': c['link_id'], 'LinkEnd': c['link_end'], 'CableEntry': c['cable_entry'],
                           'Cable': c['cable'], 'PinOrder': STATUS}}


def parts(root=ROOT):
    rec = {p['role'].split()[0]: p for p in read(RECORD, root)['parts']}
    sock, stk = rec['socket'], rec['stacker']
    line = sock['npth']['centres'][0][1] and abs(sock['npth']['centres'][0][1])
    socket_contacts = {int(p): (x, line if y > 0 else -line) for p, (x, y) in sock['pads'].items()}
    stacker_contacts = {int(p): tuple(v) for p, v in stk['post_centres'].items()}
    return sock, stk, socket_contacts, stacker_contacts


def place(contact, centre, back):
    """Board position of a footprint-local point at rotation 0; a B.Cu footprint is mirrored left-right (KiCad flip)."""
    x, y = contact
    return (round(centre[0] + (-x if back else x), 4), round(centre[1] + y, 4))


def anchor_tables(root=ROOT):
    sock, stk, sc, tc = parts(root)
    tables = {}
    for q in read(STACK, root)['candidate']['pairs']:
        if not q['id'].startswith('EL-P-E'):
            continue
        front, back = q['sites']['front'], q['sites']['back']
        if front['side'] != 'B.Cu' or back['side'] != 'F.Cu' or not front['long_axis_x'] or not back['long_axis_x']:
            raise Stop(f'{q["id"]}: site faces or axis differ from the joint record')
        s_at = {place(v, front['center'], True): p for p, v in sc.items()}
        t_at = {place(v, back['center'], False): p for p, v in tc.items()}
        rows = []
        for n, h in enumerate(q['relief_holes'], 1):
            if h['pin'] != n:
                raise Stop(f'{q["id"]}: relief holes out of order')
            c = (round(h['center'][0], 4), round(h['center'][1], 4))
            if c not in s_at or c not in t_at:
                raise Stop(f'{q["id"]}: hole {n} at {c} has no socket or stacker contact')
            rows.append({'hole': n, 'center': list(c), 'socket_pin': s_at[c], 'stacker_pin': t_at[c], 'net': q['pin_map'][n - 1]})
        if sorted(r['socket_pin'] for r in rows) != list(range(1, 9)) or sorted(r['stacker_pin'] for r in rows) != list(range(1, 9)):
            raise Stop(f'{q["id"]}: the table does not use each pin once')
        tables[q['id']] = {'site': q['id'], 'center': front['center'], 'status': TABLE_STATUS, 'rows': rows,
                           'socket': {'mpn': sock['mpn'], 'board': 'EL', 'side': 'B.Cu',
                                      'rotation': 'KiCad 180 on B.Cu: the left-right flip of the footprint, a mirror in x'},
                           'stacker': {'mpn': stk['mpn'], 'board': 'P', 'side': 'F.Cu', 'rotation': 0}}
    if len(tables) != 6:
        raise Stop(f'{len(tables)} EL-P sites in stack-candidate.json, 6 expected')
    return tables


def build_with_joint(alloc_path=ALLOC, root=ROOT):
    """build() with the six EL-P joint sites as Samtec CLT-104 sockets (EL) and TW-04 stackers (P) (brief C, DS-297)."""
    variant, disposition, gate_v = build(alloc_path, root)
    sock, stk, _, _ = parts(root)
    tables = anchor_tables(root)
    pmap = {}
    for site in variant['joint']:
        t = tables[site['id']]
        el = {str(r['socket_pin']): r['net'] for r in sorted(t['rows'], key=lambda r: r['socket_pin'])}
        p = {str(r['stacker_pin']): r['net'] for r in sorted(t['rows'], key=lambda r: r['stacker_pin'])}
        pmap[site['EL_ref']], pmap[site['P_ref']] = el, p
        site['pin_table'] = [{k: r[k] for k in ('hole', 'socket_pin', 'stacker_pin', 'net')} for r in t['rows']]
        site['pin_map'] = {str(r['hole']): r['net'] for r in t['rows']}
        site['parts'] = {'EL': sock['mpn'], 'P': stk['mpn']}
    for c in variant['connectors']:
        if c['kind'] != 'joint':
            continue
        c['pin_map'] = pmap[c['pcb_reference']]
        rec = sock if c['board'] == 'EL' else stk
        c.update({'value': rec['mpn'], 'mpn': rec['mpn'], 'symbol': f'{LIB}:{rec["symbol"]}', 'footprint': f'{LIB}:{rec["footprint"]}'})
    p_pin = {(c['pcb_reference'], n): pin for c in variant['connectors'] if c['kind'] == 'joint' and c['board'] == 'P'
             for pin, n in c['pin_map'].items() if n not in RAILS}
    p_ref = {n: r for (r, n) in p_pin}
    for pt in variant['pass_throughs']:
        if pt['board'] == 'P':
            link_pin = [x for x in pt['pins'] if not x[0].startswith('J6')]
            pt['pins'] = sorted(link_pin + [[p_ref[pt['net']], p_pin[(p_ref[pt['net']], pt['net'])]]])
    variant['variant'] = 'FH12 flat links (DS-285) with the EL joint parts (brief C, DS-297)'
    return variant, disposition, gate_v, tables


def style(c):
    """Style of a build_with_joint() connector. A joint without its Samtec identity is a build() placeholder, which the
    tracked projection does not draw."""
    if c['kind'] == 'fh12':
        return fh12_style(c)
    if c['kind'] != 'joint' or 'mpn' not in c:
        raise Stop(f'{c["id"]}: style takes build_with_joint() output only; this connector has no joint part identity')
    return {'symbol': c['symbol'], 'footprint': c['footprint'], 'value': c['mpn'], 'in_bom': True, 'on_board': True,
            'attributes': {'MPN': c['mpn'], 'Manufacturer': 'Samtec', 'LCSC': '', 'BoardSide': c['side'],
                           'JointSite': c['site'], 'PinTable': TABLE_STATUS}}


def expected_pass_throughs(alloc_path=ALLOC, root=ROOT):
    """The pass-through set from the allocation: the K nets (JL to P) and the P nets (EL to K)."""
    alloc = read(alloc_path, root)
    return {('K', pr['net']) for pr in alloc['pass_through_pairs']} | {('P', e['net']) for e in alloc['el_pass_through_via_P']}


def joint_identity(c, node):
    """A regenerated joint part carries its Samtec identity and footprint, and is not DNP."""
    fields = dict(node.fields)
    return (node.value == c['mpn'] and fields.get('MPN') == c['mpn'] and fields.get('Manufacturer') == 'Samtec'
            and node.footprint == c['footprint'] and 'dnp' not in fields)


def joint_pairs(tables):
    """Socket pin to stacker pin at each joint hole, per site."""
    return {s: [(r['socket_pin'], r['stacker_pin']) for r in t['rows']] for s, t in tables.items()}


def interface_symbols(root=ROOT):
    """The symbols the flat-link boards draw at their interfaces."""
    sock, stk, _, _ = parts(root)
    return FH12_SYMBOLS + (sock['symbol'], stk['symbol'], 'TestPoint')
