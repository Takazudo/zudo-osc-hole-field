"""A11 T4 feasibility packer, version 2 (DS-390). Anchors with eviction: each anchor IC takes the nearest pose whose
only conflicts are movable parts not yet seated in this run; those are evicted, the anchor's rule partners are seated
near it under their rows, and evicted parts are re-seated at the end (anchors again when they have partners).
Host python. Panel frame. Scratch only; unvalidated draft."""
import sys, json, time, pickle; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from plan import *
from pack import fixed, BASE, strict_for, legal, seat_single, partners
import pack

def blockers(B, t, ref):
    s = t['side']; g = t['cy'][s]
    a = allowed_c(ref, s, strict_for(ref))
    if a is None or not a.contains(g): return None
    gg = g.buffer(TOUCH)
    for i in B.tht_tree.query(g):
        if B.thl[i][1].intersects(g): return None
    if any(k.intersects(g) for k in keepouts[s]) or any(h.intersects(g) for h in holes): return None
    if s == 'B' and any(rr.intersects(gg) for name, rr in link_rects if not (name == OWN_TAIL and OWN_TAIL_SOFT)): return None
    out = []
    for i in B.tree[s].query(gg):
        r, cg = B.cys[s][i]
        if cg.intersects(gg): out.append(r)
    return out

WINDOWS = {}

def seat_evict(B, ref, centre, R, flip, keep, most=2):
    cur = B.st[ref]; cx, cy_ = centre
    base_poses = [pose(cur, 0, 0, flip, rot) for rot in (0, 90, 180, 270)]
    for ox, oy in offsets(R, 0.25):
        for t0 in base_poses:
            t = moved(t0, round(cx + ox - t0['xy'][0], 4), round(cy_ + oy - t0['xy'][1], 4))
            bl = blockers(B, t, ref)
            if bl is None or len(set(bl)) > most: continue
            if any(fixed(r) or r in keep or r == CONN for r in bl): continue
            st2 = dict(B.st); st2[ref] = t
            for r in bl: st2.pop(r, None)
            if rows_ok(st2, {ref}, BASE): return t, sorted(set(bl))
    return None

def anchor(B, ic, protected, R=12.0, rots=(0, 90, 180, 270), flips=(False, True), maxc=20000):
    mem = partners(ic)
    B.index([ic] + mem)
    cur = B.st[ic]; n = 0
    poses = [(fl, rot, pose(cur, 0, 0, fl, rot)) for fl in flips for rot in rots]
    def cands():
        if ic in WINDOWS:
            for fl, rot, t0 in poses:
                for (r0, x0, x1, y0, y1) in WINDOWS[ic]:
                    if r0 != rot % 180 or fl: continue
                    b = t0['cy'][t0['side']].bounds
                    for i in range(int(round((y1 - y0) / 0.25)) + 1):
                        for j in range(int(round((x1 - x0) / 0.25)) + 1):
                            yield fl, rot, moved(t0, round(x0 + 0.25 * j - b[0], 4), round(y0 + 0.25 * i - b[1], 4))
            return
        for ox, oy in offsets(R, 0.25):
            for fl, rot, t0 in poses:
                yield fl, rot, moved(t0, round(BASE[ic]['xy'][0] + ox - t0['xy'][0], 4), round(BASE[ic]['xy'][1] + oy - t0['xy'][1], 4))
    for fl, rot, t in cands():
        if True:
            bl = blockers(B, t, ic)
            if bl is None: continue
            bl = [r for r in set(bl) if r not in mem]
            if any(fixed(r) or r in protected or r == CONN for r in bl): continue
            n += 1
            if n > maxc: return None
            save = dict(B.st)
            ev = {r: B.st.pop(r) for r in bl}
            B.st[ic] = t; ok = True
            dx, dy = t['xy'][0] - BASE[ic]['xy'][0], t['xy'][1] - BASE[ic]['xy'][1]
            for k, m in enumerate(mem):
                B.index([m] + mem[k + 1:])
                c = B.st[m]
                if c['side'] == t['side'] and legal(B, c, m) and rows_ok(B.st, {m}, BASE): continue
                # nominal spot: the partner's offset from the IC carried by the IC's own flip, rotation and move
                tc = pose(BASE[ic], 0, 0, fl, rot)
                rel = pose(dict(BASE[m], cy={}, pads=[]), 0, 0, False, 0)
                bx, by = BASE[m]['xy'][0] - BASE[ic]['xy'][0], BASE[m]['xy'][1] - BASE[ic]['xy'][1]
                if fl: bx = -bx
                a_ = math.radians(-rot); nx, ny = bx * math.cos(a_) - by * math.sin(a_), bx * math.sin(a_) + by * math.cos(a_)
                q = seat_single(B, m, centre=(t['xy'][0] + nx, t['xy'][1] + ny), R=8.0, flips=(c['side'] != t['side'],))
                if q is None:
                    got = seat_evict(B, m, (t['xy'][0] + nx, t['xy'][1] + ny), 8.0, c['side'] != t['side'], protected | {ic} | set(mem))
                    if got is None: ok = False; break
                    q, ev2 = got
                    for r in ev2: ev[r] = B.st.pop(r)
                B.st[m] = q
            if ok:
                return ev, mem
            B.st = save
            B.index([ic] + mem)
    return None

