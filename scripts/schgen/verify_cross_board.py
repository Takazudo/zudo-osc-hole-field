#!/usr/bin/env python3
"""Check native per-board exports against the master and declared mate graph."""
from __future__ import annotations
import argparse
from collections import defaultdict, Counter
import json
import os
import re
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.schgen.core import children, parse, tokens
from scripts.schgen.project_boards import load_partition, net_token
from scripts.schgen.verify_netlist import exported_pin_nets
from scripts.pcbgen.netlist import Component, is_abstract_boundary


def export_netlist(board_id, out_dir=None, board_dir=None):
    """Defaults export the tracked boards into schematic/boards; a variant passes its ignored tree for both."""
    out_dir = out_dir or ROOT/'schematic/boards'
    out = out_dir/f'{board_id}.net'
    out.parent.mkdir(parents=True, exist_ok=True)
    board_dir = board_dir or ROOT/'boards'/board_id
    source = board_dir/f'{board_id}.kicad_sch'
    subprocess.run(['bash', str(ROOT/'scripts/kicad/run.sh'), 'kicad-cli', 'sch', 'export', 'netlist',
                    '--format', 'kicadsexpr', '-o', str(out.relative_to(ROOT)), str(source.relative_to(ROOT))],
                   cwd=ROOT, check=True)
    body = out.read_text()
    normalized, count = re.subn(r'(?m)^(\s*\(date ")\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}("\))$',
                                r'\g<1>2000-01-01T00:00:00\2', body)
    if count != 1:
        raise ValueError(f'{board_id}: expected one export timestamp, found {count}')
    out.write_text(normalized)
    copy = out_dir/f'{board_id}.kicad_sch'
    sheets = Path(os.path.relpath(board_dir/'sheets', out_dir)).as_posix()
    copy.write_text(source.read_text().replace('(property "Sheetfile" "sheets/', f'(property "Sheetfile" "{sheets}/'))
    return out


def components(netlist):
    tree, end = parse(tokens(netlist))
    if end != len(tokens(netlist)) or tree[0] != 'export':
        raise ValueError('incomplete KiCad netlist')
    result = {}
    for comp in children(children(tree, 'components')[0], 'comp'):
        ref = children(comp, 'ref')[0][1]
        if ref in result: raise ValueError(f'duplicate export component {ref}')
        result[ref] = comp
    return result


def panel_tie_nets(partition):
    """Harness nets whose crossing kind is a DS-346 panel tie (io_partition60.PANEL_TIE_KINDS)."""
    from scripts.checks.io_partition60 import PANEL_TIE_KINDS
    return {s['net'] for h in partition.get('harnesses', []) for s in h.get('signals', []) if s.get('kind') in PANEL_TIE_KINDS}


def interface_net_error(net, sensitive, ties):
    """Why `net` may not cross a board interface, or None. Matches io_partition60.crossing_kind: a raw `_TIP` net is
    refused unless the partition admitted it as a panel tie; storage and summing nets always are."""
    if net in sensitive:
        return f'Sensitive net on interface: {net}'
    if not net:
        return None
    upper = net.upper()
    if any(x in upper for x in ('RAW_TIP', 'SLEW_STORAGE', 'HOLD_CAP', 'SUMMING')):
        return f'raw/storage/summing net on interface: {net}'
    if upper.endswith('_TIP') and net not in ties:
        return f'raw/storage/summing net on interface: {net}'
    return None


