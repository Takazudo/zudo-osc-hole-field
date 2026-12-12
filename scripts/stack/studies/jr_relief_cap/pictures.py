"""JR block relief study (DS-327): the pictures. Host python. Gzipped SVG with a fixed header time (byte-stable).

Usage: pictures.py family KEY BASE_PROOF_DIR LEVEL_PROOF_DIR LEVELS.json LEVEL OUT_DIR
       pictures.py board  KEY BASE_PROOF_DIR LEVEL_PROOF_DIR BEFORE AFTER LABEL OUT.svgz
family: one picture per family, the instance of that family with the most moved parts at LEVEL (the first in natural order
when none moved), base on the left and the relieved instance on the right: region outline, courtyards and pads of both
faces (front grey, back green), moved parts outlined in orange, reserve owners (fine-pitch parts) in blue.
board: the whole board with the unsited pins before (red circles) and after (blue crosses). BEFORE and AFTER are either a
trial folder (the class 6 record's pins with no via site) or a proof folder (census pins with no free site at 2.0 mm).
Unvalidated draft tooling.
"""
import gzip
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import proof as P  # noqa: E402


def gz(text):
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as g:
        g.write(text.encode())
    return buf.getvalue()


def poly_path(g):
    out = []
    for p in getattr(g, 'geoms', [g]):
        if p.is_empty or p.geom_type != 'Polygon':
            continue
        out.append('M' + ' L'.join(f'{x:.3f},{y:.3f}' for x, y in p.exterior.coords) + ' Z')
    return ' '.join(out)


def draw_parts(B, refs, dx, moved, owners):
    o = []
    for r in sorted(refs, key=L.natural):
        p = B.parts[r]
        for side, g in sorted(p['cy'].items()):
            col = '#e07b00' if r in moved else ('#1f5fbf' if r in owners else ('#888' if side == 'F.Cu' else '#5a8a5a'))
            wd = 0.12 if (r in moved or r in owners) else 0.05
            o.append(f'<path transform="translate({dx:.3f},0)" d="{poly_path(g)}" fill="none" stroke="{col}" stroke-width="{wd}"/>')
        for q in p['pads']:
            if q['g'] is None:
                continue
            col = '#bbb' if 'F.Cu' in q['layers'] else '#9cb89c'
            o.append(f'<path transform="translate({dx:.3f},0)" d="{poly_path(q["g"])}" fill="{col}" fill-opacity="0.8"/>')
    return o


def family(key, base_d, lvl_d, levels_p, level, out_dir):
    B0, Bx = P.board(key, base_d), P.board(key, lvl_d)
    lv = json.loads(Path(levels_p).read_text())
    mv_all = {}
    lvl = lv['levels'].get(level, {})
    owners = set()
    if level == '2' and 'detail' in lvl:
        for fam, f in lvl['detail'].items():
            for inst, v in f['instances'].items():
                owners |= {o['owner'] for o in v['owners']}
    for r in B0.parts:
        if Bx.parts[r]['xy'] != B0.parts[r]['xy'] or Bx.parts[r]['side'] != B0.parts[r]['side']:
            mv_all[r] = True
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for fam in L.FAMILIES:
        insts = sorted({p['instance'] for p in B0.parts.values() if p['block_type'] == fam and p['instance'] in B0.regions}, key=L.natural)
        if not insts:
            continue
        cnt = {i: sum(1 for r in mv_all if B0.parts[r]['instance'] == i and B0.parts[r]['block_type'] == fam) for i in insts}
        inst = max(insts, key=lambda i: (cnt[i], -insts.index(i)))
        reg = [g for g in B0.regions[inst].values() if g is not None and not g.is_empty]
        u = reg[0]
        for g in reg[1:]:
            u = u.union(g)
        x0, y0, x1, y1 = u.bounds
        x0, y0, x1, y1 = x0 - 2, y0 - 2, x1 + 2, y1 + 2
        w = x1 - x0
        refs = [r for r, p in B0.parts.items() if any(g.intersects(u.buffer(2)) for g in p['cy'].values())]
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(2 * w + 4) * 10:.0f}" height="{(y1 - y0 + 9) * 10:.0f}" '
             f'viewBox="{x0:.3f} {y0:.3f} {2 * w + 4:.3f} {y1 - y0 + 9:.3f}">',
             f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{2 * w + 4:.3f}" height="{y1 - y0 + 9:.3f}" fill="#fff"/>']
        for dx, Bv, label in ((0.0, B0, 'base'), (w + 4, Bx, f'level {level}')):
            for side, g in sorted(B0.regions[inst].items()):
                o.append(f'<path transform="translate({dx:.3f},0)" d="{poly_path(g)}" fill="none" stroke="{"#2a6fdb" if side == "F.Cu" else "#8a2be2"}" '
                         f'stroke-width="0.15" stroke-dasharray="0.8 0.5"/>')
            o += draw_parts(Bv, refs, dx, set(mv_all) if Bv is Bx else set(), owners)
            o.append(f'<text x="{x0 + dx + 0.5:.3f}" y="{y1 + 2:.3f}" font-size="1.8" font-family="sans-serif">{fam} {inst}: {label}</text>')
        o.append(f'<text x="{x0 + 0.5:.3f}" y="{y1 + 4.5:.3f}" font-size="1.3" font-family="sans-serif">{cnt[inst]} parts moved in this instance; '
                 f'orange: moved parts, blue: reserve owners (fine-pitch), grey/green: front/back courtyards and pads; dashed: region '
                 f'(blue F.Cu, violet B.Cu). Scratch, not a candidate. Unvalidated draft.</text>')
        o.append('</svg>\n')
        p = out_dir / f'family-{fam}.svgz'
        p.write_bytes(gz('\n'.join(o)))
        made.append({'family': fam, 'instance': inst, 'moved': cnt[inst], 'file': p.name})
    print(json.dumps(made))


