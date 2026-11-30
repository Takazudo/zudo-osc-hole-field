"""DS-270 (DS-248 step 5, second pass): front-board eviction around the FH12 sites, on copies.

  evict270.py run BOARD EXTRACT RULES RESITE FLIPPED OUT_DIR    place the evicted parts (at most three passes) and
                                                                 write poses.json and eviction.json
  evict270.py resite-candidates BOARD BOARD_FILE RESITE EVICTION.json OUT.json
                                                                 DS-248 (b) re-site candidates for the links of the
                                                                 parts still stuck (reported, not applied)

Rules (DS-270 on DS-269, limits ASSUMED). JL and JR: each evicted part first gets the DS-269 placement (an IC: its
block by one rigid translation of at most 25 mm, else the IC alone with its block parts following; a passive: free
rear-face room within 15 mm of its owner IC, else within its move limit). A part with no room then tries, in order,
stopping at the first that works: (a) rotation in 90 degree steps at any pose inside the DS-269 limits (for an IC,
its block rotated rigidly about the IC; for a single part the DS-269 search already covers the four angles);
(b) a shove of at most 6 neighbours that are not in the way and not yet moved, each by at most 5.0 mm, only
0603 or smaller, SOD-123, SOT-23 and SOT-363 packages, each keeping its M1 pair and its M2 pads; (c) for an IC, its
block travels up to 40 mm (rigid, four angles; else the IC alone with its block parts following) and ends with the
IC courtyard within 20 mm of the courtyard of an IC it shares a signal net with; (d) a move to the front face, only
for a package that face already carries, clear of every front courtyard (panel hardware included), through-hole
pad, front rule area and the outline; an IC goes with its bypass capacitors (at most 6 IC blocks per board, each
named); a single part counts against the DS-269 cap of 10 face changes. A decoupling capacitor that met M1 and whose
DS-269 placement would lose it first gets the (b) shove aiming at 3.0 mm from its IC (as DS-270 (1) does for C122),
and an IC placed by (b) prefers a pose at which its capacitors keep M1. A part still stuck stays where it is and
is recorded with its links; if a part placed earlier in the pass took its spot, the pass is recomputed with that
part held in place from the start (it is still tried at its turn). P: the DS-269 run, then one neighbour-shove try
for C122 aiming at 3.0 mm from the U102 supply pad.
Caps: JL 200, JR 140, P 80 moved parts (shoved neighbours count). Host python, repository root."""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evict as E9  # noqa: E402
import fe_common as F  # noqa: E402
import placer as PL  # noqa: E402
from metrics_front import AMP_PINS  # noqa: E402

SHOVE = re.compile(r'^(R|C|L)0(603|402|201)$|^LED0(402|201)|^SOD-123$|^SOT-23$|^SOT-363$')
SHOVE_MAX = 6
SHOVE_MM = 5.0
TRAVEL_MM = 40.0
NEAR_IC_MM = 20.0
FRONT_IC_BLOCKS = 6
FRONT_SINGLE = 10
SHOVE_TRIES = 40
SHOVE_TRIES_M1 = 200   # once a shove works but loses M1, further poses are tried up to this count
centre = E9.centre


def _overlap_lists(R, O):
    """R (n, 4), O (m, 4) -> bool (n, m)."""
    out = np.zeros((len(R), len(O)), dtype=bool)
    for i in range(0, len(R), 2000):
        c = R[i:i + 2000]
        out[i:i + 2000] = ((c[:, None, 0] < O[None, :, 2]) & (c[:, None, 2] > O[None, :, 0]) &
                           (c[:, None, 1] < O[None, :, 3]) & (c[:, None, 3] > O[None, :, 1]))
    return out


class RearBoard(PL.Board):
    nocy = False

    def obstacles(self, exclude, window):
        cy, th = super().obstacles(exclude, window)
        return (PL._arr([]) if self.nocy else cy), th


class FrontBoard(PL.Board):
    """Front face: every front courtyard (panel hardware included), every through-hole pad, front rule areas that
    keep footprints out, the outline less EDGE. No link keep-out (the FH12 connectors stand on the rear face)."""
    nocy = False

    def __init__(self, parts, outline, rule_boxes):
        super().__init__(parts, outline, [], rule_boxes)

    def obstacles(self, exclude, window):
        cy, th = [], []
        w = F.grow(window, 3.0)
        for r, p in self.parts.items():
            if r in exclude:
                continue
            if not p.back and not self.nocy:
                rr = p.rect()
                if rr is not None and F.hit(rr, w):
                    cy.append(F.grow(rr, F.GAP))
            for t in p.th_rects():
                if F.hit(t, w):
                    th.append(t)
        return PL._arr(cy), PL._arr(th)


def face_rule_boxes(path, layer):
    d = json.loads(Path(path).read_text())['rule_areas']
    return [[r['box'][0] - F.OFFSET[0], r['box'][1] - F.OFFSET[1], r['box'][2] - F.OFFSET[0], r['box'][3] - F.OFFSET[1]]
            for r in d if layer in r['layers'] and (r['no_footprints'] or ':keepout:' in r['name'])]


