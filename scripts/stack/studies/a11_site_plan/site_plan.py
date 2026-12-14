#!/usr/bin/env python3
"""Addendum 11 task T1 (DS-381): the site plan, one record with a row per item.

    .circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py           # write
    .circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py --check   # compare
    .circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py --correct # DS-390, once

Rows: the re-sites of JL-K-JL-L03, L07, L08 and P-K-P-L06.01.01 under rule R5 (resite.py); the power posts of
TAB-POWER and ST-04 items 4 and 6, with the P main-return and spreading figures (fixings_plan.py); the four sleeves on
the cut K against ST-03 and ST-08 (fixings_plan.py); the front-field and latch-band case counts of list_physical; the
FH12 actuator-access source search. T1 changes no tracked board, definition or partition input: every board and
record is read from the tree, and only this study's record is written. The interpreter needs numpy and scipy
(scripts/pcbgen/numerical-requirements.txt). Courtyard level; unvalidated drafts; nothing adopted; #318 HOLD.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import resite  # noqa: E402
import fixings_plan as fp  # noqa: E402
import l07_compare as lc  # noqa: E402

OUT = HERE / 'site-plan.json'
REL_OUT = 'scripts/stack/studies/a11_site_plan/site-plan.json'
LOCK = 'design/grid/placements.lock.json'
LOCK_PREFIX = '297300b0'
FINDINGS = 'design/partition/fa-open-findings.json'
FH12_BUNDLE = '.claude/skills/component-hirose-fh12-0-5sh'
DEV_RESOURCES = Path('/home/user/circuit-dev-resources')
INPUTS = [LOCK, FINDINGS, 'design/stack/geometry/links/link-gate.json', 'design/stack/geometry/links/link-gate-options.json',
          'design/stack/geometry/links/link-options.json', 'design/stack/geometry/stack-candidate.json',
          'design/stack/fixings/fixing-sites.json', 'design/stack/fixings/ruled-list.json',
          'design/stack/power-posts/joint-design.json', 'design/stack/mechanics/stackups.json',
          'design/stack/mechanics/k-compliance-map.json', 'design/partition/partition.json',
          'design/partition/partition-input.json', 'design/stack/link-electrical/link-ratios.json',
          'design/stack/link-electrical/fa-contact-bounds.json', 'design/stack/geometry/parameters.json']
PROGRAM = ['scripts/stack/studies/a11_site_plan/site_plan.py', 'scripts/stack/studies/a11_site_plan/resite.py',
           'scripts/stack/studies/a11_site_plan/fixings_plan.py', 'scripts/stack/studies/a11_site_plan/l07_compare.py', 'scripts/stack/geometry/links_gate.py',
           'scripts/stack/geometry/links.py', 'scripts/stack/geometry/stackgeom.py', 'scripts/stack/fixings/fixings.py',
           'scripts/stack/mechanics/stack_mechanics_a6.py', 'scripts/stack/mechanics/stack_mechanics_a5.py',
           'scripts/stack/power_posts/power_posts.py']
HINTS = {  # the brief's starting points (DS-369 to DS-371, Addendum 11 T1), screened for the record only
    'JL-K-JL-L03': [('translation', (-0.8, 0.0), 0)],
    'JL-K-JL-L07': [('translation', (-12.7, 0.0), 0), ('translation', (16.1, 0.0), 0), ('quarter turn', (0.0, 0.0), 1),
                    ('quarter turn', (0.0, 0.0), 3)],
    'JL-K-JL-L08': [('translation', (-4.3, 0.0), 0)],
    'P-K-P-L06.01.01': [('front extension', (1.4, 0.0), 0)],
}


PENDING_T4 = {  # DS-383 (1): with no R5 site within 30 mm, the T1 best site is the plan site, closed by T4's oracle
    'JL-K-JL-L07': {'status': 'pending T4 oracle pad-copper measurement vs J408/J409 (DS-383)',
                    'plan_site': {'family': 'translation', 'offset_mm': [2.8, 8.4], 'slot_centre': [66.62, 131.61], 'direction': '+x',
                                  'distance_mm': 19.0485, 'remaining_conflict_mm': 0.085,
                                  'note': 'bounding-rectangle overlap of the first 4.0 mm of the front tail with J408 and '
                                          'J409; T4 measures it against their real pad copper, a gap of 0 or more closes '
                                          'the row; no tail trim or reshape'}}}


def plan_site_check(gate, lid, ps):
    """The plan site rebuilt from its offset and re-screened, so the record shows its remaining conflict."""
    rec = gate.by[lid]
    g0 = rec['geometry']
    d = {v: k for k, v in resite.links.DIR_NAMES.items()}[ps['direction']]
    slot = tuple(ps['slot_centre'])
    geo = gate.geometry(rec, slot, d, g0['front_extension_mm'], g0['K_extension_mm'])
    ok, det = gate.gate_screens(rec, geo)
    c = gate.conflict(rec, geo)
    cand = (ps['distance_mm'], 0, 0, tuple(ps['offset_mm']), slot, d, g0['front_extension_mm'], g0['K_extension_mm'])
    row = gate.site_row(rec, cand, {}, geo)
    keep = ('field_margin_mm', 'slot_web_mm', 'slot_fillet', 'copper_to_slot_edge', 'gate_check_4_ratio',
            'lock_rows_moved', 'displaced_free_positions', 'distance_mm')
    return {'slot_centre': [resite.r4(slot[0]), resite.r4(slot[1])], 'direction': ps['direction'], 'gate_screens_pass': ok,
            'remaining_conflict_mm': None if c is None else c[0], 'remaining_screens': None if c is None else c[1],
            'other_R5_checks': {k: row['checks'][k] for k in keep},
            'other_R5_checks_passed': all(row['checks'][k]['passed'] for k in keep),
            'parts_displaced': row['parts_displaced']}


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def strip_geo(row):
    return {k: v for k, v in row.items() if k != 'geometry'}


def hint_rows(gate, lid):
    rec = gate.by[lid]
    g0 = rec['geometry']
    d0 = {v: k for k, v in resite.links.DIR_NAMES.items()}[rec['direction']]
    F0, K0 = resite.centre(g0['front_connector']), resite.centre(g0['K_connector'])
    mx, my = (F0[0] + K0[0]) / 2, (F0[1] + K0[1]) / 2
    out = []
    for what, off, turn in HINTS[lid]:
        s0 = rec['slot_centre']
        d = resite.DIRS[(resite.DIRS.index(d0) + turn) % 4]
        rot = [(1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0)][turn]
        x, y = s0[0] - mx, s0[1] - my
        slot = (mx + rot[0] * x + rot[1] * y + off[0] * (what != 'front extension'),
                my + rot[2] * x + rot[3] * y + off[1] * (what != 'front extension'))
        ef = g0['front_extension_mm'] + (off[0] if what == 'front extension' else 0.0)
        geo = gate.geometry(rec, slot, d, ef, g0['K_extension_mm'])
        ok, det = gate.gate_screens(rec, geo)
        conflict = gate.conflict(rec, geo)
        out.append({'start_point': what, 'offset_mm': list(off), 'direction': resite.links.DIR_NAMES[d],
                    'slot_centre': [resite.r4(slot[0]), resite.r4(slot[1])], 'front_extension_mm': resite.r4(ef),
                    'gate_screens_pass': ok, 'first_failure': None if ok else det,
                    'screens_with_depth_mm': None if conflict is None else conflict[1]})
    return out


def link_rows(gate):
    rows, chosen = [], {}
    for lid in resite.LINKS:
        cur = gate.current(lid)
        res = gate.resite(lid)
        row = {'item': lid, 'kind': 'link re-site', 'rule': 'R5 (R6 when no site passes)',
               'findings_closed_if_applied': [f['id'] for f in json.loads((ROOT / FINDINGS).read_text())['links'] if f['link'] == lid],
               'current': cur, 'status': res['status'], 'candidates_screened': res['candidates_screened'],
               'search_space': res['search_space'], 'start_points': hint_rows(gate, lid)}
        if res['status'] == 'R5 site':
            s = res['site']
            row['new'] = {k: s[k] for k in ('family', 'offset_mm', 'slot_centre', 'direction', 'front_extension_mm',
                                            'K_extension_mm', 'front_connector_centre', 'K_connector_centre',
                                            'front_move_mm', 'K_move_mm', 'geometry')}
            row['distance_mm'] = s['checks']['distance_mm']['value']
            row['checks'] = s['checks']
            row['displaced'] = s['displaced']
            row['parts_displaced'] = s['parts_displaced']
            row['newly_displaced'] = s['newly_displaced']
            row['rejections_before'] = res['rejections_before']
            chosen[lid] = s['geometry']
        else:
            limit = res['search_space']['limit_mm']
            row['rejections'] = res['rejections']
            row['best'] = res.get('best')
            row['returns'] = ('R6: no site within %.0f mm passes R5; best site %s with a remaining conflict of %s mm'
                              % (limit, json.dumps(strip_geo(res['best'])) if res.get('best') else 'none',
                                 res['best']['remaining_conflict_mm'] if res.get('best') else 'n/a'))
            if lid in PENDING_T4:
                row['status'] = PENDING_T4[lid]['status']
                row['plan_site'] = PENDING_T4[lid]['plan_site']
                row['plan_site_check'] = plan_site_check(gate, lid, PENDING_T4[lid]['plan_site'])
        rows.append(row)
    return rows, chosen


def joint_check(gate, chosen):
    """Every chosen site re-screened with the other chosen sites in place, and its displaced parts' free positions."""
    for lid, geo in chosen.items():
        gate.apply(lid, geo)
    out = []
    for lid, geo in chosen.items():
        rec = gate.by[lid]
        ok, det = gate.gate_screens(rec, geo)
        free = gate.free_positions(rec, geo, gate.displaced(rec, geo))
        out.append({'link': lid, 'gate_screens_pass': ok, 'detail': det,
                    'parts_without_free_position': [p['ref'] for p in free if p['free_shift_mm'] is None],
                    'lock_rows_displaced': [p['ref'] for p in free if p['lock_row']],
                    'passed': ok and not any(p['free_shift_mm'] is None or p['lock_row'] for p in free)})
    return out


