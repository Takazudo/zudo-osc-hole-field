"""EL joint parts task, stage 3 (brief C Revision 4, DS-297): the FH12 variant with the real joint parts.

The FH12 variant (scripts/stack/studies/fh12_variant/variant.py, DS-285) draws the EL-to-P joint with 12 placeholders.
Here the 12 become six Samtec CLT-104-02-L-D-BE-K-TR sockets on EL (J60101..J60601) and six TW-04-02-L-D-170-SM-P-TR
stackers on P (J60102..J60602), with footprints, on the board. Everything else of the variant is built by variant.py
unchanged.

Anchor (brief C stage 3): relief_holes[n].center with pin_map[n-1] in stack-candidate.json; the net at hole n is
pin_map[n-1]. Each part's own pin at a hole comes from its footprint (design/connectors/samtec-el-joint.json: print
numbering) and the mated position: socket on EL B.Cu as the KiCad left-right flip of its footprint (KiCad shows
orientation 180; a pure mirror in x) and stacker on P F.Cu at orientation 0, both at the site centre with the long
axis along x. Status DERIVED from SOURCED prints with an ASSUMED mating orientation, until the coupon.

Usage (repository root): variant_joint.py --variant OUT_DIR [--prefix eljv-] [--mount-net AGND|none]
The board tree goes to .circuit-cache/<prefix><board id>/ (the depth of boards/<id>/); records go to OUT_DIR. The
prefix may not be fh12v- or fh12s3-: the stage 3 tree of the earlier run is never overwritten. Unvalidated draft.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
sys.dont_write_bytecode = True
import variant as fv  # noqa: E402
from scripts.schgen import project_boards as pb  # noqa: E402
from scripts.schgen import verify_cross_board as vcb  # noqa: E402
from scripts.schgen import check_board_erc as cbe  # noqa: E402

TREE = ROOT / '.circuit-cache'
STACK = 'design/stack/geometry/stack-candidate.json'
RECORD = 'design/connectors/samtec-el-joint.json'
SEED_ERC = '.circuit-cache/fh12-variant/seed/erc'
LIB = 'zudo-osc-hole-field'
RAILS = {'+12V', '-12V', '+5V'}
TABLE_STATUS = 'DERIVED from SOURCED prints with an ASSUMED mating orientation, until the coupon'
FORBIDDEN_PREFIXES = ('fh12v-', 'fh12s3-', 'fh12s3r-')


class Stop(Exception):
    pass


def read(rel):
    return json.loads((ROOT / rel).read_text())


def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def parts():
    rec = {p['role'].split()[0]: p for p in read(RECORD)['parts']}
    sock, stk = rec['socket'], rec['stacker']
    line = sock['npth']['centres'][0][1] and abs(sock['npth']['centres'][0][1])
    socket_contacts = {int(p): (x, line if y > 0 else -line) for p, (x, y) in sock['pads'].items()}
    stacker_contacts = {int(p): tuple(v) for p, v in stk['post_centres'].items()}
    return sock, stk, socket_contacts, stacker_contacts


def place(contact, centre, back):
    """Board position of a footprint-local point at rotation 0; a B.Cu footprint is mirrored left-right (KiCad flip)."""
    x, y = contact
    return (round(centre[0] + (-x if back else x), 4), round(centre[1] + y, 4))


def anchor_tables():
    sock, stk, sc, tc = parts()
    tables = {}
    for q in read(STACK)['candidate']['pairs']:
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


def build():
    variant, disposition, gate_v = fv.build()
    sock, stk, _, _ = parts()
    tables = anchor_tables()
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
             for pin, n in c['pin_map'].items() if n not in fv.RAILS}
    p_ref = {n: r for (r, n) in p_pin}
    for pt in variant['pass_throughs']:
        if pt['board'] == 'P':
            link_pin = [x for x in pt['pins'] if not x[0].startswith('J6')]
            pt['pins'] = sorted(link_pin + [[p_ref[pt['net']], p_pin[(p_ref[pt['net']], pt['net'])]]])
    variant['variant'] = 'FH12 flat links (DS-285) with the EL joint parts (brief C, DS-297)'
    return variant, disposition, gate_v, tables


def style(c):
    if c['kind'] == 'fh12':
        return fv.style(c)
    return {'symbol': c['symbol'], 'footprint': c['footprint'], 'value': c['mpn'], 'in_bom': True, 'on_board': True,
            'attributes': {'MPN': c['mpn'], 'Manufacturer': 'Samtec', 'LCSC': '', 'BoardSide': c['side'],
                           'JointSite': c['site'], 'PinTable': TABLE_STATUS}}


def generate(variant, out, prefix):
    for b in variant['boards']:
        d = TREE / f'{prefix}{b["id"]}'
        if d.exists():
            shutil.rmtree(d)
    sock, stk, _, _ = parts()
    pb.main(variant, retired_refs=frozenset(variant['retired']['components']), output_root=TREE,
            board_dir=lambda board_id: f'{prefix}{board_id}', connector_style=style,
            interface_symbols=tuple(f'Hirose_FH12-{n}S-0.5SH' for n in (8, 14, 26, 40)) + (sock['symbol'], stk['symbol'], 'TestPoint'),
            write_shared=False, token_report=out / 'board-net-tokens.json')


def joint_identity(c, node):
    fields = dict(node.fields)
    return (node.value == c['mpn'] and fields.get('MPN') == c['mpn'] and fields.get('Manufacturer') == 'Samtec'
            and node.footprint == c['footprint'] and 'dnp' not in fields)


def contact_counts(variant):
    n = Counter()
    for site in variant['joint']:
        for r in site['pin_table']:
            n['rail' if r['net'] in RAILS else 'AGND' if r['net'] == 'AGND' else 'signal'] += 1
    return dict(n)


def native_warnings(path):
    native = json.loads(path.read_text())
    return [{'type': v['type'], 'description': v['description'], 'items': sorted(i['description'] for i in v.get('items', []))}
            for sheet in native['sheets'] for v in sheet['violations'] if v['severity'] == 'warning']


def erc(variant, out, prefix):
    """ERC on every board; each warning is compared with the seed rebuild of the FH12 stage 2 record (DS-295), with
    interface pins (GH, FH12, joint) relabelled alike."""
    iface = re.compile(r'^Symbol (J9\d{5}|J7\d{5}|J6\d{4}) Pin .*$')

    def norm(w):
        return json.dumps({'type': w['type'], 'description': w['description'],
                           'items': sorted('Symbol <interface pin>' if iface.match(i) else i for i in w['items'])}, sort_keys=True)
    rows = []
    for b in variant['boards']:
        r = cbe.inspect(b, directory=TREE / f'{prefix}{b["id"]}', cache_dir=out / 'erc')
        seed = Counter(map(norm, native_warnings(ROOT / SEED_ERC / f'{b["id"]}.json')))
        now = Counter(map(norm, r['warnings']))
        rows.append({'board_id': b['id'], 'errors': len(r['errors']), 'error_items': r['errors'], 'warnings': r['warning_count'],
                     'warning_types': r['warning_types'], 'seed_warnings': sum(seed.values()),
                     'new_against_seed': [json.loads(k) for k in sorted((now - seed).elements())],
                     'gone_against_seed': [json.loads(k) for k in sorted((seed - now).elements())]})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', required=True, help='records directory (ignored); the switch is this explicit argument')
    ap.add_argument('--prefix', default='eljv-', help='board tree directory prefix under .circuit-cache')
    ap.add_argument('--mount-net', default='AGND', help='FH12 mounting tabs: AGND (default) or none (DS-304)')
    a = ap.parse_args()
    out, prefix = Path(a.variant).resolve(), a.prefix
    fv.MOUNT_NET = fv.mount_net(a.mount_net)
    if prefix.startswith(FORBIDDEN_PREFIXES) or not re.fullmatch(r'[a-z0-9]+-', prefix):
        print(f'STOP: prefix {prefix!r} would overwrite the stage 3 tree of the earlier run'); return 1
    out.mkdir(parents=True, exist_ok=True)
    fixed = {k: sha(k) for k in (fv.GATE, fv.PARTITION, STACK, fv.ALLOC, fv.RUN2E, fv.ERC_BASE, RECORD,
                                 'design/grid/placements.lock.json', 'design/stack/connectors/land-patterns.json')}
    result = {'decision': 'brief C stage 3 (DS-297): the FH12 variant with the EL joint parts',
              'status': 'candidate; unvalidated draft; limits ASSUMED; nothing adopted; #318 HOLD', 'fixed_inputs_sha256': fixed}
    try:
        variant, disposition, gate_v, tables = build()
        (out / 'variant-partition.json').write_text(json.dumps(variant, indent=1) + '\n')
        (out / 'gh-disposition.json').write_text(json.dumps(disposition, indent=1) + '\n')
        (out / 'link-gate-variant.json').write_text(json.dumps(gate_v, indent=1) + '\n')
        (out / 'joint-pin-tables.json').write_text(json.dumps(tables, indent=1) + '\n')
        generate(variant, out, prefix)
        nd = out / 'netlists'
        if nd.exists():
            shutil.rmtree(nd)
        netlists = {b['id']: vcb.export_netlist(b['id'], out_dir=nd, board_dir=TREE / f'{prefix}{b["id"]}').read_text()
                    for b in variant['boards']}
        master = (ROOT / fv.MASTER).read_text()
        pairs = {s: [(r['socket_pin'], r['stacker_pin']) for r in t['rows']] for s, t in tables.items()}
        try:
            result['verifier'] = vcb.verify_variant(variant, netlists, master, expected_pass_throughs=fv.expected_pass_throughs(),
                                                    joint_identity=joint_identity, joint_pairs=pairs)
        except ValueError as e:
            raise Stop(f'variant cross-board check against the master netlist fails: {e}')
        canon = json.loads((out / 'board-net-tokens.json').read_text())
        result['allocation'] = fv.allocation_check(variant, netlists, canon)
        if result['allocation']['disagreements'] or result['allocation']['two_nets']:
            raise Stop('a net in the allocation disagrees with the regenerated variant netlist')
        rows = erc(variant, out, prefix)
        result['erc'] = rows
        new = {r['board_id']: len(r['new_against_seed']) for r in rows if r['new_against_seed']}
        errs = [f"{r['board_id']}: {r['errors']}" for r in rows if r['errors']]
        if errs:
            raise Stop('ERC errors on the variant: ' + ', '.join(errs))
        if new:
            raise Stop(f'ERC warnings that the FH12 stage 2 record does not have: {new}')
        result['contacts'] = contact_counts(variant)
        result['counts'] = {'boards': [b['board_key'] for b in variant['boards']], 'links': len(variant['links']),
                            'fh12_parts': sum(c['kind'] == 'fh12' for c in variant['connectors']),
                            'joint_sites': len(variant['joint']),
                            'joint_parts_with_footprints': sum(c['kind'] == 'joint' and bool(c['footprint']) for c in variant['connectors']),
                            'joint_placeholders': result['verifier'].get('joint_placeholders'),
                            'gh_headers': result['verifier']['gh_headers'], 'gh_harnesses': len(variant['harnesses']),
                            'pass_through_nets': result['verifier']['pass_through_nets'],
                            'retired_components': result['verifier']['retired_components'],
                            'retired_board_net_pairs': result['verifier']['retired_board_net_pairs']}
        result['stop'] = None
    except (Stop, fv.Stop) as e:
        result['stop'] = str(e)
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n')
    print('STOP: ' + result['stop'] if result['stop'] else 'no STOP')
    return 1 if result['stop'] else 0


if __name__ == '__main__':
    sys.exit(main())
