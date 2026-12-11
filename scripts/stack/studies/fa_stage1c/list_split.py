#!/usr/bin/env python3
"""DS-378 (1): split the board-derived list errors of the link gate's check mode into name differences and physical
cases.

    python3 scripts/stack/studies/fa_stage1c/list_split.py OUT.json

For every placed link of the ruled design/stack/geometry/links/link-gate.json, the displaced and under-tail lists are
recomputed exactly as links_gate.check does (the links' own FH12 parts ignored, DS-377 (2)) and compared per part.

Physical test (manager reading of DS-378: what the gate itself would call a conflict): the gate's own obstacle model
(links.Model over stackgeom.Obstacles on the synced boards, P the layout board): courtyards grown 0.35 mm on their own
face, through-hole pads grown 0.3 mm on the opposite face, holes grown 0.3 mm on both faces, and panel hardware. A
part of a list difference is physical when one of its obstacle rectangles meets the front connector field (front
board, B), the slot (K, F and B), the K connector field (K, B), the K latch band (K, B: within the gate's
latch_access_margin_mm of the K connector field, not under it, not of a latch-exempt package, as
links_gate.displaced reads it), or the first 4.0 mm of the front tail or the K tail next to its connector. A link with
a physical case gets one open-finding row naming each part, the field and the overlap in mm.

Every other list difference is a name difference: the record names a part the target moved or removed, or the
recomputation names a part the record lacks with no obstacle rectangle meeting a link field. A physical case on a
lock-placed part (jack, LED, pot, switch, button, octave selector) is a STOP unless it is one of the listed open
findings of design/partition/fa-open-findings.json.
Courtyard level only; unvalidated drafts; #318 HOLD.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'scripts/stack/geometry'), str(ROOT)]
import stackgeom as sg  # noqa: E402
import links  # noqa: E402
import links_gate as lg  # noqa: E402

HARD_MM = 4.0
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


def obstacles(model, key, face):
    """(ref, kind, rect) of every gate obstacle on one face: displaceable parts, panel hardware and holes (the gate
    model holds each hole grown 0.3 mm on both faces as a forbidden `hole <ref>` rectangle)."""
    for rect, (ref, kind) in model.disp[(key, face)].items:
        yield ref, kind, rect
    for _, (kind, rect, label) in model.forb[(key, face)].items:
        if kind != 'rect':
            continue
        if label.startswith('panel hardware '):
            yield label.split(' ')[-1], 'panel hardware', rect
        elif label.startswith('hole '):
            yield label.split(' ')[-1], 'hole', rect


def tests(link, latch):
    geo, front = link['geometry'], link['front_board']
    out = [(front, 'B', 'front connector field', geo['front_connector'], None),
           ('K', 'F', 'slot', geo['slot'], None), ('K', 'B', 'slot', geo['slot'], None),
           ('K', 'B', 'K connector field', geo['K_connector'], None),
           (front, 'B', 'first 4.0 mm of the front tail', tail_first(geo['front_tail'], geo['front_connector']), None),
           ('K', 'B', 'first 4.0 mm of the K tail', tail_first(geo['K_tail'], geo['K_connector']), None)]
    if latch is not None:
        out.append(('K', 'B', 'K latch band', sg.grow(geo['K_connector'], latch), geo['K_connector']))
    return out


def physical(link, model, parts, latch):
    """Gate-model conflicts of the named parts with the link's fields (see the module docstring)."""
    hits, seen = [], set()
    under_field = {ref for ref, _, r in obstacles(model, 'K', 'B') if overlap(link['geometry']['K_connector'], r)}
    for key, face, what, rect, field in tests(link, latch):
        for ref, kind, r in obstacles(model, key, face):
            if ref not in parts:
                continue
            ov = overlap(rect, r)
            if not ov:
                continue
            if field is not None:
                if ref in under_field or lg.latch_exempt(model.lib.get(ref, '')):
                    continue
            k = (key, face, ref, what)
            if k in seen:
                continue
            seen.add(k)
            hits.append({'board': key, 'part': ref, 'face': face, 'meets': what, 'by': kind, 'overlap_mm': list(ov)})
    return hits


def classify(doc, model, ctx, locked, listed):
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
        phys = physical(r, model, {d['part'] for d in diff}, ctx.latch)
        phys_parts = {h['part'] for h in phys}
        names.append({'link': r['id'], 'differences': [d for d in diff if d['part'] not in phys_parts]})
        if phys:
            for h in phys:
                h['lock_placed'] = locked.get(h['part'])
                h['listed_open_finding'] = (r['id'], h['part']) in listed
                if h['lock_placed'] and not h['listed_open_finding']:
                    stop.append('%s: %s %s meets the %s by %s, %s mm' % (r['id'], h['lock_placed'], h['part'], h['meets'],
                                                                       h['by'], ' x '.join(map(str, h['overlap_mm']))))
            rows.append({'id': 'LIST-%s' % r['id'], 'kind': 'link open finding (physical, DS-378)', 'link': r['id'],
                         'front_board': front, 'cases': phys, 'closes': 'step 5b or 5d; 0 before any E20 package (DS-378)'})
    names = [n for n in names if n['differences']]
    return errors, names, rows, stop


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
    errors, names, rows, stop = classify(doc, model, ctx, locked, listed)
    out = {'decision': 'DS-378 (1)', 'status': 'courtyard level; unvalidated drafts; #318 HOLD',
           'boards': dict(sg.BOARD_FILES), 'obstacle_model': 'links.Model / stackgeom.Obstacles (gate model)', 'check_mode_list_errors': errors,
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