def case_counts():
    lp = json.loads((ROOT / FINDINGS).read_text())['list_physical']
    kinds = {'front connector field': 'front_field', 'K latch band': 'latch_band', 'slot': 'slot'}
    per_link, per_board, total = {}, {}, {}
    for r in lp['rows']:
        for c in r['cases']:
            k = kinds.get(c['meets'], c['meets'])
            per_link.setdefault(r['link'], {}).setdefault(k, 0)
            per_link[r['link']][k] += 1
            per_board.setdefault(c['board'], {}).setdefault(k, 0)
            per_board[c['board']][k] += 1
            total[k] = total.get(k, 0) + 1
    return {'source': FINDINGS + ' list_physical (DS-378, DS-380)', 'rule': 'input to T4 (front fields on JL, JR, P) and '
            'T5 (K latch bands and slots); a case on a lock row is a STOP', 'totals': dict(sorted(total.items())),
            'per_board': {b: dict(sorted(v.items())) for b, v in sorted(per_board.items())},
            'per_link': {lid: dict(sorted(v.items())) for lid, v in sorted(per_link.items())},
            'front_field_and_latch_band_links': sorted(l for l, v in per_link.items() if 'front_field' in v or 'latch_band' in v)}


def finger_access():
    """R9: an actuator access drawing in the FH12 owner bundle or in circuit-dev-resources, else UNSOURCED."""
    facts = json.loads((ROOT / FH12_BUNDLE / 'facts.json').read_text())
    rows = [f for f in facts['facts'] if f['fact_id'].endswith(('-latch-clearance', '-open-actuator-height', '-actuator-side'))]
    searched = [{'path': FH12_BUNDLE + '/facts.json', 'sha256': sha(FH12_BUNDLE + '/facts.json'),
                 'found': sorted({'%s: %s (%s)' % (f['fact_id'].split('-')[2], f['value'], f['verdict']) for f in rows})}]
    dev = []
    cat = DEV_RESOURCES / 'hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf'
    if cat.exists():
        dev.append({'path': 'circuit-dev-resources/hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf',
                    'sha256': hashlib.sha256(cat.read_bytes()).hexdigest(),
                    'found': 'p. 17 operating instructions: lift the actuator with thumb or index finger; no dimensioned '
                             'access envelope, open-actuator height or clearance (the bundle cites the same file, '
                             'sha256 9f056f58...)'})
    web = DEV_RESOURCES / 'hirose/fh12/fh12-series-web-page-capture-2026-11-14.html'
    if web.exists():
        dev.append({'path': 'circuit-dev-resources/hirose/fh12/fh12-series-web-page-capture-2026-11-14.html',
                    'sha256': hashlib.sha256(web.read_bytes()).hexdigest(), 'found': 'series page; no figure'})
    return {'item': 'FH12 actuator finger access (DS-378 (2), FA follow-up FH12-FINGER-ACCESS)',
            'searched': searched + dev,
            'drawing_found': False, 'status': 'UNSOURCED', 'check': 'NOT RUN',
            'release_gate': 'R9: a dimensioned actuator access drawing or a bench check of finger access at every K, '
                            'front and adapter FH12 before release; T5 keeps the ASSUMED 2.0 mm actuator-side strip'}


