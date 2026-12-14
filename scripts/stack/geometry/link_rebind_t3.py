#!/usr/bin/env python3
"""Addendum 11 T3 item 2 (DS-389 option (a), DS-390): rebind of the ruled links on the gate record, with no search.

The link gate's search is not run (link-gate.json stays a stale record under DS-378 (1); generate() is not called).
The rebind:
- applies position_rebinds for the links in APPLIED only, at the sites of
  scripts/stack/studies/a11_site_plan/site-plan.json (DS-383 R5 sites; for L07 the DS-390 ruled 20.48 mm site).
  DS-390: the T3 run applies JL-K-JL-L03, JL-K-JL-L08 and P-K-P-L06.01.01; JL-K-JL-L07 keeps its current position and
  rows until the T4 scratch JL feasibility check passes, and its rebind is a second run with L07 added to APPLIED;
- builds each link's geometry with the gate's own GeoMaker and recomputes its displaced, trim, tail, cable,
  compliance and screen fields as links_gate.apply_rebinds does, keeping the searched geometry of part 2;
- lists the open findings of the applied links from their screens (one row per screen and pad); every other row stays;
- computes the c6 pins with links_gate_c6's own digest functions and writes them into links_gate_c6.py;
- verifies with links_gate.check (the other links' errors unchanged; none on the applied links) and
  links_gate.k_outline_legality on the three moved slots;
- exports the K slot list (the 61 slots and the JL-K-JL-L05 notch) from the rebound record.

Every other link's digest must stay byte-equal; a position change outside APPLIED fails. DS-390 all-links
disqualifier: any change to another link's screens, or any rebound link's connector, field, tail or slot meeting
another link's, fails (0 screens on the link itself is not sufficient).
  python3 scripts/stack/geometry/link_rebind_t3.py            # write
  python3 scripts/stack/geometry/link_rebind_t3.py --check    # second run byte-identical
Unvalidated draft tooling; nothing adopted; #318 HOLD.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/a11_site_plan'))
import links_gate as lg  # noqa: E402
import links_gate_c6 as c6  # noqa: E402
import resite  # noqa: E402

GATE = ROOT / 'design/stack/geometry/links/link-gate.json'
OPTIONS = ROOT / 'design/stack/geometry/links/link-gate-options.json'
C6_FILE = ROOT / 'scripts/stack/geometry/links_gate_c6.py'
FINDINGS = ROOT / 'design/partition/fa-open-findings.json'
SITE_PLAN = ROOT / 'scripts/stack/studies/a11_site_plan/site-plan.json'
RATIOS = ROOT / 'design/stack/link-electrical/link-ratios.json'
T3_RECORD = ROOT / 'scripts/stack/studies/a11_t3_5b/records/link-rebind.json'
RECORD = ROOT / 'scripts/stack/studies/a11_t3_5b/records/link-rebind-l07.json'
FEASIBILITY = ROOT / 'scripts/stack/studies/a11_t4_feasibility/records/feasibility.json'
K_SLOTS = ROOT / 'design/stack/geometry/links/k-slots.json'

RULED = ('JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01')   # DS-389
# DS-390: the T3 run applied L03, L08 and L06 (records/link-rebind.json); the T4 scratch JL feasibility check passed
# (scripts/stack/studies/a11_t4_feasibility), so the second run applies all four (records/link-rebind-l07.json).
APPLIED = RULED
RULING = 'DS-389, DS-390'
CAUSE = {'JL-K-JL-L03': 'DS-383: T1 R5 site (front extension 0.6 mm, slot unchanged); site-plan.json links JL-K-JL-L03',
         'JL-K-JL-L08': 'DS-383: T1 R5 site (slot 4.1 mm in -x); site-plan.json links JL-K-JL-L08',
         'P-K-P-L06.01.01': 'DS-383: T1 R5 site (slot 1.2166 mm away); site-plan.json links P-K-P-L06.01.01',
         'JL-K-JL-L07': 'DS-390: the plan site is disqualified (its JL front connector meets that of JL-P-K-JL-L01); the '
                        '20.48 mm site (-x), after the T4 scratch JL feasibility check; site-plan.json links JL-K-JL-L07 '
                        'ds390 ruled_site'}
L07_ROW_STATUS = ('recorded compromise: 0.255 mm measured to pad copper against the 0.3 mm screen margin, short by '
                  '0.045 mm (DS-392)')   # DS-390 (4), DS-392 (3)
L07_RULING = 'DS-383, DS-390, DS-392'
# DS-392 (3): the gate keeps both rows listed at exactly 0.045 mm; the FA register carries them as recorded compromises
L07_COMPROMISE = {'measured_gap_mm': 0.255, 'screen_margin_mm': 0.3, 'short_by_mm': 0.045,
                  'evidence': 'scripts/stack/studies/l07_pad_gap/record.json',
                  'package': 'E20',
                  'first_article_item': 'first-article check of the JL-K-JL-L07 front tail over the J408 and J409 pad '
                                        'copper (0.255 mm in retained CAD; physical clearance NOT RUN) (DS-392)'}
L07_ROWS = {('first 4.0 mm of the front tail on panel hardware J408', 0.045),
            ('first 4.0 mm of the front tail on panel hardware J409', 0.045)}   # DS-390: exactly these two rows
RATIO_LIMIT = 1.0
NO_DIGEST = ('positions', 'signals', 'grounds', 'unused', 'riders_in', 'riders_out', 'c6_circuits_needed')
# Slot terms of DS-345 and DS-347 (ASSUMED as ruled), as in scripts/stack/studies/k_link_slots_prep/s2_slots.py.
SLOT_TERMS = {'form': 'corner_fillet', 'end_radius_mm': 0.5, 'min_web_mm': 2.0, 'straight_over_cable_mm': 1.0,
              'cable_thickness_mm': 0.3, 'cable_thickness_tolerance_mm': 0.05, 'end_flat_over_thickness_mm': 0.1}
SLOT_WIDTH_MM = 1.5
CUTOUT_EDGE_X = 98.0


def r4(v):
    return round(v + 0.0, 4)


def link_digest(link):
    """One link's share of the c6 geometry pin: the fields links_gate_c6.geometry_digest reads, through c6.digest."""
    return c6.digest({k: v for k, v in link.items() if k not in NO_DIGEST})


