"""Run 2 area plan from a hand-written layout (area-plan-run2-layout.json): the executor chooses, per face, the
bands (rectangles inside the outline) and the left-to-right or top-to-bottom order of functions in each band.
This script only computes where each cut falls so that every area gets free area in proportion to its need,
with a channel between areas, and reports each area's free/need ratio and short side.
Usage: draft_plan2.py LAYOUT PLAN_INPUTS OUT_PLAN [PICTURE.png]"""
import json
import subprocess
# ImageMagick writes the creation time (tIME chunk, date:* text); left out so a re-run is byte-identical (DS-254)
PNG_NO_TIME = ['+set', 'date:create', '+set', 'date:modify', '+set', 'date:timestamp', '-define', 'png:exclude-chunk=time']
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_rows as K  # noqa: E402


def free_area(ii, r):
    x0, y0, x1, y1 = K.cells(r)
    return float(ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]) * K.RES * K.RES


USABLE_MM = 8.0


def main(layout_path, inputs_path, out_path, pic=None):
    lay = json.loads(Path(layout_path).read_text())
    inp = json.loads(Path(inputs_path).read_text())
    # R1/R2: areas are sized to the need including each IC's reserved cell and bands (plan_map.py)
    need = {(f['function'], f['face']): f.get('need_with_bands_mm2', f['need_mm2']) for f in inp['functions']}
    cell_max = {(f['function'], f['face']): f.get('cell_max_mm', [0.0, 0.0]) for f in inp['functions']}
    ch = lay['channel_mm']
    c = K.setup(K.ROOT / '.circuit-cache/mc04-k-replace/k-before.json', K.HERE / K.RESITE)
    base = c['base']
    areas, problems = [], []
    seen = set()
    from scipy.ndimage import maximum_filter, minimum_filter
    for face in 'FB':
        # usable free area: free raster opened by a USABLE_MM square, so fixing holes and through-hole pads also take
        # the slivers around them that no IC cell can use (run 2 trial: areas cut up by them overflowed)
        k = int(round(USABLE_MM / K.RES))
        free = (~base[face]).astype(np.uint8)
        opened = maximum_filter(minimum_filter(free, size=k, mode='constant', cval=0), size=k, mode='constant', cval=0) > 0
        ii = K.integral(opened)
        def gneed(node):
            if isinstance(node, str):
                return need[(node, face)]
            return sum(gneed(ch_) * node.get('weights', {}).get(ch_ if isinstance(ch_, str) else '', 1.0) for ch_ in node['functions'])

        def split(node, R, band_name, outer, chb=None):
            chb = ch if chb is None else chb
            ax = 0 if node['split'] == 'x' else 1
            items = node['functions']
            w = [gneed(it) * (node.get('weights', {}).get(it, 1.0) if isinstance(it, str) else it.get('weight', 1.0)) for it in items]
            tot = sum(w)
            total_free = free_area(ii, R)
            cuts = [R[ax]]
            acc = 0.0
            for i in range(len(items) - 1):
                acc += w[i]
                lo, hi = R[ax], R[ax + 2]
                for _ in range(40):
                    mid = (lo + hi) / 2
                    r = list(R)
                    r[ax + 2] = mid
                    if free_area(ii, r) < acc / tot * total_free:
                        lo = mid
                    else:
                        hi = mid
                cuts.append(round((lo + hi) / 2, 1))
            cuts.append(R[ax + 2])
            for i, it in enumerate(items):
                r = list(R)
                r[ax] = cuts[i] + (chb / 2 if i > 0 else 0.0)
                r[ax + 2] = cuts[i + 1] - (chb / 2 if i < len(items) - 1 else 0.0)
                r = [round(v, 1) for v in r]
                if not isinstance(it, str):
                    split(it, r, band_name, False, chb)
                    continue
                f = it
                fa = free_area(ii, r)
                n = need[(f, face)]
                short = min(r[2] - r[0], r[3] - r[1])
                inside = K.Polygon(K.OUTLINE).buffer(-K.EDGE, join_style=2).contains(K.box(*r)) and not K.box(*r).intersects(K.box(*K.CUT))
                areas.append({'function': f, 'face': face, 'rect': r, 'need_mm2': n, 'free_mm2': round(fa, 1),
                              'free_over_need': round(fa / n, 3) if n else None, 'short_side_mm': round(short, 1), 'band': band_name})
                if (f, face) in seen:
                    problems.append(f'{f} {face} listed twice')
                seen.add((f, face))
                if short < 12.0:
                    problems.append(f'{f} {face} short side {short:.1f} mm')
                # k_rows runs rows along the long side, so the short side must hold the tallest cell across it
                cw, chh = cell_max.get((f, face), [0.0, 0.0])
                cx = chh if (r[2] - r[0]) >= (r[3] - r[1]) else cw
                if short < cx:
                    problems.append(f'{f} {face} short side {short:.1f} mm under its largest IC cell {cx:.1f} mm')
                if not inside:
                    problems.append(f'{f} {face} not inside the outline')

        for band in lay['faces'][face]:
            B = band['band']
            # DS-245: a band may narrow its channels (3 mm aim, 2 mm minimum); each narrowing is in the layout and reported
            chb = band.get('channel_mm', ch)
            split(band, [B[0] + chb / 2, B[1] + chb / 2, B[2] - chb / 2, B[3] - chb / 2], band['name'], True, chb)
        band_rows = []
    missing = [k for k, v in need.items() if v > 0 and k not in seen and k not in {tuple(x) for x in lay.get('no_area', [])}]
    plan = {'status': 'CANDIDATE area plan, run 2 (DS-243): hand-chosen bands and function order '
                      '(area-plan-run2-layout.json); cut positions computed to need; unvalidated draft; not adopted',
            'frame': 'panel mm (board = panel + (100, 50))', 'channel_mm': ch,
            'layout_file': 'area-plan-run2-layout.json', 'no_area': lay.get('no_area', []), 'edits': lay.get('edits', []),
            'functions': areas, 'problems': problems, 'missing': [list(k) for k in missing]}
    Path(out_path).write_text(json.dumps(plan, indent=1) + '\n')
    for a in sorted(areas, key=lambda a: a['free_over_need'] or 9):
        print(a['face'], a['function'], a['rect'], a['need_mm2'], a['free_mm2'], a['free_over_need'], a['short_side_mm'])
    print('problems', problems, 'missing', missing)
    if pic:
        draw(plan, base, pic)


