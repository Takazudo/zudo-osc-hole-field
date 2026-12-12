#!/usr/bin/env python3
"""Generate Hirose FH12-nS-0.5SH(55) bottom-contact SMT assets from the Hirose FH12 catalogue figures.

The catalogue is kept in the private circuit-dev-resources repository (not here), so this generator carries the
transcribed figures and the source hash instead of reading the PDF."""
from __future__ import annotations
import hashlib
import json
import sys
from gen_courtyards import rewrite
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = 'zudo-osc-hole-field'
SRC = 'circuit-dev-resources:hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf'
SRC_SHA = '9f056f58ff000739633cc3cb7697ba185967083dcf1429b7ab10783b3f55bac5'
URL = 'https://www.hirose.com/en/product/series/FH12'
LCSC = {8: 'C597995', 14: 'C5378715', 26: 'C202113', 40: 'C202114'}
SIZES = (8, 14, 26, 40)
# Catalogue p. 11 land: signal 0.3 x 1.3 at 0.5 pitch; metal-fitting tab 1.8 x 2.2; 1.5 gap between the two rows.
# Signal row centre y = -1.85, tab centre y = +1.4 (5.0 mm chain from -2.5 to +2.5). Identical to the KiCad 10.0.6
# library Connector_FFC-FPC Hirose_FH12-nS-0.5SH footprints (checked once; not copied).
SIG = (0.3, 1.3, -1.85)
TAB = (1.8, 2.2, 1.4)
# Catalogue p. 4: body length C = 0.5 n + 4.1, depth 5.6 to the lead tips (ASSUMED at the pad outer end y = -2.5),
# height 2.0 mm (Note 5). The cable enters and the actuator lifts on the +y side (pp. 4 and 17).
DEPTH, HEIGHT, LEAD_Y = 5.6, 2.0, -2.5
CHECK = False


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if CHECK:
        if not path.exists() or path.read_text() != content:
            raise SystemExit(f'FH12 asset drift: {path.relative_to(ROOT)}')
    else:
        path.write_text(content)


