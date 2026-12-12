"""Draw a first area plan (area_plan.py or area_plan_274.py JSON) over the usable-area masks: rear on the left (seen from the rear, not
mirrored: panel frame), front on the right; usable area white, unusable grey, one coloured rectangle per function and
face with its name, need and start point. System python3 with Pillow (the study venv has no imaging library).
Usage: python3 draw_plan.py PLAN.json MASK_PREFIX OUT.png"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

SCALE = 4   # pixels per grid cell (0.25 mm)
PALETTE = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 160, 160), (240, 50, 230),
           (128, 128, 0), (0, 128, 128), (170, 110, 40), (128, 0, 0), (0, 0, 128), (80, 80, 80), (200, 120, 0), (0, 160, 90),
           (120, 60, 200), (200, 0, 100), (40, 100, 160), (160, 160, 40), (90, 40, 40)]


def main(plan_p, mask_prefix, out):
    plan = json.load(open(plan_p))
    x0, y0 = plan['grid_origin_panel']
    step = plan['grid_mm']
    font = ImageFont.load_default(size=22)
    small = ImageFont.load_default(size=16)
    fn = {f: PALETTE[i % len(PALETTE)] for i, f in enumerate(plan['functions'])}
    panels = []
    for face in ('rear', 'front'):
        m = Image.open(f'{mask_prefix}-{face}.png').convert('RGB')
        m = m.resize((m.width * SCALE, m.height * SCALE), Image.NEAREST)
        dr = ImageDraw.Draw(m, 'RGBA')
        for r in plan['rectangles']:
            if r['face'] != face or not r['rect']:
                continue
            c = fn[r['function']]
            a = [(r['rect'][0] - x0) / step * SCALE, (r['rect'][1] - y0) / step * SCALE,
                 (r['rect'][2] - x0) / step * SCALE, (r['rect'][3] - y0) / step * SCALE]
            dr.rectangle(a, fill=c + (70,), outline=c + (255,), width=4)
            sx, sy = (r['start_xy'][0] - x0) / step * SCALE, (r['start_xy'][1] - y0) / step * SCALE
            dr.line([(sx - 10, sy), (sx + 10, sy)], fill=c + (255,), width=3)
            dr.line([(sx, sy - 10), (sx, sy + 10)], fill=c + (255,), width=3)
            if plan.get('decision') == 'DS-274':
                dr.line([(sx, sy), ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2)], fill=c + (255,), width=2)
            dr.text((a[0] + 6, a[1] + 4), r['function'], fill=(0, 0, 0), font=font)
            dr.text((a[0] + 6, a[1] + 30), f"{r['need_mm2']:.0f} mm2", fill=(0, 0, 0), font=small)
        head = Image.new('RGB', (m.width, 60), (255, 255, 255))
        hd = ImageDraw.Draw(head)
        ft = plan['face_today'][face]
        hd.text((10, 14), f"{plan['board']} {face}: need {ft['need_mm2']:.0f} / usable {ft['usable_mm2']:.0f} mm2, fill {ft['fill']:.3f}",
                fill=(0, 0, 0), font=font)
        panel = Image.new('RGB', (m.width, m.height + 60), (255, 255, 255))
        panel.paste(head, (0, 0))
        panel.paste(m, (0, 60))
        panels.append(panel)
    W = sum(p.width for p in panels) + 40
    H = max(p.height for p in panels) + 50
    img = Image.new('RGB', (W, H), (255, 255, 255))
    x = 0
    for p in panels:
        img.paste(p, (x, 0))
        x += p.width + 40
    note = ('DRAFT DS-274 re-planned area plan, unvalidated; panel frame, rear not mirrored; + marks each start point, '
            'a line joins it to its rectangle centre' if plan.get('decision') == 'DS-274' else
            'DRAFT first area plan, unvalidated; panel frame, rear not mirrored; + marks each start point')
    ImageDraw.Draw(img).text((10, H - 40), note,
                             fill=(0, 0, 0), font=small)
    img.save(out, optimize=False)
    print('wrote', out)


if __name__ == '__main__':
    main(*sys.argv[1:4])
