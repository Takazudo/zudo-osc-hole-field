"""SUB toggle source task, DS-303 (2): Check 1's field-pick list at master level.

The SUB master (.circuit-cache/sub-master) against the tracked master (.circuit-cache/partition/master.net exported from
schematic/): every reference outside the declared list whose netlist fields differ. Such a difference is a field pick
only if the reference is a multi-unit package with mixed Role values, every placed symbol block of it is equal in the
two schematics, and each differing field takes, before and after, a value that one of its own unit blocks carries.
Each pick is listed with the package's unit table. Host python, repository root. Read only.
Usage: check1_field_picks.py [RESULT_JSON]   (with RESULT_JSON, writes check1.field_picks into that record)"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sub_core as sc  # noqa: E402
import undeclared_check as uc  # noqa: E402
from design.spec.instrument import specification  # noqa: E402

MASTER = ROOT / '.circuit-cache/partition/master.net'
SUB_MASTER = ROOT / '.circuit-cache/sub-master/sub-master.net'
SCH_MASTER = ROOT / 'schematic'
SCH_SUB = ROOT / '.circuit-cache/sub-master'
TOP = 'zudo-osc-hole-field'


def blocks(d):
    """Placed symbol blocks of a master schematic tree, keyed (sheet file, reference, unit)."""
    out = {}
    for f in [d / f'{TOP}.kicad_sch'] + sorted((d / 'sheets').glob('*.kicad_sch')):
        lines = f.read_text().splitlines(keepends=True)
        i = 0
        while i < len(lines):
            m = uc.SYMBOL.match(lines[i])
            if not m:
                i += 1
                continue
            j = i + 1
            while lines[j] != '  )\n':
                j += 1
            block = ''.join(lines[i:j + 1])
            props = dict(uc.re.findall(r'\(property "([^"]+)" "([^"]*)"', block))
            unit = uc.re.search(r'\(unit (\d+)\)', lines[i])[1]
            out[(f.name, props.get('Reference', ''), unit)] = (block, props)
            i = j + 1
    return out


def carries(unit_value, net_value):
    """A unit block's field value against the exported one; the exporter resolves ${SHEETNAME} to the sheet name."""
    if unit_value is None or net_value is None:
        return unit_value == net_value
    pat = uc.re.escape(unit_value).replace(uc.re.escape('${SHEETNAME}'), r'[^:/]+')
    return uc.re.fullmatch(pat, net_value) is not None


def field_picks(master=MASTER, sub_master=SUB_MASTER, declared_refs=None):
    if declared_refs is None:
        fs, ins = specification()
        declared_refs = {r for r, _ in sc.declared_changes(fs, ins)}
    ca, _ = uc.comps(master)
    cb, _ = uc.comps(sub_master)
    ba, bb = blocks(SCH_MASTER), blocks(SCH_SUB)
    picks, other = [], []
    for ref in sorted(set(ca) & set(cb)):
        if ref in declared_refs:
            continue
        d = [[f'field {k}', ca[ref]['fields'].get(k), cb[ref]['fields'].get(k)]
             for k in sorted(set(ca[ref]['fields']) | set(cb[ref]['fields']))
             if ca[ref]['fields'].get(k) != cb[ref]['fields'].get(k)]
        d += [[k, ca[ref][k], cb[ref][k]] for k in ('value', 'footprint') if ca[ref][k] != cb[ref][k]]
        if not d:
            continue
        ka = sorted(k for k in ba if k[1] == ref)
        kb = sorted(k for k in bb if k[1] == ref)
        units = [{'unit': k[2], 'sheet': k[0], 'Role': ba[k][1].get('Role'),
                  'LogicalCellKey': ba[k][1].get('LogicalCellKey'), 'Island': ba[k][1].get('Island')}
                 for k in sorted(ka, key=lambda t: int(t[2]))]
        blocks_equal = ka == kb and all(ba[k][0] == bb[k][0] for k in ka)
        roles = {u['Role'] for u in units}
        own = all(x[0].startswith('field ') and all(any(carries(ba[k][1].get(x[0][6:]), v) for k in ka) for v in x[1:])
                  for x in d)
        row = {'ref': ref, 'differs': d, 'units': units, 'symbol_blocks_equal': blocks_equal,
               'symbol_blocks': len(ka)}
        (picks if len(units) > 1 and len(roles) > 1 and blocks_equal and own else other).append(row)
    return {'level': 'master (tracked master.net against sub-master.net)',
            'rule': 'DS-302/DS-303: a netlist field difference outside the declared list is allowed only as the '
                    "exporter's field pick on a multi-unit package with mixed Role values, symbol blocks equal",
            'packages': picks, 'differences_not_field_picks': other, 'ok': not other}


def main(result=None):
    fp = field_picks()
    if result:
        p = Path(result)
        rec = json.loads(p.read_text())
        rec['check1']['field_picks'] = fp
        p.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({'picks': [(r['ref'], r['differs']) for r in fp['packages']],
                      'not_picks': fp['differences_not_field_picks'], 'ok': fp['ok']}, indent=1))
    return 0 if fp['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:2]))