class Evictor270(E9.Evictor):
    def __init__(self, board, extract, resite, rules, flipped):
        super().__init__(board, extract, resite, rules)
        self.B = RearBoard(self.parts, self.outline, self.sites, self.rule_boxes)
        self.FB = FrontBoard(self.parts, self.outline, face_rule_boxes(rules, 'F.Cu'))
        self.flipped = json.loads(Path(flipped).read_text())['footprints']
        self.front_pkgs = sorted({p.pkg for p in self.parts.values() if not p.back and not p.th})
        self.c0 = {r: centre(p.rect()) for r, p in self.parts.items() if p.rect()}
        self.amps = self._amp_nets()
        self.m1_met0 = {}
        for r in self.parts:
            u = (self.io.get(r) or {}).get('decouples_ref')
            if u in self.parts and self.parts[u].back == self.parts[r].back and (self.link_d(r, u) or 99.0) <= 3.0:
                self.m1_met0[r] = u
        self.reset()

    # ---- state -------------------------------------------------------------------------------------------------
    def reset(self):
        self.moves, self.moved, self.faces, self.shoves = [], set(), {}, []
        self.front_blocks, self.front_single = [], []
        self.pending = set()

    def snap(self):
        return ({r: (p.pose, p.back, p.f, p.cy) for r, p in self.parts.items()}, list(self.moves), set(self.moved),
                dict(self.faces), list(self.shoves), list(self.front_blocks), list(self.front_single), set(self.pending))

    def restore(self, s):
        for r, (pose, back, f, cy) in s[0].items():
            p = self.parts[r]
            p.pose, p.back, p.f, p.cy = pose, back, f, cy
        self.moves, self.moved, self.faces, self.shoves = list(s[1]), set(s[2]), dict(s[3]), list(s[4])
        self.front_blocks, self.front_single = list(s[5]), list(s[6])
        self.pending.clear()
        self.pending |= s[7]

    def flip(self, r):
        p = self.parts[r]
        g = self.flipped[r]
        p.f = dict(p.f, pads=g['pads'], courtyard=g['courtyard'])
        p.cy = g['courtyard']
        p.back = False
        self.faces[r] = 'F'

    def put(self, r, pose, k, how, extra=None):
        p = self.parts[r]
        p.pose = pose
        self.moved.add(r)
        o = self.owner.get(r)
        row = {'ref': r, 'package': p.pkg, 'pass': k, 'how': how, 'owner': o, 'owner_rule': self.rule.get(r),
               'face': 'front' if not p.back else 'rear',
               'from_board': [round(p.pose0[0] + F.OFFSET[0], 4), round(p.pose0[1] + F.OFFSET[1], 4), p.pose0[2]],
               'to_board': [round(pose[0] + F.OFFSET[0], 4), round(pose[1] + F.OFFSET[1], 4), pose[2]],
               'moved_mm': round(math.dist(self.c0[r], centre(p.rect())), 3)}
        if o and o != r and self.parts[o].rect():
            row['to_owner_courtyard_mm'] = round(box(*self.parts[o].rect()).distance(Point(*centre(p.rect()))), 3)
        if extra:
            row.update(extra)
        self.moves.append(row)

    # ---- M1 / M2 keepers ---------------------------------------------------------------------------------------
    def _amp_nets(self):
        out = []
        for u, p in sorted(self.parts.items()):
            mpn = (self.io.get(u) or {}).get('mpn') or ''
            k = next((a for a in AMP_PINS if mpn.startswith(a)), None)
            if not k:
                continue
            pn = {n: net for n, net, _ in p.pads()}
            for ip in AMP_PINS[k]['inv']:
                if ip not in pn:
                    continue
                op = AMP_PINS[k]['pairs'].get(ip)
                if not F.sig(pn[ip]) or (op in pn and pn[op] == pn[ip]):
                    continue
                out.append((u, ip, pn[ip]))
        return out

    def keepers(self, q):
        """M1 and M2 items that part q meets now and must keep when shoved."""
        p = self.parts[q]
        out = []
        u = (self.io.get(q) or {}).get('decouples_ref')
        if u in self.parts and self.parts[u].back == p.back:
            d = self.link_d(q, u)
            if d is not None and d <= 3.0:
                out.append(('M1', u, None, None))
        for amp, ip, net in self.amps:
            if amp == q or self.parts[amp].back != p.back:
                continue
            axy = next(xy for n, _, xy in self.parts[amp].pads() if n == ip)
            for n, pnet, xy in p.pads():
                if pnet == net and math.dist(xy, axy) <= 5.0:
                    out.append(('M2', amp, ip, n))
        return out

    def keeps(self, q, pose, items):
        p = self.parts[q]
        old = p.pose
        p.pose = pose
        ok = True
        for kind, u, ip, n in items:
            if kind == 'M1':
                d = self.link_d(q, u)
                ok = d is not None and d <= 3.0
            else:
                axy = next(xy for m, _, xy in self.parts[u].pads() if m == ip)
                xy = next(xy for m, _, xy in p.pads() if m == n)
                ok = math.dist(xy, axy) <= 5.0
            if not ok:
                break
        p.pose = old
        return ok

    # ---- searches ----------------------------------------------------------------------------------------------
    def disc(self, r, mm):
        return Point(*self.c0[r]).buffer(mm)

    def disp_score(self, r):
        p = self.parts[r]
        c = centre(p.rect())
        return lambda pose: math.dist(centre(p.rect(pose)), c)

    def shoveable(self, q, E, pending):
        p = self.parts[q]
        return (p.back and p.movable and not F.is_gh(p) and SHOVE.search(p.pkg) is not None and q not in E and q not in pending
                and q not in self.moved)

    def shove_candidates(self, B, part, region, exclude, E, pending, score):
        """Poses of part clear of everything but at most SHOVE_MAX shoveable rear courtyards, best score first."""
        bx = region.bounds
        xs = np.arange(math.floor(bx[0] / PL.STEP) * PL.STEP, bx[2] + 1e-9, PL.STEP)
        ys = np.arange(math.floor(bx[1] / PL.STEP) * PL.STEP, bx[3] + 1e-9, PL.STEP)
        found = []
        for a in PL.ANGLES:
            lr = F.rbbox(part.cy, a)
            gx, gy = np.meshgrid(xs, ys)
            gx, gy = gx.ravel(), gy.ravel()
            inreg = PL.shapely.contains_xy(region, gx + (lr[0] + lr[2]) / 2, gy + (lr[1] + lr[3]) / 2)
            gx, gy = gx[inreg], gy[inreg]
            if not len(gx):
                continue
            R = np.stack([gx + lr[0], gy + lr[1], gx + lr[2], gy + lr[3]], axis=1)
            B.nocy = True
            hard = B.clear_mask(part, R, exclude)
            B.nocy = False
            idx = np.nonzero(hard)[0]
            if not len(idx):
                continue
            R2 = R[idx]
            w = F.grow([R2[:, 0].min(), R2[:, 1].min(), R2[:, 2].max(), R2[:, 3].max()], 1.0)
            refs, rects = [], []
            for q, p in sorted(self.parts.items()):
                if q in exclude or not p.back:
                    continue
                rr = p.rect()
                if rr is not None and F.hit(rr, w):
                    refs.append(q)
                    rects.append(F.grow(rr, F.GAP))
            if not refs:
                continue
            M = _overlap_lists(R2, PL._arr(rects))
            okq = np.array([self.shoveable(q, E, pending) for q in refs])
            cnt = M.sum(axis=1)
            sel = ~(M & ~okq[None, :]).any(axis=1) & (cnt >= 1) & (cnt <= SHOVE_MAX)
            for i in np.nonzero(sel)[0]:
                pose = (round(float(gx[idx[i]]), 4), round(float(gy[idx[i]]), 4), a)
                found.append((score(pose), pose, tuple(refs[j] for j in np.nonzero(M[i])[0])))
        found.sort()
        return found

    def try_shove(self, B, part, pose, blockers, exclude):
        """Shove each blocker at most SHOVE_MM to free rear room with part at pose; None if one cannot go."""
        part.pose = pose
        done, out = set(), []
        for q in sorted(blockers):
            qp = self.parts[q]
            items = self.keepers(q)
            ex = (set(exclude) - {part.ref}) | {q} | (set(blockers) - done)
            cands = B.place_many(qp, Point(*centre(qp.rect())).buffer(SHOVE_MM), self.disp_score(q), ex, 400)
            chosen = next((c for c in cands if self.keeps(q, c[1], items)), None)
            if chosen is None:
                return None
            out.append((q, chosen[1], round(chosen[0], 3), [list(map(str, i[:2])) for i in items]))
            qp.pose = chosen[1]
            done.add(q)
        return out

    def place_rigid(self, B, mem, u, max_mm, exclude, angles, cond=None):
        """Smallest rigid move of the block mem about IC u (rotation by each angle, translation at most max_mm) that
        clears every member (and meets cond(u_pose)); returns (translation_mm, angle, {ref: pose}) or None."""
        n = int(max_mm / PL.STEP)
        vs = sorted(((i * PL.STEP) ** 2 + (j * PL.STEP) ** 2, i * PL.STEP, j * PL.STEP) for i in range(-n, n + 1)
                    for j in range(-n, n + 1) if (i * PL.STEP) ** 2 + (j * PL.STEP) ** 2 <= max_mm ** 2 + 1e-9)
        arr = np.array([[d, dx, dy] for d, dx, dy in vs])
        ux, uy, _ = self.parts[u].pose
        best = None
        for th in angles:
            base = {}
            for m in mem:
                x, y, a = self.parts[m].pose
                dx, dy = F.rot(x - ux, y - uy, th)
                base[m] = (ux + dx, uy + dy, (a + th) % 360.0)
            ok = np.ones(len(arr), dtype=bool)
            for m in mem:
                b = self.parts[m].rect(base[m])
                rects = np.stack([b[0] + arr[:, 1], b[1] + arr[:, 2], b[2] + arr[:, 1], b[3] + arr[:, 2]], axis=1)
                idx = np.nonzero(ok)[0]
                if not len(idx):
                    break
                ok[idx] &= B.clear_mask(self.parts[m], rects[idx], exclude)
            for k in np.nonzero(ok)[0]:
                pu = (base[u][0] + arr[k, 1], base[u][1] + arr[k, 2], base[u][2])
                if cond is not None and not cond(pu):
                    continue
                cand = (float(math.sqrt(arr[k, 0])), th, {m: (round(base[m][0] + arr[k, 1], 4), round(base[m][1] + arr[k, 2], 4),
                                                              base[m][2]) for m in mem})
                if best is None or cand[0] < best[0] - 1e-9:
                    best = cand
                break
        return best

    def near_ic(self, u):
        """cond(u_pose): u's courtyard within NEAR_IC_MM of the courtyard of an IC sharing a signal net with u."""
        nets = {n for n in self.parts[u].nets.values() if F.sig(n)}
        others = [r for r, p in self.parts.items() if r.startswith('U') and r != u and nets & {n for n in p.nets.values() if F.sig(n)}]

        def cond(pose):
            ru = box(*self.parts[u].rect(pose))
            return any(ru.distance(box(*self.parts[o].rect())) <= NEAR_IC_MM for o in others)
        return cond

    def ic_alone_gen(self, B, u, mem, pending, radius, cond=None, tries=300):
        """Clear poses of IC u alone within radius (and cond), preferring one where every decoupling capacitor of u that
        met M1 can again be placed with its rail pad within 2.95 mm."""
        p = self.parts[u]
        cands = B.place_many(p, self.disc(u, radius), self.scorer(u, None), set(mem) | pending, 4000 if cond else tries)
        if cond:
            cands = [c for c in cands if cond(c[1])][:tries]
        if not cands:
            return None
        caps = sorted(m for m in mem if self.rule.get(m) == 'decoupling' and (self.link_d(m, u) or 99) <= 3.0)
        if not caps:
            return cands[0]
        keep = {m: self.parts[m].pose for m in caps + [u]}
        for sc, pose in cands:
            p.pose = pose
            ok = True
            for m in caps:
                q = self.parts[m]
                reg = self.disc(m, max(radius, F.BLOCK_MM)).intersection(box(*p.rect()).buffer(4.0))
                b = B.place_one(q, reg, self.scorer(m, u), (pending | set(caps)) - {u}) if not reg.is_empty else None
                if b is None or self.link_d_pose(m, u, b[1]) > 2.95:
                    ok = False
                    break
                q.pose = b[1]
            for m, v in keep.items():
                self.parts[m].pose = v
            if ok:
                return (sc, pose)
        return cands[0]

    # ---- steps -------------------------------------------------------------------------------------------------
    def followers(self, u, mem, oldpose, k, lim, pending, step):
        """Block parts of IC u that must follow it (overlapped by its new courtyard, or a decoupling capacitor or a
        5 mm neighbour that lost its distance): placed beside u within lim; False if an overlapped one has no room."""
        p = self.parts[u]
        nr = F.grow(p.rect(), F.GAP)
        fol = []
        for m in mem:
            if m == u or not self.parts[m].back:
                continue
            d0, d1 = self.link_d_pose_u(m, u, oldpose), self.link_d(m, u)
            lm = 3.0 if self.rule.get(m) == 'decoupling' else 5.0
            hitm = F.hit(nr, self.parts[m].rect()) and p.back
            if hitm or (d0 is not None and d0 <= lm and (d1 is None or d1 > lm)):
                fol.append((self.rule.get(m) != 'decoupling', m, hitm))
        fol.sort()
        left = []
        for _, m, hitm in fol:
            q = self.parts[m]
            reg, o = self.region_now(m, lim)
            B = self.B if q.back else self.FB
            best = B.place_one(q, reg, self.scorer(m, o), pending | {m})
            if best is None:
                best = B.place_one(q, self.disc(m, lim), self.scorer(m, o), pending | {m})
            if best is None:
                if hitm:
                    return None
                left.append(m)
                continue
            self.put(m, best[1], k, f'follows its IC ({step})')
            pending.discard(m)
        return left

    def region_now(self, ref, lim):
        o = self.owner.get(ref)
        d = self.disc(ref, lim)
        if o and o != ref and self.parts[o].rect():
            near = d.intersection(box(*self.parts[o].rect()).buffer(F.PART_MM))
            return (near if not near.is_empty else d), o
        return d, None

    def link_d_pose_u(self, m, u, upose):
        return self.link_d(m, u, upose)

    def ic_steps(self, r, k, pending, E):
        """DS-269 placement, then (a) to (d) for an IC in the way; returns (step, detail) or None, attempts."""
        mem = [m for m in self.block_of(r) if self.parts[m].back]
        tried = []
        u = self.parts[r]
        # DS-269: rigid translation of the block, at most 25 mm
        v = self.place_rigid(self.B, mem, r, F.BLOCK_MM, set(mem) | pending, (0.0,))
        if v is not None:
            for m in mem:
                self.put(m, v[2][m], k, 'IC with its block' if m == r else f'block of {r}', {'block_translation_mm': round(v[0], 3),
                                                                                            'step': 'DS-269 block translation'})
                pending.discard(m)
            return 'DS-269 block translation', {'block': mem, 'translation_mm': round(v[0], 3)}, tried
        tried.append('DS-269 block translation: no clear rigid translation within 25 mm')
        # DS-269: the IC alone within 25 mm, its block parts following
        s = self.snap()
        old = u.pose
        best = self.ic_alone(r, mem, pending)
        if best is not None:
            self.put(r, best[1], k, 'IC alone; block parts follow where needed', {'step': 'DS-269 IC alone'})
            pending.discard(r)
            left = self.followers(r, mem, old, k, F.BLOCK_MM, pending, 'DS-269 IC alone')
            if left is not None:
                return 'DS-269 IC alone', {'followers_left_in_place': left}, tried
            self.restore(s)
            tried.append('DS-269 IC alone: an overlapped block part had no room')
        else:
            tried.append('DS-269 IC alone: no clear pose within 25 mm')
        # (a) the block rotated rigidly about the IC, translation at most 25 mm
        v = self.place_rigid(self.B, mem, r, F.BLOCK_MM, set(mem) | pending, (90.0, 180.0, 270.0))
        if v is not None:
            for m in mem:
                self.put(m, v[2][m], k, 'IC with its block, rotated' if m == r else f'block of {r}, rotated',
                         {'block_translation_mm': round(v[0], 3), 'block_rotation_deg': v[1], 'step': '(a) rotation'})
                pending.discard(m)
            return '(a) rotation', {'block': mem, 'rotation_deg': v[1], 'translation_mm': round(v[0], 3)}, tried
        tried.append('(a) rotation: no clear rigid rotation of the block within 25 mm (the IC alone already tried four angles)')
        # (b) the IC alone with up to 6 small neighbours shoved
        res = self.shove_place(r, self.disc(r, F.BLOCK_MM), self.scorer(r, None), set(mem) | pending, E, pending, k,
                               after=lambda old_: self.followers(r, mem, old_, k, F.BLOCK_MM, pending, '(b) shove'), m1_of=r)
        if res:
            return '(b) shove', res, tried
        tried.append('(b) shove: no pose within 25 mm clear but for at most 6 shoveable neighbours that can each go within 5.0 mm')
        # (c) block travel up to 40 mm, ending within 20 mm of a net-sharing IC
        cond = self.near_ic(r)
        v = self.place_rigid(self.B, mem, r, TRAVEL_MM, set(mem) | pending, PL.ANGLES, cond)
        if v is not None:
            for m in mem:
                self.put(m, v[2][m], k, 'IC with its block, travel' if m == r else f'block of {r}, travel',
                         {'block_translation_mm': round(v[0], 3), 'block_rotation_deg': v[1], 'step': '(c) block travel'})
                pending.discard(m)
            return '(c) block travel', {'block': mem, 'rotation_deg': v[1], 'translation_mm': round(v[0], 3)}, tried
        s = self.snap()
        best = self.ic_alone_gen(self.B, r, mem, pending, TRAVEL_MM, cond)
        if best is not None:
            self.put(r, best[1], k, 'IC alone, travel; block parts follow where needed', {'step': '(c) block travel'})
            pending.discard(r)
            left = self.followers(r, mem, old, k, TRAVEL_MM, pending, '(c) block travel')
            if left is not None:
                return '(c) block travel', {'ic_alone': True, 'followers_left_in_place': left}, tried
            self.restore(s)
        tried.append('(c) block travel: no clear pose within 40 mm ending within 20 mm of a net-sharing IC')
        # (d) the front face, with the bypass capacitors
        res = self.front_ic(r, mem, k, pending)
        if res:
            return '(d) front face', res, tried
        tried.append('(d) front face: ' + self._front_no)
        return None, None, tried

    def shove_place(self, r, region, score, exclude, E, pending, k, after=None, accept=None, m1_of=None, step='(b) shove'):
        """Place r at the best pose clear but for shoveable neighbours (accept(pose) if given); for an IC (m1_of), a pose
        at which its decoupling capacitors keep M1 is preferred over the first that works."""
        p = self.parts[r]
        B = self.B
        cands = self.shove_candidates(B, p, region, exclude, E, pending, score)
        if accept is not None:
            cands = [c for c in cands if accept(c[1])]
        caps = sorted(c for c, u in self.m1_met0.items() if u == m1_of and (self.link_d(c, u) or 99.0) <= 3.0) if m1_of else []
        fb = None
        seen = 0
        for sc, pose, blk in cands:
            if seen >= (SHOVE_TRIES_M1 if fb is not None else SHOVE_TRIES):
                break
            seen += 1
            s = self.snap()
            old = p.pose
            sh = self.try_shove(B, p, pose, blk, exclude)
            if sh is None:
                self.restore(s)
                continue
            p.pose = old
            self.put(r, pose, k, 'placed with neighbours shoved', {'step': step, 'shoved': [x[0] for x in sh]})
            pending.discard(r)
            for q, qpose, d, items in sh:
                self.parts[q].pose = self.parts[q].pose0  # put() records from pose0; the shove pose is set below
                self.put(q, qpose, k, f'shoved for {r}', {'step': '(b) shove (neighbour)', 'shove_mm': d, 'keeps': items})
                self.shoves.append({'for': r, 'neighbour': q, 'package': self.parts[q].pkg, 'moved_mm': d, 'keeps': items})
            res = {'pose': list(pose), 'shoved': [{'ref': q, 'mm': d} for q, _, d, _ in sh]}
            if after is not None:
                left = after(old)
                if left is None:
                    self.restore(s)
                    continue
                res['followers_left_in_place'] = left
            lost = [c for c in caps if (self.link_d(c, m1_of) or 99.0) > 3.0 or self.parts[c].back != self.parts[m1_of].back]
            if not lost:
                return res
            if fb is None:
                fb = (self.snap(), dict(res, m1_lost=lost))
            self.restore(s)
        if fb is not None:
            self.restore(fb[0])
            return fb[1]
        return None

    def front_ic(self, r, mem, k, pending):
        u = self.parts[r]
        if u.pkg not in self.front_pkgs:
            self._front_no = f'the front face carries no {u.pkg}'
            return None
        if len(self.front_blocks) >= FRONT_IC_BLOCKS:
            self._front_no = f'{FRONT_IC_BLOCKS} IC blocks already on the front face'
            return None
        caps = sorted(m for m, p in self.parts.items() if (self.io.get(m) or {}).get('decouples_ref') == r and p.back and p.movable
                      and m in self.flipped)
        bad = [m for m in caps if self.parts[m].pkg not in self.front_pkgs]
        if bad:
            self._front_no = f'bypass part package not on the front face: {bad}'
            return None
        s = self.snap()
        for m in [r] + caps:
            self.flip(m)
        for radius, cond in ((F.BLOCK_MM, None), (TRAVEL_MM, self.near_ic(r))):
            cands = self.FB.place_many(u, self.disc(r, radius), self.disp_score(r), set(caps) | {r}, 4000 if cond else 300)
            if cond:
                cands = [c for c in cands if cond(c[1])][:300]
            fallback = None
            for sc, pose in cands:
                u.pose = pose
                placed, m1 = {}, True
                for m in caps:
                    q = self.parts[m]
                    reg = self.disc(m, max(radius, F.BLOCK_MM)).intersection(box(*u.rect()).buffer(4.0))
                    b = self.FB.place_one(q, reg, self.scorer(m, r), set(caps) - set(placed) - {m} | {m}) if not reg.is_empty else None
                    if b is None:
                        break
                    q.pose = b[1]
                    placed[m] = b[1]
                    if (self.link_d(m, r) or 99.0) > 2.95:
                        m1 = False
                if len(placed) == len(caps):
                    if m1:
                        fallback = (pose, dict(placed), True)
                        break
                    if fallback is None:
                        fallback = (pose, dict(placed), False)
                for m in caps:
                    self.parts[m].pose = s[0][m][0]
            if fallback:
                pose, placed, m1 = fallback
                for m in caps:
                    self.parts[m].pose = s[0][m][0]
                u.pose = s[0][r][0]
                self.put(r, pose, k, 'IC to the front face with its bypass capacitors', {'step': '(d) front face'})
                pending.discard(r)
                for m in caps:
                    self.put(m, placed[m], k, f'bypass of {r}, to the front face', {'step': '(d) front face'})
                    pending.discard(m)
                self.front_blocks.append({'ic': r, 'package': u.pkg, 'bypass': caps, 'm1_kept': m1,
                                          'limit_mm': radius, 'near_ic_condition': cond is not None})
                return {'front_block': r, 'bypass': caps, 'm1_kept': m1, 'limit_mm': radius}
        self.restore(s)
        self._front_no = 'no clear front-face pose for the IC with its bypass capacitors within 25 mm, or within 40 mm near a net-sharing IC'
        return None

    def part_steps(self, r, k, pending, E):
        p = self.parts[r]
        tried = []
        o_ = self.owner.get(r)
        fol = o_ in E and o_ != r and r in self.block_of_cache.get(o_, ())
        lim = F.BLOCK_MM if fol else F.PART_MM
        reg, o = self.region_now(r, lim)
        best = self.B.place_one(p, reg, self.scorer(r, o), pending | {r})
        how = 'beside its owner' if o else 'near where it stood (no IC owner)'
        if best is None and o:
            best = self.B.place_one(p, self.disc(r, lim), self.scorer(r, o), pending | {r})
            how += '; nearest the owner within the move limit'
        u = self.m1_met0.get(r)
        if best is not None and u and self.parts[u].back and self.link_d_pose(r, u, best[1]) > 3.0:
            reg2 = self.disc(r, lim).intersection(box(*self.parts[u].rect()).buffer(4.0))
            res = None
            if not reg2.is_empty:
                res = self.shove_place(r, reg2, self.scorer(r, u), pending | {r}, E, pending, k,
                                       accept=lambda ps: self.link_d_pose(r, u, ps) <= 3.0, step='(b) shove for M1')
            if res:
                return '(b) shove for M1', res, tried + ['DS-269 placement: room only beyond 3.0 mm of its IC (M1 lost)']
            tried.append('(b) shove for M1: no pose within 3.0 mm of its IC clear but for shoveable neighbours; DS-269 placement kept')
        if best is not None:
            self.put(r, best[1], k, how, {'step': 'DS-269 placement'})
            pending.discard(r)
            return 'DS-269 placement', {}, tried
        tried.append(f'DS-269 placement: no clear rear pose within {lim} mm')
        tried.append('(a) rotation: not distinct for a single part (the DS-269 search tries the four angles at every pose within the limit)')
        res = self.shove_place(r, self.disc(r, lim), self.scorer(r, o), pending | {r}, E, pending, k)
        if res:
            return '(b) shove', res, tried
        tried.append(f'(b) shove: no pose within {lim} mm clear but for at most 6 shoveable neighbours that can each go within 5.0 mm')
        tried.append('(c) block travel: applies to IC blocks only')
        if p.pkg not in self.front_pkgs:
            tried.append(f'(d) front face: the front face carries no {p.pkg}')
            return None, None, tried
        s = self.snap()
        self.flip(r)
        best = self.FB.place_one(p, reg, self.scorer(r, o), {r})
        if best is None:
            best = self.FB.place_one(p, self.disc(r, lim), self.scorer(r, o), {r})
        if len(self.front_single) >= FRONT_SINGLE:
            self.restore(s)
            tried.append('(d) front face: the DS-269 cap of 10 single-part face changes is used; ' +
                         ('a clear front pose exists within the limit (not applied)' if best else 'no clear front pose within the limit either'))
            return None, None, tried
        if best is None:
            self.restore(s)
            tried.append(f'(d) front face: no clear front pose within {lim} mm')
            return None, None, tried
        self.put(r, best[1], k, 'to the front face', {'step': '(d) front face'})
        pending.discard(r)
        self.front_single.append(r)
        return '(d) front face', {'face': 'front'}, tried

    # ---- passes ------------------------------------------------------------------------------------------------
    def run270(self, passes=3):
        fixed = set()
        restarts = []
        while True:
            self.restore(self.start)
            self.reset()
            r = self._passes(passes, fixed)
            clash = self._stuck_clash(r['stuck'])
            if not clash:
                r['recomputed_with_fixed'] = restarts
                return r
            restarts.append(sorted(clash))
            fixed |= set(clash)

    def _stuck_clash(self, stuck):
        out = set()
        for s in stuck:
            p = self.parts[s['ref']]
            if not p.back:
                continue
            rr = F.grow(p.rect(), F.GAP)
            for q in self.moved:
                if q != s['ref'] and self.parts[q].back and F.hit(rr, self.parts[q].rect()):
                    out.add(s['ref'])
        return out

    def _passes(self, passes, fixed):
        stop, steps, stuck = None, [], {}
        self.block_of_cache = {}
        for k in range(1, passes + 1):
            rows, E = E9.evict_set(self.parts, self.sites)
            E = set(E)
            if not E:
                break
            bad = sorted(r for r in E if not self.parts[r].movable)
            if bad:
                stop = {'pass': k, 'stop': 'a locked or through-hole part would have to move', 'parts': bad}
                break
            self.block_of_cache = {u: self.block_of(u) for u in E if u.startswith('U')}
            order = sorted(r for r in E if r.startswith('U')) + sorted((r for r in E if not r.startswith('U')),
                                                                       key=lambda r: (-E9._area(self.parts[r]), r))
            self.pending.clear()
            self.pending |= set(E) - fixed
            pending = self.pending
            tried_any = False
            for r in order:
                if r not in pending and r not in fixed:
                    continue
                tried_any = True
                if r.startswith('U'):
                    step, det, tried = self.ic_steps(r, k, pending, E)
                else:
                    step, det, tried = self.part_steps(r, k, pending, E)
                if step is None:
                    pending.discard(r)
                    stuck[r] = {'ref': r, 'pass': k, 'owner': self.owner.get(r), 'tried': tried,
                                'held_in_place_from_the_start': r in fixed}
                else:
                    stuck.pop(r, None)
                    steps.append({'ref': r, 'pass': k, 'step': step, 'tried_before': tried, **(det or {})})
            if len(self.moved) > F.CAP[self.board]:
                stop = {'pass': k, 'stop': f'part cap exceeded ({len(self.moved)} > {F.CAP[self.board]})'}
                break
            if not tried_any:
                break
        rows, E = E9.evict_set(self.parts, self.sites)
        for s in stuck.values():
            s['links'] = [x['link'] for x in rows if s['ref'] in x['evict']]
        return {'moves': self.moves, 'moved_parts': len(self.moved), 'remaining_in_the_way': sorted(E), 'stop': stop,
                'passes_used': max([m['pass'] for m in self.moves], default=0), 'steps': steps,
                'stuck': [stuck[r] for r in sorted(stuck) if r in E],
                'shoved_neighbours': self.shoves, 'front_ic_blocks': self.front_blocks, 'front_single_parts': self.front_single,
                'face_changes': sorted(self.faces), 'per_link_after': rows}

    def p_run(self):
        """P: the DS-269 run unchanged, then one neighbour-shove try for C122 (rail pad within 3.0 mm of U102)."""
        r = E9.Evictor.run(self)
        for m in r['moves']:
            self.moved.add(m['ref'])
        self.moves = list(r['moves'])
        rows, E = E9.evict_set(self.parts, self.sites)
        c, u = self.parts['C122'], 'U102'
        d0 = self.link_d('C122', u)
        reg = self.disc('C122', F.BLOCK_MM).intersection(box(*self.parts[u].rect()).buffer(4.0))
        sc = self.scorer('C122', u)
        cands = [x for x in self.shove_candidates(self.B, c, reg, {'C122'}, set(E), set(), sc)
                 if self.link_d_pose('C122', u, x[1]) <= 3.0]
        try_rec = {'target': 'C122 rail pad within 3.0 mm of the U102 supply pad', 'before_mm': round(d0, 3),
                   'candidate_poses_clear_but_for_shoveable_neighbours': len(cands)}
        done = None
        for n, (s_, pose, blk) in enumerate(cands[:SHOVE_TRIES]):
            snap = self.snap()
            sh = self.try_shove(self.B, c, pose, blk, {'C122'})
            if sh is None:
                self.restore(snap)
                continue
            done = (pose, sh)
            break
        if done:
            pose, sh = done
            self.moves = [m for m in self.moves if m['ref'] != 'C122']
            self.put('C122', pose, 1, 'DS-270 neighbour-shove try for M1', {'step': '(b) shove'})
            for q, qpose, d, items in sh:
                self.parts[q].pose = self.parts[q].pose0
                self.put(q, qpose, 1, 'shoved for C122', {'step': '(b) shove (neighbour)', 'shove_mm': d, 'keeps': items})
                self.shoves.append({'for': 'C122', 'neighbour': q, 'package': self.parts[q].pkg, 'moved_mm': d, 'keeps': items})
            try_rec.update({'result': 'works', 'after_mm': round(self.link_d('C122', u), 3), 'shoved': [{'ref': q, 'mm': d} for q, _, d, _ in sh]})
        else:
            try_rec.update({'result': 'fails: C122/U102 stays at the DS-269 distance, a recorded compromise (DS-270)',
                            'after_mm': round(d0, 3)})
        rows, E = E9.evict_set(self.parts, self.sites)
        r.update({'moves': self.moves, 'moved_parts': len(self.moved), 'remaining_in_the_way': sorted(E), 'per_link_after': rows,
                  'c122_shove_try': try_rec, 'shoved_neighbours': self.shoves, 'steps': [], 'stuck': [],
                  'front_ic_blocks': [], 'front_single_parts': [], 'face_changes': []})
        return r


