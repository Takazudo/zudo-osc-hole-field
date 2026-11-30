"""Step 0 screen (brief Revision 3) for JL or JR, before any placer work.

Need: the sum of the movable SMD parts' courtyard box areas (bare outline) times 1.05; decoupling bands not counted.
Usable free area per face: the outline inset by 0.30 mm; less every fixed obstacle on that face (fixed part
courtyards, on the front face the locked front-face courtyards grown by 1.0 mm; through-hole pad boxes of every
footprint grown by 0.20 mm; on the rear the link bodies with their latch margins and hard tail zones; the named
partition.json reserves on their stated sides; holes); rasterised on a 0.25 mm grid where a cell counts only when it
is wholly free, then opened with a 2.0 mm square (what the opening removes is not usable). Board rule areas that
keep footprints out are also removed (a stated addition: KiCad DRC enforces them); the figures without them are
reported beside. Split: each movable part goes to a face under the face rule so that the higher face fill is as
low as possible (largest part first to the face that keeps the higher fill lowest; ties to the rear). Bypass parts
follow their IC's face, so this part-by-part split is a lower bound; a split by IC block is reported beside it.
STOP if either face is above 0.90 for the best split.
Host python. Usage: screen.py BOARD EXTRACT.json RULE_AREAS.json HEIGHTS.json OUT.json [MASK.png]"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

F = C.F


class Raster:
    def __init__(self, outline):
        inner = outline.buffer(-C.EDGE, join_style=2)
        b = inner.bounds
        s = C.STEP
        self.x0, self.y0 = math.floor(b[0] / s) * s, math.floor(b[1] / s) * s
        self.nx, self.ny = int(math.ceil((b[2] - self.x0) / s)), int(math.ceil((b[3] - self.y0) / s))
        xs = self.x0 + s * np.arange(self.nx + 1)
        ys = self.y0 + s * np.arange(self.ny + 1)
        gx, gy = np.meshgrid(xs, ys)
        cin = shapely.contains_xy(inner, gx, gy) | shapely.intersects_xy(inner.boundary, gx, gy)
        self.base = cin[:-1, :-1] & cin[1:, :-1] & cin[:-1, 1:] & cin[1:, 1:]   # [iy, ix], all four corners in

    def mask(self, rects):
        m = self.base.copy()
        s = C.STEP
        for r in rects:
            i0 = max(0, math.floor(round((r[0] - self.x0) / s, 9)))
            i1 = min(self.nx, math.ceil(round((r[2] - self.x0) / s, 9)))
            j0 = max(0, math.floor(round((r[1] - self.y0) / s, 9)))
            j1 = min(self.ny, math.ceil(round((r[3] - self.y0) / s, 9)))
            if i1 > i0 and j1 > j0:
                m[j0:j1, i0:i1] = False
        k = int(round(C.OPEN_MM / s))
        opened = ndimage.binary_opening(m, structure=np.ones((k, k), dtype=bool), border_value=0)
        return m, opened

    def area(self, m):
        return float(m.sum()) * C.STEP * C.STEP


def obstacles(board, d, parts_fps, rule_areas, release=()):
    """Fixed obstacles per face, panel frame; release: 'gh' and/or 'fop'."""
    rear, front, rules = [], [], {'B': [], 'F': []}
    for f in parts_fps:
        th_boxes = F.Part(f).th_rects()
        rear += th_boxes
        front += th_boxes
        if C.movable(f):
            continue
        r = C.rect_panel(f)
        if r is None:
            continue
        if f['back']:
            if 'gh' in release and C.is_gh(f):
                continue
            rear.append(r)
        else:
            front.append(F.grow(r, C.FRONT_LOCKED_GROW) if f['locked'] else r)
    for s in F.link_sites(board, C.ROOT / C.RESITE):
        rear += [s['margin'], s['hard'], s['body']]
    for rv in C.reserves(board):
        if 'fop' in release and rv['id'] == 'future-output-protection':
            continue
        if 'B.Cu' in rv['sides']:
            rear.append(list(rv['rect']))
        if 'F.Cu' in rv['sides']:
            front.append(list(rv['rect']))
    for ra in rule_areas:
        if ra['no_footprints'] or ':keepout:' in ra['name']:
            b = [ra['box'][0] - F.OFFSET[0], ra['box'][1] - F.OFFSET[1], ra['box'][2] - F.OFFSET[0], ra['box'][3] - F.OFFSET[1]]
            for lay, key in (('B.Cu', 'B'), ('F.Cu', 'F')):
                if lay in ra['layers']:
                    rules[key].append(b)
    return rear, front, rules


def split(items, UR, UF):
    """items: (key, need_mm2, front_ok, is_ic, forced_face or None). Largest first to the face that keeps the higher
    fill lowest; ties to the rear. Returns (need_rear, need_front, faces)."""
    nr = nf = 0.0
    faces = {}
    for k, a, ok, ic, forced in items:
        if forced == 'B' or not ok:
            nr += a
            faces[k] = 'B'
    for k, a, ok, ic, forced in sorted((x for x in items if x[2] and x[4] != 'B'), key=lambda x: (-x[1], x[0])):
        mr = max((nr + a) / UR, nf / UF)
        mf = max(nr / UR, (nf + a) / UF)
        if mf < mr - 1e-12:
            nf += a
            faces[k] = 'F'
        else:
            nr += a
            faces[k] = 'B'
    return nr, nf, faces


def main(board, extract, rule_areas_p, heights_p, out, mask_png=None):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    H = {r['ref']: r for r in C.jload(heights_p)['parts']}
    mov = [f for f in fps if C.movable(f)]
    area = {f['ref']: (lambda r: (r[2] - r[0]) * (r[3] - r[1]))(C.rect_panel(f)) for f in mov}
    need_total = sum(area.values()) * C.NEED_FACTOR
    R = Raster(outline)

    def usable(release=(), with_rules=True):
        rear, front, rules = obstacles(board, d, fps, ra, release)
        if with_rules:
            rear, front = rear + rules['B'], front + rules['F']
        mr, orr = R.mask(rear)
        mf, of = R.mask(front)
        return {'B': R.area(orr), 'F': R.area(of), 'B_before_opening': R.area(mr), 'F_before_opening': R.area(mf),
                'masks': (orr, of)}

    ics = {f['ref'] for f in mov if f['ref'].startswith('U')}
    io = F.load_io()
    dec = {f['ref']: (io.get(f['ref']) or {}).get('decouples_ref') for f in mov}

    def items_parts(unknown_rear):
        out_ = []
        for f in mov:
            h = H[f['ref']]
            ok = h['front_allowed'] and not (unknown_rear and h['class'] in 'DE')
            out_.append((f['ref'], area[f['ref']] * C.NEED_FACTOR, ok, f['ref'] in ics, None))
        return out_

    def items_blocks(unknown_rear):
        unit = {}
        for f in mov:
            u = dec.get(f['ref'])
            unit.setdefault(u if u in ics else f['ref'], []).append(f['ref'])
        out_ = []
        for k, mem in sorted(unit.items()):
            ok = all(H[m]['front_allowed'] and not (unknown_rear and H[m]['class'] in 'DE') for m in mem)
            out_.append((k, sum(area[m] for m in mem) * C.NEED_FACTOR, ok, k in ics, None))
        return out_

    cases = {}
    for name, rel in (('as_fixed', ()), ('gh_headers_released', ('gh',)), ('future_output_protection_released', ('fop',))):
        U = usable(rel)
        row = {'usable_mm2': {'rear': round(U['B'], 1), 'front': round(U['F'], 1)},
               'usable_before_opening_mm2': {'rear': round(U['B_before_opening'], 1), 'front': round(U['F_before_opening'], 1)}}
        for label, unk in (('best_split', False), ('unknown_heights_to_rear', True)):
            for gran, fn in (('by_part', items_parts), ('by_ic_block', items_blocks)):
                nr, nf, faces = split(fn(unk), U['B'], U['F'])
                row[f'{label}_{gran}'] = {'need_rear_mm2': round(nr, 1), 'need_front_mm2': round(nf, 1),
                                          'rear_fill': round(nr / U['B'], 4), 'front_fill': round(nf / U['F'], 4),
                                          'parts_or_units_to_front': sum(v == 'F' for v in faces.values())}
                if name == 'as_fixed' and label == 'best_split' and gran == 'by_part':
                    split_faces = faces
        cases[name] = row
        if name == 'as_fixed':
            masks = U['masks']
            U0 = usable(rel, with_rules=False)
            row['usable_without_rule_areas_mm2'] = {'rear': round(U0['B'], 1), 'front': round(U0['F'], 1)}
    best = cases['as_fixed']['best_split_by_part']
    worst = max(best['rear_fill'], best['front_fill'])
    stop = worst > C.STOP_FILL
    passes_only_released = stop and any(max(cases[c]['best_split_by_part']['rear_fill'], cases[c]['best_split_by_part']['front_fill'])
                                        <= C.STOP_FILL for c in ('gh_headers_released', 'future_output_protection_released'))
    res = {
        'board': board, 'brief': C.BRIEF, 'rule': __doc__.split('Host python')[0].strip(),
        'constants': {'step_mm': C.STEP, 'opening_mm': C.OPEN_MM, 'edge_mm': C.EDGE, 'th_grow_mm': C.TH_GROW,
                      'front_locked_grow_mm': C.FRONT_LOCKED_GROW, 'need_factor': C.NEED_FACTOR, 'stop_fill': C.STOP_FILL},
        'movable_smd_parts': len(mov), 'courtyard_mm2': round(sum(area.values()), 1), 'need_mm2': round(need_total, 1),
        'balanced_lower_bound_fill': round(need_total / (cases['as_fixed']['usable_mm2']['rear'] + cases['as_fixed']['usable_mm2']['front']), 4),
        'cases': cases,
        'verdict': ('STOP: a face is above 0.90 for the best split' + ('; it passes only with a release' if passes_only_released else ''))
        if stop else 'PASS: both faces at or below 0.90 for the best split (a lower bound: bypass parts follow their IC)',
        'stop': stop, 'passes_only_with_release': passes_only_released,
        'best_split_faces': dict(sorted(split_faces.items())),
    }
    C.write(out, res)
    if mask_png:
        _png(mask_png, masks)
    print(board, res['verdict'], json.dumps({k: v for k, v in best.items()}), cases['as_fixed']['usable_mm2'])


def _png(path, masks):
    """Usable area masks side by side (rear left, front right) as a plain PNG (white usable, grey not)."""
    import zlib
    import struct
    parts = []
    for i, m in enumerate(masks):
        if i:
            parts.append(np.zeros((m.shape[0], 8), dtype=bool))
        parts.append(m)
    a = np.concatenate(parts, axis=1)
    img = np.where(a, 255, 120).astype(np.uint8)
    raw = b''.join(b'\x00' + row.tobytes() for row in img)

    def chunk(t, data):
        c = struct.pack('>I', len(data)) + t + data
        return c + struct.pack('>I', zlib.crc32(t + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', img.shape[1], img.shape[0], 8, 0, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    Path(path).write_bytes(png)


if __name__ == '__main__':
    main(*sys.argv[1:7])
