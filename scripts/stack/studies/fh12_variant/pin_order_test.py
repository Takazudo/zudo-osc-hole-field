"""FH12 source task (DS-285), site-alignment test for the 62 links (relabelled by DS-287; it was called the
independent pin-order test).

It does not use pin_order.py, but it takes the generator's two assumptions: the K cable entry is the opposite of the
link direction, and both ends are mirrored. With them, any link whose two sites are aligned gives n + 1 - p, so the
test can fail only on misaligned sites. The pin-order acceptance item is the board-level check in s3_check.py. For each link it places the real footprint pads (read from the .kicad_mod files) in
panel coordinates and follows each conductor of a same-side cable along its Z path:
- front connector on the front board's rear face, K connector on K's rear face (DS-61): both seen mirrored from the
  panel side, so a pad's local x is negated;
- the footprint's local cable entry (+y) is turned to the link direction at the front end and against it at K;
- the connector centres come from the link record (DS-269 re-site, else link-resite-run2e.json, else link-gate.json);
- a same-side cable keeps each conductor at its place across the width, so the front pad and the K pad that it meets
  lie at the same lateral panel coordinate.
It then compares that order with the generator's pin_order in the variant gate file.
DERIVED on UNSOURCED figures (FH12 catalogue, LX drawing; LCSC-hosted copies) with an ASSUMED cable path.
Usage (repository root): pin_order_test.py LINK_GATE_VARIANT.json OUT.json [RESITE_DS269.json]"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FP = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty'
TOL = 0.01


def pads(n):
    text = (FP / f'Hirose_FH12-{n}S-0.5SH_Horizontal.kicad_mod').read_text()
    got = {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r'\(pad "(\d+)" smd \w+ \(at ([-\d.]+) ([-\d.]+)', text)}
    if sorted(map(int, got)) != list(range(1, n + 1)):
        raise ValueError(f'FH12-{n}S pad numbering differs')
    return got


def unit(direction):
    return {'+x': (1, 0), '-x': (-1, 0), '+y': (0, 1), '-y': (0, -1)}[direction]


def place(local, centre, entry):
    # mirror for a rear-face part seen from the panel, then turn local +y onto the entry direction
    x, y = -local[0], local[1]
    dx, dy = unit(entry)
    return centre[0] + dy * x + dx * y, centre[1] - dx * x + dy * y


def centre(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def main(gate_variant, out, resite=None):
    gate = {l['id']: l for l in json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())['links']}
    run2e = {l['id']: l for l in json.loads((ROOT / 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json').read_text())['links']}
    r269 = {l['id']: l for l in json.loads(Path(resite).read_text())['links']} if resite else {}
    gen = {l['id']: l for l in json.loads(Path(gate_variant).read_text())['links']}
    rows, fails = [], []
    for lid in sorted(gen):
        rec = r269.get(lid) or run2e.get(lid) or gate[lid]
        d = rec['direction']
        back = ('-' if d[0] == '+' else '+') + d[1]
        geo = rec['geometry']
        n = gen[lid]['circuits']
        p = pads(n)
        lat = 0 if d[1] == 'y' else 1
        f = {k: place(v, centre(geo['front_connector']), d)[lat] for k, v in p.items()}
        k = {k: place(v, centre(geo['K_connector']), back)[lat] for k, v in p.items()}
        order = {}
        for a, xa in f.items():
            hit = [b for b, xb in k.items() if abs(xa - xb) <= TOL]
            if len(hit) != 1:
                fails.append(f'{lid}: front contact {a} meets {len(hit)} K contacts')
                continue
            order[a] = hit[0]
        agree = order == gen[lid]['pin_order']
        if not agree:
            fails.append(f'{lid}: site-aligned order differs from the generator')
        rows.append({'id': lid, 'circuits': n, 'direction': d, 'site_from': 'DS-269' if lid in r269 else
                     'run2e' if lid in run2e else 'link-gate', 'front_contact_1_meets_K': order.get('1'),
                     'agrees': agree})
    res = {'test': 'FH12 site-alignment test, DS-285 (relabelled DS-287)', 'status': 'DERIVED on UNSOURCED figures; cable path ASSUMED',
           'links': len(rows), 'agree': sum(r['agrees'] for r in rows), 'failures': fails, 'rows': rows}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f"site alignment: {res['agree']} of {res['links']} links agree; failures {len(fails)}")
    return 1 if fails or res['agree'] != 62 else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
