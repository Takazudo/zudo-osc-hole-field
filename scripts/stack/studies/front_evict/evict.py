"""DS-269 (DS-248 step 5): front-board eviction around the FH12 sites, on copies.

  evict.py screen OUT.json RESITE BASE_DIR       screen JL, JR and P: per link the parts to evict, their owner IC and
                                                 whether free rear-face room exists within 15 mm of the owner
  evict.py resite OUT_RESITE.json                the link re-site record with the seven P front connectors shifted
                                                 along the cable axis (at most 2.0 mm) so that each loop reaches 2.0 mm
  evict.py run BOARD EXTRACT RULES RESITE OUT    place the evicted parts (at most three passes) and write poses.json
                                                 and eviction.json

Rules (DS-269, limits ASSUMED): only rear-face SMD parts that are neither locked nor through-hole move; GH headers,
jacks, holes, outlines and link sites stay. A part moves to free rear-face room with its centre within 15 mm of its
owner IC's courtyard (a part with no IC owner: within 15 mm of where it stands), nearest its owner's pads on shared
nets. An IC in the way moves with its block (the parts it owns on the rear face within 15 mm of it) by one rigid
translation of at most 25 mm; if none is clear, the IC alone moves at most 25 mm and its evicted parts follow it.
Caps: JL 200, JR 140, P 80 moved parts. No face change is made (allowed up to 10; none needed). Host python, repository
root."""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402
import placer as PL  # noqa: E402

lc = F.lc


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def evict_set(parts, sites):
    rows, E = [], set()
    for s in sites:
        f = F.failures(s, parts)
        refs = sorted(set(f['body']) | set(f['latch_margin']) | set(f['tail_zone']))
        rows.append({'link': s['id'], **f, 'evict': refs})
        E |= set(refs)
    return rows, E


