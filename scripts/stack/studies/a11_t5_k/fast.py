"""Vectorized candidate screen for the T5 K planner: the same tests as model.Board.why_not, evaluated for every
offset of a search disc at once (shapely 2 array predicates and STRtree bulk queries). Courtyard holes are
ignored (conservative for intersection tests). Scratch study; unvalidated draft."""
import numpy as np
import shapely
from shapely.geometry import Polygon

import model as M

_ALLOWED = {}
_OFFS = {}
_COMP = {}


def _prep(g):
    g = g.buffer(1e-6) if g is not None else None
    if g is not None:
        shapely.prepare(g)
    return g


AREA = _prep(M.AREA)
KEEP = {s: M.KEEP[s] for s in 'FB'}
for _g in list(KEEP.values()) + [M.HOLES, M.FIELD_U, M.STRIP_U, M.LATCH_U]:
    shapely.prepare(_g)


def allowed(ref, s, strict):
    k = (M.parts[ref]['inst'], s, strict)
    if strict is None:  # anywhere on the board area
        return AREA
    if k not in _ALLOWED:
        a = M.regions.get(M.parts[ref]['inst'], {}).get(s)
        if not strict:
            a = M.UNASSIGNED[s] if a is None else a.union(M.UNASSIGNED[s])
        _ALLOWED[k] = None if a is None or a.is_empty else _prep(a)
    return _ALLOWED[k]


def offsets(R, step):
    k = (R, step)
    if k not in _OFFS:
        _OFFS[k] = np.array(M.offsets(R, step), dtype=float)
    return _OFFS[k]


def components(g):
    k = g.wkb
    if k not in _COMP:
        polys = list(g.geoms) if hasattr(g, 'geoms') else [g]
        out = []
        for p in polys:
            p = Polygon(p.exterior)
            sh = p.buffer(-M.TOUCH, join_style=2)
            gr = p.buffer(M.TOUCH, join_style=2)
            out.append((np.asarray(p.exterior.coords), np.asarray(sh.exterior.coords) if not sh.is_empty else None,
                        np.asarray(gr.exterior.coords)))
        _COMP[k] = out
    return _COMP[k]


def _arr(ring, D):
    return shapely.polygons(ring[None, :, :] + D[:, None, :])


_GR = {}


def _gate_rects(face, ex):
    k = (face, ex)
    if k not in _GR:
        rs = [r for f, r, kind, _ in M.GATE_RECTS if (f is None or f == face) and not (ex and kind == 'K latch band')]
        _GR[k] = np.array(rs, dtype=float).reshape(-1, 4)
    return _GR[k]


def gate_mask(ref, q, D):
    """True where the translated part meets no link slot, field, latch band or SUB site in the gate's model."""
    ok = np.ones(len(D), bool)
    if ref in M.CONNECTORS or ref.startswith('MH_'):
        return ok
    b = M.cy_box(q)
    if b is not None:
        for _, x, y, lim in M.sleeve_limits(ref):
            ddx = np.maximum(np.maximum(b[0] + D[:, 0] - x, 0.0), x - (b[2] + D[:, 0]))
            ddy = np.maximum(np.maximum(b[1] + D[:, 1] - y, 0.0), y - (b[3] + D[:, 1]))
            d = np.hypot(ddx, ddy)
            ok &= ~((d < lim + M.SLEEVE_MARGIN_MM) | ((lim == M.CERAMIC_MM) & (d <= lim + M.SLEEVE_MARGIN_MM)))
    ex = M.latch_exempt(ref)
    for s, b in M.gate_boxes(q):
        R = _gate_rects(s, ex)
        if not len(R):
            continue
        x0 = b[0] + D[:, 0:1]
        y0 = b[1] + D[:, 1:2]
        x1 = b[2] + D[:, 0:1]
        y1 = b[3] + D[:, 1:2]
        hit = (x0 < R[None, :, 2]) & (R[None, :, 0] < x1) & (y0 < R[None, :, 3]) & (R[None, :, 1] < y1)
        ok &= ~hit.any(axis=1)
    return ok