def site_rebinds():
    """The applied rebinds from the site plan: slot centre, direction and tail extensions of each new site."""
    plan = {r['item']: r for r in json.loads(SITE_PLAN.read_text())['links']}
    out = {}
    for lid in APPLIED:
        row = plan[lid]
        new = (row.get('ds390') or {}).get('ruled_site') if lid == 'JL-K-JL-L07' else row.get('new')
        if not new:
            raise ValueError('%s: no site in the site plan' % lid)
        out[lid] = {'slot_centre': [r4(v) for v in new['slot_centre']], 'direction': new['direction'],
                    'front_extension_mm': r4(new.get('front_extension_mm', 0.0)),
                    'K_extension_mm': r4(new.get('K_extension_mm', 0.0))}
    return out


def build_gate():
    return resite.Gate(ROOT)


def screens_of(g, out, rec):
    ctx = g.ctx
    ctx.model.memo_for(rec['id'])
    s = lg.all_screens(ctx, lg.placed_index(out, skip=(rec['id'],)), rec['front_board'], rec['geometry'], lg.rec_own(rec))
    ctx.model.drop_memo(rec['id'])
    return [list(x) for x in s]


def panel_rects(g, key, rect, part):
    rows = []
    for _, (kind, geom, label) in g.model.forb[(key, 'B')].near(rect):
        if kind == 'rect' and label == 'panel hardware ' + part:
            rows.append([r4(v) for v in geom])
    return sorted(rows)


