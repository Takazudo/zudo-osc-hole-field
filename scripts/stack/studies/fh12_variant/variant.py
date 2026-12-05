"""FH12 source task, stage 2 (DS-285, brief Revision 3): the flat-link variant of the board sources.

The variant is a partition built in memory from design/partition/partition.json, the link net allocation candidate
(scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json), the EL-P joint record
(design/stack/geometry/stack-candidate.json) and the GH disposition below. It is handed to the board generator,
verifier and ERC through their explicit arguments; the tracked boards, reports and partition are never written.

- 62 links, one FH12 part at each end, pin order from pin_order.py; spare, unused and ground positions on AGND (DS-77).
- Pass-throughs: on K the 8 JL-to-P nets; on P the 18 EL nets, between the P links and the joint.
- The EL-to-P joint: six 2x4 placeholder pairs, no footprint, excluded from the board (DS-285 (1)).
- O2 and O4 retired (DS-02, DS-40): SW201 and SW401 and the four K-O2 / K-O4 harnesses; the two OCT_SELECTED ends stay
  open on K, waiting for the SUB toggle source task.
- All 200 GH harnesses leave the variant, each with one disposition.
- DS-304: the FH12 mounting tabs (MP1, MP2) take the mounting net, AGND by default; with `--mount-net none` they stay
  unconnected and the earlier tree is rebuilt byte for byte.

Usage (repository root, host python): variant.py --variant OUT_DIR [--mount-net AGND|none]
The board tree goes to .circuit-cache/fh12v-<board id>/ (ignored, at the depth of boards/<id>/); everything else to
OUT_DIR. Every board is an unvalidated draft; nothing is adopted.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from scripts.schgen import project_boards as pb  # noqa: E402
from scripts.schgen import verify_cross_board as vcb  # noqa: E402
from scripts.schgen import check_board_erc as cbe  # noqa: E402
from scripts.schgen.core import LibrarySymbol  # noqa: E402
import pin_order as po  # noqa: E402

ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
GATE = 'design/stack/geometry/links/link-gate.json'
RUN2E = 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json'
STACK = 'design/stack/geometry/stack-candidate.json'
PARTITION = 'design/partition/partition.json'
BUNDLE = '.claude/skills/component-hirose-fh12-0-5sh/manifest.json'
ERC_BASE = 'design/reports/board-erc.json'
MASTER = '.circuit-cache/partition/master.net'
TREE = ROOT / '.circuit-cache'
PREFIX = 'fh12v-'
LIB_DIR = 'fh12v-lib'
RETIRED_BOARDS = ('O2', 'O4')
RAILS = {'AGND', '+12V', '-12V', '+5V'}
JOINT_VALUE = 'joint placeholder; parts per DS-14 and DS-28; no footprint'
JOINT_SYMBOL = 'fh12-variant:JointPlaceholder_2x4'
WAITING_SUB = 'waiting for the SUB toggle source task'
MOUNT_PADS = ('MP1', 'MP2')
MOUNT_NET = 'AGND'   # DS-304: the variant parameter; None leaves the mounting tabs unconnected (the earlier tree)


def mount_net(arg):
    """The --mount-net argument: AGND or none."""
    if arg not in ('AGND', 'none'):
        raise SystemExit(f'--mount-net must be AGND or none, not {arg!r}')
    return None if arg == 'none' else arg


def fh12_pins(pm):
    """Pin map and mechanical pads of one FH12 end: with a mounting net the tabs join the pin map on that net."""
    pins = dict(sorted(pm.items(), key=lambda kv: int(kv[0])))
    if MOUNT_NET is None:
        return {'pin_map': pins, 'mechanical_pads': list(MOUNT_PADS)}
    return {'pin_map': {**pins, **{m: MOUNT_NET for m in MOUNT_PADS}}, 'mechanical_pads': [], 'mounting_net': MOUNT_NET}


class Stop(Exception):
    """A STOP of the brief: recorded and reported, never worked around."""


def read(rel):
    return json.loads((ROOT / rel).read_text())


def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def joint_symbol():
    pins = '\n'.join(f'      (pin passive line (at -7.62 {8.89 - 2.54 * i:g} 0) (length 2.54) '
                     f'(name "{i + 1}" (effects (font (size 1 1)))) (number "{i + 1}" (effects (font (size 1 1)))))'
                     for i in range(8))
    body = ('(symbol "JointPlaceholder_2x4"\n    (in_bom no) (on_board no)\n'
            '    (property "Reference" "J" (at 0 -12.7 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Value" "{JOINT_VALUE}" (at 0 -15.24 0) (effects (font (size 1.27 1.27))))\n'
            '    (property "Footprint" "" (at 0 -17.78 0) (effects (font (size 1.27 1.27)) hide))\n'
            '    (property "Datasheet" "" (at 0 -20.32 0) (effects (font (size 1.27 1.27)) hide))\n'
            '    (symbol "JointPlaceholder_2x4_0_1"\n'
            '      (rectangle (start -5.08 11.43) (end 5.08 -11.43) (stroke (width 0.254) (type dash)) (fill (type none)))\n'
            f'{pins}\n    )\n  )')
    lib = f'(kicad_symbol_lib\n  (version 20231120)\n  (generator "fh12_variant")\n  {body}\n)\n'
    from scripts.schgen.core import Pin, parse, tokens, children
    tree, _ = parse(tokens(body))
    units = {0: tuple(Pin(str(children(p, 'number')[0][1]), float(children(p, 'at')[0][1]), float(children(p, 'at')[0][2]),
                          int(float(children(p, 'at')[0][3])), str(p[1]))
                      for u in children(tree, 'symbol') for p in children(u, 'pin'))}
    return lib, LibrarySymbol(JOINT_SYMBOL, body.replace('(symbol "JointPlaceholder_2x4"', f'(symbol "{JOINT_SYMBOL}"', 1), units)


def directions(gate):
    run2e = {x['id']: x for x in read(RUN2E)['links']}
    return {l['id']: (run2e.get(l['id']) or l)['direction'] for l in gate['links'] if l['placed']}


def build():
    part = read(PARTITION)
    alloc = read(ALLOC)
    gate = read(GATE)
    stack = {q['id']: q for q in read(STACK)['candidate']['pairs']}
    fh12 = {int(re.search(r'FH12-(\d+)S', r['mpn'])[1]): r for r in read(BUNDLE)['records']}
    direction = directions(gate)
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
        o = po.link_order(n, direction[x['id']])
        if o['faces'] != {'front': 'B.Cu', 'K': 'B.Cu'} or o['front_entry'] != po.opposite(o['K_entry']):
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
    for h in retired_h:
        b = next(x for x in h['boards'] if x in RETIRED_BOARDS)
        retired_nets[b] += [s['net'] for s in h['signals']]
    retired = {'boards': list(RETIRED_BOARDS), 'basis': 'DS-02, DS-40, DS-285 (3)', 'components': sorted(retired_comp),
               'component_boards': retired_comp, 'harnesses': [h['id'] for h in retired_h],
               'nets': {b: sorted(v) for b, v in sorted(retired_nets.items())},
               'open_ends_on_K': {n: WAITING_SUB for n in ('/O2/OCT_SELECTED', '/O4/OCT_SELECTED')}}
    # GH disposition
    carried = defaultdict(set)
    for x in links:
        for p in x['positions']:
            if p['kind'] == 'signal':
                carried[('EL' if p.get('pass_through') else x['front_board'], p['net'])].add(x['id'])
    jl_p = {pr['net'] for pr in alloc['pass_through_pairs']}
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
            stops += [f'{h["id"]}: {n}' for n in nets if not carried[(other, n)]]
        disposition.append({'harness': h['id'], 'boards': h['boards'], 'signal_nets': nets, 'disposition': d, 'by': by})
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
              'source': {'allocation': ALLOC, 'allocation_sha256': sha(ALLOC), 'link_gate_sha256': sha(GATE)},
              'links': [{**{k: v for k, v in x.items()}, 'front_ref': ref[x['id']][0], 'K_ref': ref[x['id']][1],
                         'pin_order': order[x['id']], 'cable_entry': {'front': direction[x['id']],
                                                                      'K': po.opposite(direction[x['id']])}}
                        for x in links]}
    return variant, disposition, gate_v


def style(c):
    if c['kind'] == 'fh12':
        return {'symbol': c['symbol'], 'footprint': c['footprint'], 'value': c['mpn'], 'in_bom': True, 'on_board': True,
                'attributes': {'MPN': c['mpn'], 'Manufacturer': 'Hirose', 'LCSC': c['lcsc'], 'BoardSide': c['side'],
                               'LinkId': c['link_id'], 'LinkEnd': c['link_end'], 'CableEntry': c['cable_entry'],
                               'Cable': c['cable'], 'PinOrder': po.STATUS}}
    return {'symbol': JOINT_SYMBOL, 'footprint': '', 'value': JOINT_VALUE, 'in_bom': False, 'on_board': False,
            'attributes': {'JointSite': c['site'], 'BoardSide': c['side'], 'Role': JOINT_VALUE}}


def board_dir(board_id):
    return f'{PREFIX}{board_id}'


def generate(variant, out):
    lib_text, sym = joint_symbol()
    (TREE / LIB_DIR).mkdir(parents=True, exist_ok=True)
    (TREE / LIB_DIR / 'fh12-variant.kicad_sym').write_text(lib_text)
    libline = (f'  (lib (name "fh12-variant") (type "KiCad") (uri "${{KIPRJMOD}}/../{LIB_DIR}/fh12-variant.kicad_sym") '
               '(options "") (descr "FH12 variant joint placeholders; candidate tree only"))\n')
    for b in variant['boards']:
        d = TREE / board_dir(b['id'])
        if d.exists():
            shutil.rmtree(d)
    pb.main(variant, retired_refs=frozenset(variant['retired']['components']), output_root=TREE,
            board_dir=board_dir, connector_style=style,
            interface_symbols=tuple(f'Hirose_FH12-{n}S-0.5SH' for n in (8, 14, 26, 40)) + ('TestPoint',),
            extra_symbols={JOINT_SYMBOL: sym}, extra_sym_libs=(libline,), write_shared=False,
            token_report=out / 'board-net-tokens.json')


def export(variant, out):
    """Board netlists, plus a joint view of EL and P: KiCad leaves symbols excluded from the board out of the netlist,
    so a copy of those two boards with the placeholders' on_board flag set is exported for the verifier only."""
    nd, jd = out / 'netlists', out / 'joint-view'
    for d in (nd, jd):
        if d.exists():
            shutil.rmtree(d)
    boards = {b['id']: vcb.export_netlist(b['id'], out_dir=nd, board_dir=TREE / board_dir(b['id'])).read_text()
              for b in variant['boards']}
    view = dict(boards)
    holders = {c['board'] for c in variant['connectors'] if c['kind'] == 'joint'}
    for b in variant['boards']:
        if b['board_key'] not in holders:
            continue
        src, dst = TREE / board_dir(b['id']), jd / 'tree' / board_dir(b['id'])
        shutil.copytree(src, dst)
        for f in (dst / 'sheets').glob('*.kicad_sch'):
            t = f.read_text()
            t2 = re.sub(r'(\(symbol \(lib_id "' + re.escape(JOINT_SYMBOL) + r'"\)[^\n]*\n\s*\(exclude_from_sim no\) \(in_bom no\) )'
                        r'\(on_board no\)', r'\1(on_board yes)', t)
            if t2 != t:
                f.write_text(t2)
        view[b['id']] = vcb.export_netlist(b['id'], out_dir=jd / 'netlists', board_dir=dst).read_text()
    return boards, view


