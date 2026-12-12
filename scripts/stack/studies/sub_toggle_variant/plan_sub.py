"""SUB toggle source task, stage 3 (brief D Revision 5, DS-300): hand placement plan of the SUB parts on K, and the two
toggles on P. Host python with shapely, repository root. Reads the oracle extracts of place_sub.py, writes PLAN.json.

Placement, in the order a designer would work:
- the three logic packages first, each where its signal pins are shortest to the pins they meet (U21 beside
  PULSE_CMP, then U20, then U19);
- each +5 V bypass capacitor with its rail pad within 3.0 mm of its package's VCC pad (M1);
- the comparator network (R_SAW_PULL, R_SUB_TH_TOP/BOT/HYS) at PULSE_CMP, then the remaining resistors and the
  debounce capacitors where their pins are shortest.
Cost of a pose: the sum, over the part's non-rail pads, of the distance to the centroid of the other pads of that net
(existing pads and parts already placed), plus 5 mm for the face opposite PULSE_CMP. Allowed pose:
- courtyard inside the K outline and clear of every courtyard on its face (existing and added);
- clear of every drilled pad (both faces) by 0.25 mm;
- clear, on both faces, of every link slot, every FH12 tail zone (DS-249, K end and the projection of the front end)
  and the K-end latch margin, and of the PD20 cut-out grown by 2.0 mm (run 2 rule);
- clear of every keep-out zone (K has none).
Nothing existing is moved. Board frame = panel frame + (100, 50) mm.

Usage: plan_sub.py READ_K.json READ_P.json PROBE.json K_NETLIST PLAN.json"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/mc04_k_replace'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
import link_check_2c as lc  # noqa: E402
import link_check_ds249 as l9  # noqa: E402

OFF = (100.0, 50.0)
RAILS = {'AGND', '+12V', '-12V', '+5V'}
GATE = 'design/stack/geometry/links/link-gate.json'
RUN2E = 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json'
DS269 = '/mnt/project-files/osc-fh12-variant/link-resite-ds269.json'   # DS-303: durable copy, same bytes (0c9f5e50)
VGATE = '.circuit-cache/sub-toggle/run/link-gate-variant.json'
LOCK = 'design/grid/placements.lock.json'
CUT_MARGIN = 2.0      # PD20 cut-out margin to K parts (run 2 rule, mc04_k_replace/pd20_rotate_study.py MARGIN)
HOLE_GAP = 0.25       # drilled pad to added courtyard (board hole clearance of the K rules)
COURT_GAP = 0.02      # added courtyard to any courtyard: no touching
M1_MM = 3.0           # brief D stage 3: bypass rail pad within 3.0 mm of its supply pad
FACE_PENALTY = 5.0
STEP = 0.25
CORES = {'O2': {'pre': '12', 'cmp': 'U1208'}, 'O4': {'pre': '14', 'cmp': 'U1408'}}
# DS-302 (5): one tidy try for O4's R_SUB_ISO, its PUL_SCALE-side pad to within 5 mm of the PUL_SCALE input pin
TIDY = {'ref': 'RB1443', 'pin_ic': ('U1414', '12'), 'limit_mm': 5.0}
FOOT = {'U': 'SOIC-14_3.9x8.7mm_P1.27mm', 'R': 'R0603', 'C': 'C0603'}
# role -> (designator prefix, number), from sub_core.DESIGNATORS; VCC pad of the logic packages is 14
ORDER = [('U', 21, 'logic'), ('U', 20, 'logic'), ('U', 19, 'logic'),
         ('C', 58, 'bypass:U21'), ('C', 57, 'bypass:U20'), ('C', 56, 'bypass:U19'),
         ('RB', 40, 'comparator'), ('RB', 41, 'comparator'), ('RB', 42, 'comparator'), ('RB', 39, 'comparator'),
         ('RB', 43, 'logic'), ('RB', 36, 'debounce'), ('C', 54, 'debounce'), ('RB', 35, 'debounce'),
         ('RB', 38, 'debounce'), ('C', 55, 'debounce'), ('RB', 37, 'debounce')]


def load(p):
    return json.loads(Path(p if str(p).startswith('/') else ROOT / p).read_text())


def netlist(path):
    import re
    s = Path(path).read_text()
    nodes = {}
    start = s.find('(nets')
    for chunk in re.split(r'\n\s*\(net\s*\n', s[start:])[1:]:
        name = re.search(r'\(name\s+"([^"]*)"\)', chunk)[1]
        for r, pin in re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', chunk):
            nodes.setdefault(r, {})[pin] = name
    return nodes


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def link_regions(read_k):
    """Rectangles (board frame) no added part may touch, on both faces: slot, K-end latch margin and tail zone, front
    end tail zone projected on K, per link; and the PD20 cut-out with its margin."""
    gate = {l['id']: l for l in load(GATE)['links']}
    run2e = {l['id']: l for l in load(RUN2E)['links']}
    r269 = load(DS269)
    ds269 = {l['id']: l for l in r269['links']}
    fps = {f['ref']: f for f in read_k['footprints']}
    regions = []
    for v in load(VGATE)['links']:
        lid = v['id']
        rec = ds269.get(lid) or run2e.get(lid) or gate[lid]
        g = rec['geometry']
        d = rec.get('direction', gate[lid]['direction'])
        slot = g['slot']
        k = fps[v['K_ref']]
        side = 'B' if k['pose'][3] == 'B.Cu' else 'F'
        rect = bbox(k['courtyard'][side][0])
        rect = [rect[0] - OFF[0], rect[1] - OFF[1], rect[2] - OFF[0], rect[3] - OFF[1]]
        uk = lc.toward(d, False)
        _, _, zone, margin, _ = l9.bands(rect, uk, l9.LEAD_GAP_K)
        uf = lc.toward(d, True)
        _, _, fzone, _, _ = l9.bands(g['front_connector'], uf, l9.LEAD_GAP_FRONT)
        fhard, _ = l9.split_zone(fzone, uf, slot)
        for name, r in (('slot', slot), ('K tail zone', zone), ('K latch margin', margin), ('front tail zone', fhard)):
            regions.append({'link': lid, 'kind': name, 'rect': [r[0] + OFF[0], r[1] + OFF[1], r[2] + OFF[0], r[3] + OFF[1]]})
    c = r269['cut_out']
    regions.append({'link': None, 'kind': 'PD20 cut-out + 2.0 mm',
                    'rect': [c[0] - CUT_MARGIN + OFF[0], c[1] - CUT_MARGIN + OFF[1], c[2] + CUT_MARGIN + OFF[0],
                             c[3] + CUT_MARGIN + OFF[1]]})
    return regions


class Board:
    def __init__(self, read, regions):
        self.outline = unary_union([Polygon(o) for o in read['edge_outlines']]).buffer(-0.2)
        self.inside = prep(self.outline)
        self.court = {'F': [], 'B': []}
        holes = []
        for f in read['footprints']:
            for side, polys in f['courtyard'].items():
                for p in polys:
                    if len(p) >= 3:
                        self.court[side].append(Polygon(p))
            for q in f['pads']:
                if q['attr'] in ('pth', 'npth'):
                    holes.append(box(*q['bbox']).union(Point(q['at']).buffer(max(q['drill']) / 2)).buffer(HOLE_GAP))
        keep = [Polygon(z['outline'][0]) for z in read['zones'] if z['keepout'] and z['outline']]
        self.common = unary_union(holes + keep + [box(*r['rect']) for r in regions])
        self.regions = regions
        self.added = {'F': [], 'B': []}
        self.rebuild()

    def rebuild(self):
        """Existing courtyards and the common regions are fixed; added courtyards are kept as rectangles."""
        if not hasattr(self, 'block'):
            self.block = {s: prep(unary_union(self.court[s] + [self.common]).buffer(COURT_GAP)) for s in ('F', 'B')}

    def ok(self, side, rect):
        b = box(*rect)
        if not self.inside.contains(b) or self.block[side].intersects(b):
            return False
        g = COURT_GAP
        return not any(r[0] < rect[2] + g and r[2] > rect[0] - g and r[1] < rect[3] + g and r[3] > rect[1] - g
                       for r in self.added[side])

    def add(self, side, rect):
        self.added[side].append(list(rect))


def pose_geom(probe, lib, side, rot, x, y):
    p = probe[f'{lib}|{side}|{rot}']
    c = bbox(p['courtyard'][side][0])
    pads = {n: (x + q['at'][0], y + q['at'][1]) for n, q in p['pads'].items()}
    return [c[0] + x, c[1] + y, c[2] + x, c[3] + y], pads


def main(read_k_path, read_p_path, probe_path, net_path, out):
    read_k, read_p, probe = load(read_k_path), load(read_p_path), load(probe_path)
    nodes = netlist(net_path)
    regions = link_regions(read_k)
    brd = Board(read_k, regions)
    fps = {f['ref']: f for f in read_k['footprints']}
    padpos = {}
    for f in read_k['footprints']:
        for q in f['pads']:
            padpos[(f['ref'], q['number'])] = tuple(q['at'])
    bynet = {}
    for r, pins in nodes.items():
        for p, n in pins.items():
            bynet.setdefault(n, []).append((r, p))
    plan, report, tidy = [], [], {}
    for core, cfg in CORES.items():
        pre = cfg['pre']
        cmp_fp = fps[cfg['cmp']]
        cmp_side = 'B' if cmp_fp['pose'][3] == 'B.Cu' else 'F'
        cmp_xy = tuple(cmp_fp['pose'][:2])
        other = 'F' if cmp_side == 'B' else 'B'

        def targets(ref):
            sig = {p: n for p, n in nodes[ref].items() if n not in RAILS and not n.startswith('unconnected-(')}
            out = {}
            for p, n in sig.items():
                pts = [padpos[k] for k in bynet[n] if k[0] != ref and k in padpos]
                if pts:
                    out[p] = (sum(t[0] for t in pts) / len(pts), sum(t[1] for t in pts) / len(pts))
            return out

        def search(ref, lib, group, sides, m1=None, limit=400, accept=None):
            """Feasible poses in cost order: first inside the 25 mm disk round PULSE_CMP, then (stage 2) the nearest
            free room to PULSE_CMP. accept(pose) may refuse a pose (a logic package without room for its bypass)."""
            tg = targets(ref)
            if m1:
                centre = m1[1]
            elif tg:
                centre = (sum(t[0] for t in tg.values()) / len(tg), sum(t[1] for t in tg.values()) / len(tg))
            else:
                centre = cmp_xy
            if group == 'comparator' or math.dist(centre, cmp_xy) > 25.0:
                # the comparator network sits with PULSE_CMP; a pin centroid outside the disk is pulled to its rim
                if group == 'comparator':
                    centre = cmp_xy if not tg else ((centre[0] + cmp_xy[0]) / 2, (centre[1] + cmp_xy[1]) / 2)
                if math.dist(centre, cmp_xy) > 25.0:
                    k = 24.0 / math.dist(centre, cmp_xy)
                    centre = (cmp_xy[0] + (centre[0] - cmp_xy[0]) * k, cmp_xy[1] + (centre[1] - cmp_xy[1]) * k)

            def cost(side, pads):
                c = sum(math.dist(pads[p], t) for p, t in tg.items())
                if group == 'comparator':
                    c += 0.25 * math.dist(((pads['1'][0] + pads['2'][0]) / 2, (pads['1'][1] + pads['2'][1]) / 2), cmp_xy)
                if m1:
                    c += math.dist(pads[m1[2]], m1[1])
                return c + (FACE_PENALTY if side != cmp_side else 0)
            for stage in (1, 2):
                c0 = centre if stage == 1 else cmp_xy
                for radius in ((6.0, 12.0, 25.0, 50.0) if stage == 1 else (30.0, 50.0, 100.0)):
                    n = int(radius / STEP)
                    cands = sorted((i * i + j * j, round(c0[0] + i * STEP, 3), round(c0[1] + j * STEP, 3))
                                   for i in range(-n, n + 1) for j in range(-n, n + 1) if (i * i + j * j) * STEP * STEP <= radius * radius)
                    feas = []
                    for _, x, y in cands:
                        if stage == 1 and math.dist((x, y), cmp_xy) > 25.0:
                            continue
                        for side in sides:
                            for rot in (0, 90, 180, 270):
                                rect, pads = pose_geom(probe, lib, side, rot, x, y)
                                if m1 and math.dist(pads[m1[2]], m1[1]) > M1_MM + 1e-9 and stage == 1:
                                    continue
                                if brd.ok(side, rect):
                                    feas.append((cost(side, pads), side, rot, x, y, rect, pads))
                        if len(feas) >= limit:
                            break
                    for f in sorted(feas, key=lambda t: (round(t[0], 6), t[1], t[2], t[3], t[4])):
                        if accept is None or accept(f):
                            return f, tg, stage
                    if stage == 2 and feas:
                        break
            raise SystemExit(f'{ref}: no free pose within 100 mm')

        def bypass_pose(cap, side, m1):
            """The bypass capacitor on its package's face, rail pad within M1 of the VCC pad; nearest first."""
            n = int((M1_MM + 1.5) / STEP)
            best = None
            for i in range(-n, n + 1):
                for j in range(-n, n + 1):
                    x, y = round(m1[1][0] + i * STEP, 3), round(m1[1][1] + j * STEP, 3)
                    for rot in (0, 90, 180, 270):
                        rect, pads = pose_geom(probe, FOOT['C'], side, rot, x, y)
                        dm = math.dist(pads[m1[2]], m1[1])
                        if dm > M1_MM + 1e-9 or (best and dm >= best[0] - 1e-9):
                            continue
                        if brd.ok(side, rect):
                            best = (dm, side, rot, x, y, rect, pads)
            return best

        def record(ref, lib, group, best, tg, stage, m1=None):
            c, side, rot, x, y, rect, pads = best
            centre_xy = (x, y)
            d_cmp = math.dist(centre_xy, cmp_xy)
            row = {'ref': ref, 'core': core, 'group': group, 'lib': lib, 'layer': f'{side}.Cu', 'rot': rot, 'x': x, 'y': y,
                   'courtyard': [round(v, 4) for v in rect], 'distance_to_pulse_cmp_mm': round(d_cmp, 3),
                   'within_25mm_of_pulse_cmp': d_cmp <= 25.0, 'face_of_pulse_cmp': side == cmp_side,
                   'search_stage': stage,
                   'signal_length_estimate_mm': round(sum(math.dist(pads[p], t) for p, t in tg.items()), 3)}
            comp = []
            if m1:
                dm = math.dist(pads[m1[2]], m1[1])
                row['M1'] = {'ic': m1[0], 'rail_pad': m1[2], 'distance_mm': round(dm, 4), 'met': dm <= M1_MM + 1e-9}
                if not row['M1']['met']:
                    comp.append(f'M1 missed: {dm:.3f} mm from the rail pad to {m1[0]}.14')
            if d_cmp > 25.0:
                comp.append(f'{d_cmp:.2f} mm from {cfg["cmp"]} (no free room within 25 mm)')
            if side != cmp_side:
                comp.append(f'on {side}.Cu, the face opposite {cfg["cmp"]}')
            row['compromises'] = comp
            plan.append(row)
            report.append(f'{ref:7s} {side}.Cu rot {rot:3d} ({x:.2f}, {y:.2f}) {d_cmp:6.2f} mm from {cfg["cmp"]}'
                          + (f' M1 {row["M1"]["distance_mm"]:.3f}' if m1 else '') + (' | ' + '; '.join(comp) if comp else ''))

        def tidy_try(cmp_side, other):
            """DS-302 (5): the part alone is lifted and re-posed on the same rules (holes, keep-outs, link regions, slots,
            tail zones, corridors, courtyards of every other part, which stay where they are); the pose must put its
            pad on the PUL_SCALE input net within 5 mm of that pin. Nearest pad first, the IC's face first."""
            ref, (ic, pin), lim = TIDY['ref'], TIDY['pin_ic'], TIDY['limit_mm']
            row = next(r for r in plan if r['ref'] == ref)
            net = nodes[ic][pin]
            rpin = next(p for p, n in nodes[ref].items() if n == net)
            target = padpos[(ic, pin)]
            before = math.dist(padpos[(ref, rpin)], target)
            ic_side = 'B' if fps[ic]['pose'][3] == 'B.Cu' else 'F'
            side0 = row['layer'][0]
            brd.added[side0].remove(row['courtyard'])
            n = int((lim + 1.5) / STEP)
            best = None
            for i in range(-n, n + 1):
                for j in range(-n, n + 1):
                    x, y = round(target[0] + i * STEP, 3), round(target[1] + j * STEP, 3)
                    for side in (ic_side, 'F' if ic_side == 'B' else 'B'):
                        for rot in (0, 90, 180, 270):
                            rect, pads = pose_geom(probe, row['lib'], side, rot, x, y)
                            d = math.dist(pads[rpin], target)
                            if d > lim + 1e-9:
                                continue
                            key = (side != ic_side, round(d, 6), rot, x, y)
                            if (best is None or key < best[0]) and brd.ok(side, rect):
                                best = (key, side, rot, x, y, rect, pads, d)
            out = {'ref': ref, 'pin': f'{ref}.{rpin}', 'to': f'{ic}.{pin}', 'limit_mm': lim,
                   'before': {'layer': row['layer'], 'rot': row['rot'], 'x': row['x'], 'y': row['y'],
                              'pad_to_pin_mm': round(before, 3)}}
            if best is None:
                brd.added[side0].append(row['courtyard'])
                out.update({'moved': False, 'stub_mm': round(before, 3),
                            'reason': 'no free pose within 5 mm on either face with every other part fixed'})
                return {ref: out}
            _, side, rot, x, y, rect, pads, d = best
            brd.add(side, rect)
            for p_, xy in pads.items():
                padpos[(ref, p_)] = xy
            idx = plan.index(row)
            plan.pop(idx)
            tg = targets(ref)
            record(ref, row['lib'], row['group'], (0.0, side, rot, x, y, rect, pads), tg, 'DS-302 tidy')
            plan.insert(idx, plan.pop())
            out.update({'moved': True, 'after': {'layer': f'{side}.Cu', 'rot': rot, 'x': x, 'y': y,
                                                 'pad_to_pin_mm': round(d, 3)}, 'stub_mm': round(d, 3)})
            return {ref: out}

        def commit(ref, best):
            brd.add(best[1], best[5])
            for p, xy in best[6].items():
                padpos[(ref, p)] = xy

        for prefix, num, group in ORDER:
            ref = f'{prefix}{pre}{num:02d}'
            lib = FOOT['U' if prefix == 'U' else prefix[0]]
            if group.startswith('bypass'):
                continue
            if prefix == 'U':
                cap = next(f'C{pre}{n:02d}' for p_, n, g in ORDER if g == f'bypass:U{num}')
                held = {}

                def with_bypass(f, ref=ref, cap=cap):
                    commit(ref, f)
                    rail = next(p for p, n in nodes[cap].items() if n == '+5V')
                    m1 = (ref, f[6]['14'], rail)
                    cb = bypass_pose(cap, f[1], m1)
                    if cb is None:
                        brd.added[f[1]].pop()
                        for p in f[6]:
                            padpos.pop((ref, p), None)
                        return False
                    held['cap'] = (cb, m1)
                    return True
                best, tg, stage = search(ref, lib, group, (cmp_side, other), accept=with_bypass, limit=20000)
                record(ref, lib, group, best, tg, stage)
                cb, m1 = held['cap']
                commit(cap, cb)
                record(cap, FOOT['C'], f'bypass:{ref}', cb, targets(cap), 1, m1=m1)
            else:
                best, tg, stage = search(ref, lib, group, (cmp_side, other))
                commit(ref, best)
                record(ref, lib, group, best, tg, stage)
        if TIDY['ref'].startswith(f'RB{pre}'):
            tidy.update(tidy_try(cmp_side, other))
    placements = load(LOCK)['placements']
    toggles = []
    for ref in ('SW201', 'SW401'):
        row = next(r for r in placements if r.get('ref') == ref)
        toggles.append({'ref': ref, 'layer': 'F.Cu', 'rot': 0, 'x': round(row['x_mm'] + OFF[0], 4),
                        'y': round(row['y_mm'] + OFF[1], 4),
                        'lock_row': {k: row.get(k) for k in ('uid', 'x_mm', 'y_mm', 'rot_deg', 'hole_d_mm', 'component')},
                        'rotation_difference': f'lock row rotation {row.get("rot_deg")} belongs to the selector; the '
                                               'toggle is placed at 0 (DS-300); the lock is not changed'})
    res = {'status': 'hand placement plan on an unvalidated draft; courtyard level; no routing; nothing adopted; #318 HOLD',
           'rules': {'cut_out_margin_mm': CUT_MARGIN, 'hole_gap_mm': HOLE_GAP, 'courtyard_gap_mm': COURT_GAP,
                     'M1_mm': M1_MM, 'face_penalty_mm': FACE_PENALTY, 'grid_mm': STEP,
                     'regions': len(regions), 'region_kinds': sorted({r['kind'] for r in regions})},
           'boards': {'K': {'parts': plan}, 'P': {'parts': toggles}},
           'compromises': [f"{r['ref']}: {c}" for r in plan for c in r['compromises']],
           'tidy_DS302': tidy}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('\n'.join(report))
    print(f'compromises: {len(res["compromises"])}')
    print('tidy:', json.dumps(tidy))


if __name__ == '__main__':
    main(*sys.argv[1:6])
