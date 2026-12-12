"""SUB toggle source task, DS-301 (4): every attribute of every part outside the declared list against the variant
before task D (the EL joint variant, .circuit-cache/el-joint/run/netlists), on all eight board netlists and on the
transformed specification itself. Host python, repository root. Read only.

- Netlist level: value, footprint, every field and every pin net of each reference present in both exports, except the
  declared references (the SUB parts, the changed parts, the toggles) and nets renamed only by the retired selector.
- Specification level: each Part of the O2 and O4 families outside the declared list, before and after transform(),
  compared field by field (attributes, value, footprint, symbol, unit, pins, page, position).
- DS-302 (Revision 7) symbol level: every placed symbol block (one per unit) of every reference outside the declared
  list, in every sheet of the eight board schematics (.circuit-cache/eljv-<board> against subv-<board>), compared as
  text. A netlist difference is allowed only as the exporter's field pick on a multi-unit package with mixed Role
  values: each differing field takes, before and after, a value that one of the package's own unit blocks carries;
  each such package is listed with its unit table.
Usage: undeclared_check.py OUT.json"""
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sub_core  # noqa: E402
from design.spec.instrument import specification  # noqa: E402

BEFORE = ROOT / '.circuit-cache/el-joint/run/netlists'
AFTER = ROOT / '.circuit-cache/sub-toggle/run/netlists'
SCH_BEFORE, SCH_AFTER = '.circuit-cache/eljv-{}', '.circuit-cache/subv-{}'
SYMBOL = re.compile(r'^  \(symbol \(lib_id "([^"]+)"\)')
BOARDS = ['osc-core', 'osc-control', 'osc-jack-left', 'osc-jack-right', 'osc-stage-optical', 'osc-octave-1',
          'osc-octave-3', 'osc-octave-5']