class Evictor:
    def __init__(self, board, extract, resite, rules):
        self.board = board
        self.d, self.parts, self.outline = F.load_board(extract)
        self.rule_boxes = F.rule_boxes(rules)
        self.sites = F.link_sites(board, resite)
        self.io = F.load_io()
        self.owner, self.rule = F.ownership(self.parts, self.io)
        self.B = PL.Board(self.parts, self.outline, self.sites, self.rule_boxes)

    def region(self, ref, limit=None):
        """Centre within limit (15 mm a part, 25 mm a block member) of where the part stood, and within 15 mm of its
        owner IC's courtyard where that overlaps; the score then pulls it toward the owner's pads."""
        o = self.owner.get(ref)
        p = self.parts[ref]
        disc = Point(*centre(p.rect(p.pose0))).buffer(limit or F.PART_MM)
        if o and o != ref and self.parts[o].rect():
            near = disc.intersection(box(*self.parts[o].rect()).buffer(F.PART_MM))
            return (near if not near.is_empty else disc), o
        return disc, None

    def link_d(self, m, u, upose=None):
        """Least pad distance between m and IC u over their shared nets (ground left out)."""
        up = [(net, xy) for _, net, xy in self.parts[u].pads(upose) if net and net not in F.GROUND]
        ds = [math.dist(xy, uxy) for _, net, xy in self.parts[m].pads() for n2, uxy in up if n2 == net]
        return min(ds) if ds else None

    def scorer(self, ref, o):
        p = self.parts[ref]
        c0 = centre(p.rect())
        if o:
            opads = [(net, xy) for _, net, xy in self.parts[o].pads() if net and net not in F.GROUND]
            shared = {net for _, net, _ in p.pads()} & {net for net, _ in opads}
        else:
            shared = set()
        dec = self.rule.get(ref) == 'decoupling' and o is not None

        def s(pose):
            c = centre(p.rect(pose))
            disp = math.dist(c, c0)
            if shared:
                d = min(math.dist(xy, oxy) for _, net, xy in p.pads(pose) if net in shared for n2, oxy in opads if n2 == net)
            elif o:
                d = math.dist(c, centre(self.parts[o].rect()))
            else:
                d = disp
            if dec and d > 2.95:   # M1: a decoupling capacitor keeps its rail pad within 3.0 mm where room allows
                d += 100.0
            return d + 0.02 * disp
        return s

    def ic_alone(self, u, mem, pending):
        """Nearest clear pose of IC u (at most 25 mm) at which every decoupling capacitor of u that met M1 can again be
        placed with its rail pad within 2.95 mm (tried in order over the 300 nearest poses); else the nearest pose."""
        p = self.parts[u]
        cands = self.B.place_many(p, Point(*centre(p.rect())).buffer(F.BLOCK_MM), self.scorer(u, None), set(mem) | pending, 300)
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
                reg = Point(*centre(q.rect(q.pose0))).buffer(F.BLOCK_MM).intersection(box(*p.rect()).buffer(4.0))
                b = self.B.place_one(q, reg, self.scorer(m, u), (pending | set(caps)) - {u}) if not reg.is_empty else None
                if b is None or self.link_d_pose(m, u, b[1]) > 2.95:
                    ok = False
                    break
                q.pose = b[1]
            for m, v in keep.items():
                self.parts[m].pose = v
            if ok:
                return (sc, pose)
        return cands[0]

    def link_d_pose(self, m, u, mpose):
        q = self.parts[m]
        old = q.pose
        q.pose = mpose
        d = self.link_d(m, u)
        q.pose = old
        return d if d is not None else 99.0

    def block_of(self, u):
        ur = self.parts[u].rect()
        out = [u]
        for r, p in self.parts.items():
            if r != u and self.owner.get(r) == u and p.back and p.movable:
                if box(*ur).distance(Point(*centre(p.rect()))) <= F.PART_MM:
                    out.append(r)
        return sorted(out)

    def room(self, E):
        """Screen: each evicted part tested alone, with every evicted part out of the way."""
        res = {}
        for r in sorted(E):
            p = self.parts[r]
            if not p.movable:
                res[r] = {'room': False, 'why': 'locked' if p.locked else 'through-hole' if p.th else 'no courtyard'}
                continue
            if r.startswith('U'):
                mem = self.block_of(r)
                v = self.B.place_block(mem, F.BLOCK_MM, set(E) | set(mem))
                if v is not None:
                    res[r] = {'room': True, 'how': 'block', 'block': mem, 'move_mm': round(v[0], 3)}
                    continue
                best = self.B.place_one(p, Point(*centre(p.rect())).buffer(F.BLOCK_MM), self.scorer(r, None), set(E) | set(mem))
                res[r] = {'room': best is not None, 'how': 'IC alone, its block to follow', 'block': mem}
                if best is not None:
                    res[r]['move_mm'] = round(best[0], 3)
                else:
                    res[r]['diagnosis_ic_alone_within_25mm'] = PL.diagnose(self.B, p, Point(*centre(p.rect())).buffer(F.BLOCK_MM),
                                                                         set(E) | set(mem))
                continue
            o_ = self.owner.get(r)
            lim = F.BLOCK_MM if (o_ in E and o_ != r and r in self.block_of(o_)) else F.PART_MM
            reg, o = self.region(r, lim)
            best = self.B.place_one(p, reg, self.scorer(r, o), set(E))
            if best is None and o:
                reg = Point(*centre(p.rect(p.pose0))).buffer(lim)
                best = self.B.place_one(p, reg, self.scorer(r, o), set(E))
            res[r] = {'room': best is not None, 'owner': o, 'rule': self.rule.get(r), 'move_limit_mm': lim}
            if best:
                res[r]['score_mm'] = round(best[0], 3)
            else:
                res[r]['diagnosis_within_15mm_of_owner'] = PL.diagnose(self.B, p, reg, set(E))
        return res

    def run(self, passes=3):
        moves, stop = [], None
        moved = set()
        for k in range(1, passes + 1):
            rows, E = evict_set(self.parts, self.sites)
            if not E:
                break
            bad = sorted(r for r in E if not self.parts[r].movable)
            if bad:
                stop = {'pass': k, 'stop': 'a locked or through-hole part would have to move', 'parts': bad}
                break
            order = sorted(r for r in E if r.startswith('U')) + sorted((r for r in E if not r.startswith('U')),
                                                                       key=lambda r: (-_area(self.parts[r]), r))
            pending = set(E)     # evicted parts not yet placed in this pass: they leave their spots
            following = set()
            queue = list(order)
            while queue:
                r = queue.pop(0)
                if r not in pending and r not in E:
                    pass
                p = self.parts[r]
                if r.startswith('U') and r in E:
                    mem = self.block_of(r)
                    v = self.B.place_block(mem, F.BLOCK_MM, set(mem) | pending)
                    if v is not None:
                        for m in mem:
                            q = self.parts[m]
                            new = (round(q.pose[0] + v[1], 4), round(q.pose[1] + v[2], 4), q.pose[2])
                            moves.append(self._mv(m, new, k, 'block of ' + r if m != r else 'IC with its block', v[0]))
                            q.pose = new
                            moved.add(m)
                            pending.discard(m)
                            if m in queue:
                                queue.remove(m)
                        continue
                    best = self.ic_alone(r, mem, pending)
                    how = 'IC alone (no clear block translation); block parts follow where needed'
                    follow = []
                    nr = F.grow(p.rect(best[1]), F.GAP) if best else None
                    for m in mem:
                        if m == r or best is None:
                            continue
                        d0, d1 = self.link_d(m, r), self.link_d(m, r, best[1])
                        lim = 3.0 if self.rule.get(m) == 'decoupling' else 5.0
                        if F.hit(nr, self.parts[m].rect()) or (d0 is not None and d0 <= lim and (d1 is None or d1 > lim)):
                            follow.append(m)
                else:
                    o_ = self.owner.get(r)
                    fol = r in following or (o_ in E and o_ != r and r in self.block_of(o_))
                    lim = F.BLOCK_MM if fol else F.PART_MM
                    reg, o = self.region(r, lim)
                    best = self.B.place_one(p, reg, self.scorer(r, o), pending | {r})
                    how = 'follows its IC (block)' if fol else ('beside its owner' if o else 'near where it stood (no IC owner)')
                    if best is None and o:
                        best = self.B.place_one(p, Point(*centre(p.rect(p.pose0))).buffer(lim), self.scorer(r, o), pending | {r})
                        how += '; no room within 15 mm of the owner, nearest the owner within the move limit'
                    follow = []
                if best is None:
                    stop = {'pass': k, 'stop': 'no free rear-face room for an evicted part', 'part': r, 'owner': self.owner.get(r)}
                    break
                moves.append(self._mv(r, best[1], k, how, None))
                p.pose = best[1]
                moved.add(r)
                pending.discard(r)
                if follow:
                    follow.sort(key=lambda m: (self.rule.get(m) != 'decoupling', m))
                    for m in follow:
                        if m in queue:
                            queue.remove(m)
                    pending |= set(follow)
                    following |= set(follow)
                    queue = follow + queue
            if stop:
                break
            if len(moved) > F.CAP[self.board]:
                stop = {'pass': k, 'stop': f'part cap exceeded ({len(moved)} > {F.CAP[self.board]})'}
                break
        rows, E = evict_set(self.parts, self.sites)
        return {'moves': moves, 'moved_parts': len(moved), 'remaining_in_the_way': sorted(E), 'stop': stop,
                'passes_used': max([m['pass'] for m in moves], default=0), 'per_link_after': rows}

    def _mv(self, r, new, k, how, block_mm):
        p = self.parts[r]
        c0 = centre(p.rect(p.pose0))
        o = self.owner.get(r)
        row = {'ref': r, 'package': p.pkg, 'pass': k, 'how': how, 'owner': o, 'owner_rule': self.rule.get(r),
               'from_board': [round(p.pose0[0] + F.OFFSET[0], 4), round(p.pose0[1] + F.OFFSET[1], 4), p.pose0[2]],
               'to_board': [round(new[0] + F.OFFSET[0], 4), round(new[1] + F.OFFSET[1], 4), new[2]],
               'moved_mm': round(math.dist(c0, centre(p.rect(new))), 3)}
        if o and o != r and self.parts[o].rect():
            row['to_owner_courtyard_mm'] = round(box(*self.parts[o].rect()).distance(Point(*centre(p.rect(new)))), 3)
        if block_mm is not None:
            row['block_translation_mm'] = round(block_mm, 3)
        return row