K1_MAX_UNSEATED = 3                # DS-385: T5 K1 rule, target 0, at most 3 named unseated K parts


def l07_choice(gate, scr, rows):
    """DS-385: the plan site and the 20.48 mm site compared by displaced parts with no DS-339 block-rule position;
    the chosen site carries the DS-383 T4 pad-measurement status; its displaced K parts form the T5 re-seat list."""
    lid = 'JL-K-JL-L07'
    row = next(r for r in rows if r['item'] == lid)
    if row['status'] == 'R5 site':
        return
    plan = PENDING_T4[lid]['plan_site']
    alt = {k: row['best'][k] for k in ('family', 'offset_mm', 'slot_centre', 'direction', 'distance_mm',
                                       'remaining_conflict_mm')}
    comp = lc.compare(gate, scr, lid, {'plan': plan, 'alternative': alt})
    site = plan if comp['chosen'] == 'plan' else alt
    check = row['plan_site_check'] if comp['chosen'] == 'plan' else plan_site_check(gate, lid, site)
    row['site_comparison'] = comp
    row['chosen_site'] = dict(site, which=comp['chosen'], status=PENDING_T4[lid]['status'],
                              t4_rule='T4 oracle measures the first 4.0 mm of the front tail against the real pad copper '
                                      'of J408 and J409; a gap of 0 or more closes the row; an overlap is one open-finding '
                                      'row with the measured value in the E20 package (DS-383); no tail trim or reshape')
    row['chosen_site_check'] = check
    ds60 = {(p['board'], p['ref']): p for p in check['parts_displaced']}
    blk = {(r['board'], r['ref']): r for r in comp['sites'][comp['chosen']]['rows']}
    reseat = []
    for (b, ref), r in sorted(blk.items()):
        if b != 'K':
            continue
        pos = r.get('position')
        reseat.append({'ref': ref, 'ds60_free_shift_mm': ds60.get((b, ref), {}).get('free_shift_mm'),
                       'ds339_position': None if pos is None else pos.get('offset_mm'),
                       'ds339_face': None if pos is None else pos.get('face'),
                       'ds339_region': None if pos is None else pos.get('region'),
                       'moved_with': r.get('moved_with'),
                       'seated_in_T1': r.get('moved_with') is not None or (pos is not None and pos['offset_mm'] is not None)})
    unseated = [x['ref'] for x in reseat if not x['seated_in_T1']]
    row['T5_reseat'] = {'rule': 'K1: target 0, at most %d named unseated K parts (DS-385)' % K1_MAX_UNSEATED,
                        'parts': reseat, 'unseated_under_DS339': unseated,
                        'within_K1': len(unseated) <= K1_MAX_UNSEATED}
    row['T4_front_parts'] = [{'board': b, 'ref': ref, 'ds339_position': (r.get('position') or {}).get('offset_mm'),
                              'moved_with': r.get('moved_with')}
                             for (b, ref), r in sorted(blk.items()) if b != 'K']