def rebuild(g, doc, rebinds):
    """The record with the applied links rebuilt at their rebinds (in memory); returns (doc, per-link detail)."""
    if set(rebinds) != set(APPLIED):
        raise ValueError('rebinds outside APPLIED: %s' % sorted(set(rebinds) ^ set(APPLIED)))
    ctx = g.ctx
    names = {v: k for k, v in lg.DIR_NAMES.items()}
    out = copy.deepcopy(doc['links'])
    by = {r['id']: r for r in out}
    for lid, b in rebinds.items():
        rec = by[lid]
        if not rec.get('placed') or rec.get('gone') or 'position_rebind' not in rec:
            raise ValueError('%s: not a placed rebound link' % lid)
        size = lg.rec_size(ctx, rec)
        (sx, sy), d = b['slot_centre'], names[b['direction']]
        ef, ek = b['front_extension_mm'], b['K_extension_mm']
        geo = lg.GeoMaker(size, ctx.opts, ctx.hard).full(sx, sy, d, ef, ek)
        front = rec['front_board']
        need = ctx.need(front, geo['a_mm'], geo['b_mm'])
        if need > size['cable_length_mm'] + 1e-9:
            raise ValueError('%s: cable %g mm is short of the %g mm its tails need' % (lid, size['cable_length_mm'], need))
        ctx.model.memo_for(lid)
        disp = lg.displaced(ctx.model, front, geo, ctx.latch)
        dist = math.hypot(sx - rec['centre'][0], sy - rec['centre'][1])
        cost = len(disp['front B']) + len(lg.k_union(disp)) + ctx.w * (dist + ef + ek)
        ctx.model.drop_memo(lid)
        rec.update({'slot_centre': [sx, sy], 'direction': b['direction'], 'slot_distance_from_centre_mm': r4(dist),
                    'geometry': geo, 'displaced': disp, 'lengthened_tail': ef > 0 or ek > 0,
                    'trim_leads': lg.trim_list(ctx.model, front, geo),
                    'under_tails': lg.links.under_tails(ctx.model, front, geo),
                    'cable_needed_mm': need, 'loop_mm': r4(size['cable_length_mm'] - need), 'cost': r4(cost),
                    'compliance_mm_per_N': lg.cvalue(ctx.cmap, geo['K_connector'])})
        rec['position_rebind'] = {'ruling': RULING, 'cause': CAUSE[lid], 'searched': rec['position_rebind']['searched'],
                                  'gate_screens': []}
    for lid in APPLIED:
        rec = by[lid]
        scr = screens_of(g, out, rec)
        rec['position_rebind']['gate_screens'] = scr
        if scr:
            rec['position_rebind']['open_finding'] = True
    ctx.model.memo_for(None)
    new = dict(doc, links=out)
    return new


def new_open_findings(g, gopts, doc):
    """Open findings: every row of another link kept; the applied links' rows from their screens."""
    by = {r['id']: r for r in doc['links']}
    keep = [f for f in gopts['position_rebinds']['open_findings'] if f['link'] not in APPLIED]
    rows = []
    for lid in APPLIED:
        rec = by[lid]
        for s, d in rec['position_rebind']['gate_screens']:
            m = re.match(r'^(first [0-9.]+ mm of the front tail|front field) on panel hardware (\S+)$', s)
            if not m or lid != 'JL-K-JL-L07':
                raise ValueError('%s: screen %s at %s mm at the rebound site (STOP)' % (lid, s, d))
            rect_key = 'front_tail_first' if m.group(1).startswith('first') else 'front_connector'
            part = m.group(2)
            rows.append({'link': lid, 'screen': s, 'pad': part, 'depth_mm': d, 'board': rec['front_board'],
                         'link_rect': {rect_key: rec['geometry'][rect_key]},
                         'panel_hardware_rects': panel_rects(g, rec['front_board'], rec['geometry'][rect_key], part),
                         'cause': CAUSE[lid], 'status': L07_ROW_STATUS, 'ruling': L07_RULING})
    got = {(r['screen'], r['depth_mm']) for r in rows}
    if 'JL-K-JL-L07' in APPLIED and (got != L07_ROWS or len(rows) != 2):
        raise ValueError('L07 rows at the new site are %s, not the ruled tail over J408 and J409 at 0.045 mm (STOP)'
                         % sorted(got))
    order = {lid: i for i, lid in enumerate(r['id'] for r in doc['links'])}
    return sorted(keep + rows, key=lambda f: (order[f['link']], f['screen']))


def legality(g, doc):
    """K outline legality, field margins, slot web and fillet of the applied links at their rebinds."""
    by = {r['id']: r for r in doc['links']}
    out = {}
    for lid in APPLIED:
        rec = by[lid]
        geo = rec['geometry']
        lg.k_outline_legality(g.ctx, [{'id': lid, 'placed': True, 'geometry': geo}], g.k_real, g.cut, g.supports,
                              lg.K_NOTCH_LINKS)
        fm = g.field_margins(rec, geo)
        web = g.slot_web(geo)
        fil = g.fillet(rec, geo)
        if min(fm.values()) < 0.3 - 1e-9 or web < 2.0 - 1e-9 or not fil['passed']:
            raise ValueError('%s: field margin %s, web %s, fillet %s (STOP)' % (lid, fm, web, fil))
        out[lid] = {'k_outline_legality': 'passed (links_gate.k_outline_legality: slot web 2.0 mm, K field margin '
                                          '0.30 mm, K tail on board material, support collars, cut-out)',
                    'field_margin_mm': fm, 'slot_web_mm': web, 'slot_fillet': fil}
    return out