def excluded_check(variant, boards, view):
    """The board netlists equal the joint view less the placeholders: the joint is excluded from every board."""
    from scripts.schgen.verify_netlist import exported_pin_nets
    refs = {c['pcb_reference'] for c in variant['connectors'] if c['kind'] == 'joint'}
    out = {}
    for bid in boards:
        a, v = exported_pin_nets(boards[bid]), exported_pin_nets(view[bid])
        on_board = sorted({r for r, _ in a} & refs)
        rest = {k: n for k, n in v.items() if k[0] not in refs}
        if on_board or a != rest:
            raise Stop(f'{bid}: joint placeholders are not excluded from the board netlist cleanly')
        out[bid] = len({r for r, _ in v} & refs)
    return out


def allocation_check(variant, netlists, canon):
    from scripts.schgen.verify_netlist import exported_pin_nets
    pins = {}
    for data in netlists.values():
        pins.update(exported_pin_nets(data))
    bad, two = [], []
    alloc = {x['id']: x for x in read(ALLOC)['links']}
    for lk in variant['links']:
        for p in alloc[lk['id']]['positions']:
            want = p['net'] if p['kind'] == 'signal' else 'AGND'
            f = pins.get((lk['front_ref'], str(p['pos'])))
            k = pins.get((lk['K_ref'], lk['pin_order'][str(p['pos'])]))
            got = {canon.get(f, f), canon.get(k, k)}
            if got != {want}:
                bad.append(f'{lk["id"]}.{p["pos"]}: allocation {want}, netlist {sorted(map(str, got))}')
            if p['kind'] == 'signal' and p.get('net', '').count(',') or (p['kind'] != 'signal' and p.get('net')):
                two.append(f'{lk["id"]}.{p["pos"]}')
    return {'positions': sum(len(x['positions']) for x in alloc.values()), 'disagreements': bad, 'two_nets': two}