DS390_PENDING = 'pad measurement pending (T4, oracle, real pad copper)'


def ds390_correction(gate, doc):
    """DS-390: the record corrected. The all-links disqualifier (resite.Gate.all_links) runs on every chosen site; the
    L07 plan site fails it (its JL front connector meets that of JL-P-K-JL-L01), so L07 takes the 20.48 mm site
    subject to the T4 scratch JL feasibility check. The DS-385 comparison stays as recorded, as history."""
    by = {r['item']: r for r in doc['links']}
    for lid, r in by.items():
        if r['status'] == 'R5 site':
            d = {v: k for k, v in resite.links.DIR_NAMES.items()}[r['new']['direction']]
            geo = gate.geometry(gate.by[lid], r['new']['slot_centre'], d, r['new']['front_extension_mm'],
                                r['new']['K_extension_mm'])
            r['ds390_all_links'] = gate.all_links(gate.by[lid], geo)
    lid = 'JL-K-JL-L07'
    r = by[lid]
    if r['status'] == 'R5 site':
        return
    rec = gate.by[lid]
    g0 = rec['geometry']
    names = {v: k for k, v in resite.links.DIR_NAMES.items()}
    plan, alt = r['plan_site'], r['best']
    pg = gate.geometry(rec, plan['slot_centre'], names[plan['direction']], g0['front_extension_mm'], g0['K_extension_mm'])
    ag = gate.geometry(rec, alt['slot_centre'], names[alt['direction']], alt['front_extension_mm'], alt['K_extension_mm'])
    p_chk, a_chk = gate.all_links(rec, pg), gate.all_links(rec, ag)
    depth = max((dd for v in p_chk['other_links_screens_changed'].values() for _, dd in v['after'] if dd is not None),
                default=None)
    if p_chk['passed'] or not a_chk['passed']:
        raise SystemExit('STOP: the DS-390 all-links check does not reproduce the ruling (plan %s, 20.48 mm %s)'
                         % (p_chk['passed'], a_chk['passed']))
    rows = [{'screen': s, 'pad': s.split('panel hardware ')[-1], 'depth_mm': dd, 'status': DS390_PENDING}
            for s, dd in alt['remaining_screens']]
    r['ds390'] = {
        'ruling': 'DS-390',
        'plan_site': {'slot_centre': plan['slot_centre'], 'direction': plan['direction'], 'disqualified': True,
                      'cause': 'its JL front connector %s meets that of JL-P-K-JL-L01 %s; JL-P-K-JL-L01 gains the '
                               'screen "front field on front field of JL-K-JL-L07" at %s mm; T1 screened only the '
                               'own rows of L07' % (pg['front_connector'],
                                                    gate.by['JL-P-K-JL-L01']['geometry']['front_connector'], depth),
                      'all_links': p_chk},
        'ruled_site': {k: alt[k] for k in ('family', 'offset_mm', 'slot_centre', 'direction', 'front_extension_mm',
                                           'K_extension_mm', 'distance_mm', 'remaining_conflict_mm')},
        'ruled_site_all_links': a_chk,
        'ruled_site_open_findings': rows,
        'ruled_site_status': 'subject to the scratch JL feasibility check, first step of T4 (DS-390): U109, U3201, '
                             'U3202, C118, C3204, C3206 and C3207 re-seated under DS-339; L07 keeps its current '
                             'position and rows until it passes; on a fail one re-site study within 30 mm returns its '
                             'best site under R6',
        'K_part_to_T5': 'C2125 under K1, with the K list recomputed for the ruled site',
        'superseded': 'chosen_site, chosen_site_check, T5_reseat and T4_front_parts describe the disqualified plan '
                      'site and are kept as history; the DS-385 comparison rule is corrected by the all-links '
                      'disqualifier, applied before any count',
    }
    doc['corrections'] = [{'ruling': 'DS-390', 'date': '2026-12-12',
                           'what': 'L07 plan site disqualified by the all-links check (JL-P-K-JL-L01 conflict); L07 '
                                   'takes the 20.48 mm site subject to the T4 feasibility check; R5 gains the '
                                   'all-links check (resite.Gate.all_links, resite.link_contacts)',
                           'computed_on': {'link-gate.json': sha('design/stack/geometry/links/link-gate.json')}}]
    doc['gate_S']['ds390'] = 'the L07 deferrals now refer to the ruled 20.48 mm site (links JL-K-JL-L07 ds390)'