def _area(p):
    r = p.rect()
    return (r[2] - r[0]) * (r[3] - r[1])


def p_resite(out):
    """The seven P front connectors whose loop is under 2.0 mm, shifted toward the slot by the least 0.1 mm step that
    gives a 2.0 mm loop (DS-269: at most 2.0 mm along the cable axis); every other link keeps its record site."""
    gate = json.loads((F.ROOT / F.GATE).read_text())
    rs_in = json.loads((F.ROOT / F.RESITE_IN).read_text())
    planes = json.loads((F.ROOT / lc.STACK).read_text())['candidate']['planes']
    by = {l['id']: l for l in rs_in['links']}
    shifted = []
    for l in gate['links']:
        if not l.get('placed') or l['front_board'] != 'P':
            continue
        r = by.get(l['id'])
        src = r or l
        g = src['geometry']
        d = r.get('direction', l['direction']) if r else l['direction']
        uf, uk = lc.toward(d, True), lc.toward(d, False)
        ax = 0 if uf[0] else 1
        sc = ((g['slot'][0] + g['slot'][2]) / 2, (g['slot'][1] + g['slot'][3]) / 2)
        a = abs(sc[ax] - lc.opening_edge(g['front_connector'], uf))
        b = abs(sc[ax] - lc.opening_edge(g['K_connector'], uk))
        V = planes['P']['rear_z_mm'] - planes['K']['rear_z_mm']
        loop = src['cable_length_mm'] - (2 * lc.INSERTION + a + b + V + (math.pi - 4) * lc.R)
        if loop >= l9_min() - 1e-9:
            continue
        s = math.ceil(round((l9_min() - loop) * 10, 6)) / 10
        if s > F.P_SHIFT_MM + 1e-9:
            raise SystemExit(f'STOP: {l["id"]} needs a {s} mm shift (limit {F.P_SHIFT_MM} mm)')
        dv = [uf[0] * s, uf[1] * s]
        ng = dict(g)
        ng['front_connector'] = _shift(g['front_connector'], dv)
        for key in ('front_tail', 'front_tail_first'):
            if key in g:
                t = list(g[key])
                if ax == 1:
                    if uf[1] > 0:
                        t[1] += s
                        if key == 'front_tail_first':
                            t[3] += s
                    else:
                        t[3] -= s
                        if key == 'front_tail_first':
                            t[1] -= s
                else:
                    if uf[0] > 0:
                        t[0] += s
                        if key == 'front_tail_first':
                            t[2] += s
                    else:
                        t[2] -= s
                        if key == 'front_tail_first':
                            t[0] -= s
                ng[key] = [round(v, 4) for v in t]
        ng['a_mm'] = round(a - s, 4)
        rec = {'id': l['id'], 'geometry': ng, 'cable': src['cable'], 'cable_length_mm': src['cable_length_mm'], 'direction': d,
               'ds269_front_shift_mm': s, 'ds269_note': 'DS-269: P front connector shifted toward the slot along the cable axis for the 2.0 mm loop; K end unchanged'}
        for k_ in src:
            if k_ not in rec and k_ not in ('geometry',):
                rec[k_] = src[k_]
        by[l['id']] = rec
        shifted.append({'id': l['id'], 'shift_mm': s, 'loop_before_mm': round(loop, 3), 'loop_after_mm': round(loop + s, 3),
                        'a_before_mm': round(a, 3), 'a_after_mm': round(a - s, 3)})
    out_rec = dict(rs_in)
    ids = [x['id'] for x in rs_in['links']]
    out_rec['links'] = [by[i] for i in ids] + [by[x['id']] for x in shifted if x['id'] not in ids]
    out_rec['ds269'] = {'source': F.RESITE_IN, 'source_sha256': F.sha(F.RESITE_IN), 'shifted': shifted}
    F.write(out, out_rec)
    print(json.dumps(shifted, indent=1))