def run(board, extract, rules, resite, flipped, out_dir):
    ev = Evictor270(board, extract, resite, rules, flipped)
    ev.start = ev.snap()
    r = ev.p_run() if board == 'P' else ev.run270()
    out = Path(out_dir)
    final = {}
    for m in r['moves']:
        final[m['ref']] = m['to_board']
    F.write(out / 'poses.json', {'board': board, 'poses': final, 'faces': {x: 'F' for x in r['face_changes']}})
    rec = {'decision': 'DS-270', 'board': board, 'rule': __doc__.split('Rules')[1].split('Host')[0].strip(),
           'inputs': {'extract': str(extract), 'rule_areas': str(rules), 'resite': str(resite), 'flipped': str(flipped)},
           'rear_rule_areas_kept_clear': len(ev.rule_boxes), 'front_rule_areas_kept_clear': len(ev.FB.rules),
           'front_face_packages': ev.front_pkgs, 'cap': F.CAP[board], **r, 'distinct_parts_moved': len(final)}
    F.write(out / 'eviction.json', rec)
    print(board, 'moved', len(final), 'stop', r['stop'], 'stuck', [s['ref'] for s in r['stuck']],
          'front blocks', [b['ic'] for b in r['front_ic_blocks']], 'shoved', len(r['shoved_neighbours']))