def tightest_margin(rows):
    out = []
    for r in rows:
        if r['status'] == 'R5 site':
            fm = r['checks']['field_margin_mm']['value']
        elif r.get('chosen_site_check'):
            fm = r['chosen_site_check']['other_R5_checks']['field_margin_mm']['value']
        else:
            continue
        for field, v in fm.items():
            out.append((v, r['item'], field))
    v, item, field = min(out)
    return {'item': item, 'field': field, 'margin_mm': v, 'rule_mm': resite.FIELD_MARGIN_MM,
            'spare_mm': round(v - resite.FIELD_MARGIN_MM, 4)}


def gate_s(link_rows_, posts, sleeves, joint):
    lock_rows = []
    for r in link_rows_:
        lock_rows += [p['ref'] for p in r.get('parts_displaced', []) if p['lock_row']]
        lock_rows += [p['ref'] for p in (r.get('chosen_site_check') or {}).get('parts_displaced', []) if p['lock_row']]
    for r in posts:
        for c in r['checks'].values():
            if isinstance(c, dict):
                lock_rows += c.get('lock_rows_displaced', [])
    for s in sleeves['sets']:
        for x in s['sleeves']:
            lock_rows += x['lock_rows_displaced']
    rows_ok = all(r['status'] in ('R5 site', 'R6 return') or (r['item'] in PENDING_T4 and r.get('chosen_site'))
                  for r in link_rows_)
    posts_ok = all(all(c.get('passed', True) if isinstance(c, dict) else not c for c in r['checks'].values() if c is not None)
                   for r in posts)
    deferrals = []
    for r in link_rows_:
        if r['item'] in PENDING_T4 and r.get('chosen_site'):
            deferrals.append({'item': r['item'], 'deferred_to': 'T4',
                              'what': 'oracle pad-copper measurement of the front tail vs J408/J409 (DS-383) at the '
                                      'chosen site, slot %s' % r['chosen_site']['slot_centre']})
            deferrals.append({'item': r['item'], 'deferred_to': 'T5',
                              'what': 'displaced K parts re-seated under K1 (DS-385): %s' %
                                      ', '.join(x['ref'] for x in r['T5_reseat']['parts']),
                              'unseated_under_DS339': r['T5_reseat']['unseated_under_DS339'],
                              'within_K1': r['T5_reseat']['within_K1']})
    k1_ok = all(d.get('within_K1', True) for d in deferrals)
    passed = rows_ok and posts_ok and not lock_rows and all(j['passed'] for j in joint) and sleeves['accepted'] is not None \
        and k1_ok
    return {'rule': 'every row has a passing site or a DS-383/DS-385 chosen site with named deferrals; no lock row among '
                    'displaced parts; K1 within its limit',
            'link_rows': {r['item']: r['status'] for r in link_rows_},
            'joint_check_passed': all(j['passed'] for j in joint),
            'post_rows_passed': posts_ok, 'sleeve_set': sleeves['accepted'] or 'returns for a ruling',
            'lock_rows_displaced': sorted(set(lock_rows)),
            'deferrals': deferrals,
            'status': ('passes with two named deferrals' if len(deferrals) == 2 else
                       'passes with %d named deferrals' % len(deferrals)) if passed else 'fails',
            'passed': passed}