def expected_pass_throughs():
    """The pass-through set from the allocation candidate: 8 K nets (JL to P) and 18 P nets (EL to K)."""
    alloc = read(ALLOC)
    return {('K', pr['net']) for pr in alloc['pass_through_pairs']} | {('P', e['net']) for e in alloc['el_pass_through_via_P']}


def erc(variant, out):
    base = {r['board_id']: r for r in read(ERC_BASE)['boards']}
    ident = lambda w: json.dumps({k: w[k] for k in ('type', 'description', 'items')}, sort_keys=True)  # noqa: E731
    iface = re.compile(r'^Symbol (J9\d{5}|J7\d{5}|J6\d{4}) Pin .*$')

    def norm(w):
        return json.dumps({'type': w['type'], 'description': w['description'],
                           'items': sorted('Symbol <interface pin>' if iface.match(i) else i for i in w['items'])},
                          sort_keys=True)
    rows = []
    for b in variant['boards']:
        r = cbe.inspect(b, directory=TREE / board_dir(b['id']), cache_dir=out / 'erc')
        now, was = Counter(map(ident, r['warnings'])), Counter(map(ident, base[b['id']]['warnings']))
        rows.append({'board_id': b['id'], 'errors': len(r['errors']), 'error_items': r['errors'],
                     'warnings': r['warning_count'], 'baseline_warnings': base[b['id']]['warning_count'],
                     'warning_types': r['warning_types'], 'baseline_warning_types': base[b['id']]['warning_types'],
                     'new_warnings': [json.loads(k) for k in sorted((now - was).elements())],
                     'gone_warnings': [json.loads(k) for k in sorted((was - now).elements())]})
        # the same warning with a GH header pin replaced by an FH12 or placeholder pin is a relabel, not a new one
        nn, nw = Counter(map(norm, r['warnings'])), Counter(map(norm, base[b['id']]['warnings']))
        rows[-1].update({'new_after_interface_relabel': [json.loads(k) for k in sorted((nn - nw).elements())],
                         'gone_after_interface_relabel': [json.loads(k) for k in sorted((nw - nn).elements())]})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', required=True, help='output directory (ignored); the switch is this explicit argument')
    ap.add_argument('--mount-net', default='AGND', help='FH12 mounting tabs: AGND (default) or none (earlier tree)')
    a = ap.parse_args()
    global MOUNT_NET
    MOUNT_NET = mount_net(a.mount_net)
    out = Path(a.variant).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixed = {k: sha(k) for k in (GATE, PARTITION, STACK, ALLOC, RUN2E, ERC_BASE, 'design/grid/placements.lock.json')}
    result = {'decision': 'DS-285 FH12 source task stage 2', 'status': 'candidate; unvalidated draft; limits ASSUMED; '
              'nothing adopted; #318 HOLD', 'fixed_inputs_sha256': fixed}
    try:
        variant, disposition, gate_v = build()
        (out / 'variant-partition.json').write_text(json.dumps(variant, indent=1) + '\n')
        (out / 'gh-disposition.json').write_text(json.dumps(disposition, indent=1) + '\n')
        (out / 'link-gate-variant.json').write_text(json.dumps(gate_v, indent=1) + '\n')
        generate(variant, out)
        boards, netlists = export(variant, out)
        result['placeholders_in_joint_view_only'] = excluded_check(variant, boards, netlists)
        master = (ROOT / MASTER).read_text()
        try:
            result['verifier'] = vcb.verify_variant(variant, netlists, master,
                                                    expected_pass_throughs=expected_pass_throughs())
        except ValueError as e:
            raise Stop(f'variant cross-board check against the master netlist fails: {e}')
        canon = json.loads((out / 'board-net-tokens.json').read_text())
        result['allocation'] = allocation_check(variant, netlists, canon)
        if result['allocation']['disagreements'] or result['allocation']['two_nets']:
            raise Stop('a net in the allocation disagrees with the regenerated variant netlist')
        result['erc'] = erc(variant, out)
        errs = [f"{r['board_id']}: {r['errors']}" for r in result['erc'] if r['errors']]
        if errs:
            raise Stop('ERC errors on the variant: ' + ', '.join(errs))
        result['counts'] = {'boards': [b['board_key'] for b in variant['boards']], 'links': len(variant['links']),
                            'fh12_parts': sum(c['kind'] == 'fh12' for c in variant['connectors']),
                            'joint_sites': len(variant['joint']),
                            'joint_placeholders': sum(c['kind'] == 'joint' for c in variant['connectors']),
                            'gh_harnesses': len(variant['harnesses']), 'gh_disposition': dict(Counter(d['disposition'] for d in disposition)),
                            'gh_harnesses_listed': len(disposition)}
        result['stop'] = None
    except Stop as e:
        result['stop'] = str(e)
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n')
    print('STOP: ' + result['stop'] if result['stop'] else 'no STOP')
    return 1 if result['stop'] else 0


if __name__ == '__main__':
    sys.exit(main())