def draw(plan, base, pic):
    # one picture of the plan alone: both faces side by side, rear mirrored as seen from the rear
    tiles = []
    for face in 'FB':
        img = np.where(base[face], 150, 255).astype(np.uint8)[::2, ::2]
        rgb = np.stack([img, img, img], axis=-1)
        cmds = []
        for a in plan['functions']:
            if a['face'] != face:
                continue
            x0, y0, x1, y1 = [v / 0.2 for v in a['rect']]
            if face == 'B':
                x0, x1 = 1600 - x1, 1600 - x0
            cmds += ['-fill', 'none', '-stroke', '#1f5fbf' if face == 'B' else '#bf1f3f', '-strokewidth', '3',
                     '-draw', f'rectangle {x0:.0f},{y0:.0f} {x1:.0f},{y1:.0f}',
                     '-stroke', 'none', '-fill', 'black', '-pointsize', '26',
                     '-draw', f"text {x0 + 6:.0f},{y0 + 28:.0f} '{a['function']}'",
                     '-pointsize', '18', '-draw', f"text {x0 + 6:.0f},{y0 + 50:.0f} '{a['free_over_need']}'"]
        if face == 'B':
            rgb = rgb[:, ::-1]
        ppm = Path(pic).with_suffix(f'.{face}.ppm')
        with open(ppm, 'wb') as fh:
            fh.write(f'P6 {rgb.shape[1]} {rgb.shape[0]} 255\n'.encode())
            fh.write(np.ascontiguousarray(rgb).tobytes())
        tile = Path(pic).with_suffix(f'.{face}.png')
        title = 'K front (F), panel frame' if face == 'F' else 'K rear (B), seen from the rear (mirrored)'
        subprocess.run(['convert', str(ppm)] + cmds + ['-pointsize', '34', '-fill', 'black', '-draw', f"text 20,40 '{title}'"] + PNG_NO_TIME + [str(tile)], check=True)
        tiles.append(str(tile))
        ppm.unlink()
    subprocess.run(['convert'] + tiles + ['+append'] + PNG_NO_TIME + [pic], check=True)


if __name__ == '__main__':
    main(*sys.argv[1:5])