def build():
    lock = sha(LOCK)
    if not lock.startswith(LOCK_PREFIX):
        raise SystemExit('STOP: the placement lock differs (%s)' % lock)
    gate = resite.Gate(ROOT)
    scr = fp.Screens(ROOT)
    links_, chosen = link_rows(gate)
    l07_choice(gate, scr, links_)
    joint = joint_check(gate, chosen)
    posts, site = fp.posts_plan(scr, gate)
    figures = fp.return_figures(site)
    sleeves = fp.sleeves_plan(scr, site, gate, fp.mechanics())
    doc = {
        'task': 'Addendum 11 T1: site plan (DS-381), with the T1 supplement of DS-383 and the L07 comparison of DS-385',
        'status': 'desk study; courtyard level; paper figures on ASSUMED models; unvalidated drafts; nothing adopted; '
                  'no tracked board, definition or partition input changed; #318 HOLD',
        'provenance': {'generator': 'scripts/stack/studies/a11_site_plan/site_plan.py',
                       'inputs_sha256': {p: sha(p) for p in INPUTS},
                       'boards_sha256': {k: sha(v) for k, v in sorted(resite.sg.BOARD_FILES.items()) if k in ('K', 'JL', 'JR', 'P', 'EL')},
                       'program_sha256': {p: sha(p) for p in PROGRAM}},
        'lock': {'path': LOCK, 'sha256': lock, 'byte_equal': lock.startswith(LOCK_PREFIX)},
        'rules': {'R5': {'panel_hardware_screens': 0, 'field_margin_mm': resite.FIELD_MARGIN_MM, 'slot_web_mm': resite.SLOT_WEB_MM,
                         'slot_fillet_r_mm': resite.FILLET_R_MM, 'fillet_status': 'ASSUMED',
                         'copper_to_edge_mm': resite.COPPER_TO_EDGE_MM, 'gate_check_4_limit': resite.RATIO_LIMIT,
                         'distance_limit_mm': resite.LIMIT_MM, 'distance_limit_by_link_mm': resite.LIMIT_BY_LINK,
                         'distance_status': 'ASSUMED (20 mm DS-381; 30 mm for L07 DS-383 (1))',
                         'obstacle_model': 'links.Model / stackgeom.Obstacles: own-face courtyards +0.35 mm, holes and '
                                           'opposite-face through-hole pads +0.3 mm, panel hardware forbidden'},
                  'R6': 'an item with no passing site returns alone with its best site and remaining conflict in mm',
                  'R9': 'an unsourced component fact makes its check NOT RUN with a release gate'},
        'links': links_,
        'links_joint_check': joint,
        'posts': posts,
        'post_return_figures': figures,
        'sleeves': sleeves,
        'list_physical_cases': case_counts(),
        'finger_access': finger_access(),
    }
    doc['tightest_margin'] = tightest_margin(links_)
    doc['gate_S'] = gate_s(links_, posts, sleeves, joint)
    ds390_correction(gate, doc)
    return doc


