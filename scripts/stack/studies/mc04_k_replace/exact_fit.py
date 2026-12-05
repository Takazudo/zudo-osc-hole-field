"""DS-266 (run 2h): exact, face-aware clearance test for the hand steps (tail_zone_fix.py, bypass_nudge.py).
A candidate pose of one part is tested on real rectangles, not on the outward-rounded 0.1 mm occupancy cells:
  - its courtyard grown by GROW lies inside the K outline less EDGE and clear of the cut-out grown by EDGE;
  - it does not overlap a reservation of its own face (setup's list, the rail-protection reserve included);
  - it does not overlap another courtyard on its face grown by GROW (a gap of at least 2 x GROW = 0.35 mm), a
    through-hole pad box (TH_GROW) of a part on the other face, or the courtyard of a hand-placed through-hole part
    on the other face (DS-264 (2));
  - its own through-hole pad boxes do not overlap a courtyard on the other face;
  - link keep-outs by face: a rear part is tested against every placed link's K connector body, tail zone and latch
    margin (the K connectors are rear parts); a front part against every slot (no front part over a slot).
Rectangles that only touch do not overlap."""
import numpy as np
from shapely.geometry import box

import k_rows as K
import link_check_2c as lc
import link_check_ds249 as l9


def link_keepouts():
    gate = {l['id']: l for l in __import__('json').loads((lc.ROOT / lc.GATE).read_text())['links'] if l.get('placed')}
    rs = {l['id']: l for l in __import__('json').loads((K.HERE / K.RESITE).read_text())['links']}
    rear, front = [], []
    for lid, l in gate.items():
        g = (rs.get(lid) or l)['geometry']
        d = rs[lid].get('direction', l['direction']) if lid in rs else l['direction']
        _, _, zone, margin, _ = l9.bands(g['K_connector'], lc.toward(d, False), l9.LEAD_GAP_K)
        rear += [(lid, 'K connector body', g['K_connector']), (lid, 'K tail zone', zone), (lid, 'K latch margin', margin)]
        front.append((lid, 'slot', g['slot']))
    return {'B': rear, 'F': front}


def _arr(rs):
    return np.array(rs, dtype=float).reshape(-1, 4)


def _over(a, r):
    return bool(((a[:, 0] < r[2]) & (a[:, 2] > r[0]) & (a[:, 1] < r[3]) & (a[:, 3] > r[1])).any()) if len(a) else False


class Fit:
    def __init__(self, c, poses, window):
        """c: K.setup context; poses: {ref: panel pose} of every placed part; window: panel rect of the search."""
        self.m = c['m']
        self.k_in = c['k_in']
        self.cut = box(K.CUT[0] - K.EDGE, K.CUT[1] - K.EDGE, K.CUT[2] + K.EDGE, K.CUT[3] + K.EDGE)
        wb = box(*window)
        self.res = {f: [g for _, _, g in c['res'][f] if g.intersects(wb)] for f in 'FB'}
        self.res_box = {f: _arr([g.bounds for g in self.res[f] if g.equals(box(*g.bounds))]) for f in 'FB'}
        self.res_poly = {f: [g for g in self.res[f] if not g.equals(box(*g.bounds))] for f in 'FB'}
        ko = link_keepouts()
        self.keep = {f: [(lid, kind, r) for lid, kind, r in ko[f] if lc.hit(r, window)] for f in 'FB'}
        self.keep_arr = {f: _arr([r for *_, r in self.keep[f]]) for f in 'FB'}
        self.poses = dict(poses)
        self.window = window
        self._index()

    def _index(self):
        cy = {'F': [], 'B': []}
        th = {'F': [], 'B': []}       # through-hole boxes acting on this face (parts on the other face)
        hand = {'F': [], 'B': []}     # hand-placed through-hole courtyards acting on this face
        refs = {'F': [], 'B': []}
        for r, pose in self.poses.items():
            p = self.m.parts.get(r)
            if p is None:
                continue
            g = p.world_rect(pose, K.GROW)
            if not lc.hit(g, [self.window[0] - 20, self.window[1] - 20, self.window[2] + 20, self.window[3] + 20]):
                continue
            f = 'B' if pose[3] else 'F'
            o = 'F' if f == 'B' else 'B'
            cy[f].append(g)
            refs[f].append(r)
            th[o] += p.th_rects(pose)
            if K.RUN2G and r in K.HAND_FIXED and p.th:
                hand[o].append(g)
        self.refs = refs
        self.cy = {f: _arr(cy[f]) for f in 'FB'}
        self.th = {f: _arr(th[f]) for f in 'FB'}
        self.hand = {f: _arr(hand[f]) for f in 'FB'}

    def remove(self, ref):
        self.poses.pop(ref, None)
        self._index()

    def add(self, ref, pose):
        self.poses[ref] = pose
        self._index()

    def why(self, ref, pose):
        """None when the pose is clear, else the first reason it is not."""
        p = self.m.parts[ref]
        f = 'B' if pose[3] else 'F'
        o = 'F' if f == 'B' else 'B'
        g = p.world_rect(pose, K.GROW)
        bg = box(*g)
        if not self.k_in.contains(bg) or bg.intersection(self.cut).area > 0:
            return 'outline or cut-out'
        if _over(self.res_box[f], g) or any(bg.intersection(q).area > 0 for q in self.res_poly[f]):
            return 'reservation'
        if _over(self.keep_arr[f], g):
            return 'link keep-out (' + ('K connector body, tail zone or latch margin' if f == 'B' else 'slot') + ')'
        if _over(self.cy[f], g):
            return 'courtyard gap under 0.35 mm'
        if _over(self.th[f], g):
            return 'through-hole pad of a part on the other face'
        if _over(self.hand[f], g):
            return 'hand-placed through-hole courtyard on the other face'
        for t in p.th_rects(pose):
            if _over(self.cy[o], t) or _over(self.res_box[o], t):
                return 'own through-hole pad on the other face'
        return None
