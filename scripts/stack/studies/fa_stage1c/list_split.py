#!/usr/bin/env python3
"""DS-378 (1): split the board-derived list errors of the link gate's check mode into name differences and physical
cases.

    python3 scripts/stack/studies/fa_stage1c/list_split.py OUT.json

For every placed link of the ruled design/stack/geometry/links/link-gate.json, the displaced and under-tail lists are
recomputed exactly as links_gate.check does (the links' own FH12 parts ignored, DS-377 (2)) and compared per part.

Physical test, on the synced boards (P: the synced layout board), with raw courtyards (a part without a courtyard by
its pad box) and no growth, the FH12 link parts left out: a courtyard that meets the front connector field (front
board, B side), the slot (K, both sides), the K connector field (K, B side), or lies under the first 4.0 mm of a tail
(the 4.0 mm of the front tail and of the K tail next to their connectors; front board and K, B side). A through-hole
part on the opposite face counts by its through-hole pads grown by the obstacle model's
opposite_face_through_hole_pad_growth_mm, as the gate's own obstacle model does (its body courtyard is not on that
face). Only the parts of a list difference are tested. A link with a physical case gets one open-finding row naming
each part and its overlap.

Every list difference of a link without a physical case on that part is a name difference: the record names a part
the target moved or removed, or the recomputation names a part the record lacks, and no raw courtyard meets a link
field. A physical case on a lock-placed part (jack, LED, pot, switch, button, octave selector) is a STOP unless it is
one of the listed open findings of design/partition/fa-open-findings.json.
Courtyard level only; unvalidated drafts; #318 HOLD.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'scripts/stack/geometry'), str(ROOT)]
import stackgeom as sg  # noqa: E402
import kicad_extract  # noqa: E402
import links  # noqa: E402
import links_gate as lg  # noqa: E402

SYNCED = dict(sg.BOARD_FILES, P='boards/osc-control/osc-control-layout.kicad_pcb')
HARD_MM = 4.0
GROWTH = json.loads((ROOT / 'design/stack/geometry/parameters.json').read_text())['obstacle_model'][
    'opposite_face_through_hole_pad_growth_mm']
LIST_KEYS = ('front B', 'K F (slot)', 'K B (slot)', 'K B (field)', 'K B (latch)')


def overlap(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return (round(w, 4), round(h, 4)) if w > 0 and h > 0 else None


def tail_first(tail, connector, hard=HARD_MM):
    """The `hard` mm of a tail rectangle next to its connector rectangle."""
    x0, y0, x1, y1 = tail
    if abs(tail[3] - connector[1]) < 1e-6:
        return [x0, max(y0, y1 - hard), x1, y1]
    if abs(tail[1] - connector[3]) < 1e-6:
        return [x0, y0, x1, min(y1, y0 + hard)]
    if abs(tail[2] - connector[0]) < 1e-6:
        return [max(x0, x1 - hard), y0, x1, y1]
    if abs(tail[0] - connector[2]) < 1e-6:
        return [x0, y0, min(x1, x0 + hard), y1]
    raise ValueError('tail does not abut its connector')


def boxes(key):
    t = sg.load_raw()['lock']['frame']['kicad_translation_mm']
    out = []
    link_parts = sg.link_part_refs(ROOT / SYNCED[key])
    for fp in kicad_extract.parse_board(ROOT / SYNCED[key], (t['x'], t['y'])):
        if fp['ref'] in link_parts:
            continue
        box = fp['courtyard']
        if box is None:
            pads = [p['bbox'] for p in fp['pads']]
            if not pads:
                continue
            box = [min(b[0] for b in pads), min(b[1] for b in pads), max(b[2] for b in pads), max(b[3] for b in pads)]
        pins = [sg.grow(p['bbox'], GROWTH) for p in fp['pads'] if p['type'] in ('thru_hole', 'np_thru_hole')]
        out.append({'ref': fp['ref'], 'side': fp['side'], 'pins': pins, 'box': box})
    return out


def physical(link, cache, parts):
    geo = link['geometry']
    front = link['front_board']
    tests = [(front, 'B', 'front connector field', geo['front_connector']),
             ('K', 'F', 'slot', geo['slot']), ('K', 'B', 'slot', geo['slot']),
             ('K', 'B', 'K connector field', geo['K_connector']),
             (front, 'B', 'first 4.0 mm of the front tail', tail_first(geo['front_tail'], geo['front_connector'])),
             ('K', 'B', 'first 4.0 mm of the K tail', tail_first(geo['K_tail'], geo['K_connector']))]
    hits = []
    for key, face, what, rect in tests:
        for b in cache.setdefault(key, boxes(key)):
            if b['ref'] not in parts:
                continue
            shapes = [b['box']] if b['side'] == face else b['pins']
            ovs = [ov for ov in (overlap(rect, x) for x in shapes) if ov]
            if ovs:
                hits.append({'board': key, 'part': b['ref'], 'face': face, 'meets': what,
                             'by': 'courtyard' if b['side'] == face else 'opposite-face through-hole pads',
                             'overlap_mm': list(max(ovs, key=lambda o: o[0] * o[1]))})
    seen, out = set(), []
    for h in hits:
        k = (h['board'], h['part'], h['meets'])
        if k not in seen:
            seen.add(k)
            out.append(h)
    return out


def main(argv):
    doc = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    inp = lg.load_inputs()
    flags = dict(lg.RECORD, **doc.get('flags', {}))
    sites = lg.gate_sites(inp, flags['allocation'])
    model = lg.cached_model(inp, sites, flags)
    ctx = lg.Ctx(inp, model, flags)
    lock = sg.load_raw()['lock']['placements']
    locked = {r['ref']: '%s (%s)' % (r['kind'], r['domain']) for r in lock}
    findings = json.loads((ROOT / 'design/partition/fa-open-findings.json').read_text())['links']
    listed = {(f['link'], f['panel_part']) for f in findings}
    cache = {}
    rows, names, stop = [], [], []
    errors = {'displaced': 0, 'under_tails': 0}
    for r in doc['links']:
        if not r.get('placed'):
            continue
        geo, front = r['geometry'], r['front_board']
        disp = lg.displaced(model, front, geo, ctx.latch)
        tails = links.under_tails(ctx.model, front, geo)
        diff = []
        if disp != r['displaced']:
            errors['displaced'] += 1
            for k in LIST_KEYS:
                a, b = set(r['displaced'].get(k, [])), set(disp.get(k, []))
                diff += [{'list': 'displaced ' + k, 'part': p, 'record': p in a, 'recomputed': p in b} for p in sorted(a ^ b)]
        if tails != r['under_tails']:
            errors['under_tails'] += 1
            for k in ('front tail', 'K tail'):
                a, b = set(r['under_tails'].get(k, [])), set(tails.get(k, []))
                diff += [{'list': 'under ' + k, 'part': p, 'record': p in a, 'recomputed': p in b} for p in sorted(a ^ b)]
        if not diff:
            continue
        phys = physical(r, cache, {d['part'] for d in diff})
        phys_parts = {h['part'] for h in phys}
        names.append({'link': r['id'], 'differences': [d for d in diff if d['part'] not in phys_parts]})
        if phys:
            for h in phys:
                h['lock_placed'] = locked.get(h['part'])
                h['listed_open_finding'] = (r['id'], h['part']) in listed
                if h['lock_placed'] and not h['listed_open_finding']:
                    stop.append('%s: %s %s meets the %s' % (r['id'], h['lock_placed'], h['part'], h['meets']))
            rows.append({'id': 'LIST-%s' % r['id'], 'kind': 'link open finding (physical, DS-378)', 'link': r['id'],
                         'front_board': front, 'cases': phys, 'closes': 'step 5b or 5d; 0 before any E20 package (DS-378)'})
    names = [n for n in names if n['differences']]
    out = {'decision': 'DS-378 (1)', 'status': 'courtyard level; unvalidated drafts; #318 HOLD',
           'boards': SYNCED, 'check_mode_list_errors': errors,
           'links_with_list_errors': sorted({n['link'] for n in names} | {x['link'] for x in rows}),
           'name_differences': {'links': len(names), 'part_entries': sum(len(n['differences']) for n in names),
                                'rows': names},
           'physical': {'links': len(rows), 'rows': rows}, 'stop': stop}
    Path(argv[0]).write_text(json.dumps(out, indent=1) + '\n')
    print('list errors', errors, '; name-difference links', len(names), 'entries', out['name_differences']['part_entries'],
          '; physical links', len(rows), '; stop', len(stop))
    for x in rows:
        print(' ', x['link'], [(h['part'], h['meets'], h['overlap_mm'], h['lock_placed']) for h in x['cases']])
    for s in stop:
        print('STOP', s)
    return 1 if stop else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