def assert_partition(partition, assignment):
    connectors = {c['id']: c for c in partition['connectors']}
    if len(connectors) != len(partition['connectors']): raise ValueError('duplicate connector id')
    seen = set()
    edges = defaultdict(set)
    for h in partition['harnesses']:
        if seen.intersection(h['header_ids']):
            raise ValueError(f'{h["id"]}: header used by multiple harnesses')
        a, b = (connectors[x] for x in h['header_ids'])
        if a['board'] == b['board']: raise ValueError(f'{h["id"]}: same-board harness')
        if a['contacts'] != b['contacts']: raise ValueError(f'{h["id"]}: contact mismatch')
        for pin in range(1, a['contacts'] + 1):
            key = str(pin)
            na, nb = a['pin_map'].get(key), b['pin_map'].get(key)
            if na != nb: raise ValueError(f'{h["id"]}: swapped/mismatched pin {pin}: {na} / {nb}')
            if na not in (None, 'NC'):
                edges[na].add(frozenset((a['board'], b['board'])))
        seen.update(h['header_ids'])
    if seen != set(connectors): raise ValueError('orphan/duplicated header in harness list')
    terminals = {t['reference']: t for t in partition['load_side_terminals']}
    if len(terminals) != partition['counts']['load_side_copper_terminals']: raise ValueError('load terminal count differs from manifest')
    for w in partition['load_side_wires']:
        a, b = (terminals[r] for r in w['terminal_refs'])
        if a['net'] != b['net'] or a['net'] != w['net']:
            raise ValueError(f'{w["id"]}: wire net mismatch')
        edges[w['net']].add(frozenset((a['board'], b['board'])))
    if len(partition['load_side_wires']) != partition['counts']['factory_load_side_wires']: raise ValueError('load wire count differs from manifest')
    used_terminals=[r for w in partition['load_side_wires'] for r in w['terminal_refs']]
    if Counter(used_terminals)!=Counter(terminals.keys()):raise ValueError('every load terminal must appear in exactly one wire')
    audit=json.loads((ROOT/'design/reports/master-audit.json').read_text())
    sensitive={x['net'] for x in audit['sensitive_nets']}
    ties=panel_tie_nets(partition)
    def check_interface_net(label,net,ties=ties):
        error=interface_net_error(net,sensitive,ties)
        if error:raise ValueError(f'{label}: {error}')
    for c in connectors.values():
        for net in c['pin_map'].values():check_interface_net(c['id'],net)
    # The independent source contract defines these as regulated main-power
    # and return wires, never a second channel for ordinary or Sensitive signals.
    distribution=json.loads((ROOT/'design/partition/partition-input.json').read_text())['load_distribution']
    net_order=distribution['net_order']
    if not isinstance(net_order,list) or not net_order or any(not isinstance(n,str) or not n for n in net_order):
        raise ValueError('source load-distribution net order must be a nonempty net list')
    allowed_load_nets=set(net_order)
    for terminal in terminals.values():
        net=terminal['net']
        check_interface_net(terminal['reference'],net,ties=frozenset())
        if net not in allowed_load_nets:
            raise ValueError(f'{terminal["reference"]}: net outside source load-distribution rails: {net}')
    islands=audit['islands']
    for island, refs in islands.items():
        boards = {assignment[ref]['board'] for ref in refs if ref in assignment}
        if len(boards) > 1: raise ValueError(f'split island {island}: {sorted(boards)}')
    return edges


def native_component(ref, node):
    """Adapt the native component to the shared strict boundary policy."""
    def scalar(name, optional=False):
        rows=children(node,name)
        if optional and not rows:return ''
        if len(rows)!=1 or len(rows[0])!=2:
            raise ValueError(f'{ref}: expected one native {name}')
        return rows[0][1]
    properties=[]
    for prop in children(node,'property'):
        names,values=children(prop,'name'),children(prop,'value')
        if len(names)!=1 or len(names[0])!=2 or len(values)>1 or any(len(row)!=2 for row in values):
            raise ValueError(f'{ref}: malformed native property')
        properties.append((names[0][1],values[0][1] if values else ''))
    if len(dict(properties))!=len(properties):
        raise ValueError(f'{ref}: duplicate native property')
    return Component(ref,scalar('value'),scalar('footprint',optional=True),'','','',tuple(properties))


def interface_pin_maps(partition):
    """All declared interface pins, including explicit NC and mechanical pads."""
    board_keys=[b['board_key'] for b in partition['boards']]
    if len(set(board_keys))!=len(board_keys):raise ValueError('duplicate declared board key')
    boards=set(board_keys)
    result={board:{} for board in boards}
    seen=set()
    def add(ref,board,pins):
        if ref in seen:raise ValueError(f'duplicate interface reference {ref}')
        if board not in boards:raise ValueError(f'{ref}: unknown interface board {board}')
        seen.add(ref)
        result[board].update({(ref,pin):net_token(net) if net not in (None,'NC') else None
                              for pin,net in pins.items()})
    for c in partition['connectors']:
        count=c['contacts']
        if type(count) is not int or count<1:raise ValueError('invalid connector contact count')
        electrical={str(pin) for pin in range(1,count+1)}
        if set(c['pin_map'])!=electrical:
            raise ValueError(f'{c["id"]}: incomplete electrical pin declaration')
        mechanical=c['mechanical_pads']
        if (any(not isinstance(pin,str) or not pin for pin in mechanical) or
                len(set(mechanical))!=len(mechanical) or electrical.intersection(mechanical)):
            raise ValueError(f'{c["id"]}: invalid mechanical pin declaration')
        add(c['pcb_reference'],c['board'],{**c['pin_map'],**dict.fromkeys(mechanical)})
    for terminal in partition['load_side_terminals']:
        pin=terminal['manufacturer_pin']
        if not isinstance(pin,str) or not pin:raise ValueError('invalid load terminal pin')
        add(terminal['reference'],terminal['board'],{pin:terminal['net']})
    return result


