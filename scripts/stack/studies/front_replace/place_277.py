"""One plan round of the DS-277 placer for JL or JR (brief Revision 3: three plan rounds per board; Revision 4 order;
inside the plan_277.py patches).

Starts from the plan: seated ICs and posed bypass parts (same face or by via) stay where the plan put them. Every
other movable part keeps its face from the plan (the part-to-function map) and takes a legal pose: its courtyard (bare
outline, four rotations, origins on a 0.125 mm grid) overlaps none of the plan's obstacles (Faces in plan_277.py), grown
by EPS_MM, and no courtyard already placed grown by GAP_MM. Order (Revision 4): carried bypass misses (nearest their IC's rail pad),
then inverting-node parts (their pad on the inverting net nearest the amplifier pin), net-sharing parts (most signal
nets shared with other parts of the function first; courtyard centre nearest the centroid of the pads already placed
on those nets), jack-wired parts (their pad on the jack net nearest the jack pin), then the rest (nearest the centroid
of the function's ICs on that face); ties by larger courtyard first, then reference. Poses are searched in rings of 6, 12, 24 and 48 mm
around the target (pass 3 also 96 and 200 mm); among the legal poses up to CONTACT_MM farther than the nearest, the one with the lowest distance plus
CONTACT_MM x (1 - the share of its 0.125 mm perimeter ring that touches placed parts, obstacles or the edge of its
allowed region) wins (ties x, y, angle).
  Pass 1: every covered 0.25 mm cell is the part's own patch or not usable, and the courtyard centre is in its patch.
  Pass 2 (parts unplaced in pass 1): covered cells are its own patch, unclaimed, or not usable, within 10 mm of its
          patch.
  Pass 3 (parts still unplaced): anywhere on its face.
A spill is a placed part whose courtyard centre is not in its own patch (passes 2 and 3 can make them). A part
unplaced after pass 3 keeps today's pose and is unplaced in this round. Host python.
Usage: place_277.py BOARD EXTRACT.json RULE_AREAS.json HEIGHTS.json FLIP.json PLAN.json LABELS_PREFIX OUT_DIR"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import metrics_front as MF  # noqa: E402
import plan_277 as P  # noqa: E402
import screen as S  # noqa: E402
import terr_275 as T  # noqa: E402

F = C.F
GRID = 0.125
RES = 0.125          # contact raster (half a 0.25 mm screen cell)
CONTACT_MM = 2.0     # a legal pose up to this much farther from the target may win by touching more of its surroundings
MAX_TESTED = 30000
GAP_MM = 0.02
EPS_MM = 0.005        # a placed courtyard also stands this far clear of every plan obstacle (the link check reads the board file's rounding)
RINGS = (6.0, 12.0, 24.0, 48.0)
FAR_RINGS = (96.0, 200.0)   # pass 3 only: anywhere on the face
NEAR_PATCH_MM = 10.0
BATCH = 3000


PROFILE_LIMIT = None


def main(board, extract, rule_areas_p, heights_p, flip_p, plan_p, labels_prefix, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    flip = C.jload(flip_p)['footprints']
    plan = C.jload(plan_p)
    io = F.load_io()
    FA = P.Faces(board, d, fps, ra, outline)
    mov = {f['ref']: f for f in fps if C.movable(f)}
    G = {r: P.Geo(f, flip) for r, f in mov.items()}
    R = S.Raster(outline)
    labs = {'B': np.load(f'{labels_prefix}-rear.npy'), 'F': np.load(f'{labels_prefix}-front.npy')}
    usable = {'B': np.load(f'{labels_prefix}-rear-usable.npy'), 'F': np.load(f'{labels_prefix}-front-usable.npy')}
    fidx = {'B': {fn: i for i, fn in enumerate(plan['faces']['rear']['functions'])},
            'F': {fn: i for i, fn in enumerate(plan['faces']['front']['functions'])}}
    face = {r: ('B' if v[1] == 'rear' else 'F') for r, v in plan['part_function'].items()}
    func = {r: v[0] for r, v in plan['part_function'].items()}
    pose = {r: G[r].pose0 for r in mov}
    fixed_by_plan = set(plan['poses_board'])
    for r, (x, y, a, fn) in plan['poses_board'].items():
        pose[r] = (x - F.OFFSET[0], y - F.OFFSET[1], a)
        face[r] = 'B' if fn == 'rear' else 'F'
    occ = {'B': [], 'F': []}
    placed = set()
    placed_r = None

    def put(r):
        q = G[r].rect(face[r], pose[r])
        occ[face[r]].append([q[0] - GAP_MM, q[1] - GAP_MM, q[2] + GAP_MM, q[3] + GAP_MM])
        placed.add(r)
        if placed_r is not None:
            placed_r[face[r]] |= raster([q])
    # targets
    fixed_pads = []
    for f in fps:
        if f['ref'] in mov:
            continue
        for p in f['pads']:
            if p['net']:
                fixed_pads.append((p['net'], (p['wxy'][0] - F.OFFSET[0], p['wxy'][1] - F.OFFSET[1])))
    jack_pins = {}
    for f in fps:
        if C.pkg(f).startswith('Jack_'):
            for p in f['pads']:
                if p['net'] and F.sig(p['net']):
                    jack_pins.setdefault(p['net'], []).append((p['wxy'][0] - F.OFFSET[0], p['wxy'][1] - F.OFFSET[1]))
    inv_target = {}
    for u in sorted(mov):
        mpn = (io.get(u) or {}).get('mpn') or ''
        k = next((a for a in MF.AMP_PINS if mpn.startswith(a)), None)
        if not k:
            continue
        pads_u = {n: (net, xy) for n, net, xy in G[u].pad_xy(face[u], pose[u])}
        for ip in MF.AMP_PINS[k]['inv']:
            if ip not in pads_u:
                continue
            net, xy = pads_u[ip]
            op = MF.AMP_PINS[k]['pairs'].get(ip)
            if not net or not F.sig(net) or (op in pads_u and pads_u[op][0] == net):
                continue
            for r in sorted(mov):
                if r == u or r in fixed_by_plan or r in inv_target:
                    continue
                if any(n2 == net for _, n2, _ in G[r].pads[G[r].face0]):
                    inv_target[r] = (net, xy, u, ip)
    sig_nets = {r: sorted({n2 for _, n2, _ in G[r].pads[G[r].face0] if n2 and F.sig(n2)}) for r in mov}
    func_nets = {}
    for r in mov:
        for n2 in sig_nets[r]:
            func_nets.setdefault((func[r], n2), set()).add(r)
    shared = {r: sum(1 for n2 in sig_nets[r] if len(func_nets[(func[r], n2)]) > 1) for r in mov}
    jack_of = {r: [n2 for n2 in sig_nets[r] if n2 in jack_pins] for r in mov}
    ic_centre = {}
    for r in mov:
        if r.startswith('U'):
            ic_centre.setdefault((func[r], face[r]), []).append(P.centre(G[r].rect(face[r], pose[r])))
    patch_centroid = {}
    for nm, fc in (('rear', 'B'), ('front', 'F')):
        for p in plan['faces'][nm]['patches']:
            patch_centroid[(p['function'], fc)] = p['centroid_xy']
    carried = [m['bypass'] for m in plan['bypass_carried_misses']]
    bypass_of = plan['bypass_of']

    def group(r):
        if r in carried:
            return 0
        if r in inv_target:
            return 1
        if jack_of[r]:
            return 3
        if shared[r]:
            return 2
        return 4
    area0 = {r: (lambda q: (q[2] - q[0]) * (q[3] - q[1]))(G[r].rect(G[r].face0, G[r].pose0)) for r in mov}
    todo = sorted((r for r in mov if r not in fixed_by_plan), key=lambda r: (group(r), -shared[r], -round(area0[r], 4), r))

    def target(r):
        """(point, local pad index or None): the point a pad (or the courtyard centre) is scored against."""
        g = group(r)
        fc = face[r]
        if g == 0:
            u = bypass_of[r]
            best = None
            for n, net, xy in G[u].pad_xy(face[u], pose[u]):
                if net and net not in F.GROUND and any(net == bn for _, bn, _ in G[r].pads[fc]):
                    best = best or (xy, [k for k, (_, bn, _) in enumerate(G[r].pads[fc]) if bn == net])
            if best:
                return best
        if g == 1:
            net, xy, u, ip = inv_target[r]
            return xy, [k for k, (_, bn, _) in enumerate(G[r].pads[fc]) if bn == net]
        if g == 3:
            best = None
            for k, (_, bn, lxy) in enumerate(G[r].pads[fc]):
                if bn in jack_pins:
                    for jxy in jack_pins[bn]:
                        dd = math.dist(P.centre(G[r].rect(fc, G[r].pose0)), jxy)
                        if best is None or dd < best[0]:
                            best = (dd, jxy, [k])
            return best[1], best[2]
        if g == 2:
            pts = []
            for n2 in sig_nets[r]:
                for q in func_nets[(func[r], n2)]:
                    if q in placed and q != r:
                        pts += [xy for _, bn, xy in G[q].pad_xy(face[q], pose[q]) if bn == n2]
                pts += [xy for nn, xy in fixed_pads if nn == n2]
            if pts:
                return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), None
        cs = ic_centre.get((func[r], fc))
        if cs:
            return (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs)), None
        c = patch_centroid.get((func[r], fc))
        if c:
            return tuple(c), None
        return P.centre(G[r].rect(fc, G[r].pose0)), None

    ii_cache = {}

    def region(fc, ki, rnd):
        key = (fc, ki, rnd)
        if key not in ii_cache:
            own = labs[fc] == ki
            if rnd == 1:
                m = own | ~usable[fc]
            elif rnd == 2:
                near = ndimage.distance_transform_edt(~own) * C.STEP <= NEAR_PATCH_MM if own.any() else np.zeros_like(own)
                m = (own | (labs[fc] < 0) | ~usable[fc]) & near
            else:
                m = np.ones_like(own)
            ii_cache[key] = (T.integral(m.astype(np.int64)), own)
        return ii_cache[key]

    FN = (2 * R.ny, 2 * R.nx)

    def raster(rects, grow=0.0):
        m = np.zeros(FN, dtype=bool)
        for q in rects:
            a0 = max(0, int(math.floor((q[0] - grow - R.x0) / RES)))
            a1 = min(FN[1], int(math.ceil((q[2] + grow - R.x0) / RES)))
            b0 = max(0, int(math.floor((q[1] - grow - R.y0) / RES)))
            b1 = min(FN[0], int(math.ceil((q[3] + grow - R.y0) / RES)))
            if a1 > a0 and b1 > b0:
                m[b0:b1, a0:a1] = True
        return m
    static = {fc: raster(FA.all[fc]) for fc in 'BF'}
    static_nonex = {fc: raster(FA.nonex[fc]) for fc in 'BF'}
    placed_r = {fc: np.zeros(FN, dtype=bool) for fc in 'BF'}
    notreg_cache = {}

    def notregion(fc, ki, rnd):
        key = (fc, ki, rnd)
        if key not in notreg_cache:
            ii, own = region(fc, ki, rnd)
            if rnd == 1:
                m = own | ~usable[fc]
            elif rnd == 2:
                h = ii[1:, 1:] - ii[:-1, 1:] - ii[1:, :-1] + ii[:-1, :-1]
                m = h > 0
            else:
                m = R.base.copy()
            m = m & R.base
            notreg_cache[key] = ~np.repeat(np.repeat(m, 2, axis=0), 2, axis=1)
        return notreg_cache[key]

    def contact_ii(fc, exempt, ki, rnd):
        m = static[fc] | placed_r[fc] | notregion(fc, ki, rnd)
        if not exempt:
            m |= static_nonex[fc]
        m = np.pad(m, 1, constant_values=True)
        return T.integral(m.astype(np.int32))

    def contact(ii, rects):
        a0 = np.floor(np.round((rects[:, 0] - R.x0) / RES, 6)).astype(int) + 1
        a1 = np.ceil(np.round((rects[:, 2] - R.x0) / RES, 6)).astype(int) + 1
        b0 = np.floor(np.round((rects[:, 1] - R.y0) / RES, 6)).astype(int) + 1
        b1 = np.ceil(np.round((rects[:, 3] - R.y0) / RES, 6)).astype(int) + 1
        ny_, nx_ = ii.shape[0] - 1, ii.shape[1] - 1
        a0, b0 = np.clip(a0, 1, nx_ - 1), np.clip(b0, 1, ny_ - 1)
        a1, b1 = np.clip(a1, a0 + 1, nx_ - 1), np.clip(b1, b0 + 1, ny_ - 1)
        w, h = a1 - a0, b1 - b0
        top = T.boxsum(ii, b0 - 1, a0, 1, w)
        bot = T.boxsum(ii, b1, a0, 1, w)
        lef = T.boxsum(ii, b0, a0 - 1, h, 1)
        rig = T.boxsum(ii, b0, a1, h, 1)
        return (top + bot + lef + rig) / (2.0 * (w + h))

    for r in sorted(fixed_by_plan):
        put(r)

    def search(r, rnd):
        fc = face[r]
        g = G[r]
        ki = fidx[fc].get(func[r], -1)
        ii, own = region(fc, ki, rnd)
        (tx, ty), pad_k = target(r)
        local = g.pads[fc]
        for rad in (RINGS if rnd < 3 else RINGS + FAR_RINGS):
            cand = []
            for a in P.ANGLES:
                lr = F.rbbox(g.cy[fc], a)
                if pad_k:
                    offs = [F.rot(local[k][2][0], local[k][2][1], a) for k in pad_k]
                else:
                    offs = [((lr[0] + lr[2]) / 2, (lr[1] + lr[3]) / 2)]
                for ox, oy in offs:
                    xs = np.round(np.arange(math.floor((tx - ox - rad) / GRID), math.ceil((tx - ox + rad) / GRID) + 1) * GRID, 4)
                    ys = np.round(np.arange(math.floor((ty - oy - rad) / GRID), math.ceil((ty - oy + rad) / GRID) + 1) * GRID, 4)
                    X, Y = np.meshgrid(xs, ys)
                    X, Y = X.ravel(), Y.ravel()
                    dd = np.hypot(X + ox - tx, Y + oy - ty)
                    m = dd <= rad + 1e-9
                    X, Y, dd = X[m], Y[m], dd[m]
                    x0, y0, x1, y1 = X + lr[0], Y + lr[1], X + lr[2], Y + lr[3]
                    j0 = np.floor(np.round((y0 - R.y0) / C.STEP, 9)).astype(int)
                    j1 = np.ceil(np.round((y1 - R.y0) / C.STEP, 9)).astype(int)
                    i0 = np.floor(np.round((x0 - R.x0) / C.STEP, 9)).astype(int)
                    i1 = np.ceil(np.round((x1 - R.x0) / C.STEP, 9)).astype(int)
                    ok = (j0 >= 0) & (i0 >= 0) & (j1 <= R.ny) & (i1 <= R.nx)
                    X, Y, dd, j0, j1, i0, i1 = X[ok], Y[ok], dd[ok], j0[ok], j1[ok], i0[ok], i1[ok]
                    if rnd < 3:
                        s = ii[j1, i1] - ii[j0, i1] - ii[j1, i0] + ii[j0, i0]
                        ok = s == (j1 - j0) * (i1 - i0)
                        X, Y, dd = X[ok], Y[ok], dd[ok]
                        if rnd == 1 and len(X):
                            cx = X + (lr[0] + lr[2]) / 2
                            cy = Y + (lr[1] + lr[3]) / 2
                            cj = np.clip(np.floor((cy - R.y0) / C.STEP).astype(int), 0, R.ny - 1)
                            ci = np.clip(np.floor((cx - R.x0) / C.STEP).astype(int), 0, R.nx - 1)
                            ok = own[cj, ci]
                            X, Y, dd = X[ok], Y[ok], dd[ok]
                    if len(X):
                        cand.append(np.stack([np.round(dd, 6), X, Y, np.full(len(X), a), X + lr[0], Y + lr[1], X + lr[2], Y + lr[3]], axis=1))
            if not cand:
                continue
            A = np.concatenate(cand)
            A = A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]
            legal, d0 = [], None
            tested = 0
            for s0 in range(0, len(A), BATCH):
                B = A[s0:s0 + BATCH]
                if d0 is not None and (B[0, 0] > d0 + CONTACT_MM or tested >= MAX_TESTED):
                    break
                ok = FA.clear(fc, B[:, 4:8] + np.array([-EPS_MM, -EPS_MM, EPS_MM, EPS_MM]), g.exempt, occ[fc])
                tested += len(B)
                k = np.nonzero(ok)[0]
                if len(k):
                    if d0 is None:
                        d0 = float(B[k[0], 0])
                    legal.append(B[k])
            if d0 is None:
                continue
            L = np.concatenate(legal)
            L = L[L[:, 0] <= d0 + CONTACT_MM + 1e-9]
            if len(L) == 1:
                _, x, y, a = L[0, :4]
                return (round(float(x), 4), round(float(y), 4), float(a))
            ii2 = contact_ii(fc, g.exempt, ki, rnd)
            frac = contact(ii2, L[:, 4:8])
            sc = np.round(L[:, 0] + CONTACT_MM * (1.0 - frac), 6)
            o = np.lexsort((L[:, 3], L[:, 2], L[:, 1], sc))[0]
            _, x, y, a = L[o, :4]
            return (round(float(x), 4), round(float(y), 4), float(a))
        return None

    rounds = {}
    placed_round = {}
    left = list(todo) if PROFILE_LIMIT is None else list(todo)[:PROFILE_LIMIT]
    for rnd in (1, 2, 3):
        got = []
        for r in left:
            p = search(r, rnd)
            if p is not None:
                pose[r] = p
                put(r)
                got.append(r)
                placed_round[r] = rnd
        left = [r for r in left if r not in placed]
        rounds[rnd] = {'placed': len(got), 'unplaced_after': len(left)}
        print(board, 'pass', rnd, rounds[rnd], flush=True)
        if not left:
            break
    spills = []
    for r in todo:
        if r not in placed:
            continue
        fc = face[r]
        c = P.centre(G[r].rect(fc, pose[r]))
        j = int(math.floor((c[1] - R.y0) / C.STEP))
        i = int(math.floor((c[0] - R.x0) / C.STEP))
        lab = int(labs[fc][j, i]) if 0 <= j < R.ny and 0 <= i < R.nx else -1
        ki = fidx[fc].get(func[r], -2)
        if lab != ki:
            names = plan['faces']['rear' if fc == 'B' else 'front']['functions']
            q = G[r].rect(fc, pose[r])
            spills.append({'ref': r, 'function': func[r], 'face': 'rear' if fc == 'B' else 'front', 'pass': placed_round[r],
                           'in': names[lab] if lab >= 0 else 'unclaimed or not usable', 'courtyard_mm2': round((q[2] - q[0]) * (q[3] - q[1]), 4)})
    face_changes = sorted(r for r in mov if face[r] != G[r].face0)
    rec = {'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]] for r in sorted(mov)},
           'faces': {r: face[r] for r in face_changes}}
    C.write(out_dir / 'poses.json', rec)
    groups_n = {}
    for r in todo:
        groups_n[group(r)] = groups_n.get(group(r), 0) + 1
    placement = {'board': board, 'decision': 'DS-277', 'rule': __doc__.split('Host python')[0].strip(),
                 'status': 'DRAFT placement on a copy; no routing', 'grid_mm': GRID, 'gap_mm': GAP_MM,
                 'fixed_by_plan': len(fixed_by_plan), 'to_place': len(todo),
                 'order_groups': {'carried bypass': groups_n.get(0, 0), 'inverting-node': groups_n.get(1, 0), 'net-sharing': groups_n.get(2, 0),
                                  'jack-wired': groups_n.get(3, 0), 'rest': groups_n.get(4, 0)},
                 'passes': rounds, 'placed_in_pass': dict(sorted(placed_round.items())), 'unplaced': left,
                 'unplaced_detail': [{'ref': r, 'function': func[r], 'face': 'rear' if face[r] == 'B' else 'front',
                                      'courtyard_mm2': round((lambda q: (q[2] - q[0]) * (q[3] - q[1]))(G[r].rect(face[r], pose[r])), 4)}
                                     for r in left], 'spills': spills, 'spill_count': len(spills),
                 'spills_per_face': {nm: sum(1 for s in spills if s['face'] == nm) for nm in ('rear', 'front')},
                 'face_changes': face_changes}
    C.write(out_dir / 'placement.json', placement)
    print(board, 'unplaced', len(left), 'spills', len(spills), 'face changes', len(face_changes))


if __name__ == '__main__':
    main(*sys.argv[1:9])
