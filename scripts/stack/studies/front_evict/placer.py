"""DS-269 placement engine for the front-board eviction: exact rectangle tests on the rear face, vectorised.
A pose is clear when the courtyard box (grown by GAP) stays inside the outline less EDGE, overlaps no other rear
courtyard, no through-hole pad box of any footprint and no rear rule area that keeps footprints out, and stays out of every link keep-out: the connector body and the
hard tail zone for every part, the latch margin for non-exempt packages."""
import math

import numpy as np
import shapely
from shapely.geometry import box
from shapely.prepared import prep

import fe_common as F

ANGLES = (0.0, 90.0, 180.0, 270.0)
STEP = 0.25


def _arr(rs):
    return np.array(rs, dtype=float).reshape(-1, 4)


def _any_overlap(cand, obs):
    """cand (n, 4), obs (m, 4) -> bool (n,): candidate overlaps at least one obstacle."""
    if len(obs) == 0:
        return np.zeros(len(cand), dtype=bool)
    out = np.zeros(len(cand), dtype=bool)
    for i in range(0, len(cand), 4000):
        c = cand[i:i + 4000]
        o = ((c[:, None, 0] < obs[None, :, 2]) & (c[:, None, 2] > obs[None, :, 0]) &
             (c[:, None, 1] < obs[None, :, 3]) & (c[:, None, 3] > obs[None, :, 1]))
        out[i:i + 4000] = o.any(axis=1)
    return out


class Board:
    def __init__(self, parts, outline, sites, rule_boxes=()):
        self.parts = parts
        self.rules = _arr(list(rule_boxes))
        self.inner = outline.buffer(-F.EDGE, join_style=2)
        self.inner_p = prep(self.inner)
        self.sites = sites
        self.holes = len(self.inner.interiors) > 0 if self.inner.geom_type == 'Polygon' else True
        allp, nonex = F.keepouts(sites)
        self.keep_all = _arr(allp)
        self.keep_nonex = _arr(nonex)

    def obstacles(self, exclude, window):
        """Rear-face obstacles near window, leaving out the parts in exclude."""
        cy, th = [], []
        w = F.grow(window, 3.0)
        for r, p in self.parts.items():
            if r in exclude:
                continue
            if p.back:
                rr = p.rect()
                if rr is not None and F.hit(rr, w):
                    cy.append(F.grow(rr, F.GAP))
            for t in p.th_rects():
                if F.hit(t, w):
                    th.append(t)
        return _arr(cy), _arr(th)

    def clear_mask(self, part, rects, exclude):
        """rects (n, 4) of candidate courtyards of part -> bool (n,) clear."""
        if len(rects) == 0:
            return np.zeros(0, dtype=bool)
        win = [rects[:, 0].min(), rects[:, 1].min(), rects[:, 2].max(), rects[:, 3].max()]
        cy, th = self.obstacles(exclude, win)
        ok = (~_any_overlap(rects, cy) & ~_any_overlap(rects, th) & ~_any_overlap(rects, self.keep_all) &
              ~_any_overlap(rects, self.rules))
        if not part.exempt:
            ok &= ~_any_overlap(rects, self.keep_nonex)
        b = self.inner.bounds
        ok &= (rects[:, 0] >= b[0]) & (rects[:, 1] >= b[1]) & (rects[:, 2] <= b[2]) & (rects[:, 3] <= b[3])
        idx = np.nonzero(ok)[0]
        if len(idx):
            r = rects[idx]
            inside = (shapely.contains_xy(self.inner, r[:, 0], r[:, 1]) & shapely.contains_xy(self.inner, r[:, 2], r[:, 1]) &
                      shapely.contains_xy(self.inner, r[:, 2], r[:, 3]) & shapely.contains_xy(self.inner, r[:, 0], r[:, 3]))
            for k in np.nonzero(inside)[0]:
                if self.holes and not self.inner_p.contains(box(*r[k])):
                    inside[k] = False
            ok[idx] = inside
        return ok

    def place_one(self, part, region, score, exclude):
        """Best clear pose of part with its centre in region (shapely geometry); score(pose) -> float (lower better)."""
        r = self.place_many(part, region, score, exclude, 1)
        return r[0] if r else None

    def place_many(self, part, region, score, exclude, k):
        """The k best clear poses, best first (ties: pose order)."""
        bx = region.bounds
        xs = np.arange(math.floor(bx[0] / STEP) * STEP, bx[2] + 1e-9, STEP)
        ys = np.arange(math.floor(bx[1] / STEP) * STEP, bx[3] + 1e-9, STEP)
        found = []
        for a in ANGLES:
            lr = F.rbbox(part.cy, a)
            gx, gy = np.meshgrid(xs, ys)
            gx, gy = gx.ravel(), gy.ravel()
            cx = gx + (lr[0] + lr[2]) / 2
            cy = gy + (lr[1] + lr[3]) / 2
            inreg = shapely.contains_xy(region, cx, cy)
            gx, gy = gx[inreg], gy[inreg]
            rects = np.stack([gx + lr[0], gy + lr[1], gx + lr[2], gy + lr[3]], axis=1)
            ok = self.clear_mask(part, rects, exclude)
            for i in np.nonzero(ok)[0]:
                pose = (round(float(gx[i]), 4), round(float(gy[i]), 4), a)
                found.append((score(pose), pose))
        found.sort()
        return found[:k]

    def place_block(self, members, max_mm, exclude):
        """Smallest rigid translation (at most max_mm) that clears every member."""
        n = int(max_mm / STEP)
        vs = sorted(((i * STEP) ** 2 + (j * STEP) ** 2, i * STEP, j * STEP) for i in range(-n, n + 1) for j in range(-n, n + 1)
                    if (i * STEP) ** 2 + (j * STEP) ** 2 <= max_mm ** 2 + 1e-9)
        base = {r: self.parts[r].rect() for r in members}
        arr = np.array([[d, dx, dy] for d, dx, dy in vs])
        ok = np.ones(len(arr), dtype=bool)
        for r in members:
            b = base[r]
            rects = np.stack([b[0] + arr[:, 1], b[1] + arr[:, 2], b[2] + arr[:, 1], b[3] + arr[:, 2]], axis=1)
            idx = np.nonzero(ok)[0]
            if len(idx) == 0:
                break
            ok[idx] &= self.clear_mask(self.parts[r], rects[idx], exclude)
        idx = np.nonzero(ok)[0]
        if len(idx) == 0:
            return None
        k = idx[0]
        return float(math.sqrt(arr[k, 0])), float(arr[k, 1]), float(arr[k, 2])




