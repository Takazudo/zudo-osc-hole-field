#!/usr/bin/env python3
"""Generate the Samtec EL-to-P joint assets (brief C stage 2, DS-297) from the retained Samtec prints and layouts.

Socket CLT-104-02-L-D-BE-K-TR (EL B.Cu) and stacker TW-04-02-L-D-170-SM-P-TR (P tab F.Cu). The documents are kept in
the private circuit-dev-resources repository, so this generator carries the transcribed figures and the source hashes
instead of reading the PDFs. Courtyards follow `courtyard_growth_mm` of design/stack/connectors/land-patterns.json
(0.25 mm), the rule the envelopes in stack-candidate.json were derived with. Unvalidated draft; physical fit NOT RUN."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from gen_courtyards import courtyard_box, rewrite

ROOT = Path(__file__).resolve().parents[2]
LIB = 'zudo-osc-hole-field'
GROWTH = 0.25
CHECK = False

CLT_PRINT = ('circuit-dev-resources:samtec/clt/clt-1xx-02-xx-d-print-rev-ct.pdf',
             '0f2251dfcf25fb80a1f29209bce3a8cf8170c51c4ab75c6faee32055b343c6ef')
CLT_LAYOUT = ('circuit-dev-resources:samtec/clt/clt-1xx-02-xx-d-recommended-pcb-layout-rev-j.pdf',
              '55368dafc562d29d1c0aaa02933cdeedc27fee0403cb53c40a9caecc1d05ab9f')
TW_PRINT = ('circuit-dev-resources:samtec/tw-sm/tw-sm-print-rev-da.pdf',
            '5ebc9747de16c3e22064cd311cd5df98b331248a69685112900a9ced8a091a61')
TW_LAYOUT = ('circuit-dev-resources:samtec/tw-sm/tw-recommended-pcb-layout-rev-c.pdf',
             'ab03319ec45dbfc53789f17286e63477745c8bb85eea27c6f75c04c6258ee8d0')
TW_CATALOGUE = ('circuit-dev-resources:samtec/tw-sm/tw-sm-tw-th-catalog-page-f-226-pdf-2025-10-20.pdf',
                'a165c6f3f2131addb0f8f039304c845cafbcd5603b79c7751986afbde7f89ee5')

N = 4            # positions per row
PITCH = 2.00     # along the row, both prints
# Socket, CLT layout J fig 5 (bottom entry / pass through), "same as fig 1, different as shown":
# pad 0.89 along x 1.40 across with the 5.92 mm outer span of fig 1; NPTH 0.86 +0.05/-0 under each contact on lines
# 2.000 apart. Body (print CT): n x 2.00 +/- 0.20 long, 4.00 REF wide, 2.29 +/- 0.05 high; no -A holes.
CLT = dict(part='CLT-104-02-L-D-BE-K-TR', symbol='Samtec_CLT-104-02-L-D-BE-K-TR',
           footprint='Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry', record='rec-clt-104-02-l-d-be-k-tr',
           pad=(0.89, 1.40), outer_span=5.92, hole=0.86, hole_line=1.000, body=(8.00, 4.00, 2.29), body_tol=0.20,
           # DS-308, owner decision (option B): project deviation from Samtec layout rev J fig 5, each pad shortened on the NPTH side.
           npth_side_trim=0.07, tool_version='2',
           url='https://suddendocs.samtec.com/prints/clt-1xx-02-xx-d-xx-x-xx-mkt.pdf', sources=(CLT_PRINT, CLT_LAYOUT))
# Stacker, TW layout C fig 2: pad 1.02 along, outer span 7.57, inner gap 3.94 (pad 1.815 across derived).
# Body (print DA): n x 2.00 +/- 0.25 long, 4.00 wide (catalogue -D drawing); "A" 4.32 (-170) to the top of the upper
# insulator; post top 7.85 above the "A" datum (lead style -02, datum ASSUMED, DS-297); no -A or -LC holes.
TW = dict(part='TW-04-02-L-D-170-SM-P-TR', symbol='Samtec_TW-04-02-L-D-170-SM-P-TR',
          footprint='Samtec_TW-04-02-xx-D-170-SM_2x04_P2.00mm', record='rec-tw-04-02-l-d-170-sm-p-tr',
          pad_along=1.02, outer_span=7.57, inner_gap=3.94, body=(8.00, 4.00, 4.32), body_tol=0.25, post_top=7.85,
          post=0.50, tool_version='1', url='https://suddendocs.samtec.com/prints/tw-xx-xx-xxx-x-xxx-sm-xxx-xx-x-xx-mkt.pdf',
          sources=(TW_PRINT, TW_LAYOUT, TW_CATALOGUE))


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if CHECK:
        if not path.exists() or path.read_text() != content:
            raise SystemExit(f'Samtec EL joint asset drift: {path.relative_to(ROOT)}')
    else:
        path.write_text(content)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def g(v):
    return f'{round(v, 4):g}'


def columns():
    """Column k = 1..4 centre x, from -3 to +3."""
    return [-(N - 1) * PITCH / 2 + PITCH * (k - 1) for k in range(1, N + 1)]


def socket_pins():
    """Print CT fig 1 top view: 01 (lower row, +y) and 02 (upper row, -y) at the right end (+x); numbering rises
    column by column toward -x (Samtec convention beyond 02; UNSOURCED, first-article item)."""
    xs = columns()[::-1]
    return {**{2 * k + 1: (xs[k], +1) for k in range(N)}, **{2 * k + 2: (xs[k], -1) for k in range(N)}}


def stacker_pins():
    """Print DA -D view and layout C fig 2: 01 lower left (+y, -x), 02 upper left, rising toward +x."""
    xs = columns()
    return {**{2 * k + 1: (xs[k], +1) for k in range(N)}, **{2 * k + 2: (xs[k], -1) for k in range(N)}}


def socket_geometry():
    pw, pl = CLT['pad']
    pl = round(pl - CLT['npth_side_trim'], 4)
    pad_y = round(CLT['outer_span'] / 2 - pl / 2, 4)
    pads = {p: (x, s * pad_y) for p, (x, s) in socket_pins().items()}
    holes = [(x, s * CLT['hole_line']) for x, s in socket_pins().values()]
    return pads, (pw, pl), holes


def stacker_geometry():
    across = (TW['outer_span'] - TW['inner_gap']) / 2
    pad_y = (TW['outer_span'] + TW['inner_gap']) / 4
    pads = {p: (x, s * pad_y) for p, (x, s) in stacker_pins().items()}
    contacts = {p: (x, s * PITCH / 2) for p, (x, s) in stacker_pins().items()}
    return pads, (TW['pad_along'], across), contacts


def envelope_box(part, pad_size, pads):
    """land-patterns.json rule: outer extent of copper and body (with its length tolerance), grown by 0.25 mm."""
    half_across = max(abs(y) for _, y in pads.values()) + pad_size[1] / 2
    half_len = max(max(abs(x) for x, _ in pads.values()) + pad_size[0] / 2, (part['body'][0] + part['body_tol']) / 2)
    return (-half_len - GROWTH, -half_across - GROWTH, half_len + GROWTH, half_across + GROWTH)


def symbol(part, value_note):
    name = part['symbol']
    lines = ['(kicad_symbol_lib', '  (version 20231120)', '  (generator "kicad_symbol_editor")', '  (generator_version "8.0")',
             f'  (symbol "{name}"', '    (in_bom yes) (on_board yes)']
    props = [('Reference', 'J'), ('Value', name), ('Footprint', f'{LIB}:{part["footprint"]}'), ('Datasheet', part['url']),
             ('MPN', part['part']), ('Manufacturer', 'Samtec'), ('LCSC', ''), ('Description', value_note)]
    for idx, (k, v) in enumerate(props):
        lines.append(f'    (property "{k}" "{v}" (at 0 {-(7.62 + idx * 2.54):g} 0) (effects (font (size 1.27 1.27))'
                     + (' hide' if idx > 1 else '') + '))')
    lines.append(f'    (symbol "{name}_0_1"')
    lines.append('      (rectangle (start -5.08 5.08) (end 5.08 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))')
    for k in range(N):
        y = 3.81 - 2.54 * k
        lines.append(f'      (pin passive line (at -7.62 {y:g} 0) (length 2.54) (name "{2 * k + 1}" (effects (font (size 1 1)))) '
                     f'(number "{2 * k + 1}" (effects (font (size 1 1)))))')
        lines.append(f'      (pin passive line (at 7.62 {y:g} 180) (length 2.54) (name "{2 * k + 2}" (effects (font (size 1 1)))) '
                     f'(number "{2 * k + 2}" (effects (font (size 1 1)))))')
    lines += ['    )', '  )', ')']
    return '\n'.join(lines) + '\n'


def fab_rect(length, width):
    return (f'  (fp_rect (start {g(-length / 2)} {g(-width / 2)}) (end {g(length / 2)} {g(width / 2)}) '
            '(stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))')


def socket_footprint():
    pads, size, holes = socket_geometry()
    box = envelope_box(CLT, size, pads)
    lines = [f'(footprint "{CLT["footprint"]}"', '  (version 20240108)', '  (generator "samtec-el-joint")', '  (layer "F.Cu")', '  (attr smd)',
             f'  (descr "{CLT["part"]}; Samtec layout J fig 5 bottom entry / pass through and print CT; mating face up in this view, '
             'placed on EL B.Cu; pin 1 at +x +y (print 01 mark), 2 at +x -y; eight 0.86 +0.05/-0 mm NPTH, no -A holes; '
             'DS-308 project deviation from Samtec layout rev J fig 5: pads 0.07 mm shorter on the NPTH side")',
             '  (property "Reference" "J" (at 0 -4.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
             f'  (property "Value" "{CLT["footprint"]}" (at 0 4.6 0) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))',
             f'  (property "ProjectCourtyardMinimumBox" "{" ".join(g(v) for v in box)}" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1)) hide))',
             fab_rect(CLT['body'][0], CLT['body'][1]),
             '  (fp_circle (center 3.6 1.6) (end 3.8 1.6) (stroke (width 0.1) (type default)) (fill solid) (layer "F.Fab"))']
    for p in sorted(pads):
        x, y = pads[p]
        lines.append(f'  (pad "{p}" smd rect (at {g(x)} {g(y)}) (size {g(size[0])} {g(size[1])}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    for x, y in holes:
        lines.append(f'  (pad "" np_thru_hole circle (at {g(x)} {g(y)}) (size {g(CLT["hole"])} {g(CLT["hole"])}) (drill {g(CLT["hole"])}) (layers "*.Cu" "*.Mask"))')
    lines.append(f'  (model "${{KIPRJMOD}}/../../footprints/kicad/{LIB}.3dshapes/{CLT["footprint"]}.wrl" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    lines.append(')')
    return '\n'.join(lines) + '\n', box


def stacker_footprint():
    pads, size, _ = stacker_geometry()
    box = envelope_box(TW, size, pads)
    lines = [f'(footprint "{TW["footprint"]}"', '  (version 20240108)', '  (generator "samtec-el-joint")', '  (layer "F.Cu")', '  (attr smd)',
             f'  (descr "{TW["part"]}; Samtec layout C fig 2 and print DA; posts up, placed on the P tab F.Cu; pin 1 at -x +y '
             '(print 01), 2 at -x -y; no -A or -LC holes; post top 7.85 mm above the seating plane (datum ASSUMED, DS-297)")',
             '  (property "Reference" "J" (at 0 -4.9 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
             f'  (property "Value" "{TW["footprint"]}" (at 0 5.3 0) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))',
             f'  (property "ProjectCourtyardMinimumBox" "{" ".join(g(v) for v in box)}" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1)) hide))',
             fab_rect(TW['body'][0], TW['body'][1]),
             '  (fp_circle (center -3.6 1.6) (end -3.4 1.6) (stroke (width 0.1) (type default)) (fill solid) (layer "F.Fab"))']
    for p in sorted(pads):
        x, y = pads[p]
        lines.append(f'  (pad "{p}" smd rect (at {g(x)} {g(y)}) (size {g(size[0])} {g(size[1])}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    lines.append(f'  (model "${{KIPRJMOD}}/../../footprints/kicad/{LIB}.3dshapes/{TW["footprint"]}.wrl" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    lines.append(')')
    return '\n'.join(lines) + '\n', box


def prism(x0, y0, x1, y1, z0, z1, color):
    # KiCad WRL coordinates are 2.54 mm per unit; footprint +y is model -y. Nominal envelopes, not exact solids.
    u = 2.54
    xa, xb, ya, yb, za, zb = x0 / u, x1 / u, -y1 / u, -y0 / u, z0 / u, z1 / u
    pts = [(xa, ya, za), (xb, ya, za), (xb, yb, za), (xa, yb, za), (xa, ya, zb), (xb, ya, zb), (xb, yb, zb), (xa, yb, zb)]
    return ('Shape { appearance Appearance { material Material { diffuseColor ' + color + ' } } geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ '
            + ', '.join(' '.join(f'{v:.6f}' for v in p) for p in pts)
            + ' ] } coordIndex [ 0,1,2,3,-1,4,7,6,5,-1,0,4,5,1,-1,1,5,6,2,-1,2,6,7,3,-1,3,7,4,0,-1 ] } }\n')


def socket_model():
    length, width, height = CLT['body']
    return '#VRML V2.0 utf8\n' + prism(-length / 2, -width / 2, length / 2, width / 2, 0, height, '0.12 0.12 0.12')


def stacker_model():
    length, width, a = TW['body']
    half = (N - 1) * PITCH / 2 + TW['post'] / 2
    posts = prism(-half, -PITCH / 2 - TW['post'] / 2, half, PITCH / 2 + TW['post'] / 2, a, TW['post_top'], '0.85 0.7 0.3')
    return '#VRML V2.0 utf8\n' + prism(-length / 2, -width / 2, length / 2, width / 2, 0, a, '0.12 0.12 0.12') + posts


def receipt(part, asset_id, files, reason, params, remaining):
    # tool_version is per part: version 2 changes only the socket (DS-308); the stacker output is byte-equal to version 1.
    srcs = {p: h for p, h in part['sources']}
    return {'receipt_version': 1,
            'identity': {'asset_id': asset_id, 'record_id': part['record'], 'manufacturer': 'Samtec', 'mpn': part['part'],
                         'package': part['footprint'], 'variant_notes': 'Exact code; options not ordered (-A, -LC) are left out'},
            'acquisition': {'provider': 'manufacturer prints and recommended layouts retained in circuit-dev-resources', 'library_release_tag': None,
                            'source_url': part['url'], 'acquired_on': '2026-11-14', 'original_filenames': [p.split('/')[-1] for p in srcs], 'sha256': srcs},
            'representation': {'files': [str(p.relative_to(ROOT)) for p in files], 'formats': ['kicad_sym', 'kicad_mod', 'wrl'],
                               'units': 'footprint mm; WRL 2.54 mm per unit', 'original_paths': list(srcs)},
            'fidelity': {'class': 'derived', 'reason': reason,
                         'evidence': ['Samtec prints and layouts visually inspected (raster pages) and transcribed in scripts/libgen/gen_samtec_el_joint.py']},
            'derivation': {'derived': True, 'input_sha256': srcs, 'output_sha256': {str(p.relative_to(ROOT)): sha(p) for p in files},
                           'tool': 'scripts/libgen/gen_samtec_el_joint.py', 'tool_version': part['tool_version'], 'parameters': params},
            'cad_use': {'symbol': f'{LIB}:{part["symbol"]}', 'footprint': f'{LIB}:{part["footprint"]}',
                        'model_path': f'${{KIPRJMOD}}/../../footprints/kicad/{LIB}.3dshapes/{part["footprint"]}.wrl', 'transform': None, 'seating_plane': None},
            'checks': {'performed': ['figure transcription', 'courtyard against the stack-candidate.json envelope'],
                       'remaining_physical_checks': remaining}}


def deviation():
    pw, pl = CLT['pad']
    trim = CLT['npth_side_trim']
    return {'decision': 'DS-308', 'statement': 'project deviation from Samtec layout rev J fig 5 (owner decision, option B)',
            'vendor_value': {'pad': [pw, pl], 'pad_centre': round(CLT['outer_span'] / 2 - pl / 2, 4),
                             'npth_side_edge': round(CLT['outer_span'] / 2 - pl, 4), 'outer_span': CLT['outer_span']},
            'project_value': {'pad': [pw, round(pl - trim, 4)], 'pad_centre': round(CLT['outer_span'] / 2 - (pl - trim) / 2, 4),
                              'npth_side_edge': round(CLT['outer_span'] / 2 - pl + trim, 4), 'outer_span': CLT['outer_span'],
                              'npth_side_trim': trim},
            'pad_to_own_npth': {'vendor': round(CLT['outer_span'] / 2 - pl - CLT['hole_line'] - CLT['hole'] / 2, 4),
                                'project': round(CLT['outer_span'] / 2 - pl + trim - CLT['hole_line'] - CLT['hole'] / 2, 4)},
            'sources': [{'path': p, 'sha256': h} for p, h in (CLT_LAYOUT, CLT_PRINT)]}


def main():
    global CHECK
    CHECK = sys.argv[1:] == ['--check']
    out = {}
    for part, fp_fn, model_fn, note in ((CLT, socket_footprint, socket_model, 'EL-to-P joint socket, bottom entry, 2x4, 2.00 mm'),
                                        (TW, stacker_footprint, stacker_model, 'EL-to-P joint board stacker, 2x4, 2.00 mm, -170')):
        sp = ROOT / f'symbols/src/{part["symbol"]}.kicad_sym'
        fpp = ROOT / f'footprints/kicad/{LIB}.pretty/{part["footprint"]}.kicad_mod'
        mp = ROOT / f'footprints/kicad/{LIB}.3dshapes/{part["footprint"]}.wrl'
        text, box = fp_fn()
        fp_text = rewrite(text)
        write(sp, symbol(part, note)); write(fpp, fp_text); write(mp, model_fn())
        out[part['part']] = {'files': (sp, fpp, mp), 'box': box, 'courtyard': courtyard_box(fp_text)}
    s_pads, s_size, s_holes = socket_geometry()
    t_pads, t_size, t_contacts = stacker_geometry()
    rc = {'clt-104-02-l-d-be-k-tr-layout-derived':
          receipt(CLT, 'clt-104-02-l-d-be-k-tr-layout-derived', out[CLT['part']]['files'],
                  'Pads and NPTH holes from layout J fig 5 (bottom entry) with fig 1 for the unchanged pad width and outer span; body prism from print CT; pin numbering from the 01/02 marks of print CT fig 1 with the Samtec sequence beyond 02 (UNSOURCED). DS-308: project deviation from Samtec layout rev J fig 5, each pad shortened 0.07 mm on the NPTH side (1.33 mm across, edge 1.63 mm, outer edge 2.96 mm kept) so the pad to its own NPTH is 0.20 mm.',
                  {'figures': ['layout J sheet 5 fig 5', 'layout J sheet 1 fig 1', 'print CT sheet 1 fig 1 and section A-A'],
                   'view': 'mating face up; placed on EL B.Cu', 'pin1': '+x +y',
                   'project_deviation': deviation()},
                  ['top entry of the stacker post through the -BE body', 'mated height and numbering on a coupon', 'removal of the -K film before mating']),
          'tw-04-02-l-d-170-sm-p-tr-layout-derived':
          receipt(TW, 'tw-04-02-l-d-170-sm-p-tr-layout-derived', out[TW['part']]['files'],
                  'Pads from layout C fig 2 (pad across derived from span and gap); body and post prisms from print DA fig 1 and table 1 with the catalogue -02 OAL; post-top datum ASSUMED (DS-297).',
                  {'figures': ['layout C sheet 2 fig 2', 'print DA sheet 1 fig 1, -D view and table 1', 'catalogue F-226 -02 row'],
                   'view': 'posts up; placed on the P tab F.Cu', 'pin1': '-x +y'},
                  ['post-top height above the seating plane', 'mated height and numbering on a coupon', 'removal of the -P pad before mating'])}
    for asset_id, r in rc.items():
        write(ROOT / f'circuit/cad-receipts/{asset_id}.receipt.json', json.dumps(r, indent=2, ensure_ascii=False) + '\n')
    record = {'schema_version': 1, 'status': 'layout-derived nominal geometry for the EL-to-P joint (brief C stage 2, DS-297); unvalidated draft; physical fit NOT RUN',
              'courtyard_rule': {'growth_mm': GROWTH, 'source': 'design/stack/connectors/land-patterns.json courtyard_growth_mm'},
              'parts': [
                  {'role': 'socket (EL B.Cu)', 'mpn': CLT['part'], 'symbol': CLT['symbol'], 'footprint': CLT['footprint'],
                   'sources': [{'path': p, 'sha256': h} for p, h in CLT['sources']],
                   'pads': {str(p): [round(x, 4), round(y, 4)] for p, (x, y) in sorted(s_pads.items())}, 'pad_size': list(s_size),
                   'npth': {'diameter': CLT['hole'], 'tolerance': '+0.05/-0.00', 'centres': [[round(x, 4), round(y, 4)] for x, y in s_holes]},
                   'body': {'length': CLT['body'][0], 'length_tolerance': CLT['body_tol'], 'width': CLT['body'][1], 'height': CLT['body'][2]},
                   'courtyard': [round(v, 4) for v in out[CLT['part']]['courtyard']], 'project_deviation': deviation()},
                  {'role': 'stacker (P tab F.Cu)', 'mpn': TW['part'], 'symbol': TW['symbol'], 'footprint': TW['footprint'],
                   'sources': [{'path': p, 'sha256': h} for p, h in TW['sources']],
                   'pads': {str(p): [round(x, 4), round(y, 4)] for p, (x, y) in sorted(t_pads.items())}, 'pad_size': [round(v, 4) for v in t_size],
                   'post_centres': {str(p): [round(x, 4), round(y, 4)] for p, (x, y) in sorted(t_contacts.items())},
                   'body': {'length': TW['body'][0], 'length_tolerance': TW['body_tol'], 'width': TW['body'][1], 'space_option_A': TW['body'][2],
                            'post_top': TW['post_top'], 'post_top_datum': 'ASSUMED (DS-297)'},
                   'courtyard': [round(v, 4) for v in out[TW['part']]['courtyard']]}],
              'orientation': 'socket footprint drawn mating face up (placed flipped on EL B.Cu); stacker footprint drawn posts up (P F.Cu); site anchor and per-site pin tables live in the variant study'}
    write(ROOT / 'design/connectors/samtec-el-joint.json', json.dumps(record, indent=2, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