def legal_mask(board, ref, q, D, strict):
    """Boolean mask over translations D (N x 2) of posed part q (at zero translation)."""
    if M.is_trimmer(ref) and q['side'] != 'B':
        return np.zeros(len(D), bool)  # calibration access: a re-seated K trimmer stays on the rear face
    ok = gate_mask(ref, q, D)
    for s, c in q['cy'].items():
        if c is None:
            continue
        a = allowed(ref, s, strict)
        if a is None:
            return np.zeros(len(D), bool)
        for ring, shr, grow in components(c):
            idx = np.nonzero(ok)[0]
            if not len(idx):
                return ok
            d = D[idx]
            P = _arr(ring, d)
            bad = ~shapely.contains(a, P) | ~shapely.contains(AREA, P)
            bad |= shapely.intersects(KEEP[s], P) | shapely.intersects(M.HOLES, P)
            if s == 'B' and ref not in M.CONNECTORS and shr is not None:
                S = _arr(shr, d)
                bad |= shapely.intersects(M.FIELD_U, S) | shapely.intersects(M.STRIP_U, S)
                if not M.latch_exempt(ref):
                    bad |= shapely.intersects(M.LATCH_U, S)
            G = _arr(grow, d)
            if len(board.cys[s]):
                hit = board.tree[s].query(G, predicate='intersects')[0]
                bad[np.unique(hit)] = True
            if len(board.thl):
                hit = board.tht_tree.query(P, predicate='intersects')[0]
                bad[np.unique(hit)] = True
            ok[idx[bad]] = False
    return ok


def search(board, geo, full, ref, x0, y0, R, faces, strict, rots, target=None, step=0.25, extra_ok=None):
    tx, ty = target or (x0, y0)
    offs = offsets(R, step)
    D = np.round(offs + [tx - x0, ty - y0], 4)
    cands = []
    k = 0
    for flip in faces:
        for rot in rots:
            q = geo(ref, flip, rot)
            m = legal_mask(board, ref, q, D, strict)
            for i in np.nonzero(m)[0]:
                cands.append((int(i), k, flip, rot))
            k += 1
    cands.sort()
    for i, _, flip, rot in cands:
        dx, dy = float(D[i][0]), float(D[i][1])
        f = full(ref, dx, dy, flip, rot)
        if extra_ok is None or extra_ok(f):
            return f, (dx, dy, flip, rot)
    return None, None


def candidates(board, geo, ref, x0, y0, R, faces, strict, rots, target=None, step=0.25):
    """Every legal (dx, dy, flip, rot), nearest first."""
    tx, ty = target or (x0, y0)
    D = np.round(offsets(R, step) + [tx - x0, ty - y0], 4)
    cands = []
    k = 0
    for flip in faces:
        for rot in rots:
            m = legal_mask(board, ref, geo(ref, flip, rot), D, strict)
            for i in np.nonzero(m)[0]:
                cands.append((int(i), k, float(D[i][0]), float(D[i][1]), flip, rot))
            k += 1
    cands.sort()
    return [c[2:] for c in cands]


def blockers(board, ref, q, D, strict):
    """Per translation: None when a static test fails, else the set of board parts whose courtyard or
    through-hole pad the posed part would meet."""
    n = len(D)
    ok = gate_mask(ref, q, D)
    if M.is_trimmer(ref) and q['side'] != 'B':
        ok[:] = False
    hits = [set() for _ in range(n)]
    for s, c in q['cy'].items():
        if c is None:
            continue
        a = allowed(ref, s, strict)
        if a is None:
            return [None] * n
        for ring, shr, grow in components(c):
            P = _arr(ring, D)
            bad = ~shapely.contains(a, P) | ~shapely.contains(AREA, P)
            bad |= shapely.intersects(KEEP[s], P) | shapely.intersects(M.HOLES, P)
            if s == 'B' and ref not in M.CONNECTORS and shr is not None:
                S = _arr(shr, D)
                bad |= shapely.intersects(M.FIELD_U, S) | shapely.intersects(M.STRIP_U, S)
                if not M.latch_exempt(ref):
                    bad |= shapely.intersects(M.LATCH_U, S)
            ok &= ~bad
            G = _arr(grow, D)
            if len(board.cys[s]):
                ci, ti = board.tree[s].query(G, predicate='intersects')
                for i, t in zip(ci, ti):
                    hits[i].add(board.cys[s][t][0])
            if len(board.thl):
                ci, ti = board.tht_tree.query(P, predicate='intersects')
                for i, t in zip(ci, ti):
                    hits[i].add(board.thl[t][0])
    return [hits[i] if ok[i] else None for i in range(n)]
