"""Draw the DS-279 or DS-280 stray repair, or the DS-281 hand rule, on one board: rear on the left (panel frame, not mirrored), front on the right. Pads of
every footprint grey; parts the repair moved green; each remaining stray red with a red line from its pad on the owner
net to the owner's nearest pad on that net, labelled with its distance. System python3 with Pillow.
Usage: python3 draw_strays_279.py AFTER.json REPAIR.json OUT.png"""
import json
import math
import sys

from PIL import Image, ImageDraw, ImageFont

SCALE = 6
OX, OY = 100.0, 50.0


def main(after_p, repair_p, out):
    fps = {f['ref']: f for f in json.load(open(after_p))['footprints'] if f['ref']}
    rp = json.load(open(repair_p))
    moved = set(rp['moved_parts'])
    if 'unanchored' in rp:   # DS-280 record: unanchored strays in red, jack-side strays in blue
        rp['strays'] = rp['unanchored']
    if 'remaining' in rp:   # DS-281 record: hand-rule parts still over 10 mm in red
        rp['strays'] = rp['remaining']
    jack = {x['ref']: x for x in rp.get('jack_side', [])}
    allx = [p['wxy'][0] for f in fps.values() for p in f['pads']]
    ally = [p['wxy'][1] for f in fps.values() for p in f['pads']]
    x0, y0, x1, y1 = min(allx) - 3, min(ally) - 3, max(allx) + 18, max(ally) + 3
    w, h = int((x1 - x0) * SCALE), int((y1 - y0) * SCALE)
    font = ImageFont.load_default(size=18)
    panels = []
    for back, name in ((True, 'rear'), (False, 'front')):
        im = Image.new('RGB', (w, h + 40), (255, 255, 255))
        dr = ImageDraw.Draw(im)

        def px(x, y):
            return ((x - x0) * SCALE, (y - y0) * SCALE + 40)
        for r, f in sorted(fps.items()):
            on = f['back'] == back
            col = (60, 170, 60) if r in moved and on else ((150, 150, 150) if on else (228, 228, 228))
            for p in f['pads']:
                a, b = px(*p['wxy'])
                dr.rectangle([a - 2, b - 2, a + 2, b + 2], fill=col)
        for s in rp['strays']:
            if (s['face'] == 'rear') != back:
                continue
            f, o = fps[s['ref']], fps[s['owner']]
            best = min(((math.dist(p['wxy'], q['wxy']), p['wxy'], q['wxy']) for p in f['pads'] if p['net'] == s['net']
                        for q in o['pads'] if q['net'] == s['net']))
            a, b = px(*best[1])
            c, d = px(*best[2])
            dr.line([a, b, c, d], fill=(220, 0, 0), width=3)
            dr.ellipse([a - 7, b - 7, a + 7, b + 7], outline=(220, 0, 0), width=3)
            dr.text((a + 9, b - 9), f"{s['ref']} {s['distance_mm']:.1f}", fill=(200, 0, 0), font=font)
        for r, x in sorted(jack.items()):
            f = fps[r]
            if f['back'] != back:
                continue
            a, b = px(*f['pads'][0]['wxy'])
            dr.ellipse([a - 7, b - 7, a + 7, b + 7], outline=(0, 70, 220), width=3)
            dr.text((a + 9, b - 9), f"{r} jack {x['jack_distance_mm']:.1f}", fill=(0, 70, 220), font=font)
        if 'remaining' in rp:
            dr.text((10, 8), f"{rp['board']} {name}: DS-281 hand rule; green moved, red remaining strays over 10 mm to owner pad "
                             f"({sum(1 for s in rp['strays'] if (s['face'] == 'rear') == back)} on this face)", fill=(0, 0, 0), font=font)
            panels.append(im)
            continue
        if 'jack_side' not in rp:   # DS-279 record: its original title
            dr.text((10, 8), f"{rp['board']} {name}: DS-279 stray repair; green moved, red remaining strays to owner pad "
                             f"({sum(1 for s in rp['strays'] if (s['face'] == 'rear') == back)} on this face)", fill=(0, 0, 0), font=font)
            panels.append(im)
            continue
        dr.text((10, 8), f"{rp['board']} {name}: {rp.get('decision', 'DS-279')} stray repair; green moved, red {'unanchored' if jack or 'jack_side' in rp else 'remaining'} strays to owner pad, blue jack-side "
                         f"({sum(1 for s in rp['strays'] if (s['face'] == 'rear') == back)} on this face)", fill=(0, 0, 0), font=font)
        panels.append(im)
    img = Image.new('RGB', (2 * w + 40, h + 80), (255, 255, 255))
    img.paste(panels[0], (0, 0))
    img.paste(panels[1], (w + 40, 0))
    ImageDraw.Draw(img).text((10, h + 50), 'DRAFT, unvalidated; panel frame, rear not mirrored; pads only (courtyards in the KiCad renders)',
                             fill=(0, 0, 0), font=font)
    img.save(out, optimize=False)


if __name__ == '__main__':
    main(*sys.argv[1:4])
