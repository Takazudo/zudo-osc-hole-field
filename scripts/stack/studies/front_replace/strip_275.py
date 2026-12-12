"""DS-275 front-face check: on a 0.05 mm grid, the clear front-face area (the step 0 obstacles on the front, locked
front courtyards grown by 1.0 mm, before the opening) is tested for a free axis-aligned box of S x 7.5 mm, either way
round, for S from 5.0 to 6.0 mm. Beside it, the courtyard boxes of every front-face IC of 30 mm2 or more.
Host python. Usage: strip_275.py BOARD EXTRACT.json RULE_AREAS.json OUT.json"""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import screen as S  # noqa: E402

F = C.F
FINE = 0.05


def main(board, extract, rule_areas_p, out):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    rear, front, rules = S.obstacles(board, d, fps, C.jload(rule_areas_p)['rule_areas'])
    C.STEP = FINE
    R = S.Raster(outline)
    m = R.mask(front + rules['F'])[0]
    rows = []
    for s_mm in (5.0, 5.25, 5.5, 5.75, 6.0):
        s, L = int(round(s_mm / FINE)), int(round(7.5 / FINE))
        ok = bool(ndimage.binary_erosion(m, np.ones((s, L), bool)).any() or ndimage.binary_erosion(m, np.ones((L, s), bool)).any())
        rows.append({'short_mm': s_mm, 'long_mm': 7.5, 'clear_box_exists': ok})
    ics = []
    for f in fps:
        if C.movable(f) and f['ref'].startswith('U') and not f['back']:
            r = C.rect_panel(f)
            w, h = r[2] - r[0], r[3] - r[1]
            if w * h >= 30.0:
                ics.append({'ref': f['ref'], 'block': f['fields'].get('Block'), 'package': C.pkg(f),
                            'courtyard_mm': [round(min(w, h), 3), round(max(w, h), 3)]})
    C.write(out, {'board': board, 'rule': __doc__.split('Host python')[0].strip(), 'grid_mm': FINE, 'boxes': rows,
                  'large_front_ics': sorted(ics, key=lambda x: x['ref'])})
    print(board, rows, len(ics))


if __name__ == '__main__':
    main(*sys.argv[1:5])
