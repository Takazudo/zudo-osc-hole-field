"""JR relief analysis (DS-314): block types, pin roles (measure 2), room (measure 5) and shared blocks (measure 7).
Host python with shapely; reads seeded copies, board definitions and oracle records only; writes OUT.json.

Usage: blocks.py JR_COPY JL_COPY K_COPY FOOTPRINTS_JR.json DUMP_JR.json OUT.json
JR_COPY etc. are the bare mnta- copy folders (their sheets/ hold one schematic sheet file per region instance).
Block type and instance: a footprint belongs to the instance named in its schematic sheet file
<family>_<instance>_<SUFFIX>[-pN].kicad_sch (the census and pilot rule) when the board definition has a region of that
instance; the block type is <family>. A footprint with no such sheet is in "no region"; its block type is its sheet's
name without the board suffix (or "none" with no sheet), and it has one instance.
The source specification's family name of each instance (design/spec/instrument.py, read only) is listed beside it;
it separates package variants that share a sheet family name (for example offset and offset_tssop).
Pin role: every instance sheet of one family is generated from the same template, so a part's position in its region
instance is the placement of its symbol units in its sheet: (library symbol, x, y, unit) of every unit. Parts of two
instances with the same placement hold the same role. A role is labelled by its library symbol and first-unit position.
Room, per region instance and face: the region's rectangles (definition + (100, 50) mm) cut to the board outline;
courtyard area = the union of every courtyard of that face inside it (all parts, and the instance's own parts), over the
region area; the largest free axis-aligned rectangle on a 0.25 mm grid of cells that lie inside the region and touch
no courtyard of that face. Unvalidated draft tooling.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

DEF_OFFSET = (100.0, 50.0)
CELL = 0.25
BOARDS = {'jr': ('osc-jack-right', 'JR'), 'jl': ('osc-jack-left', 'JL'), 'k': ('osc-core', 'K')}
ROOT = Path(__file__).resolve().parents[4]


def sheet_symbols(path):
    t = Path(path).read_text()
    out = defaultdict(list)
    for m in re.finditer(r'\n  \(symbol \(lib_id "([^"]+)"\) \(at ([-\d.]+) ([-\d.]+) (\d+)\) \(unit (\d+)\)(.*?)\n  \)', t, re.S):
        ref = re.search(r'\(property "Reference" "([^"]+)"', m.group(6)).group(1)
        out[ref].append((m.group(1).split(':')[-1], float(m.group(2)), float(m.group(3)), int(m.group(5))))
    return {r: sorted(v, key=lambda s: (s[3], s[1], s[2])) for r, v in out.items()}


def board_blocks(copy, bkey):
    name, suf = BOARDS[bkey]
    d = json.loads((ROOT / f'design/boards/{name}.json').read_text())
    inst = []
    for r in d.get('regions') or []:
        if r['instance'] not in inst:
            inst.append(r['instance'])
    parts, sheets = {}, {}
    for f in sorted((Path(copy) / 'sheets').glob('*.kicad_sch')):
        m = [(f.name[:mm.start()], i) for i in inst for mm in [re.search(rf'_{re.escape(i)}_{suf}(-p\d+)?\.kicad_sch$', f.name)] if mm]
        syms = sheet_symbols(f)
        if len(m) == 1:
            fam, ins = m[0]
        else:
            fam, ins = re.sub(rf'_{suf}(-p\d+)?\.kicad_sch$', '', f.name), None
        sheets[f.name] = {'block_type': fam, 'instance': ins, 'parts': len(syms)}
        for ref, s in syms.items():
            parts[ref] = {'block_type': fam if ins else f'no region ({fam})', 'instance': ins or 'no region', 'sheet': f.name,
                          'role_key': json.dumps(s), 'role': f'{s[0][0]}@{s[0][1]:g},{s[0][2]:g}' + ('' if len(s) == 1 else f'+{len(s) - 1}u')}
    types = defaultdict(list)
    for sh in sheets.values():
        if sh['instance'] and sh['instance'] not in types[sh['block_type']]:
            types[sh['block_type']].append(sh['instance'])
    missing = [i for i in inst if not any(i in v for v in types.values())]
    return {'board_id': d['board_id'], 'region_instances': inst, 'instances_without_sheet': missing,
            'block_types': {t: sorted(v) for t, v in sorted(types.items())}, 'sheets': sheets, 'parts': parts, 'regions': d.get('regions') or []}


def largest_free_rect(region, occ):
    x0, y0, x1, y1 = region.bounds
    nx, ny = int(np.ceil((x1 - x0) / CELL)), int(np.ceil((y1 - y0) / CELL))
    xs = x0 + np.arange(nx) * CELL
    ys = y0 + np.arange(ny) * CELL
    X, Y = np.meshgrid(xs, ys)
    cells = shapely.box(X.ravel(), Y.ravel(), X.ravel() + CELL, Y.ravel() + CELL)
    inside = shapely.contains(region, cells)
    hit = shapely.intersects(occ, cells) if not occ.is_empty else np.zeros(len(cells), bool)
    free = (inside & ~hit).reshape(ny, nx)
    best = (0, None)
    h = np.zeros(nx, int)
    for j in range(ny):
        h = np.where(free[j], h + 1, 0)
        st = []
        for i in range(nx + 1):
            cur = h[i] if i < nx else 0
            start = i
            while st and st[-1][1] >= cur:
                s, hh = st.pop()
                a = hh * (i - s)
                if a > best[0]:
                    best = (a, (s, j - hh + 1, i, j + 1))
                start = s
            st.append((start, cur))
    if best[1] is None:
        return {'area_mm2': 0.0}
    s, r0, e, r1 = best[1]
    return {'area_mm2': round(best[0] * CELL * CELL, 4), 'width_mm': round((e - s) * CELL, 2), 'height_mm': round((r1 - r0) * CELL, 2),
            'rect_mm': [round(x0 + s * CELL, 3), round(y0 + r0 * CELL, 3), round(x0 + e * CELL, 3), round(y0 + r1 * CELL, 3)]}


def courtyard(fp, layer):
    gs = [Polygon([(x / 1e6, y / 1e6) for x, y in r['outline']], [[(x / 1e6, y / 1e6) for x, y in h] for h in r['holes']]).buffer(0)
          for r in fp['courtyards'].get(layer, [])]
    return unary_union(gs) if gs else None


def room(jr, fps, dump):
    edges = dump['edges']
    from shapely.geometry import LineString
    from shapely.ops import polygonize
    outline = unary_union(list(polygonize([LineString([(e[0] / 1e6, e[1] / 1e6), (e[2] / 1e6, e[3] / 1e6)]) for e in edges])))
    of = {r: v['instance'] for r, v in jr['parts'].items()}
    rows = []
    for side, cy_layer in (('F.Cu', 'F.CrtYd'), ('B.Cu', 'B.CrtYd')):
        on = [f for f in fps['footprints'] if f['side'] == side]
        allc = unary_union([g for g in (courtyard(f, cy_layer) for f in on) if g is not None])
        for inst in jr['region_instances']:
            rects = [r['rect'] for r in jr['regions'] if r['instance'] == inst and r['side'] == side]
            if not rects:
                continue
            reg = unary_union([box(a + DEF_OFFSET[0], b + DEF_OFFSET[1], c + DEF_OFFSET[0], d + DEF_OFFSET[1]) for a, b, c, d in rects]).intersection(outline)
            own = unary_union([g for g in (courtyard(f, cy_layer) for f in on if of.get(f['ref']) == inst) if g is not None])
            occ = allc.intersection(reg)
            rows.append({'region': inst, 'face': side, 'region_area_mm2': round(reg.area, 3), 'courtyard_area_mm2': round(occ.area, 3),
                         'courtyard_share': round(occ.area / reg.area, 4) if reg.area else None,
                         'own_parts_courtyard_area_mm2': round(own.intersection(reg).area, 3) if not own.is_empty else 0.0,
                         'own_parts_courtyard_share': round(own.intersection(reg).area / reg.area, 4) if reg.area and not own.is_empty else 0.0,
                         'own_parts_on_face': sum(1 for f in on if of.get(f['ref']) == inst),
                         'largest_free_rect': largest_free_rect(reg, allc)})
    return rows


def source_families():
    """The source specification's family name of every instance (design/spec/instrument.py, read only)."""
    sys.path.insert(0, str(ROOT))
    from design.spec.instrument import specification
    fams, insts = specification()
    return {i.name: i.family for i in insts}