def run(anchors, log):
    st = dict(BASE)
    c = dict(st[CONN]); c['cy'] = {'B': box(*FIELD)}; c['pads'] = [dict(pd, g=None, tht=False) for pd in c['pads']]; c['xy'] = CONN_NEW; st[CONN] = c
    B = Board(st)
    fieldB = box(*FIELD).buffer(TOUCH)
    pending = {r for r, p in st.items() if r != CONN and p['cy'].get('B') is not None and p['cy']['B'].intersects(fieldB)}
    protected = set()
    evicted = {}
    order = list(anchors)
    while True:
        ics = [r for r in order if r in pending or r in evicted]
        ics += sorted([r for r in (pending | set(evicted)) if partners(r) and r not in ics], key=lambda r: -BASE[r]['cy'][BASE[r]['side']].area)
        if not ics: break
        ic = ics[0]
        for r in [ic] + partners(ic):
            if r in evicted: B.st[r] = evicted.pop(r)
        t0 = time.time()
        res = anchor(B, ic, protected)
        log.append((ic, 'ok' if res else 'FAILED', round(time.time() - t0, 1)))
        print('  anchor', log[-1], flush=True)
        if not res: return None, log
        ev, mem = res
        protected |= {ic, *mem}
        pending -= {ic, *mem}
        for r in mem: evicted.pop(r, None)
        evicted.update(ev)
        pending -= set(ev)
    pickle.dump({'st': B.st, 'pending': pending, 'evicted': evicted, 'protected': protected, 'log': log}, open(CKPT, 'wb'))
    return singles(B, pending, evicted, protected, log)

CKPT = str(WORK) + '/anchors.pkl'

def singles(B, pending, evicted, protected, log):
    queue = sorted(pending | set(evicted), key=lambda r: -BASE[r]['cy'][BASE[r]['side']].area)
    steps = 0
    while queue:
        r = queue.pop(0); steps += 1
        if steps > 60: log.append(('too many evictions',)); return None, log
        if r in evicted: B.st[r] = evicted.pop(r)
        B.index([r])
        if legal(B, B.st[r], r) and rows_ok(B.st, {r}, BASE) and r not in pending:
            continue
        pending.discard(r)
        q = seat_single(B, r, R=30.0)
        ev2 = []
        if q is None:
            got = seat_evict(B, r, B.st[r]['xy'], 12.0, False, protected, most=1) or seat_evict(B, r, B.st[r]['xy'], 12.0, True, protected, most=1)
            if got:
                q, ev2 = got
                for x in ev2:
                    evicted[x] = B.st.pop(x); queue.append(x)
        log.append((r, 'ok' if q else 'FAILED', ev2))
        print('  single', log[-1], flush=True)
        if q is None: return None, log
        B.st[r] = q; protected.add(r)
    return B.st, log

if __name__ == '__main__':
    pack.TAILS = True
    import plan
    if sys.argv[1] == 'resume':
        ck = pickle.load(open(CKPT, 'rb'))
        B = Board(ck['st'])
        st, log = singles(B, ck['pending'], ck['evicted'], ck['protected'], ck['log'])
        print('RESULT', 'ok' if st else 'FAILED', log)
        if st:
            mv = {r: q for r, q in st.items() if r != CONN and (q['side'] != BASE[r]['side'] or [p['xy'] for p in q['pads']] != [p['xy'] for p in BASE[r]['pads']])}
            pickle.dump(mv, open(str(WORK) + '/solution.pkl', 'wb'))
            print('moved', len(mv), sorted(mv))
        sys.exit(0)
    if sys.argv[1] == 'extra':
        # DS-393 (2): start from a recorded solution (A11T4_FROM) and seat the named unmoved parts that the
        # all-parts tail keep-out now rejects; the parts the solution moved are protected from eviction.
        import os
        prior = pickle.load(open(str(ROOT / os.environ['A11T4_FROM']) + '/solution.pkl', 'rb'))
        st0 = dict(BASE); st0.update(prior)
        B = Board(st0)
        st, log = singles(B, set(sys.argv[2].split(',')), {}, set(prior), [])
        print('RESULT', 'ok' if st else 'FAILED', log)
        if st:
            mv = {r: q for r, q in st.items() if r != CONN and (q['side'] != BASE[r]['side'] or [p['xy'] for p in q['pads']] != [p['xy'] for p in BASE[r]['pads']])}
            pickle.dump(mv, open(str(WORK) + '/solution.pkl', 'wb'))
            print('moved', len(mv), sorted(mv))
        sys.exit(0)
    order = sys.argv[1].split(',')
    WINDOWS['U3202'] = [(0, 66.75, 67.25, 144.40, 149.55), (90, 66.75, 69.50, 144.40, 147.30)]
    st, log = run(order, [])
    print('RESULT', 'ok' if st else 'FAILED', log)
    if st:
        mv = {r: q for r, q in st.items() if r != CONN and (q['side'] != BASE[r]['side'] or [p['xy'] for p in q['pads']] != [p['xy'] for p in BASE[r]['pads']])}
        pickle.dump(mv, open(str(WORK) + '/solution.pkl', 'wb'))
        print('moved', len(mv), sorted(mv))
