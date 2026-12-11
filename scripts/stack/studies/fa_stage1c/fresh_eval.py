#!/usr/bin/env python3
"""DS-377 (2): the link generators on the synced boards, in check mode, against their ruled records.

    python3 scripts/stack/studies/fa_stage1c/fresh_eval.py OUT.json

Nothing tracked is written; the ruled records keep their stale mark (records/fa7-consumers.json). Per generator:

- generate.py (stack-candidate.json): the fresh candidate and the top-level candidate keys that differ.
- links_gate.py (link-gate.json): two fresh runs, with every LegalPlace failure and every position-rebind screen
  that is not a listed open finding recorded instead of raised. Run "as
  found" counts the links' own FH12 parts on the synced boards as obstacles (the tool before the DS-377 fix); run
  "fixed" ignores them (stackgeom.link_part_refs). A failure of the as-found run that the fix removes is classed
  "own FH12 part" when every FH12 part under the link's ruled geometry belongs to the link itself, else "other
  link's FH12 part"; a failure left in the fixed run is a "listed open finding" when its link carries one of the
  rows of design/partition/fa-open-findings.json (its panel part named in the failure), a "new conflict" (a STOP)
  when check mode (below) re-screens the link or the link it names with an error, and otherwise a "regeneration
  divergence": the re-run search moved a link on the re-placed boards, while the ruled placement passes check mode.
  Check mode is links_gate.check on the ruled link-gate.json against the synced boards (link parts ignored): it
  re-screens every placed link against every other and against panel hardware, holes and outline, and recomputes the
  board-derived lists (displaced parts, parts under the tails). Per link, the fields that differ from the ruled
  record are listed.
- link_net_allocation.py (link-net-allocation.json): every allocation error named with its term and cause.
- c6_report.py --check (the c6 source snapshot and c6-pass.json): current or the error it stops with.

Courtyard level only; unvalidated drafts; #318 HOLD.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'scripts/stack/geometry'), str(ROOT)]
import stackgeom as sg  # noqa: E402
import kicad_extract  # noqa: E402

GEOMETRY = ROOT / 'scripts/stack/geometry'
LINK_FIELDS = ('K_connector', 'K_tail', 'slot', 'front_connector', 'front_tail')
COMPARED = ('placed', 'size', 'slot_centre', 'direction', 'displaced', 'positions', 'cost')


def link_owner_map():
    """ref -> LinkId of every FH12 part on the synced boards, per board key."""
    out = {}
    for key, path in sg.BOARD_FILES.items():
        text = (ROOT / path).read_text(encoding='utf-8')
        refs = {}
        for block in text.split('\n\t(footprint "')[1:]:
            head = block.split('\n\t\t(pad ', 1)[0]
            m, r = sg.LINK_ID_RE.search(head), sg.REFERENCE_RE.search(head)
            if m and r:
                refs[r.group(1)] = m.group(1)
        out[key] = refs
    return out


def overlaps(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def parts_under(link, owners, boards):
    """FH12 parts whose courtyard meets a field of the link's ruled geometry, with their LinkId."""
    geo = link.get('geometry') or {}
    hits = []
    for key in ('K', link['front_board']):
        for fp in boards.get(key, []):
            if fp['ref'] in owners.get(key, {}) and fp['courtyard']:
                if any(geo.get(f) and overlaps(geo[f], fp['courtyard']) for f in LINK_FIELDS):
                    hits.append({'board': key, 'ref': fp['ref'], 'link_id': owners[key][fp['ref']]})
    return hits


def run_gate(ignore_link_parts):
    import links_gate as lg
    events = []
    orig_why, orig_mb = lg.why_no_place, lg.misses_and_blockers
    orig_refs = sg.link_part_refs

    def why(ctx, placed, r):
        try:
            return orig_why(ctx, placed, r)
        except lg.LegalPlace as e:
            events.append({'link': r['id'], 'where': 'why_no_place', 'message': str(e)})
            return {'lacks': 'LegalPlace (fresh_eval): ' + str(e)}

    def mb(ctx, placed, r, k=3):
        try:
            return orig_mb(ctx, placed, r, k)
        except lg.LegalPlace as e:
            events.append({'link': r['id'], 'where': 'misses_and_blockers', 'message': str(e)})
            return [], []
    orig_ofe = lg.open_finding_errors

    def ofe(link, screens, findings):
        errs = orig_ofe(link, screens, findings)
        for e in errs:
            events.append({'link': link, 'where': 'apply_rebinds screen', 'message': e})
        return []
    lg.why_no_place, lg.misses_and_blockers, lg.open_finding_errors = why, mb, ofe
    if not ignore_link_parts:
        sg.link_part_refs = lambda path: frozenset()
    stopped = None
    doc = None
    try:
        doc = lg.generate()
    except ValueError as e:  # a run-wide check of the gate that ends the run; recorded, then reported
        stopped = str(e)
    finally:
        lg.why_no_place, lg.misses_and_blockers, lg.open_finding_errors = orig_why, orig_mb, orig_ofe
        sg.link_part_refs = orig_refs
    return doc, events, stopped