def main(jr_copy, jl_copy, k_copy, fps_p, dump_p, out_p):
    fps = json.loads(Path(fps_p).read_text())
    dump = json.loads(Path(dump_p).read_text())
    b = {'jr': board_blocks(jr_copy, 'jr'), 'jl': board_blocks(jl_copy, 'jl'), 'k': board_blocks(k_copy, 'k')}
    jr = b['jr']
    fp_refs = {f['ref'] for f in fps['footprints']}
    no_role = sorted(fp_refs - set(jr['parts']))
    sheet_by_fp = {f['ref']: Path(f['sheetfile']).name for f in fps['footprints']}
    mismatch = sorted(r for r in fp_refs & set(jr['parts']) if sheet_by_fp[r] != jr['parts'][r]['sheet'])
    # role check: within a block type, one role per instance at most, and refs of one role share their symbol
    clash = []
    for t, insts in jr['block_types'].items():
        seen = defaultdict(list)
        for r, v in jr['parts'].items():
            if v['block_type'] == t:
                seen[(v['role_key'], v['instance'])].append(r)
        clash += [{'block_type': t, 'refs': rs} for rs in seen.values() if len(rs) > 1]
    src = source_families()
    shared = []
    for t, insts in jr['block_types'].items():
        shared.append({'source_families': {bk: {i: src.get(i) for i in b[bk]['block_types'].get(t, [])} for bk in ('jr', 'jl', 'k')},'block_type': t, 'jr_instances': len(insts), 'jl_instances': len(b['jl']['block_types'].get(t, [])),
                       'k_instances': len(b['k']['block_types'].get(t, [])), 'jr': insts, 'jl': b['jl']['block_types'].get(t, []),
                       'k': b['k']['block_types'].get(t, [])})
    out = {'schema_version': 1, 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'jr': {'board_id': jr['board_id'], 'region_instances': jr['region_instances'], 'instances_without_sheet': jr['instances_without_sheet'],
                  'block_types': jr['block_types'], 'sheets': jr['sheets'],
                  'footprints': len(fp_refs), 'footprints_without_sheet_symbol': no_role, 'sheet_mismatch_footprint_vs_copy': mismatch,
                  'role_clashes': clash, 'parts': jr['parts']},
           'jl': {'board_id': b['jl']['board_id'], 'block_types': b['jl']['block_types'], 'instances_without_sheet': b['jl']['instances_without_sheet']},
           'k': {'board_id': b['k']['board_id'], 'block_types': b['k']['block_types'], 'instances_without_sheet': b['k']['instances_without_sheet']},
           'shared_block_types': shared,
           'room': room(jr, fps, dump)}
    Path(out_p).write_text(json.dumps(out, sort_keys=True) + '\n')
    print('jr types', {t: len(v) for t, v in jr['block_types'].items()}, 'no sheet symbol', len(no_role), 'mismatch', len(mismatch), 'clashes', len(clash))
    print('shared', [(s['block_type'], s['jr_instances'], s['jl_instances'], s['k_instances']) for s in shared])


if __name__ == '__main__':
    main(*sys.argv[1:7])