def ratios():
    rows = {r['id']: r for r in json.loads(RATIOS.read_text())['links']}
    out = {}
    for lid in APPLIED:
        r = rows[lid]
        if r['ratio'] is None or r['ratio'] > RATIO_LIMIT:
            raise ValueError('%s: gate check 4 ratio %s over %s (STOP)' % (lid, r['ratio'], RATIO_LIMIT))
        out[lid] = {'ratio': r['ratio'], 'cable_length_mm': r['length_mm'], 'largest_pair': r.get('largest_pair'),
                    'source': 'design/stack/link-electrical/link-ratios.json (order and cable length unchanged by the '
                              'rebind)'}
    return out


def check_errors(doc, inp, pins):
    """links_gate.check with the new c6 pins in memory."""
    old = (c6.SOURCE_GEOMETRY_SHA256, c6.OUTPUT_LINKS_SHA256)
    c6.SOURCE_GEOMETRY_SHA256, c6.OUTPUT_LINKS_SHA256 = pins
    try:
        return lg.check(doc, inp)
    finally:
        c6.SOURCE_GEOMETRY_SHA256, c6.OUTPUT_LINKS_SHA256 = old


def k_slots(doc):
    """The K slot list from the rebound record: each placed link's slot rectangle as a corner_fillet item; the
    JL-K-JL-L05 slot is the notch onto the DS-256 cut-out edge (x 98). Keep-out exceptions are the definition
    writer's (scripts/checks/partition35.py), which knows the keep-outs."""
    items = []
    for r in doc['links']:
        if not r.get('placed') or r.get('gone'):
            continue
        x0, y0, x1, y1 = r['geometry']['slot']
        along_x = (x1 - x0) >= (y1 - y0)
        long_, narrow = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
        if abs(narrow - SLOT_WIDTH_MM) > 1e-6:
            raise ValueError('%s: slot width %s mm is not %s mm' % (r['id'], narrow, SLOT_WIDTH_MM))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        a = [r4(cx - long_ / 2), r4(cy)] if along_x else [r4(cx), r4(cy - long_ / 2)]
        b = [r4(cx + long_ / 2), r4(cy)] if along_x else [r4(cx), r4(cy + long_ / 2)]
        n = r['circuits']
        it = {'id': r['id'], 'kind': 'slot', 'start': a, 'end': b, 'width_mm': SLOT_WIDTH_MM,
              'cable_width_mm': r4((n - 1) * 0.5 + 1.0), 'rect': [r4(v) for v in (x0, y0, x1, y1)]}
        if r['id'] in lg.K_NOTCH_LINKS:
            if along_x or not (0 < x0 - CUTOUT_EDGE_X < SLOT_TERMS['min_web_mm']):
                raise ValueError('%s: not a notch onto the cut-out edge' % r['id'])
            it['kind'] = 'notch'
            it['open_side'] = '-x'
        items.append(it)
    return {'status': 'unvalidated draft; K slot list exported from the rebound gate record without a search (DS-389)',
            'written_by': 'scripts/stack/geometry/link_rebind_t3.py',
            'source': 'design/stack/geometry/links/link-gate.json', 'source_sha256': None,
            'terms': dict(SLOT_TERMS, width_mm=SLOT_WIDTH_MM, status='ASSUMED (DS-345, DS-347)'),
            'counts': {'slots': sum(i['kind'] == 'slot' for i in items), 'notches': sum(i['kind'] == 'notch' for i in items)},
            'items': items}


def write_pins(text, pins, cause):
    geo, out = pins
    g0 = re.search(r"^SOURCE_GEOMETRY_SHA256 = '([0-9a-f]{64})'$", text, re.M).group(1)
    o0 = re.search(r"^OUTPUT_LINKS_SHA256 = '([0-9a-f]{64})'$", text, re.M).group(1)
    if (g0, o0) == (geo, out):
        return text
    text = text.replace("SOURCE_GEOMETRY_SHA256 = '%s'" % g0,
                        "# %s\n# Previous geometry pin: %s\nSOURCE_GEOMETRY_SHA256 = '%s'" % (cause, g0, geo), 1)
    text = text.replace("OUTPUT_LINKS_SHA256 = '%s'" % o0,
                        "# Previous output pin: %s (%s)\nOUTPUT_LINKS_SHA256 = '%s'" % (o0, cause, out), 1)
    return text


