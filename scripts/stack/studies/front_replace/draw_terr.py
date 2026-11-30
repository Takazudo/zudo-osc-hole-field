"""Draw DS-275 territories (terr_275.py JSON and label maps): rear on the left (seen from the rear, not mirrored: panel
frame), front on the right. Usable cells white, unusable grey; each territory tinted in its function's colour, with its
start point (+), its centroid (o) and its IC seats (outlined boxes). Header: STOP items. System python3 with Pillow.
Usage: python3 draw_terr.py TERR.json LABELS_PREFIX OUT.png"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCALE = 4
PALETTE = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 160, 160), (240, 50, 230),
           (128, 128, 0), (0, 128, 128), (170, 110, 40), (128, 0, 0), (0, 0, 128), (80, 80, 80), (200, 120, 0), (0, 160, 90),
           (120, 60, 200), (200, 0, 100), (40, 100, 160), (160, 160, 40), (90, 40, 40)]


def main(tp, prefix, out):
    t = json.load(open(tp))
    x0, y0 = t['grid_origin_panel']
    st = t['grid_mm']
    allf = sorted({f for fc in t['faces'].values() for f in fc['functions']})
    col = {f: PALETTE[i % len(PALETTE)] for i, f in enumerate(allf)}
    font = ImageFont.load_default(size=22)
    small = ImageFont.load_default(size=16)
    panels = []
    for face in ('rear', 'front'):
        lab = np.load(f'{prefix}-{face}.npy')
        us = np.load(f'{prefix}-{face}-usable.npy')
        img = np.where(us[..., None], np.array([255, 255, 255], np.uint8), np.array([150, 150, 150], np.uint8)).astype(np.float32)
        fns = t['faces'][face]['functions']
        for k, f in enumerate(fns):
            m = lab == k
            c = np.array(col[f], np.float32)
            img[m] = img[m] * 0.45 + c * 0.55
        im = Image.fromarray(img.astype(np.uint8), 'RGB').resize((lab.shape[1] * SCALE, lab.shape[0] * SCALE), Image.NEAREST)
        dr = ImageDraw.Draw(im)
        for tr in t['faces'][face]['territories']:
            c = col[tr['function']]
            sx, sy = (tr['start_xy'][0] - x0) / st * SCALE, (tr['start_xy'][1] - y0) / st * SCALE
            cx, cy = (tr['centroid_xy'][0] - x0) / st * SCALE, (tr['centroid_xy'][1] - y0) / st * SCALE
            dr.line([(sx - 10, sy), (sx + 10, sy)], fill=(0, 0, 0), width=3)
            dr.line([(sx, sy - 10), (sx, sy + 10)], fill=(0, 0, 0), width=3)
            dr.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], outline=(0, 0, 0), width=3)
            for se in tr['seats']:
                j0, i0, j1, i1 = se['cells']
                dr.rectangle([i0 * SCALE, j0 * SCALE, i1 * SCALE, j1 * SCALE], outline=(0, 0, 0), width=2)
            bad = (['no IC seat anywhere'] if tr['ics_with_no_seat_anywhere_on_face'] else []) + \
                  ([] if tr['all_seated'] or tr['ics_with_no_seat_anywhere_on_face'] else ['IC unseated']) + \
                  (['below 1.00'] if tr['quota'] == 'below 1.00' else [])
            dr.text((cx + 10, cy - 10), tr['function'] + (' STOP: ' + ', '.join(bad) if bad else ''), fill=(0, 0, 0), font=font)
        head = Image.new('RGB', (im.width, 60), (255, 255, 255))
        ImageDraw.Draw(head).text((10, 14), f"{t['board']} {face}: territories (DS-275); + start, o centroid, boxes IC seats",
                                  fill=(0, 0, 0), font=font)
        p = Image.new('RGB', (im.width, im.height + 60), (255, 255, 255))
        p.paste(head, (0, 0))
        p.paste(im, (0, 60))
        panels.append(p)
    W = sum(p.width for p in panels) + 40
    H = max(p.height for p in panels) + 50
    img = Image.new('RGB', (W, H), (255, 255, 255))
    x = 0
    for p in panels:
        img.paste(p, (x, 0))
        x += p.width + 40
    g = t['gate']
    ImageDraw.Draw(img).text((10, H - 40), f"DRAFT, unvalidated; panel frame, rear not mirrored. Round-1 gate: {'PASS' if g['pass'] else 'FAIL'}; "
                             f"{len(g['stops'])} STOP items", fill=(0, 0, 0), font=small)
    img.save(out, optimize=False)


if __name__ == '__main__':
    main(*sys.argv[1:4])