def verify_header_identity(connector, node, catalogue):
    ref=connector['pcb_reference'];count=connector['contacts']
    expected=catalogue.get(count)
    component=native_component(ref,node)
    properties=dict(component.fields)
    source=children(node,'libsource')
    if (expected is None or connector['header_mpn']!=expected or
            component.value!=expected or properties.get('MPN')!=expected or
            properties.get('Manufacturer')!='JST' or 'dnp' in properties or
            component.footprint!=f'zudo-osc-hole-field:JST_GH{count}_BM_TopEntry' or
            len(source)!=1 or children(source[0],'lib')!=[['lib','zudo-osc-hole-field']] or
            children(source[0],'part')!=[['part',f'JST_GH{count}_BM']]):
        raise ValueError(f'{ref}: fitted interface header identity differs from declared/audited GH source')


def verify(partition, board_netlists, master_netlist, header_record=None):
    assignment = {x['ref']: x for x in partition['assignment']['components']}
    if len(assignment) != len(partition['assignment']['components']): raise ValueError('duplicate component assignment')
    edges = assert_partition(partition, assignment)
    master = exported_pin_nets(master_netlist)
    master_components = components(master_netlist)
    native_master={ref:native_component(ref,node) for ref,node in master_components.items()}
    abstract={ref for ref,component in native_master.items() if is_abstract_boundary(component)}
    declared_abstract=partition['assignment']['abstract_boundaries']
    if len(set(declared_abstract))!=len(declared_abstract) or set(declared_abstract)!=abstract:
        raise ValueError('declared abstract boundaries differ from validated master boundaries')
    physical_master=set(master_components)-abstract
    if set(assignment)!=physical_master:
        raise ValueError(f'master physical component coverage mismatch: missing={sorted(physical_master-set(assignment))[:8]} extra={sorted(set(assignment)-physical_master)[:8]}')
    master_dnp={ref:'dnp' in dict(native_master[ref].fields) for ref in physical_master}
    for ref,item in assignment.items():
        if type(item.get('fitted')) is not bool or item['fitted']!= (not master_dnp[ref]):
            raise ValueError(f'{ref}: assignment fitted population differs from native master DNP')
    master={key:net for key,net in master.items() if key[0] not in abstract}
    interface_maps=interface_pin_maps(partition)
    headers={c['pcb_reference']:c for c in partition['connectors']}
    catalogue={row['positions']:row['header_mpn'] for row in json.loads(
        (header_record or ROOT/'design/connectors/jst-gh.json').read_text())['sizes']}
    if set(assignment).intersection(ref for pins in interface_maps.values() for ref,pin in pins):
        raise ValueError('interface reference collides with a master physical component')
    projected = {}
    net_boards = defaultdict(set)
    refs = Counter()
    interface_pins=unconnected_interface_pins=0
    board_by_id = {b['id']: b['board_key'] for b in partition['boards']}
    if (len(board_by_id)!=len(partition['boards']) or
            len(set(board_by_id.values()))!=len(board_by_id) or set(board_netlists)!=set(board_by_id)):
        raise ValueError('board export set differs from unique declared boards')
    for board_id, data in board_netlists.items():
        board = board_by_id[board_id]
        comp = components(data)
        actual = exported_pin_nets(data)
        expected_refs = {r for r, a in assignment.items() if a['board'] == board}
        physical = set(comp) & set(assignment)
        if physical != expected_refs: raise ValueError(f'{board_id}: component set mismatch: missing={sorted(expected_refs-physical)[:8]} extra={sorted(physical-expected_refs)[:8]}')
        for ref in physical: refs[ref] += 1
        expected_pins=interface_maps[board]
        expected_interfaces={ref for ref,pin in expected_pins}
        if any(ref not in comp for ref,pin in actual):
            raise ValueError(f'{board_id}: exported pin has no component')
        actual_interfaces={key:net for key,net in actual.items() if key[0] in expected_interfaces}
        if actual_interfaces!=expected_pins:
            missing=sorted(set(expected_pins)-set(actual_interfaces))
            extra=sorted(set(actual_interfaces)-set(expected_pins))
            changed=sorted(key for key in set(expected_pins)&set(actual_interfaces)
                           if expected_pins[key]!=actual_interfaces[key])
            raise ValueError(f'{board_id}: interface pin set/map mismatch: missing={missing[:8]} extra={extra[:8]} changed={changed[:8]}')
        interface_pins+=len(actual_interfaces)
        unconnected_interface_pins+=sum(net is None for net in actual_interfaces.values())
        if set(comp) != physical | expected_interfaces:
            raise ValueError(f'{board_id}: interface component set mismatch')
        for ref in expected_interfaces & headers.keys():
            verify_header_identity(headers[ref],comp[ref],catalogue)
        for ref in physical:
            if ('dnp' in dict(native_component(ref,comp[ref]).fields))!=master_dnp[ref]:
                raise ValueError(f'{ref}: projected DNP population differs from native master')
            for field in ('value', 'footprint'):
                if children(comp[ref], field) != children(master_components[ref], field):
                    raise ValueError(f'{ref}: {field} differs from master')
            def identity(node):
                fields = children(node, 'fields')
                if not fields: return {}
                return {children(x, 'name')[0][1]: (x[-1] if len(x) > 2 else '')
                        for x in children(fields[0], 'field') if children(x, 'name')}
            old, new = identity(master_components[ref]), identity(comp[ref])
            for field in ('MPN', 'Manufacturer', 'LCSC', 'PanelUid'):
                if old.get(field) != new.get(field):
                    raise ValueError(f'{ref}: {field} differs from master')
        for key, token in actual.items():
            ref, pin = key
            if ref in assignment:
                if key in projected: raise ValueError(f'duplicate physical pin {key}')
                projected[key] = token
                if token is not None: net_boards[master[key]].add(board)
    if set(refs) != set(assignment) or any(v != 1 for v in refs.values()):
        raise ValueError('missing/duplicate physical package')
    if set(projected) != set(master):
        raise ValueError(f'physical pin set differs: missing={sorted(set(master)-set(projected))[:8]} extra={sorted(set(projected)-set(master))[:8]}')
    for key, net in master.items():
        if projected[key] != (net_token(net) if net is not None else None):
            raise ValueError(f'{key}: master={net}, board={projected[key]}')
    for net, boards in net_boards.items():
        if len(boards) < 2: continue
        reached = {next(iter(boards))}
        while True:
            new = {b for pair in edges.get(net, ()) if pair & reached for b in pair}
            if new <= reached: break
            reached |= new
        if not boards <= reached:
            raise ValueError(f'{net}: declared harness/wire graph disconnects {sorted(boards-reached)}')
    return {'status': 'PASS - native joined pin/net and declared interface graph only; unvalidated draft',
            'physical_components': len(refs), 'physical_pins': len(projected),
            'interface_pins': interface_pins, 'unconnected_interface_pins': unconnected_interface_pins,
            'validated_abstract_exclusions': sorted(abstract), 'verified_header_identities':len(headers),
            'fitted_components': sum(x['fitted'] for x in assignment.values()),
            'dnp_components': sum(not x['fitted'] for x in assignment.values()),
            'fitted_ICs': sum(x['fitted'] and ref.startswith('U') for ref, x in assignment.items()),
            'master_nets': len(set(n for n in master.values() if n is not None)),
            'cross_board_nets': sum(len(v)>1 for v in net_boards.values()),
            'headers': len(partition['connectors']), 'harnesses': len(partition['harnesses']),
            'load_side_terminals': len(partition['load_side_terminals']), 'load_side_wires': len(partition['load_side_wires'])}