def diagnose(B, part, region, exclude):
    """Counts of candidate poses (centre in region, four angles, STEP grid) clear of each obstacle class."""
    bx = region.bounds
    xs = np.arange(math.floor(bx[0] / STEP) * STEP, bx[2] + 1e-9, STEP)
    ys = np.arange(math.floor(bx[1] / STEP) * STEP, bx[3] + 1e-9, STEP)
    n = {'candidates': 0, 'clear_of_courtyards': 0, 'clear_of_through_hole_pads': 0, 'clear_of_link_keep_outs_and_rule_areas': 0,
         'inside_outline': 0, 'clear_of_all': 0}
    for a in ANGLES:
        lr = F.rbbox(part.cy, a)
        gx, gy = np.meshgrid(xs, ys)
        gx, gy = gx.ravel(), gy.ravel()
        m = shapely.contains_xy(region, gx + (lr[0] + lr[2]) / 2, gy + (lr[1] + lr[3]) / 2)
        gx, gy = gx[m], gy[m]
        R = np.stack([gx + lr[0], gy + lr[1], gx + lr[2], gy + lr[3]], axis=1)
        if not len(R):
            continue
        cy, th = B.obstacles(exclude, [R[:, 0].min(), R[:, 1].min(), R[:, 2].max(), R[:, 3].max()])
        a1 = ~_any_overlap(R, cy)
        a2 = ~_any_overlap(R, th)
        a3 = ~_any_overlap(R, B.keep_all) & (part.exempt | ~_any_overlap(R, B.keep_nonex)) & ~_any_overlap(R, B.rules)
        a4 = (shapely.contains_xy(B.inner, R[:, 0], R[:, 1]) & shapely.contains_xy(B.inner, R[:, 2], R[:, 3]) &
              shapely.contains_xy(B.inner, R[:, 2], R[:, 1]) & shapely.contains_xy(B.inner, R[:, 0], R[:, 3]))
        n['candidates'] += len(R)
        n['clear_of_courtyards'] += int(a1.sum())
        n['clear_of_through_hole_pads'] += int(a2.sum())
        n['clear_of_link_keep_outs_and_rule_areas'] += int(a3.sum())
        n['inside_outline'] += int(a4.sum())
        n['clear_of_all'] += int(B.clear_mask(part, R, exclude).sum())
    return n