# ---- DS-248 (b) re-site candidates for the links of stuck parts ------------------------------------------------------
def resite_candidates(board, board_file, resite, eviction, out):
    l9, lc = F.l9, F.lc
    ev = json.loads(Path(eviction).read_text())
    links = sorted({l for s in ev['stuck'] for l in s['links']})
    gate = json.loads((F.ROOT / F.GATE).read_text())
    rs = {l['id']: l for l in json.loads(Path(resite).read_text())['links']}
    resite_d = json.loads(Path(resite).read_text())
    f_obs, _ = l9.obstacles(board_file, 'B.Cu')
    k_obs, _ = l9.obstacles(F.K_BOARD, 'B.Cu')
    k_front, _ = l9.obstacles(F.K_BOARD, 'F.Cu')
    geo = {}
    for l in gate['links']:
        if l.get('placed'):
            r = rs.get(l['id'])
            geo[l['id']] = ((r or l)['geometry'], r.get('direction', l['direction']) if r else l['direction'], l['front_board'])
    rows = []
    for lid in links:
        g, d, fb = geo[lid]
        uf, uk = lc.toward(d, True), lc.toward(d, False)
        ax = 0 if uf[0] else 1
        lat = 1 - ax
        others_f = [geo[o][0]['front_connector'] for o in geo if o != lid and geo[o][2] == fb]
        others_k = [geo[o][0]['K_connector'] for o in geo if o != lid]
        cands = []
        for i in range(-20, 21):
            s = i * 0.25
            dv = [0.0, 0.0]
            dv[lat] = s
            sh = lambda r_: [r_[0] + dv[0], r_[1] + dv[1], r_[2] + dv[0], r_[3] + dv[1]]  # noqa: E731
            fc, kc, slot = sh(g['front_connector']), sh(g['K_connector']), sh(g['slot'])
            fr = l9.end_check(fc, uf, f_obs, slot, True, l9.LEAD_GAP_FRONT)
            kr = l9.end_check(kc, uk, k_obs, slot, False, l9.LEAD_GAP_K, cut=resite_d.get('cut_out'))
            slot_front = sorted({l9.tag(o) for o in k_front if lc.hit(slot, o['rect'])})
            clash_f = any(lc.hit(fc, o) for o in others_f)
            clash_k = any(lc.hit(kc, o) for o in others_k)
            ok = fr['ok'] and kr['ok'] and not slot_front and not clash_f and not clash_k
            cands.append({'shift_mm': s, 'ok': ok, 'front_ok': fr['ok'], 'K_ok': kr['ok'],
                          'front_fails': fr['body_hits'] + fr['latch_margin_fails'] + fr['tail_zone_fails'],
                          'K_fails': kr['body_hits'] + kr['latch_margin_fails'] + kr['tail_zone_fails'] +
                          (['tail zone in the PD20 cut-out'] if kr.get('tail_zone_in_pd20_cut_out') else []),
                          'K_front_over_slot': slot_front, 'overlaps_another_front_connector': clash_f,
                          'overlaps_another_K_connector': clash_k})
        good = sorted((c for c in cands if c['ok'] and c['shift_mm'] != 0), key=lambda c: (abs(c['shift_mm']), c['shift_mm']))
        rows.append({'link': lid, 'front_board': fb, 'long_axis': 'xy'[lat], 'stuck_parts': sorted(s['ref'] for s in ev['stuck'] if lid in s['links']),
                     'smallest_clear_shift_mm': good[0]['shift_mm'] if good else None,
                     'clear_shifts_mm': [c['shift_mm'] for c in good],
                     'at_zero': next(c for c in cands if c['shift_mm'] == 0), 'shifts': cands})
    F.write(out, {'decision': 'DS-270 re-site candidates under DS-248 (b), reported, not applied',
                  'rule': ('each link of a stuck part shifted along its connector long axis by -5.0 to +5.0 mm in 0.25 mm steps, '
                           'front connector, slot and K connector alike; a shift is clear when the DS-249 front end check on this '
                           'board candidate and the K end check on K run 2h pass, no K front-face part is over the slot, and the '
                           'connector overlaps no other link connector on either board. The loop is unchanged (lateral shift).'),
                  'board': board, 'board_file': str(board_file), 'K': F.K_BOARD, 'links': rows})
    print(board, {r['link']: r['smallest_clear_shift_mm'] for r in rows})


if __name__ == '__main__':
    m = sys.argv[1]
    if m == 'run':
        run(*sys.argv[2:8])
    elif m == 'resite-candidates':
        resite_candidates(*sys.argv[2:7])