def render(doc):
    return json.dumps(doc, indent=1, sort_keys=False) + '\n'


def correct():
    """Apply the DS-390 correction to the recorded T1 snapshot without the half-hour search; it runs once, on the
    link-gate record the snapshot was screened on (a later gate record would not reproduce T1)."""
    doc = json.loads(OUT.read_text())
    if doc.get('corrections'):
        print('site-plan.json already carries the DS-390 correction')
        return 0
    if sha('design/stack/geometry/links/link-gate.json') != doc['provenance']['inputs_sha256'][
            'design/stack/geometry/links/link-gate.json']:
        raise SystemExit('STOP: link-gate.json is not the record T1 screened on')
    ds390_correction(resite.Gate(ROOT), doc)
    OUT.write_text(render(doc))
    print('site-plan.json corrected (DS-390)')
    return 0


def main(argv):
    if '--correct' in argv:
        return correct()
    doc = render(build())
    if '--check' in argv:
        if not OUT.exists() or OUT.read_text() != doc:
            print('site-plan.json differs from a fresh generation')
            return 1
        print('site-plan.json is current')
        return 0
    OUT.write_text(doc)
    d = json.loads(doc)
    for r in d['links']:
        print(r['item'], r['status'], r.get('distance_mm'), r.get('returns', ''))
    print('posts', [(r['id'], r['new']) for r in d['posts']])
    print('sleeves', d['sleeves']['accepted'])
    print('gate S', d['gate_S']['passed'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
