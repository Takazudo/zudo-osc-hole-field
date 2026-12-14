"""Fixed-obstacle fit: can a part's courtyard box (either rotation) lie anywhere in its own instance region on a face,
counting only items no re-seat may move (lock rows, connectors, test points, holes, keep-outs, THT copper, link
fields and tails). Raster 0.05 mm. Every movable part is ignored (the most optimistic case)."""
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from plan import *
import numpy as np
from shapely import contains_xy
STEP = 0.05
def fixed(r):
    return r in LOCKED or r.startswith(('J', 'TP', 'H', 'MH')) or r == CONN
def grid_free(inst, s, tail_mode):
    a = regions[inst].get(s)
    if a is None: return None
    a = a.intersection(EDGE)
    obs = [g for r, p in parts.items() if fixed(r) and r != CONN for ss, g in p['cy'].items() if ss == s and g is not None]
    obs += [pd['g'].buffer(THT_CLR) for p in parts.values() for pd in p['pads'] if pd['tht'] and pd['g'] is not None]
    obs += keepouts[s] + holes
    if s == 'B':
        for n, rr in link_rects:
            if 'field' in n: obs.append(rr)
            elif tail_mode == 'hard' or (tail_mode == 'own' and 'L07' not in n): obs.append(rr)
    free = a.difference(unary_union(obs))
    x0, y0, x1, y1 = a.bounds
    xs = np.arange(x0 + STEP / 2, x1, STEP); ys = np.arange(y0 + STEP / 2, y1, STEP)
    X, Y = np.meshgrid(xs, ys)
    m = contains_xy(free, X, Y)
    return m, x0, y0
def fits(m, w, h):
    kw, kh = int(np.ceil(w / STEP)) + 1, int(np.ceil(h / STEP)) + 1
    c = np.pad(np.cumsum(np.cumsum(m.astype(np.int32), 0), 1), ((1, 0), (1, 0)))
    if kh > m.shape[0] or kw > m.shape[1]: return 0, None
    s = c[kh:, kw:] - c[:-kh, kw:] - c[kh:, :-kw] + c[:-kh, :-kw]
    ok = s == kw * kh
    return int(ok.sum()), (np.argwhere(ok)[0].tolist() if ok.any() else None)
out = {}
for ref in (sys.argv[1].split(',') if __name__ == '__main__' else []):
    p = parts[ref]; g = p['cy'][p['side']]; b = g.bounds; w, h = b[2] - b[0], b[3] - b[1]
    for s in 'BF':
        for tm in ('hard', 'own', 'soft'):
            r = grid_free(p['inst'], s, tm)
            if r is None: continue
            m, x0, y0 = r
            n0, _ = fits(m, w, h); n90, _ = fits(m, h, w)
            out[(ref, s, tm)] = (n0, n90)
            print(ref, p['inst'], 'face', s, 'tails', tm, 'cy %.2fx%.2f' % (w, h), 'positions(0deg, 90deg):', n0, n90, flush=True)