def verify_variant(variant, board_netlists, master_netlist, expected_pass_throughs=None, joint_identity=None, joint_pairs=None):
    """Variant check (FH12 source task, DS-285): native board exports against the master netlist, with three interface
    classes in place of the GH harnesses (flat links with a per-link pin order, pass-throughs, the rigid joint pin n
    to pin n) and a retired list that must account for every difference, exactly.

    Every non-rail net that sits on a board on interface pins only must be a declared pass-through. When
    expected_pass_throughs (pairs of board key and net, derived by the caller from its own source) is given, the
    declared pass-throughs must equal it.

    joint_identity(connector, node) replaces the placeholder identity check of the joint parts, and joint_pairs[site id]
    lists the (EL pin, P pin) pairs that meet at each joint hole in place of pin n to pin n; both default to the
    placeholder joint of DS-285 (brief C stage 3, DS-297)."""
    assignment = {x['ref']: x for x in variant['assignment']['components']}
    retired = variant['retired']
    retired_refs = set(retired['components'])
    retired_boards = set(retired['boards'])
    master_pins = exported_pin_nets(master_netlist)
    master_components = components(master_netlist)
    native_master = {ref: native_component(ref, node) for ref, node in master_components.items()}
    abstract = {ref for ref, c in native_master.items() if is_abstract_boundary(c)}
    if set(variant['assignment']['abstract_boundaries']) != abstract:
        raise ValueError('declared abstract boundaries differ from validated master boundaries')
    physical_master = set(master_components) - abstract
    if set(assignment) | retired_refs != physical_master or set(assignment) & retired_refs:
        raise ValueError('variant assignment plus retired packages differ from the master physical packages')
    original_board = {**{r: a['board'] for r, a in assignment.items()}, **retired['component_boards']}
    # Under SUB (DS-354) O2 and O4 keep no package (the toggle moves to P), so a retired board may hold none; every
    # retired package still lies on a retired board and no assigned package does.
    if {original_board[r] for r in retired_refs} - retired_boards or any(a['board'] in retired_boards for a in assignment.values()):
        raise ValueError('retired packages are not exactly the packages of the retired boards')
    master = {k: n for k, n in master_pins.items() if k[0] not in abstract}
    audit = json.loads((ROOT/'design/reports/master-audit.json').read_text())
    sensitive = {x['net'] for x in audit['sensitive_nets']}
    interfaces = {c['pcb_reference']: c for c in variant['connectors']}
    terminals = {t['reference']: t for t in variant['load_side_terminals']}
    board_by_id = {b['id']: b['board_key'] for b in variant['boards']}
    if set(board_netlists) != set(board_by_id) or retired_boards & set(board_by_id.values()):
        raise ValueError('board export set differs from the variant boards')
    expected_iface = defaultdict(dict)
    for c in interfaces.values():
        pins = {str(p): (net_token(n) if n not in (None, 'NC') else None) for p, n in c['pin_map'].items()}
        pins.update(dict.fromkeys(c['mechanical_pads']))
        expected_iface[c['board']].update({(c['pcb_reference'], p): n for p, n in pins.items()})
        for n in c['pin_map'].values():
            if n in sensitive:
                raise ValueError(f'{c["id"]}: Sensitive net on interface: {n}')
    for t in terminals.values():
        expected_iface[t['board']][(t['reference'], t['manufacturer_pin'])] = net_token(t['net'])
    actual_all = {}
    projected = {}
    net_boards = defaultdict(set)
    counts = Counter()
    for board_id, data in board_netlists.items():
        board = board_by_id[board_id]
        comp = components(data)
        actual = exported_pin_nets(data)
        physical = set(comp) & set(assignment)
        if physical != {r for r, a in assignment.items() if a['board'] == board}:
            raise ValueError(f'{board_id}: component set mismatch')
        refs_iface = {r for r, _ in expected_iface[board]}
        if set(comp) != physical | refs_iface:
            raise ValueError(f'{board_id}: interface component set mismatch: {sorted(set(comp) ^ (physical | refs_iface))[:8]}')
        got = {k: n for k, n in actual.items() if k[0] in refs_iface}
        if got != expected_iface[board]:
            bad = sorted(k for k in set(got) | set(expected_iface[board]) if got.get(k, '<absent>') != expected_iface[board].get(k, '<absent>'))
            raise ValueError(f'{board_id}: interface pin map mismatch: {bad[:8]}')
        for ref in refs_iface & interfaces.keys():
            c = interfaces[ref]
            node = native_component(ref, comp[ref])
            fields = dict(node.fields)
            if c['kind'] == 'fh12':
                ok = (node.value == c['mpn'] and fields.get('MPN') == c['mpn'] and fields.get('Manufacturer') == 'Hirose'
                      and node.footprint == c['footprint'] and 'dnp' not in fields)
                counts['fh12'] += 1
            elif joint_identity is not None:
                ok = joint_identity(c, node)
                counts['joint_parts'] += 1
            else:
                ok = node.footprint == '' and node.value == c['value']
                counts['joint_placeholders'] += 1
            if not ok:
                raise ValueError(f'{ref}: interface identity differs from the variant declaration')
        counts['gh_headers'] += sum(1 for r in comp if re.fullmatch(r'J9\d{5}', r))
        for ref in physical:
            for field in ('value', 'footprint'):
                if children(comp[ref], field) != children(master_components[ref], field):
                    raise ValueError(f'{ref}: {field} differs from master')
        for key, token in actual.items():
            actual_all[key] = (board, token)
            if key[0] in assignment:
                projected[key] = token
                if token is not None:
                    net_boards[master[key]].add(board)
    expected_master = {k: n for k, n in master.items() if k[0] not in retired_refs}
    if set(projected) != set(expected_master):
        raise ValueError('physical pin set differs from the master less the retired packages')
    for key, net in expected_master.items():
        if projected[key] != (net_token(net) if net is not None else None):
            raise ValueError(f'{key}: master={net}, board={projected[key]}')
    inverse = {}
    for key, net in expected_master.items():
        if net is not None:
            inverse[net_token(net)] = net
    edges = defaultdict(set)
    riders = defaultdict(set)

    def pin_net(ref, pin):
        return actual_all[(ref, str(pin))][1]
    for link in variant['links']:
        a, b = link['front_ref'], link['K_ref']
        for fp, kp in link['pin_order'].items():
            na, nb = pin_net(a, fp), pin_net(b, kp)
            if na != nb:
                raise ValueError(f'{link["id"]}: front pin {fp} {na} meets K pin {kp} {nb}')
            if na is not None:
                net = inverse.get(na, na)
                edges[net].add(frozenset((link['front_board'], 'K')))
                if net not in RAILS_AND_RETURN:
                    riders[(net, frozenset((link['front_board'], 'K')))].add(link['id'])
    for site in variant['joint']:
        pairs = joint_pairs[site['id']] if joint_pairs is not None else [(p, p) for p in range(1, site['contacts'] + 1)]
        for ep, pp in pairs:
            na, nb = pin_net(site['EL_ref'], ep), pin_net(site['P_ref'], pp)
            if na != nb:
                raise ValueError(f'{site["id"]}: EL pin {ep} {na} meets P pin {pp} {nb}')
            if na is not None:
                net = inverse.get(na, na)
                edges[net].add(frozenset(('EL', 'P')))
                if net not in RAILS_AND_RETURN:
                    riders[(net, frozenset(('EL', 'P')))].add(site['id'])
    for w in variant['load_side_wires']:
        x, y = (terminals[r] for r in w['terminal_refs'])
        if x['net'] != w['net'] or y['net'] != w['net']:
            raise ValueError(f'{w["id"]}: wire net mismatch')
        edges[w['net']].add(frozenset((x['board'], y['board'])))
    doubled = sorted(f'{n} {sorted(p)}: {sorted(v)}' for (n, p), v in riders.items() if len(v) > 1)
    if doubled:
        raise ValueError(f'a net rides two links between the same boards: {doubled[:4]}')
    for pt in variant['pass_throughs']:
        board = pt['board']
        holders = {(r, p) for (r, p), (b, t) in actual_all.items() if b == board and t == net_token(pt['net'])}
        if holders != {tuple(x) for x in pt['pins']} or any(r in assignment for r, _ in holders):
            raise ValueError(f'{pt["net"]}: pass-through on {board} joins {sorted(holders)}, declared {pt["pins"]}')
    declared_pt = {(pt['board'], net_token(pt['net'])) for pt in variant['pass_throughs']}
    iface_only = defaultdict(set)
    other = set()
    for (ref, _pin), (board, token) in actual_all.items():
        if token is None:
            continue
        if ref in assignment:
            other.add((board, token))
        else:
            iface_only[(board, token)].add(ref)
    found_pt = {k for k, refs in iface_only.items() if k not in other and len(refs) > 1
                and inverse.get(k[1], k[1]) not in RAILS_AND_RETURN}
    if found_pt != declared_pt:
        raise ValueError(f'pass-throughs in the netlists differ from the declaration: undeclared='
                         f'{sorted((b, inverse.get(t, t)) for b, t in found_pt - declared_pt)[:6]} '
                         f'not found={sorted((b, inverse.get(t, t)) for b, t in declared_pt - found_pt)[:6]}')
    if expected_pass_throughs is not None:
        expected_pt = {(b, net_token(n)) for b, n in expected_pass_throughs}
        if expected_pt != declared_pt:
            raise ValueError(f'declared pass-throughs differ from the expected set: missing='
                             f'{sorted((b, inverse.get(t, t)) for b, t in expected_pt - declared_pt)[:6]} '
                             f'extra={sorted((b, inverse.get(t, t)) for b, t in declared_pt - expected_pt)[:6]}')
    for net, boards in net_boards.items():
        if len(boards) < 2:
            continue
        reached = {next(iter(boards))}
        while True:
            new = {b for pair in edges.get(net, ()) if pair & reached for b in pair}
            if new <= reached:
                break
            reached |= new
        if not boards <= reached:
            raise ValueError(f'{net}: link, pass-through and joint graph disconnects {sorted(boards - reached)}')
    master_boards = defaultdict(set)
    for key, net in master.items():
        if net is not None:
            master_boards[net].add(original_board[key[0]])
    lost = {(n, b) for n, bs in master_boards.items() for b in bs - net_boards.get(n, set())}
    declared = {(n, b) for b, ns in retired['nets'].items() for n in ns}
    if lost != declared:
        raise ValueError(f'differences from the master are not the retired list: extra={sorted(lost - declared)[:6]} '
                         f'missing={sorted(declared - lost)[:6]}')
    result = {'status': 'PASS - variant links, pass-throughs and joint against the master netlist; only the retired list '
                      'differs; unvalidated draft',
            'boards': len(board_netlists), 'physical_components': len(set(k[0] for k in projected)),
            'physical_pins': len(projected), 'retired_components': sorted(retired_refs),
            'retired_board_net_pairs': len(declared), 'links': len(variant['links']), 'fh12_parts': counts['fh12'],
            'joint_sites': len(variant['joint']), 'joint_placeholders': counts['joint_placeholders'],
            'gh_headers': counts['gh_headers'], 'pass_through_nets': len(variant['pass_throughs']),
            'pass_through_nets_derived_from_netlists': len(found_pt),
            'cross_board_nets': sum(len(v) > 1 for v in net_boards.values())}
    if joint_identity is not None:
        result['joint_parts'] = counts['joint_parts']
    return result