def guard_others(old_by, new_by):
    """Every link outside APPLIED keeps its digest byte-equal; a change is a STOP (DS-389)."""
    if set(old_by) != set(new_by):
        raise ValueError('link set changes (STOP)')
    out = {k: link_digest(old_by[k]) == link_digest(new_by[k]) for k in old_by if k not in APPLIED}
    if not all(out.values()):
        raise ValueError('a digest changes outside the applied links: %s (STOP)' % sorted(k for k, v in out.items() if not v))
    return out


def build():
    g = build_gate()
    base = json.loads(GATE.read_text())
    gopts = json.loads(OPTIONS.read_text())
    rebinds = site_rebinds()
    old_by = {r['id']: r for r in base['links']}
    before_screens = {r['id']: screens_of(g, base['links'], r) for r in base['links']
                      if r.get('placed') and not r.get('gone')}
    doc = rebuild(g, base, rebinds)
    new_by = {r['id']: r for r in doc['links']}
    # the placed set the gate model reads now carries the rebound links
    g.out, g.by = doc['links'], new_by
    after_screens = {r['id']: screens_of(g, doc['links'], r) for r in doc['links'] if r.get('placed') and not r.get('gone')}
    others_screen_changes = {k: {'old': before_screens[k], 'new': after_screens[k]} for k in after_screens
                             if k not in APPLIED and before_screens[k] != after_screens[k]}
    if others_screen_changes:
        raise ValueError('screens of other links change: %s (STOP)' % sorted(others_screen_changes))
    contacts = {lid: resite.link_contacts(doc['links'], lid, new_by[lid]['geometry']) for lid in APPLIED}
    if any(contacts.values()):
        raise ValueError('a rebound link meets another link: %s (STOP, DS-390)' % {k: v for k, v in contacts.items() if v})
    findings = new_open_findings(g, gopts, doc)
    # the DS-371 block: the applied links' rows from their screens; every other row as recorded
    old_rows = base['all_screens_check']['rows']
    rows = []
    for r in doc['links']:
        if r['id'] in APPLIED:
            rows += [{'link': r['id'], 'screen': s, 'depth_mm': d} for s, d in after_screens[r['id']]]
        else:
            rows += [x for x in old_rows if x['link'] == r['id']]
    doc['all_screens_check'] = dict(base['all_screens_check'], rows=rows)
    # c6 pins from c6's own functions; c6's positions are not touched, so its output order is unchanged
    geometry_pin = c6.geometry_digest(doc)
    doc['c6'] = dict(base['c6'], geometry_sha256=geometry_pin)
    output_pin = c6.digest(doc['links'])
    new_gopts = copy.deepcopy(gopts)
    for b in new_gopts['position_rebinds']['value']:
        if b['link'] in APPLIED:
            b.update(rebinds[b['link']], cause=CAUSE[b['link']], ruling=RULING,
                     evidence='scripts/stack/studies/a11_site_plan/site-plan.json')
    new_gopts['position_rebinds']['open_findings'] = findings
    # verification
    pins = (geometry_pin, output_pin)
    errs_before = set(lg.check(base, g.inp))
    errs_after = set(check_errors(doc, dict(g.inp, gopts=new_gopts), pins))
    applied_errs = sorted(e for e in errs_after if e.split(':')[0] in APPLIED)
    other_new = sorted(e for e in errs_after - errs_before if e.split(':')[0] not in APPLIED)
    other_gone = sorted(e for e in errs_before - errs_after if e.split(':')[0] not in APPLIED)
    per_link = {}
    for lid in APPLIED:
        a, b = old_by[lid], new_by[lid]
        per_link[lid] = {
            'cause': CAUSE[lid], 'ruling': RULING,
            'old': {'slot_centre': a['slot_centre'], 'direction': a['direction'],
                    'front_extension_mm': a['geometry']['front_extension_mm'], 'K_extension_mm': a['geometry']['K_extension_mm'],
                    'slot': a['geometry']['slot'], 'gate_screens': a['position_rebind'].get('gate_screens')},
            'new': {'slot_centre': b['slot_centre'], 'direction': b['direction'],
                    'front_extension_mm': b['geometry']['front_extension_mm'], 'K_extension_mm': b['geometry']['K_extension_mm'],
                    'slot': b['geometry']['slot'], 'gate_screens': b['position_rebind']['gate_screens']},
            'link_geometry_digest': {'old': link_digest(a), 'new': link_digest(b)},
            'signals_and_contacts_unchanged': all(a[k] == b[k] for k in ('positions', 'signals', 'grounds', 'unused')),
            'all_links': {'contacts': contacts[lid], 'passed': not contacts[lid],
                          'rule': 'DS-390: no item meets another link\'s connector, field, tail or slot (resite.link_contacts)'},
            'slot_moved': a['geometry']['slot'] != b['geometry']['slot'],
            'displaced': b['displaced'],
            'cable_needed_mm': [a['cable_needed_mm'], b['cable_needed_mm']],
        }
    other_digests = guard_others(old_by, new_by)
    if c6.signal_digest(doc) != c6.signal_digest(base) or \
            [x['positions'] for x in doc['links']] != [x['positions'] for x in base['links']]:
        raise ValueError('signal or positions change (STOP)')
    if not all(per_link[l]['signals_and_contacts_unchanged'] for l in APPLIED):
        raise ValueError('signals or contacts change on a rebound link (STOP)')
    if applied_errs:
        raise ValueError('links_gate.check errors on the applied links: %s' % applied_errs)
    if other_new:
        raise ValueError('links_gate.check errors new on other links: %s' % other_new)
    removed = [f for f in gopts['position_rebinds']['open_findings'] if f['link'] in APPLIED]
    placed_others = sum(1 for k in other_digests if old_by[k].get('placed') and not old_by[k].get('gone'))
    record = {
        'record': 'Addendum 11 T3 item 2, second run: rebind of %s on the ruled gate record (DS-389 option (a), '
                  'DS-390); no search, generate() not run' % ', '.join(APPLIED),
        'first_run': {'record': str(T3_RECORD.relative_to(ROOT)),
                      'new_pins_are_this_run_old_pins': json.loads(T3_RECORD.read_text())['new_pins'] ==
                      {'geometry': c6.SOURCE_GEOMETRY_SHA256, 'output_links': c6.OUTPUT_LINKS_SHA256}},
        'feasibility': feasibility(),
        'applied': list(APPLIED), 'ruled': list(RULED),
        'not_yet_applied': {lid: 'DS-390: current position and rows kept until the T4 scratch JL feasibility check '
                                 'passes; second run of this tool' for lid in RULED if lid not in APPLIED},
        'status': 'unvalidated draft; nothing adopted; #318 HOLD',
        'tool': 'scripts/stack/geometry/link_rebind_t3.py',
        'digest_function': 'links_gate_c6.digest over the fields links_gate_c6.geometry_digest reads',
        'old_pins': {'geometry': c6.SOURCE_GEOMETRY_SHA256, 'output_links': c6.OUTPUT_LINKS_SHA256},
        'new_pins': {'geometry': geometry_pin, 'output_links': output_pin},
        'signal_and_positions_unchanged': {
            'signal_digest_equal': c6.signal_digest(doc) == c6.signal_digest(base),
            'positions_equal': [x['positions'] for x in doc['links']] == [x['positions'] for x in base['links']],
            'rule': 'links_gate_c6.signal_digest and every link\'s positions equal before and after the rebind; the '
                    'SOURCE_SIGNAL_SHA256 and SOURCE_POSITIONS_SHA256 pins are not rewritten'},
        'rebound_links': per_link,
        'other_links': {'compared': len(other_digests), 'placed': placed_others,
                        'digests_byte_equal': all(other_digests.values()), 'screens_unchanged': True,
                        'all_links_rule': 'DS-390: every other placed link\'s all_screens equal before and after; no '
                                          'rebound item meets another link\'s item'},
        'open_findings': {'removed': [{'link': f['link'], 'screen': f['screen'], 'depth_mm': f['depth_mm'],
                                       'cause': removed_cause(f, findings)} for f in removed],
                          'listed_for_the_applied': [{'link': f['link'], 'screen': f['screen'], 'depth_mm': f['depth_mm']}
                                                  for f in findings if f['link'] in APPLIED],
                          'total_rows': len(findings)},
        'k_outline': legality(g, doc),
        'gate_check_4': ratios(),
        'links_gate_check': {'errors_before': len(errs_before), 'errors_after': len(errs_after),
                             'on_the_applied_links': applied_errs, 'new_on_other_links': other_new,
                             'gone_on_other_links': other_gone,
                             'rule': 'links_gate.check on the rebound record with the new c6 pins; the other links keep '
                                     'their stale-record errors (DS-378 (1), FA7)'},
        'k_reseat': k_reseat(new_by),
    }
    slots = k_slots(doc)
    return doc, new_gopts, record, slots, pins