def dump(path, value):
    write(path, json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def names(n):
    return f'Hirose_FH12-{n}S-0.5SH', f'Hirose_FH12-{n}S-0.5SH_Horizontal', f'FH12-{n}S-0.5SH(55)'


def rect(x1, y1, x2, y2, layer):
    return f'  (fp_rect (start {x1:g} {y1:g}) (end {x2:g} {y2:g}) (stroke (width 0.05) (type default)) (fill none) (layer "{layer}"))'


def symbol(n):
    name, fp, mpn = names(n)
    lines = ['(kicad_symbol_lib', '  (version 20231120)', '  (generator "kicad_symbol_editor")', '  (generator_version "8.0")', f'  (symbol "{name}"', '    (in_bom yes) (on_board yes)']
    props = [('Reference', 'J'), ('Value', name), ('Footprint', f'{LIB}:{fp}'), ('Datasheet', URL), ('MPN', mpn), ('Manufacturer', 'Hirose'), ('LCSC', LCSC[n])]
    for idx, (k, v) in enumerate(props):
        lines.append(f'    (property "{k}" "{v}" (at 0 {-((n + 1) * 1.27 + 2.54 + idx * 2.54):g} 0) (effects (font (size 1.27 1.27))' + (' hide' if idx > 1 else '') + '))')
    h = (n + 1) * 1.27
    lines.append(f'    (symbol "{name}_0_1"')
    lines.append(f'      (rectangle (start -5.08 {h:g}) (end 5.08 {-h:g}) (stroke (width 0.254) (type default)) (fill (type background)))')
    for i in range(1, n + 1):
        y = (n + 1 - 2 * i) * 1.27
        lines.append(f'      (pin passive line (at -7.62 {y:g} 0) (length 2.54) (name "{i}" (effects (font (size 1 1)))) (number "{i}" (effects (font (size 1 1)))))')
    for j in (1, 2):
        lines.append(f'      (pin passive line (at 7.62 {2.54 - j * 2.54:g} 180) (length 2.54) (name "MOUNT" (effects (font (size 1 1)))) (number "MP{j}" (effects (font (size 1 1)))))')
    lines += ['    )', '  )', ')']
    return '\n'.join(lines) + '\n'


def footprint(n):
    _, fp, mpn = names(n)
    a = 0.5 * (n - 1)
    c = 0.5 * n + 4.1
    tab_x = a / 2 + 1.9          # catalogue p. 11: B = A + 5.6, C(land) = A + 2.0, tab 1.8 wide
    lines = [f'(footprint "{fp}"', '  (version 20240108)', '  (generator "hirose-fh12-catalogue")', '  (layer "F.Cu")', '  (attr smd)',
             f'  (descr "{mpn}; Hirose FH12 catalogue p. 4 body and p. 11 land; bottom contact; cable entry and actuator at +y; pin 1 at -x")',
             '  (property "Reference" "J" (at 0 -4 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
             f'  (property "Value" "{fp}" (at 0 5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
             rect(-c / 2, LEAD_Y, c / 2, LEAD_Y + DEPTH, 'F.Fab')]
    for i in range(1, n + 1):
        lines.append(f'  (pad "{i}" smd rect (at {-a / 2 + 0.5 * (i - 1):g} {SIG[2]:g}) (size {SIG[0]:g} {SIG[1]:g}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    for j, s in ((1, -1), (2, 1)):
        lines.append(f'  (pad "MP{j}" smd rect (at {s * tab_x:g} {TAB[2]:g}) (size {TAB[0]:g} {TAB[1]:g}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    lines.append(f'  (model "${{KIPRJMOD}}/../../footprints/kicad/{LIB}.3dshapes/{fp}.wrl" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    lines.append(')')
    return '\n'.join(lines) + '\n'


def model(n):
    # KiCad WRL coordinates are 2.54 mm per unit; footprint +y is model -y. Nominal body prism, not an exact solid.
    c = 0.5 * n + 4.1
    x = c / 5.08; ya = -(LEAD_Y + DEPTH) / 2.54; yb = -LEAD_Y / 2.54; z = HEIGHT / 2.54
    pts = [(-x, ya, 0), (x, ya, 0), (x, yb, 0), (-x, yb, 0), (-x, ya, z), (x, ya, z), (x, yb, z), (-x, yb, z)]
    return ('#VRML V2.0 utf8\nShape { appearance Appearance { material Material { diffuseColor 0.85 0.78 0.62 } } geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ '
            + ', '.join(' '.join(f'{v:.6f}' for v in p) for p in pts)
            + ' ] } coordIndex [ 0,1,2,3,-1,4,7,6,5,-1,0,4,5,1,-1,1,5,6,2,-1,2,6,7,3,-1,3,7,4,0,-1 ] } }\n')


def main():
    global CHECK
    CHECK = sys.argv[1:] == ['--check']
    sizes = []
    for n in SIZES:
        name, fp, mpn = names(n)
        sp = ROOT / f'symbols/src/{name}.kicad_sym'
        fpp = ROOT / f'footprints/kicad/{LIB}.pretty/{fp}.kicad_mod'
        mp = ROOT / f'footprints/kicad/{LIB}.3dshapes/{fp}.wrl'
        write(sp, symbol(n)); write(fpp, rewrite(footprint(n))); write(mp, model(n))
        a = 0.5 * (n - 1)
        sizes.append({'positions': n, 'mpn': mpn, 'lcsc': LCSC[n], 'symbol': name, 'footprint': fp,
                      'catalogue_row_p4': {'A': a, 'C_body_length': 0.5 * n + 4.1},
                      'land_p11': {'A': a, 'B': a + 5.6, 'C': a + 2.0, 'signal_pad': [SIG[0], SIG[1]], 'tab': [TAB[0], TAB[1]], 'row_gap': 1.5}})
        receipt = {'receipt_version': 1,
                   'identity': {'asset_id': f'fh12-{n}s-catalogue-derived', 'record_id': f'rec-fh12-{n}s', 'manufacturer': 'Hirose', 'mpn': mpn, 'package': fp,
                                'variant_notes': 'Standard (not strengthened FH12S) bottom-contact horizontal SMT, gold plated (55)'},
                   'acquisition': {'provider': 'manufacturer-authored catalogue, LCSC-hosted copy retained in circuit-dev-resources', 'library_release_tag': None,
                                   'source_url': URL, 'acquired_on': '2026-11-14', 'original_filenames': ['fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf'], 'sha256': {SRC: SRC_SHA}},
                   'representation': {'files': [str(p.relative_to(ROOT)) for p in (sp, fpp, mp)], 'formats': ['kicad_sym', 'kicad_mod', 'wrl'],
                                      'units': 'footprint mm; WRL 2.54 mm per unit', 'original_paths': [SRC]},
                   'fidelity': {'class': 'derived', 'reason': 'Lands from catalogue p. 11 and body length/depth/height from p. 4; nominal body prism only. Where the 5.0 mm land chain lies inside the 5.6 mm body depth is not dimensioned (ASSUMED: body from the lead-pad outer end).',
                                'evidence': ['Catalogue pp. 4 and 11 visually inspected (Nov.1.2016 issue)', 'Pad positions and sizes equal to the KiCad 10.0.6 library Hirose_FH12 footprints (one-time comparison)']},
                   'derivation': {'derived': True, 'input_sha256': {SRC: SRC_SHA}, 'output_sha256': {str(p.relative_to(ROOT)): sha(p) for p in (sp, fpp, mp)},
                                  'tool': 'scripts/libgen/gen_fh12_connectors.py', 'tool_version': '1',
                                  'parameters': {'pages': [4, 11, 17], 'cable_entry': '+y', 'pin1': '-x', 'model_scope': 'nominal body bounding prism, closed actuator'}},
                   'cad_use': {'symbol': f'{LIB}:{name}', 'footprint': f'{LIB}:{fp}', 'model_path': f'${{KIPRJMOD}}/../../footprints/kicad/{LIB}.3dshapes/{fp}.wrl', 'transform': None, 'seating_plane': None},
                   'checks': {'performed': ['catalogue figure transcription', 'pad comparison against the KiCad 10.0.6 library footprint'],
                              'remaining_physical_checks': ['open-actuator height and swing', 'finger access at the latch lip', 'body position over the lands', 'FFC retention']}}
        dump(ROOT / f'circuit/cad-receipts/fh12-{n}s-catalogue-derived.receipt.json', receipt)
    dump(ROOT / 'design/connectors/hirose-fh12.json', {
        'schema_version': 1,
        'source': {'path': SRC, 'sha256': SRC_SHA, 'title': '0.5 mm and 1 mm Pitch FPC/FFC Connectors FH12 Series', 'issue': 'Nov.1.2016 (page footer)', 'url': URL},
        'sizes': sizes,
        'orientation': 'cable entry, actuator and latch lip on the +y (cable) side; signal leads at -y; bottom contact: cable conductors face the board',
        'status': 'catalogue-derived nominal geometry; physical fit NOT RUN'})


if __name__ == '__main__':
    main()