def comps(path):
    s = path.read_text()
    out = {}
    for m in re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\)\s+\(value\s+"([^"]*)"\)\s+\(footprint\s+"([^"]*)"\)', s):
        block = s[m.end():s.find('(libsource', m.end())]
        fields = {k: v for k, v in re.findall(r'\(field\s+\(name\s+"([^"]+)"\)\s*(?:"([^"]*)")?\s*\)', block)}
        out[m[1]] = {'value': m[2], 'footprint': m[3], 'fields': fields}
    pins = {}
    start = s.find('(nets')
    for chunk in re.split(r'\n\s*\(net\s*\n', s[start:])[1:]:
        name = re.search(r'\(name\s+"([^"]*)"\)', chunk)[1]
        for r, pin in re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', chunk):
            pins.setdefault(r, {})[pin] = name
    return out, pins


def symbol_blocks(board_dir, board):
    """{(sheet file, reference, unit): (block text, {property: value}, lib_id)} for every placed symbol."""
    out = {}
    d = ROOT / board_dir.format(board)
    for f in [d / f'{board}.kicad_sch'] + sorted((d / 'sheets').glob('*.kicad_sch')):
        lines = f.read_text().splitlines(keepends=True)
        i = 0
        while i < len(lines):
            m = SYMBOL.match(lines[i])
            if not m:
                i += 1
                continue
            j = i + 1
            while lines[j] != '  )\n':
                j += 1
            block = ''.join(lines[i:j + 1])
            props = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', block))
            unit = re.search(r'\(unit (\d+)\)', lines[i])[1]
            out[(f.name, props.get('Reference', ''), unit)] = (block, props, m[1])
            i = j + 1
    return out


def main(out):
    fams, inst = specification()
    declared = sub_core.declared_changes(fams, inst)
    declared_refs = {r for r, _ in declared}
    # specification level
    spec_rows = []
    by_family = {i.family: i for i in inst}
    for f in fams:
        if f.name not in sub_core.FAMILIES:
            continue
        nf, _ = sub_core.transform_family(f, by_family[f.name])
        new = {p.key: p for p in nf.parts}
        for p in f.parts:
            ref = f'{p.prefix}{by_family[f.name].index * 100 + p.ordinal}'
            if ref in declared_refs or p.key not in new:
                continue
            a, b = asdict(p), asdict(new[p.key])
            diff = sorted(k for k in a if a[k] != b[k])
            if diff:
                spec_rows.append({'family': f.name, 'key': p.key, 'ref': ref, 'differs': diff})
    # netlist level; the four L08 contact pins at both ends are declared by the SUB allocation
    alloc = json.loads((ROOT / 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json').read_text())
    vgate = {l['id']: l for l in json.loads((ROOT / '.circuit-cache/sub-toggle/run/link-gate-variant.json').read_text())['links']}
    l08 = set()
    for lk in alloc['links']:
        for q in lk['positions']:
            if 'was' in q:
                v = vgate[lk['id']]
                l08 |= {(v['front_ref'], str(q['pos'])), (v['K_ref'], str(v['circuits'] + 1 - q['pos']))}
    net_rows = []
    for b in BOARDS:
        ca, pa = comps(BEFORE / f'{b}.net')
        cb, pb = comps(AFTER / f'{b}.net')
        for ref in sorted(set(ca) & set(cb)):
            if ref in declared_refs:
                continue
            d = []
            if ca[ref]['value'] != cb[ref]['value']:
                d.append(['value', ca[ref]['value'], cb[ref]['value']])
            if ca[ref]['footprint'] != cb[ref]['footprint']:
                d.append(['footprint', ca[ref]['footprint'], cb[ref]['footprint']])
            for k in sorted(set(ca[ref]['fields']) | set(cb[ref]['fields'])):
                if ca[ref]['fields'].get(k) != cb[ref]['fields'].get(k):
                    d.append([f'field {k}', ca[ref]['fields'].get(k), cb[ref]['fields'].get(k)])
            for pin in sorted(set(pa.get(ref, {})) | set(pb.get(ref, {}))):
                x, y = pa.get(ref, {}).get(pin), pb.get(ref, {}).get(pin)
                if x != y and (ref, pin) not in l08:
                    d.append([f'pin {pin}', x, y])
            if d:
                net_rows.append({'board': b, 'ref': ref, 'differs': d})
    # symbol level (DS-302)
    sym_rows, sym_count, units = [], 0, {}
    for b in BOARDS:
        sa, sb = symbol_blocks(SCH_BEFORE, b), symbol_blocks(SCH_AFTER, b)
        for k in sorted(set(sa) | set(sb)):
            ref = k[1]
            if ref in declared_refs or ref.startswith('#'):
                continue
            if k in sa and k in sb:
                sym_count += 1
                units.setdefault((b, ref), []).append((k[0], k[2], sa[k][1]))
                if sa[k][0] != sb[k][0]:
                    sym_rows.append({'board': b, 'sheet': k[0], 'ref': ref, 'unit': k[2], 'differs': 'block text'})
            else:
                sym_rows.append({'board': b, 'sheet': k[0], 'ref': ref, 'unit': k[2],
                                 'differs': 'missing after' if k in sa else 'missing before'})
    # netlist differences: field picks of multi-unit packages with mixed Role values, or not allowed
    picks, not_allowed = [], []
    for r in net_rows:
        u = units.get((r['board'], r['ref']), [])
        roles = {p.get('Role') for _, _, p in u}
        ok = len(u) > 1 and len(roles) > 1 and all(
            d[0].startswith('field ') and all(v in {p.get(d[0][6:]) for _, _, p in u} for v in d[1:]) for d in r['differs'])
        if ok:
            picks.append({**r, 'units': [{'unit': un, 'sheet': sh, 'Role': p.get('Role'),
                                          'LogicalCellKey': p.get('LogicalCellKey')}
                                         for sh, un, p in sorted(u, key=lambda t: int(t[1]))]})
        else:
            not_allowed.append(r)
    res = {'test': 'DS-301 (4) undeclared parts against the variant before task D; DS-302 symbol level and field picks',
           'declared_refs': sorted(declared_refs), 'declared_l08_pins': sorted(f'{r}.{p}' for r, p in l08),
           'specification_level': {'parts_differing': spec_rows, 'ok': not spec_rows},
           'netlist_level': {'parts_differing': net_rows, 'ok': not net_rows},
           'symbol_level': {'blocks_compared': sym_count, 'blocks_differing': sym_rows, 'ok': not sym_rows and sym_count > 0},
           'netlist_field_picks': {'packages': picks, 'differences_not_field_picks': not_allowed, 'ok': not not_allowed},
           'row_ok_revision_7': not spec_rows and not sym_rows and sym_count > 0 and not not_allowed}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'spec_ok': res['specification_level']['ok'], 'spec_rows': len(spec_rows),
                      'netlist_ok': res['netlist_level']['ok'], 'netlist_rows': net_rows[:20],
                      'symbol_blocks': sym_count, 'symbol_rows': sym_rows[:10], 'field_picks': [p['ref'] for p in picks],
                      'not_field_picks': not_allowed[:10], 'row_ok_revision_7': res['row_ok_revision_7']}, indent=0)[:4000])


if __name__ == '__main__':
    main(sys.argv[1])