K_KEYS = ('K F (slot)', 'K B (slot)', 'K B (field)')


def removed_cause(f, findings):
    same = [x for x in findings if x['link'] == f['link'] and x['screen'] == f['screen']]
    if not same:
        return 'the rebind moves the link off the pad (DS-383, DS-390); the screen is not met at the new site'
    if same[0]['depth_mm'] == f['depth_mm']:
        return 'kept'
    return 'replaced by the row at the new site, depth %s mm (DS-390)' % same[0]['depth_mm']


def feasibility():
    """DS-390: the L07 rebind runs only after the scratch JL feasibility check passed."""
    if 'JL-K-JL-L07' not in APPLIED:
        return None
    f = json.loads(FEASIBILITY.read_text())
    if f['verdict'] != 'PASS':
        raise ValueError('the T4 scratch JL feasibility check did not pass (STOP)')
    return {'record': str(FEASIBILITY.relative_to(ROOT)),
            'sha256': __import__('hashlib').sha256(FEASIBILITY.read_bytes()).hexdigest(), 'verdict': f['verdict'],
            'seven_seated': sorted(f['seven']), 'moved_parts': f['moved_parts'],
            'scratch_gate': {k: f['drc']['scratch_board'][k] for k in ('errors', 'schematic_parity')}}