RAILS_AND_RETURN = {'AGND', '+12V', '-12V', '+5V', '+12V_IN', '-12V_IN', '+5V_IN'}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--export', action='store_true')
    args = parser.parse_args()
    from scripts.schgen.project_boards import board_partition
    chosen = board_partition()
    partition = chosen['partition']
    data = {}
    for b in partition['boards']:
        path = export_netlist(b['id']) if args.export else ROOT/'schematic/boards'/f'{b["id"]}.net'
        data[b['id']] = path.read_text()
    master = (ROOT/'.circuit-cache/partition/master.net').read_text()
    if chosen['family'] == 'fh12_flat_link':
        # DS-359: the flat-link check with the tracked builder's own helpers; O2 and O4 are retired, not exported.
        from scripts.partition import flat_links
        result = verify_variant(partition, data, master,
                                expected_pass_throughs=flat_links.expected_pass_throughs(chosen['allocation']),
                                joint_identity=flat_links.joint_identity,
                                joint_pairs=flat_links.joint_pairs(chosen['tables']))
        result = {'family': 'fh12_flat_link (DS-353, DS-359)', 'allocation': chosen['allocation'],
                  'retired_boards': partition['retired']['boards'], **result}
    else:
        result = verify(partition, data, master)
    report = ROOT/'design/reports/board-projection.json'
    report.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__': main()