def l9_min():
    return F.l9.MIN_LOOP


def _shift(r, dv):
    return [round(r[0] + dv[0], 4), round(r[1] + dv[1], 4), round(r[2] + dv[0], 4), round(r[3] + dv[1], 4)]


def screen(out, resite, base):
    res = {'decision': 'DS-269 screen', 'rule': ('each evicted part tested alone with every evicted part (and, for an IC, its '
                                                 'block) out of the way: free rear-face room for its courtyard (grown by GAP) '
                                                 'with its centre at most 15 mm (a member of an evicted IC block: 25 mm) from where '
                                                 'it stands, within 15 mm of its owner IC courtyard where such room exists, or for '
                                                 'an IC within 25 mm of where it stands; clear of every rear courtyard, through-hole pad box, link '
                                                 'keep-out and the outline less 0.3 mm; four angles on a 0.25 mm grid'),
           'constants': {'GAP': F.GAP, 'TH_GROW': F.TH_GROW, 'EDGE': F.EDGE, 'STEP': PL.STEP},
           'resite': str(Path(resite)), 'resite_sha256': __import__('hashlib').sha256(Path(resite).read_bytes()).hexdigest(),
           'sensitivity': 'with GAP and TH_GROW set to 0 the same JL and JR parts have no room (checked during the study)',
           'boards': {}}
    for b in ('JL', 'JR', 'P'):
        ex = Path(base) / f'{b}-before.json'
        ev = Evictor(b, ex, resite, Path(base) / f'{b}-rule-areas.json')
        rows, E = evict_set(ev.parts, ev.sites)
        room = ev.room(E)
        links = []
        for r in rows:
            if not r['evict']:
                continue
            links.append({'link': r['link'], 'evict': [{'ref': x, 'owner': ev.owner.get(x), 'owner_rule': ev.rule.get(x), **room[x]}
                                                       for x in r['evict']],
                          'room_for_all': all(room[x]['room'] for x in r['evict'])})
        stop = [l['link'] for l in links if not l['room_for_all']]
        res['boards'][b] = {'extract': str(ex), 'extract_sha256': __import__('hashlib').sha256(ex.read_bytes()).hexdigest(), 'links_with_parts_in_the_way': len(links), 'distinct_parts': len(E),
                            'ics': sorted(x for x in E if x.startswith('U')), 'cap': F.CAP[b],
                            'verdict': 'STOP: no room for ' + ', '.join(stop) if stop else 'room found for every evicted part',
                            'links': links}
        print(b, len(E), res['boards'][b]['verdict'])
    F.write(out, res)


def run(board, extract, rules, resite, out_dir):
    ev = Evictor(board, extract, resite, rules)
    r = ev.run()
    out = Path(out_dir)
    poses = {m['ref']: m['to_board'] for m in r['moves']}
    final = {}
    for m in r['moves']:
        final[m['ref']] = m['to_board']
    F.write(out / 'poses.json', {'board': board, 'poses': final})
    rec = {'decision': 'DS-269', 'board': board, 'rule': __doc__.split('Rules')[1].split('Host')[0].strip(),
           'inputs': {'extract': str(extract), 'rule_areas': str(rules), 'resite': str(resite)},
           'rear_rule_areas_kept_clear': len(ev.rule_boxes), 'cap': F.CAP[board], **r,
           'face_changes': 0, 'distinct_parts_moved': len(poses)}
    F.write(out / 'eviction.json', rec)
    print(board, 'moved', len(poses), 'stop', r['stop'], 'remaining', r['remaining_in_the_way'])


if __name__ == '__main__':
    m = sys.argv[1]
    if m == 'screen':
        screen(sys.argv[2], sys.argv[3], sys.argv[4])
    elif m == 'resite':
        p_resite(sys.argv[2])
    elif m == 'run':
        run(*sys.argv[2:7])