def k_reseat(new_by):
    """K parts displaced by the rebound links (slot and K field), for the T5 re-seat under K1 (DS-385, DS-390)."""
    plan = json.loads(SITE_PLAN.read_text())
    l07 = next(r for r in plan['links'] if r['item'] == 'JL-K-JL-L07')
    alt = l07['site_comparison']['sites']['alternative']
    by_link = {lid: sorted({x for k in K_KEYS for x in new_by[lid]['displaced'][k]}) for lid in APPLIED}
    return {'rule': 'K1 (DS-385): target 0, at most 3 named unseated K parts; seated in T5 (5d K re-seat)',
            'by_link': by_link, 'all': sorted({x for v in by_link.values() for x in v}),
            'no_ds339_position_in_T1': sorted(r for b, r in alt['no_position'] if b == 'K'),
            'ruling': 'DS-390: C2125 goes to T5 under K1'}


def texts(doc, gopts, record, slots, pins):
    slots = dict(slots, source_sha256=__import__('hashlib').sha256(lg.render(doc).encode()).hexdigest())
    find = json.loads(FINDINGS.read_text())
    by_old = {r['id']: r for r in find['links']}
    rows, compromises = [], []
    for f in gopts['position_rebinds']['open_findings']:
        kind = 'tail' if f['screen'].startswith('first') else 'field'
        if f['link'] in APPLIED and f.get('status') == L07_ROW_STATUS:
            rid = 'LINK-%s-%s-%s' % (f['link'], kind, f['pad'])
            old = by_old.get(rid) or {r['id']: r for r in find.get('links_recorded_compromises', [])}.get(rid, {})
            row = dict({'id': rid, 'kind': 'recorded compromise', 'decision': f['ruling'], 'link': f['link'],
                        'screen': f['screen'], 'panel_part': f['pad'], 'depth_mm': f['depth_mm'], 'status': f['status'],
                        'source': 'design/stack/geometry/links/link-gate-options.json position_rebinds.open_findings'},
                       **L07_COMPROMISE)
            if old.get('replaces'):
                row['replaces'] = old['replaces']
            compromises.append(row)
            continue
        rid = 'LINK-%s-%s-%s' % (f['link'], kind, f['pad'])
        old = by_old.get(rid)
        row = {'id': rid, 'kind': 'link open finding', 'decision': f['ruling'] if f['link'] in APPLIED else old['decision'],
               'link': f['link'], 'screen': f['screen'], 'panel_part': f['pad'], 'depth_mm': f['depth_mm'],
               'source': 'design/stack/geometry/links/link-gate-options.json position_rebinds.open_findings',
               'closes': 'T4 oracle pad-copper measurement against J408 and J409, a gap of 0 or more (DS-383, DS-390)'
               if f['link'] in APPLIED
               else old['closes']}
        if f['link'] in APPLIED and old and old['link'] == f['link'] and old['depth_mm'] != f['depth_mm']:
            # same screen at the rebound site with a new depth: the row stays open (R4) and names the depth it replaces
            row['replaces'] = {'depth_mm': old['depth_mm'], 'decision': old['decision'],
                               'cause': 'rebind to the ruled site (DS-390); the row is not closed (Addendum 11 R4)'}
        elif old and old.get('replaces') and old['depth_mm'] == f['depth_mm']:
            row['replaces'] = old['replaces']
        rows.append(row)
    new_ids = {r['id'] for r in rows}
    closed = list(find.get('links_closed', []))
    new_ids |= {r['id'] for r in compromises}
    for rid, old in by_old.items():
        if old['link'] in APPLIED and rid not in new_ids:
            closed.append({'id': rid, 'link': old['link'], 'screen': old['screen'], 'old_depth_mm': old['depth_mm'],
                           'measured': 'screen not met at the rebound site (links_gate.all_screens: 0)',
                           'closed_by': 'DS-389/DS-390 rebind, second run (scripts/stack/geometry/link_rebind_t3.py; '
                                        '%s)' % RECORD.relative_to(ROOT)})
    find = dict(find, links=rows, links_closed=closed, links_recorded_compromises=compromises,
                links_recorded_compromises_rule='DS-392 (3): listed by the link gate at exactly their depth; not open '
                'FA findings; carried into the E20 package with a first-article item; a depth change is a STOP')
    c6_text = write_pins(C6_FILE.read_text(), pins,
                         'Addendum 11 rebind (DS-389, DS-390), second run: %s at their site-plan sites; signal, positions '
                         'and the other links unchanged; pins copied from %s (link_rebind_t3.py).'
                         % (', '.join(APPLIED), RECORD.relative_to(ROOT)))
    dump = lambda d: json.dumps(d, indent=1, ensure_ascii=False) + '\n'  # noqa: E731
    return {GATE: lg.render(doc), OPTIONS: dump(gopts), RECORD: dump(record), K_SLOTS: dump(slots), FINDINGS: dump(find),
            C6_FILE: c6_text}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    if args.check:
        # second run: a rebind from the rebound record reproduces every file byte for byte
        rec = json.loads(RECORD.read_text())
        doc, gopts, record, slots, pins = build_from_rebound()
        out = texts(doc, gopts, dict(rec), slots, pins)
        stale = [str(p.relative_to(ROOT)) for p, t in out.items() if p != RECORD and p.read_text() != t]
        print('link rebind current' if not stale else 'link rebind STALE: ' + ', '.join(stale))
        return 1 if stale else 0
    doc, gopts, record, slots, pins = build()
    out = texts(doc, gopts, record, slots, pins)
    for p, t in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    print(json.dumps({k: record[k] for k in ('new_pins', 'other_links', 'open_findings', 'links_gate_check')}, indent=1))
    return 0


def build_from_rebound():
    """The fixed point: rebuild the applied links from the rebound record and options; every output must be unchanged."""
    g = build_gate()
    doc0 = json.loads(GATE.read_text())
    gopts = json.loads(OPTIONS.read_text())
    rebinds = site_rebinds()
    doc = rebuild(g, doc0, rebinds)
    g.out, g.by = doc['links'], {r['id']: r for r in doc['links']}
    doc['all_screens_check'] = doc0['all_screens_check']
    doc['c6'] = dict(doc0['c6'], geometry_sha256=c6.geometry_digest(doc))
    pins = (c6.geometry_digest(doc), c6.digest(doc['links']))
    gopts2 = copy.deepcopy(gopts)
    gopts2['position_rebinds']['open_findings'] = new_open_findings(g, gopts, doc)
    slots = k_slots(doc)
    return doc, gopts2, None, slots, pins


if __name__ == '__main__':
    sys.exit(main())
