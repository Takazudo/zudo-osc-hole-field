"""Draw a DS-276 or DS-277 seats-and-patches record (seats_276.py or plan_277.py JSON and label maps): rear on the left (seen from the rear, not
mirrored: panel frame), front on the right. Usable cells white, unusable grey; each function's patch tinted in its
colour and labelled at its centroid; seated ICs outlined black, posed bypass parts outlined blue; ICs named in a STOP
item outlined red and labelled. System python3 with Pillow.
Usage: python3 draw_seats.py SEATS.json LABELS_PREFIX OUT.png"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCALE = 4
PALETTE = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 160, 160), (240, 50, 230),
           (128, 128, 0), (0, 128, 128), (170, 110, 40), (128, 0, 0), (0, 0, 128), (80, 80, 80), (200, 120, 0), (0, 160, 90),
           (120, 60, 200), (200, 0, 100), (40, 100, 160), (160, 160, 40), (90, 40, 40)]


def main(sp, prefix, out):
    t = json.load(open(sp))
    x0, y0 = t['grid_origin_panel']
    st = t['grid_mm']
    allf = sorted({f for fc in t['faces'].values() for f in fc['functions']})
    col = {f: PALETTE[i % len(PALETTE)] for i, f in enumerate(allf)}
    font = ImageFont.load_default(size=22)
    small = ImageFont.load_default(size=16)
    bad = {s['ic'] for s in t['stop'].get('bypass_without_pose', t.get('bypass_carried_misses', []))} | {s['ref'] for s in t['stop']['owner_condition']}

    def px(x, y):
        return ((x - x0) / st * SCALE, (y - y0) / st * SCALE)
    panels = []
    for face in ('rear', 'front'):
        lab = np.load(f'{prefix}-{face}.npy')
        us = np.load(f'{prefix}-{face}-usable.npy')
        img = np.where(us[..., None], np.array([255, 255, 255], np.uint8), np.array([150, 150, 150], np.uint8)).astype(np.float32)
        for k, f in enumerate(t['faces'][face]['functions']):
            m = lab == k
            img[m] = img[m] * 0.5 + np.array(col[f], np.float32) * 0.5
        im = Image.fromarray(img.astype(np.uint8), 'RGB').resize((lab.shape[1] * SCALE, lab.shape[0] * SCALE), Image.NEAREST)
        dr = ImageDraw.Draw(im)
        for r, v in t['rects_panel'].items():
            if v[4] != face:
                continue
            a, b = px(v[0], v[1]), px(v[2], v[3])
            c = (220, 0, 0) if r in bad else ((0, 0, 0) if r.startswith('U') else (0, 60, 220))
            dr.rectangle([a[0], a[1], b[0], b[1]], outline=c, width=3 if r.startswith('U') else 2)
            if r in bad:
                dr.text((b[0] + 4, a[1]), r, fill=(220, 0, 0), font=font)
        for p in t['faces'][face]['patches']:
            if p['centroid_xy']:
                c = px(*p['centroid_xy'])
                dr.text((c[0], c[1]), p['function'] + ('' if p['quota'] == '1.05' else f" {p['counted_over_need']}"), fill=(0, 0, 0), font=font)
        head = Image.new('RGB', (im.width, 60), (255, 255, 255))
        fl = t['fills'][face]
        ImageDraw.Draw(head).text((10, 14), f"{t['board']} {face}: seats and patches ({t.get('decision', 'DS-276')}); fills today {fl['need_today_faces_fill']}, "
                                  f"after face changes {fl['need_after_face_changes_fill']}, patches {fl['patch_fill']}", fill=(0, 0, 0), font=font)
        p_ = Image.new('RGB', (im.width, im.height + 60), (255, 255, 255))
        p_.paste(head, (0, 0))
        p_.paste(im, (0, 60))
        panels.append(p_)
    W = sum(p.width for p in panels) + 40
    H = max(p.height for p in panels) + 50
    img = Image.new('RGB', (W, H), (255, 255, 255))
    x = 0
    for p in panels:
        img.paste(p, (x, 0))
        x += p.width + 40
    g = t['gate']
    ImageDraw.Draw(img).text((10, H - 40), "DRAFT, unvalidated; panel frame, rear not mirrored; black: IC seats, blue: bypass poses, red: STOP. "
                             + (f"Round-1 gate: {'PASS' if g['pass'] else 'FAIL'}" if 'pass' in g else f"{g.get('round_1', '')}; red: IC with a carried M1 miss"),
                             fill=(0, 0, 0), font=small)
    img.save(out, optimize=False)


if __name__ == '__main__':
    main(*sys.argv[1:4])
