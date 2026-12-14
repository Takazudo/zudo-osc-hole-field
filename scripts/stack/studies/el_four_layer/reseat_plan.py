"""EL access-hole re-seat plan (DS-403 (b)): poses for D4225, RB4220, RB4221 and RB4222 out of the EL-ACCESS-SLV-L2 keep-out.

The keep-out is tested as the axis-aligned square scripts/pcbgen/place.py tests (stage_optical35.collar_distance); RB4220
enters that square by 0.03 mm although it is clear of the 3.75 mm circle, so it moves as well. Each move records its cause
(DS-406 (2)): a part whose packed courtyard meets the ruled circle is a DS-403 keep-out part; RB4220 is moved by the
placer's square test only. The ruled keep-out stays the circle (DS-76, DS-405); place.py changes to box-to-circle in T6.

Usage: reseat_plan.py [--check]   (host python, any directory). Writes reseat-plan.json beside this file.
Rule (DS-339 block rule, as DS-403 states it): each part seats in its own instance region or in unassigned board
area, keeps its face and rotation 0, and is legal against every other packed courtyard, the passages, posts and the
access-hole collar (courtyard clearance 0.7 mm),
and clear of the DS-15 6.8 mm pot passages as well as the 6.3 mm ones the EL definition still writes. Capped pairs: C1 bypass to IC supply pad 3.0 mm, C2 pads on an
op-amp inverting-input net 5.0 mm (metrics_front.py M1/M2, pad centres, same face); a pair over its cap on the base
may not grow. Selection: a part with a capped pair takes the legal pose with the smallest capped distance; a part
without one takes the legal pose nearest its packed pose. Ties: (x, y). None of the four is a lock row.
Unvalidated draft planning tool; it changes no source. stage_optical35.py validates the poses copied into
stage-optical-input.json placement_proposal.reseat.
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts.checks import stage_optical35 as S  # noqa: E402

OUT = HERE / 'reseat-plan.json'
MOVES = ('D4225', 'RB4220', 'RB4221', 'RB4222')
OPA_INV = {'2': '1', '6': '7', '9': '8', '13': '14'}  # metrics_front.py AMP_PINS for OPA4196IDR: inverting pin -> output
LIB = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty'


def square_overlap_mm(box, hole):
    # place.py's mounting-hole square: hole diameter / 2 + region.mounting 0.25 mm (scripts/pcbgen/place.py)
    (x, y), h = hole['xy'], hole['diameter_mm'] / 2 + .25
    return max(0.0, min(box[2] - (x - h), (x + h) - box[0], box[3] - (y - h), (y + h) - box[1]))


def circle_gap_mm(box, hole):
    (x, y), r = hole['xy'], hole['keepout_radius_mm']
    return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3])) - r


def cause(box, access):
    if any(circle_gap_mm(box, h) < 0 for h in access):
        return 'DS-403 keep-out part: its packed courtyard meets the ruled keep-out circle'
    overlap = max(square_overlap_mm(box, h) for h in access)
    return f"moved by the placer's square test ({overlap:.2f} mm), not by the ruled keep-out; not a DS-403 keep-out part (DS-406 (2))"


def pads(footprint):
    text = (LIB / (footprint.split(':')[1] + '.kicad_mod')).read_text()
    return {m.group(1): (float(m.group(2)), float(m.group(3)))
            for m in re.finditer(r'\(pad "([^"]*)" smd \w+\s*\(at ([-\d.]+) ([-\d.]+)', text)}


def world(row, local):
    if row['rotation_deg'] != 0:
        raise ValueError('rotation 0 expected ' + row['ref'])
    return (row['x_mm'] + local[0], row['y_mm'] + local[1])


def capped_pairs(io, nets):
    """C1/C2 pairs that touch a moving part: (moving ref, moving pad, other ref, other pad, class, cap)."""
    parts = {p['ref']: p for p in io['physical_packages']}
    out = []
    for ref in MOVES:
        u = parts[ref].get('decouples_ref')
        if u:
            for (r, n), net in nets.items():
                if r == ref and net not in ('AGND',):
                    out += [(ref, n, u, m, 'C1', 3.0) for (q, m), nt in nets.items() if q == u and nt == net]
    for u, p in parts.items():
        if not (p.get('mpn') or '').startswith('OPA4196IDR'):
            continue
        for ip, op in OPA_INV.items():
            net = nets.get((u, ip))
            if not net or nets.get((u, op)) == net:
                continue
            out += [(r, n, u, ip, 'C2', 5.0) for (r, n), nt in nets.items() if nt == net and r in MOVES]
    return sorted(out)


def plan():
    io = json.loads((ROOT / 'design/reports/io-partition.json').read_text())
    source = json.loads((ROOT / 'design/partition/stage-optical-input.json').read_text())
    cand = json.loads(S.build(apply_reseat=False)[0])
    from scripts.pcbgen.netlist import read_netlist
    components, nets = read_netlist(ROOT / 'schematic/boards/osc-stage-optical.net')[:2]
    fp = {c.ref: c.footprint for c in components}
    rows = {p['ref']: dict(p) for p in cand['placement_proposal']}
    inst = {p['ref']: p['instance'] for p in io['physical_packages'] if p['ref'] in rows}
    prop = source['placement_proposal']
    gap, fixed_gap = prop['courtyard_clearance_mm'], prop['fixed_part_clearance_mm']
    left, top = source['outline'][0]
    right, bottom = source['outline'][2]
    obstacles = [(h['center_mm'], h['diameter_mm'] / 2) for h in cand['passages']]
    obstacles += [(p['center_mm'], prop['support_head_diameter_mm'] / 2) for p in cand['support_posts']]
    # DS-15 grows the 18 EL pot passages from 6.3 to 6.8 mm (stack-candidate.json el_pot_passages); the plan keeps
    # clear of the larger circle as well, although the EL definition still writes 6.3 mm.
    stack = json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']
    obstacles += [(p['center'], p['diameter_mm'] / 2) for p in stack['el_pot_passages']]
    reserves = source.get('bulk_reservation_rectangles_mm', [])
    access = S.access_holes()
    pairs = capped_pairs(io, nets)

    def inside(a, b):
        return b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3]

    def hit(a, b, g):
        return a[0] < b[2] + g and b[0] < a[2] + g and a[1] < b[3] + g and b[1] < a[3] + g

    def distance(ref, row, pair):
        _, n, u, m, _, _ = pair
        return math.dist(world(row, pads(fp[ref])[n]), world(rows[u], pads(fp[u])[m]))

    base = {p: round(distance(p[0], rows[p[0]], p), 3) for p in pairs}
    out = []
    for ref in MOVES:
        row = rows[ref]
        local = [a - b for a, b in zip(row['courtyard_mm'], (row['x_mm'], row['y_mm']) * 2)]
        side = next(r['side'] for r in prop['regions'] if r['instance'] == inst[ref])
        foreign = [r['rect'] for r in prop['regions'] if r['instance'] != inst[ref] and r['side'] == side]
        others = [p for r, p in rows.items() if r != ref]
        own_rect = next(r['rect'] for r in prop['regions'] if r['instance'] == inst[ref])
        own = [p for p in pairs if p[0] == ref]
        best = None
        for xi in range(int(left * 4), int(right * 4) + 1):
            for yi in range(int(top * 4), int(bottom * 4) + 1):
                x, y = xi / 4, yi / 4
                box = [round(a + b, 6) for a, b in zip(local, (x, y) * 2)]
                if not (left + .3 <= box[0] and box[2] <= right - .3 and top + .3 <= box[1] and box[3] <= bottom - .3):
                    continue
                if any(hit(box, r, 0) for r in foreign) or any(hit(box, r, gap) for r in reserves):
                    continue
                if any(hit(box, p['courtyard_mm'], fixed_gap if p['fixed'] else gap) for p in others):
                    continue
                if any(hit(box, [cx - r, cy - r, cx + r, cy + r], gap) for (cx, cy), r in obstacles):
                    continue
                if any(S.collar_distance(box, h) < gap for h in access):
                    continue
                trial = dict(row, x_mm=x, y_mm=y, courtyard_mm=box)
                capped = [distance(ref, trial, p) for p in own]
                if any(d > max(p[5], base[p]) + 1e-9 for d, p in zip(capped, own)):
                    continue
                key = (max(capped) if capped else math.dist((x, y), (row['x_mm'], row['y_mm'])), x, y)
                if best is None or key < best[0]:
                    best = (key, trial, capped)
        if best is None:
            raise SystemExit('STOP: no legal re-seat pose for ' + ref)
        _, trial, capped = best
        out.append({'ref': ref, 'instance': inst[ref], 'side': side, 'from_mm': [row['x_mm'], row['y_mm']],
                    'cause': cause(row['courtyard_mm'], access),
                    'x_mm': trial['x_mm'], 'y_mm': trial['y_mm'], 'rotation_deg': 0, 'courtyard_mm': trial['courtyard_mm'],
                    'seat': 'own instance region' if inside(trial['courtyard_mm'], own_rect) else 'own instance region and unassigned board area',
                    'access_collar_clearance_mm': round(min(S.collar_distance(trial['courtyard_mm'], h) for h in access), 3),
                    'capped_pairs': [{'pad': f'{p[0]}.{p[1]}', 'to': f'{p[2]}.{p[3]}', 'class': p[4], 'cap_mm': p[5],
                                      'base_mm': base[p], 'new_mm': round(d, 3),
                                      'met': d <= p[5] + 1e-9} for p, d in zip(own, capped)]})
        rows[ref] = trial
    return {'schema_version': 1, 'decision': 'DS-403 (b); DS-406 (1)-(2)', 'status': 'UNVALIDATED DRAFT planning record',
            'rule': 'DS-339 block rule: own instance region or unassigned board area; C1 3.0 mm, C2 5.0 mm, same face; '
                    'a pair over its cap on the base may not grow',
            'access_holes': [{k: h[k] for k in ('id', 'xy', 'diameter_mm', 'keepout_radius_mm', 'decision')} for h in access],
            'lock_rows': 'none of D4225, RB4220, RB4221, RB4222 is in design/grid/placements.lock.json',
            'moves': out}


def main():
    text = json.dumps(plan(), indent=1) + '\n'
    if '--check' in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != text:
            raise SystemExit('reseat plan drift')
    else:
        OUT.write_text(text)
    print(text)


if __name__ == '__main__':
    main()
