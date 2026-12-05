"""Run 2 planning inputs: per (function, face) need and today's centroid, and a free-area map per face (PGM, then
PNG via ImageMagick) for drawing the area plan by hand. Usage: plan_map.py EXTRACT OUTDIR"""
import json
import subprocess
# ImageMagick writes the creation time (tIME chunk, date:* text); left out so a re-run is byte-identical (DS-254)
PNG_NO_TIME = ['+set', 'date:create', '+set', 'date:modify', '+set', 'date:timestamp', '-define', 'png:exclude-chunk=time']
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_rows as K  # noqa: E402


def kept_face(b):
    return b.get('single') and b['ic'].th or (b.get('single') and b['ic'].fp.startswith('Potentiometer') and b['ic'].ref in K_OWNED)


K_OWNED = set()


CELL_FILL = 0.72
NEED_MARGIN = 1.05   # DS-245 (3): measured need plus 5 % (ASSUMED designer allowance)


def main(extract, outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    c = K.setup(extract, K.HERE / K.RESITE)
    m, blocks, base = c['m'], c['blocks'], c['base']
    K_OWNED.update(m.owner)
    rows = defaultdict(lambda: {'need_mm2': 0.0, 'ics': 0, 'parts': 0, 'xy': [], 'kept_face_parts': 0, 'ic_cells': [],
                                'band_extra_mm2': 0.0, 'cells_mm2': 0.0, 'cell_h': 0.0, 'cell_w': 0.0})
    for b in blocks:
        if b['fixed_ic']:
            if K.RUN2C and b['ic'].ref in K.HAND_FIXED:
                # DS-245: the hand-placed U6101 needs no area; its own parts do
                key = (b['function'], b['face'])
                for p in b['parts']:
                    rows[key]['need_mm2'] += p.area_grown() * K.ALLOW
                    rows[key]['parts'] += 1
                    rows[key]['xy'].append(p.xy0)
            continue
        key = (b['function'], b['face'])
        if b.get('single') and b['ic'].ref in m.owner:
            rows[key]['kept_face_parts'] += 1
            continue
        for p in [b['ic']] + b['parts']:
            rows[key]['need_mm2'] += p.area_grown() * K.ALLOW
            rows[key]['parts'] += 1
            rows[key]['xy'].append(p.xy0)
        if not b.get('single'):
            rows[key]['ics'] += 1
            # R2: the IC's reserved cell (IC, two 3.0 mm bands, row gaps as in k_rows.cells_for) replaces the need of the
            # IC and of its rule 1 capacitors, which sit in the bands
            e = K.ext_rect(b['ic'], (0, 0, 0, b['face'] == 'B'))
            cell = (e[2] - e[0] + 0.6) * (e[3] - e[1] + 0.5)
            inside = b['ic'].area_grown() * K.ALLOW + sum(q.area_grown() * K.ALLOW for q in b['parts'] if m.rule.get(q.ref) == 1)
            rows[key]['band_extra_mm2'] += max(0.0, cell - inside)
            rows[key]['cells_mm2'] += cell
            rows[key]['cell_h'] = max(rows[key]['cell_h'], e[3] - e[1] + 0.5)
            rows[key]['cell_w'] = max(rows[key]['cell_w'], e[2] - e[0] + 0.5)
    tab = []
    for (f, face), v in sorted(rows.items()):
        xy = np.array(v['xy']) if v['xy'] else np.zeros((1, 2))
        tab.append({'function': f, 'face': face, 'need_mm2': round(v['need_mm2'], 1),
                    'cells_mm2': round(v['cells_mm2'], 1), 'cell_max_mm': [round(v['cell_w'], 2), round(v['cell_h'], 2)],
                    # rows of cells cannot be packed past about CELL_FILL of an area with fixing holes and through-hole
                    # pads in it (run 2 trial: IC-dense areas over this overflowed), so the cells set a floor on the area
                    'need_with_bands_mm2': round((v['need_mm2'] + v['band_extra_mm2']) * NEED_MARGIN if K.RUN2C else
                                                 max(v['need_mm2'] + v['band_extra_mm2'], v['cells_mm2'] / CELL_FILL), 1), 'ics': v['ics'], 'parts': v['parts'],
                    'kept_face_parts': v['kept_face_parts'],
                    'today_centroid': [round(float(xy[:, 0].mean()), 1), round(float(xy[:, 1].mean()), 1)],
                    'today_bbox': [round(float(np.percentile(xy[:, 0], 10)), 1), round(float(np.percentile(xy[:, 1], 10)), 1),
                                   round(float(np.percentile(xy[:, 0], 90)), 1), round(float(np.percentile(xy[:, 1], 90)), 1)]})
    (out / 'plan-inputs.json').write_text(json.dumps({'sizing': c['sizing'], 'reservation_area': c['res_area'],
                                                     'functions': tab}, indent=1) + '\n')
    for face in 'FB':
        occ = base[face]
        img = np.where(occ, 90, 255).astype(np.uint8)[::2, ::2]
        for x in range(0, img.shape[1], 50):
            img[:, x] = np.minimum(img[:, x], 200)
        for y in range(0, img.shape[0], 50):
            img[y, :] = np.minimum(img[y, :], 200)
        pgm = out / f'free-{face}.pgm'
        with open(pgm, 'wb') as fh:
            fh.write(f'P5 {img.shape[1]} {img.shape[0]} 255\n'.encode())
            fh.write(img.tobytes())
        subprocess.run(['convert', str(pgm)] + PNG_NO_TIME + [str(out / f'free-{face}.png')], check=True)
    for t in tab:
        print(t['function'], t['face'], t['need_mm2'], t['ics'], t['parts'], t['kept_face_parts'], t['today_centroid'], t['today_bbox'])
    print(c['sizing'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