def unsited(src):
    src = Path(src)
    r6 = src / 'route/stage2/rec-6-fanout.json'
    if r6.exists():
        rec = json.loads(r6.read_text())
        return [(p['pin'], tuple(p.get('xy') or [])) for p in rec['pins'] if p.get('sited') is False and 'skipped' not in p], 'class 6 pins with no via site'
    c = json.loads((src / 'census.json').read_text())
    return [(r['pin'], tuple(r['xy_mm'])) for r in c['pins'] if not r['free']['2.0']['site']], 'census pins with no free site at 2.0 mm'


def board_pic(key, base_d, lvl_d, before, after, label, out_p):
    Bx = P.board(key, lvl_d)
    dump = json.loads((Path(lvl_d) / 'oracle.json').read_text())
    pos = {f"{q['ref']}.{q['pad']}": (q['xy'][0] / 1e6, q['xy'][1] / 1e6) for q in dump['pads']}
    b0 = P.board(key, base_d)
    pos0 = {f"{r}.{q['pad']}": q['c'] for r, p in b0.parts.items() for q in p['pads']}
    ub, kb = unsited(before)
    ua, ka = unsited(after)
    xs = [v for e in dump['edges'] for v in (e[0] / 1e6, e[2] / 1e6)]
    ys = [v for e in dump['edges'] for v in (e[1] / 1e6, e[3] / 1e6)]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 8
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(x1 - x0) * 6:.0f}" height="{(y1 - y0) * 6:.0f}" viewBox="{x0:.3f} {y0:.3f} {x1 - x0:.3f} {y1 - y0:.3f}">',
         f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{x1 - x0:.3f}" height="{y1 - y0:.3f}" fill="#fff"/>']
    for e in dump['edges']:
        o.append(f'<line x1="{e[0] / 1e6:.3f}" y1="{e[1] / 1e6:.3f}" x2="{e[2] / 1e6:.3f}" y2="{e[3] / 1e6:.3f}" stroke="#000" stroke-width="0.2"/>')
    for inst, rg in sorted(Bx.regions.items()):
        for side, g in sorted(rg.items()):
            o.append(f'<path d="{poly_path(g)}" fill="none" stroke="{"#2a6fdb" if side == "F.Cu" else "#8a2be2"}" stroke-width="0.1" stroke-dasharray="0.8 0.5"/>')
    for r, p in sorted(Bx.parts.items()):
        for q in p['pads']:
            if q['g'] is not None:
                o.append(f'<path d="{poly_path(q["g"])}" fill="{"#ccc" if "F.Cu" in q["layers"] else "#b0c4b0"}"/>')
    for pin, xy in ub:
        c = pos0.get(pin) or xy
        o.append(f'<circle cx="{c[0]:.3f}" cy="{c[1]:.3f}" r="0.5" fill="none" stroke="#d62728" stroke-width="0.15"/>')
    for pin, xy in ua:
        c = pos.get(pin) or xy
        o.append(f'<path d="M{c[0] - 0.4:.3f},{c[1] - 0.4:.3f} L{c[0] + 0.4:.3f},{c[1] + 0.4:.3f} M{c[0] - 0.4:.3f},{c[1] + 0.4:.3f} '
                 f'L{c[0] + 0.4:.3f},{c[1] - 0.4:.3f}" stroke="#1f5fbf" stroke-width="0.15"/>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 3:.3f}" font-size="2" font-family="sans-serif">{label}: {len(ub)} before (red circles, {kb}), '
             f'{len(ua)} after (blue crosses, {ka})</text>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 0.8:.3f}" font-size="1.4" font-family="sans-serif">Pads grey (front) and green-grey (back), at the after '
             f'positions; dashed: regions. Scratch, not a candidate. Unvalidated draft.</text>')
    o.append('</svg>\n')
    Path(out_p).write_bytes(gz('\n'.join(o)))
    print(label, len(ub), len(ua))


if __name__ == '__main__':
    if sys.argv[1] == 'family':
        family(*sys.argv[2:8])
    else:
        board_pic(*sys.argv[2:9])