def link_diff(fresh, ruled):
    a = {l['id']: l for l in fresh['links']}
    b = {l['id']: l for l in ruled['links']}
    out = {'only_fresh': sorted(set(a) - set(b)), 'only_ruled': sorted(set(b) - set(a)), 'changed': []}
    for i in sorted(set(a) & set(b)):
        fields = [k for k in COMPARED if a[i].get(k) != b[i].get(k)]
        if fields:
            out['changed'].append({'link': i, 'fields': fields,
                                   'placed': [b[i].get('placed'), a[i].get('placed')],
                                   'slot_centre': [b[i].get('slot_centre'), a[i].get('slot_centre')]})
    return out


def main(argv):
    out_path = Path(argv[0])
    ruled_gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    findings = json.loads((ROOT / 'design/partition/fa-open-findings.json').read_text())['links']
    finding_links = {f['link'] for f in findings}
    report = {'decision': 'DS-377 (2)', 'status': 'check mode on the synced boards; no tracked record written; '
              'courtyard level; unvalidated drafts; #318 HOLD',
              'boards_sha256': {p: sg.sha256_file(ROOT / p) for p in sorted(sg.BOARD_FILES.values())}}

    # generate.py
    import generate as gen
    try:
        cand, _ = gen.generate()
        ruled = json.loads(sg.CANDIDATE.read_text())
        keys = sorted(k for k in set(cand['candidate']) | set(ruled['candidate'])
                      if cand['candidate'].get(k) != ruled['candidate'].get(k))
        report['generate'] = {'ran': True, 'equal_to_ruled': gen.render(cand) == sg.CANDIDATE.read_text(),
                              'canonical_input_digest': [ruled['canonical_input_digest'], cand['canonical_input_digest']],
                              'candidate_keys_that_differ': keys}
    except Exception as e:  # reported, not raised: this is a check-mode report
        report['generate'] = {'ran': False, 'error': '%s: %s' % (type(e).__name__, e)}

    # links_gate.py, as found and fixed
    t = sg.load_raw()['lock']['frame']['kicad_translation_mm']
    boards = {k: kicad_extract.parse_board(ROOT / p, (t['x'], t['y'])) for k, p in sg.BOARD_FILES.items()}
    owners = link_owner_map()
    ruled_by = {l['id']: l for l in ruled_gate['links']}
    gate = {}
    for name, fix in (('as_found', False), ('fixed', True)):
        doc, events, stopped = run_gate(fix)
        gate[name] = {'legal_place_failures': events, 'stopped_by': stopped}
        if doc is not None:
            gate[name].update({'links': len(doc['links']), 'placed': sum(1 for l in doc['links'] if l.get('placed')),
                               'differs_from_ruled': link_diff(doc, ruled_gate)})
    import links_gate as lg
    check_errs = lg.check(ruled_gate, lg.load_inputs())
    board_lists = ('recorded displaced lists differ', 'recorded lists under the tails differ')
    screen_errs = [e for e in check_errs if not any(b in e for b in board_lists)]
    gate['check_ruled'] = {'errors': len(check_errs),
                           'by_kind': {b: sum(1 for e in check_errs if b in e) for b in board_lists},
                           'screen_or_other_errors': screen_errs,
                           'board_list_links': sorted({e.split(':')[0] for e in check_errs if any(b in e for b in board_lists)})}
    fixed_keys = {(e['link'], e['message']) for e in gate['fixed']['legal_place_failures']}
    named = lambda e: {e['link']} | set(re.findall(r'of ((?:JL|JR|P|O\d)[-\w.]+)', e['message']))
    classes = []
    for run in ('as_found', 'fixed'):
        for e in gate[run]['legal_place_failures']:
            under = parts_under(ruled_by[e['link']], owners, boards) if e['link'] in ruled_by else []
            if run == 'as_found' and (e['link'], e['message']) not in fixed_keys:
                own = bool(under) and all(h['link_id'] == e['link'] for h in under)
                cls = ('own FH12 part (tool fix)' if own else "other link's FH12 part (tool fix)" if under
                       else 'removed by the tool fix')
            elif run == 'as_found':
                cls = 'also in the fixed run (classed there)'
            elif any(f['link'] == e['link'] and f['panel_part'] in e['message'] for f in findings):
                cls = 'listed open finding'
            elif any(l in x for l in named(e) for x in screen_errs):
                cls = 'new conflict (STOP)'
            else:
                cls = 'regeneration divergence (the ruled placement passes check mode)'
            classes.append({'run': run, 'link': e['link'], 'where': e['where'], 'message': e['message'],
                            'links_named': sorted(named(e)), 'fh12_parts_under_ruled_geometry': under, 'class': cls})
    gate['classification'] = classes
    gate['stop'] = sorted({c['link'] for c in classes if c['class'].startswith('new conflict')})
    report['links_gate'] = gate

    # link_net_allocation.py
    import link_net_allocation as lna
    ruled_alloc = json.loads((ROOT / lna.OUT).read_text())
    res = lna.build()
    report['allocation'] = {
        'equal_to_ruled': json.dumps(res, indent=1) + '\n' == (ROOT / lna.OUT).read_text(),
        'stop': res['stop'],
        'summary': {k: {'ruled': ruled_alloc['summary'].get(k), 'fresh': v} for k, v in res['summary'].items()
                    if ruled_alloc['summary'].get(k) != v},
        'errors': [{'link': l['id'], 'front_board': l['front_board'], 'allocation_errors_a8': l['allocation_errors_a8'],
                    'positions': l['positions']} for l in res['links'] if l['allocation_errors_a8']],
        'ruled_errors': ruled_alloc['links_with_allocation_errors']}

    # c6 source and c6-pass.json: c6_report.py --check, and the fields of the rebuilt c6-pass.json that differ
    p = subprocess.run([sys.executable, 'scripts/stack/link_electrical/c6_report.py', '--check'], cwd=ROOT,
                       capture_output=True, text=True)
    report['c6'] = {'exit': p.returncode, 'stdout': p.stdout.strip()[-400:], 'stderr': p.stderr.strip()[-600:]}
    try:
        sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
        import c6_report
        import link_electrical as le
        fresh = json.loads(json.dumps(le.rnd(c6_report.build())))
        ruled = json.loads(c6_report.OUT.read_text())
        report['c6']['top_level_fields_that_differ'] = {k: [ruled.get(k), fresh.get(k)] for k in sorted(set(fresh) | set(ruled))
                                                        if k != 'rows' and fresh.get(k) != ruled.get(k)}
        fr, rr = {r['id']: r for r in fresh['rows']}, {r['id']: r for r in ruled['rows']}
        report['c6']['rows_that_differ'] = {i: sorted(k for k in set(fr[i]) | set(rr[i]) if fr[i].get(k) != rr[i].get(k))
                                            for i in sorted(set(fr) & set(rr)) if fr[i] != rr[i]}
    except Exception as e:
        report['c6']['build_error'] = '%s: %s' % (type(e).__name__, e)

    out_path.write_text(json.dumps(report, indent=1) + '\n')
    print('generate', report['generate'].get('ran'), report['generate'].get('error', ''))
    for name in ('as_found', 'fixed'):
        g = gate[name]
        print('links_gate', name, len(g['legal_place_failures']), 'events;', 'stopped by: %s' % g['stopped_by'] if g['stopped_by']
              else '%s placed; %d links differ' % (g['placed'], len(g['differs_from_ruled']['changed'])))
    for c in classes:
        print(' ', c['run'], c['link'], '->', c['class'])
    print('check mode on the ruled record:', gate['check_ruled']['errors'], 'errors', gate['check_ruled']['by_kind'],
          'screen/other', len(gate['check_ruled']['screen_or_other_errors']))
    print('allocation errors', [e['link'] for e in report['allocation']['errors']], 'stop', len(res['stop']))
    print('c6 exit', p.returncode)
    return 1 if gate['stop'] or gate['fixed']['stopped_by'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
