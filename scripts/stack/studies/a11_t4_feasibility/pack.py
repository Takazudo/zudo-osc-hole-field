"""A11 T4 feasibility packer (DS-390). Host python. Panel frame. Scratch only; unvalidated draft.
U3202 is seated first in a fixed-obstacle fit window; parts on its courtyard are evicted; its rule partners are
seated near it under their rows; then every evicted or displaced part is seated (IC clusters first), each in its own
instance region (a part already outside its region may use unassigned area, DS-339), either face."""
import sys, json, time; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from plan import *
import plan as P

def fixed(r):
    return r in LOCKED or r.startswith(('J', 'TP', 'H', 'MH'))
BASE = dict(parts)
def strict_for(r):
    p = BASE[r]; a = regions.get(p['inst'], {}).get(p['side'])
    return a is not None and a.buffer(1e-6).contains(p['cy'][p['side']])

def legal(B, t, ref):
    return B.why_not(t, strict_for(ref), TAILS) is None

def seat_single(B, ref, centre=None, R=20.0, flips=(False, True), rots=(0, 90, 180, 270), extra_ok=None):
    cur = B.st[ref]
    cx, cy_ = centre if centre else cur['xy']
    base_poses = [(fl, rot, pose(cur, 0, 0, fl, rot)) for fl in flips for rot in rots]
    for ox, oy in offsets(R, 0.25):
        for fl, rot, t0 in base_poses:
            t = moved(t0, round(cx + ox - t0['xy'][0], 4), round(cy_ + oy - t0['xy'][1], 4))
            if not legal(B, t, ref): continue
            st2 = dict(B.st); st2[ref] = t
            if not rows_ok(st2, {ref}, BASE): continue
            if extra_ok and not extra_ok(st2): continue
            return t
    return None

def seat_cluster(B, ic, mem, R=20.0, flips=(False, True)):
    """IC translation (and flip), then its partners near their mirrored/translated spots under their rows."""
    for fl in flips:
        t0 = pose(B.st[ic], 0, 0, fl, 0)
        B.index([ic] + mem)
        for ox, oy in offsets(R, 0.25):
            t = moved(t0, round(BASE[ic]['xy'][0] + ox - t0['xy'][0], 4), round(BASE[ic]['xy'][1] + oy - t0['xy'][1], 4))
            if not legal(B, t, ic): continue
            save = dict(B.st); B.st[ic] = t; ok = True
            for m in mem:
                B.index([m] + [x for x in mem if x != m])
                cur = B.st[m]
                if legal(B, cur, m) and rows_ok(B.st, {m}, BASE): continue
                mx = (2 * BASE[ic]['xy'][0] - cur['xy'][0]) if fl else cur['xy'][0]
                q = seat_single(B, m, centre=(mx + ox, cur['xy'][1] + oy), R=5.0, flips=(cur['side'] != B.st[ic]['side'],))
                if q is None: ok = False; break
                B.st[m] = q
            if ok:
                return True
            B.st = save
            B.index([ic] + mem)
    return False

def partners(ic):
    return sorted({r[3] for r in ROWS_BY.get(ic, []) if r[1] == ic})

def run(u_pose, log):
    st = dict(BASE)
    c = dict(st[CONN]); c['cy'] = {'B': box(*FIELD)}; c['pads'] = [dict(pd, g=None, tht=False) for pd in c['pads']]; c['xy'] = CONN_NEW; st[CONN] = c
    B = Board(st)
    fieldB = box(*FIELD).buffer(TOUCH)
    queue = [r for r, p in st.items() if r != CONN and p['cy'].get('B') is not None and p['cy']['B'].intersects(fieldB)]
    # 1. U3202 at the given pose; evict movable parts on its courtyard
    B.index(['U3202'])
    t = u_pose
    if B.why_not(t, True, TAILS) not in (None,) and not B.why_not(t, True, TAILS).startswith('courtyard'):
        return None
    B.st['U3202'] = t
    g = t['cy'][t['side']].buffer(TOUCH)
    ev = [r for r, p in B.st.items() if r != 'U3202' and p['cy'].get(t['side']) is not None and p['cy'][t['side']].intersects(g)]
    if any(fixed(r) or r == CONN for r in ev): return None
    removed = {}
    for r in ev:
        removed[r] = B.st.pop(r)
    # 2. U3202 partners near it
    mem = partners('U3202')
    for m in mem:
        if m in removed: B.st[m] = removed.pop(m)
    for m in mem:
        B.index([m] + [x for x in mem if x != m])
        cur = B.st[m]
        if cur['side'] == t['side'] and legal(B, cur, m) and rows_ok(B.st, {m}, BASE): continue
        dx, dy = t['xy'][0] - BASE['U3202']['xy'][0], t['xy'][1] - BASE['U3202']['xy'][1]
        q = seat_single(B, m, centre=(BASE[m]['xy'][0] + dx, BASE[m]['xy'][1] + dy), R=8.0, flips=(cur['side'] != t['side'],))
        if q is None:
            log.append(('U3202 partner failed', m)); return None
        B.st[m] = q
    # 3. everything else: evicted and displaced parts, clusters first
    todo = [r for r in sorted(set(queue) | set(removed)) if r not in mem and r != 'U3202']
    for r, p in removed.items():
        B.st[r] = p  # back on the board at the old spot until re-seated (skipped while seating itself)
    ics = [r for r in todo if partners(r)]
    done = set()
    for ic in sorted(ics, key=lambda r: -BASE[r]['cy'][BASE[r]['side']].area):
        mem2 = partners(ic)
        if not seat_cluster(B, ic, mem2):
            log.append(('cluster failed', ic)); return None
        done |= {ic, *mem2}
    for r in sorted([x for x in todo if x not in done], key=lambda r: -BASE[r]['cy'][BASE[r]['side']].area):
        B.index([r])
        if legal(B, B.st[r], r) and rows_ok(B.st, {r}, BASE): continue
        q = seat_single(B, r)
        if q is None:
            log.append(('single failed', r)); return None
        B.st[r] = q
    return B.st

TAILS = True
if __name__ == '__main__':
    win = {0: (66.75, 67.25, 144.40, 149.55), 90: (66.75, 69.50, 144.40, 147.30)}
    u = BASE['U3202']; res = None
    for rot in (0, 180, 90, 270):
        x0, x1, y0, y1 = win[0 if rot in (0, 180) else 90]
        t0 = pose(u, 0, 0, False, rot); b = t0['cy']['B'].bounds
        ys = [y0 + 0.25 * i for i in range(int((y1 - y0) / 0.25) + 1)]; xs = [x0 + 0.25 * i for i in range(int((x1 - x0) / 0.25) + 1)]
        for y in ys:
            for x in xs:
                t = moved(t0, round(x - b[0], 4), round(y - b[1], 4))
                log = []; tt = time.time()
                out = run(t, log)
                print('U3202 rot', rot, 'cy top-left', x, y, 'ok' if out else log, round(time.time() - tt, 1), flush=True)
                if out:
                    res = out; break
            if res: break
        if res: break
    if res:
        mv = {}
        for r, q in res.items():
            if r == CONN: continue
            if q is not BASE[r] and (q['xy'] != BASE[r]['xy'] or q['side'] != BASE[r]['side'] or q['cy'] != BASE[r]['cy']):
                mv[r] = q
        import pickle; pickle.dump({r: q for r, q in mv.items()}, open(str(ROOT / '.circuit-cache/a11-t4') + '/solution.pkl', 'wb'))
        print('moved', len(mv), sorted(mv))
