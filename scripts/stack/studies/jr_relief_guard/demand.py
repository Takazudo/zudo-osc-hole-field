"""JR block relief study (DS-327) stage 1: demand per family, role and cause. Host python (study venv).

Usage: demand.py WORK_BASE_DIR CENSUS_BASE.json OUT.json
Inputs (all pinned and checked by seed.py):
  - the base board model (rb_lib.Board from the oracle records of the seeded base copy in WORK_BASE_DIR);
  - pilot 6's class 6 fan-out record (.circuit-cache/jr-relief-guard/p6/rec-6-fanout.json): the pins left with no via site
    and their main cause. Pilot 6b ran no fan-out (swaps of classes 7 to 9 only), so these pins are its unsited pins;
  - pilot 6b's open-edges-final.json and copper-use.json at d23e1bc1 (git show): the 282 open edges and their sort;
  - the relief analysis pins-8l.json at c01732d1 (git show), for the shift scope of each role;
  - the base census record (stage 3 item 3 of the unchanged base): set pins and free/greedy sites per pin.
A pin's family, instance and role come from blocks.py (the sheet file names the instance, the symbol placement the
role); the pin role is the part role plus the pad number. Main cause: the fan-out record's main_cause, labelled
"own part" when it is a same-face pad of the pin's own part. An open edge of sort "no via site" is assigned to the
pins it ends at that have no site (its bare_pins); a "no channel" edge to the region of its first end (the sort record's
region) and through it to that region's family. Ranking: roles by the open edges ending at their pins, then by unsited
pins; parts by the open edges ending at the pins they block (main cause identity). Unvalidated draft tooling.
"""
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402

ROOT = L.ROOT
C = ROOT / '.circuit-cache'


def git_json(commit, path):
    return json.loads(subprocess.run(['git', 'show', f'{commit}:{path}'], cwd=ROOT, capture_output=True, check=True).stdout)


def cause_label(mc):
    if mc['kind'] == 'same-face pad':
        return 'own part' if mc.get('own_part') else "another part's pad (same face)"
    return {'opposite-face pad': "another part's pad (opposite face)", 'inverting-node copper': 'node copper'}.get(mc['kind'], mc['kind'])


def main(work, census_p, out_p):
    work = Path(work)
    B = L.Board('osc-jack-right', C / 'jr-relief-guard/jr', work / 'fp-jr.json', work / 'oracle-jr.json', work / 'extract-jr.json',
                ROOT / 'design/grid/placements.lock.json')
    rec6 = json.loads((C / 'jr-relief-guard/p6/rec-6-fanout.json').read_text())
    oe = git_json('d23e1bc1', 'scripts/stack/studies/jr_pilot6b/open-edges-final.json')
    cu = git_json('d23e1bc1', 'scripts/stack/studies/jr_pilot6b/copper-use.json')
    ra = git_json('c01732d1', 'scripts/stack/studies/jr_relief_analysis/pins-8l.json')
    cen = json.loads(Path(census_p).read_text()) if census_p != '-' else {'pins': [], 'board_sha256': None}
    inst_family = {}
    for r, p in B.parts.items():
        if p['instance'] and p['block_type'] in L.FAMILIES:
            inst_family[p['instance']] = p['block_type']

    def where(ref, pad=None):
        p = B.parts.get(ref)
        if p is None or p['block_type'] not in L.FAMILIES:
            return {'family': 'outside the families', 'instance': (p or {}).get('instance'), 'role': None,
                    'block_type': (p or {}).get('block_type')}
        return {'family': p['block_type'], 'instance': p['instance'], 'role': p['role'] + (f' pad {pad}' if pad is not None else ''),
                'part_role': p['role']}
    # --- unsited pins
    un = [p for p in rec6['pins'] if p.get('sited') is False and 'skipped' not in p]
    rows = []
    for p in un:
        ref, pad = p['pin'].rsplit('.', 1)
        w = where(ref, pad)
        mc = p['cause']['main_cause']
        rows.append({'pin': p['pin'], 'part': ref, 'net': p['net'], 'class': p['class'], 'face': p['face'], **w,
                     'cause': cause_label(mc), 'cause_identity': mc.get('identity'), 'cause_share': mc.get('share'),
                     'fanout_reason': p.get('reason') or 'via keep-out, pad or clearance'})
    by_fam = defaultdict(lambda: defaultdict(lambda: {'pins': 0, 'instances': Counter(), 'by_cause': Counter(), 'by_class': Counter()}))
    for r in rows:
        if r['family'] == 'outside the families':
            continue
        x = by_fam[r['family']][r['role']]
        x['pins'] += 1
        x['instances'][r['instance']] += 1
        x['by_cause'][r['cause']] += 1
        x['by_class'][r['class']] += 1
    sig = {'Default': 'signal', 'Rails': 'rail', 'Ground': 'ground'}
    fam_tot = {f: {'pins': sum(v['pins'] for v in by_fam[f].values()),
                   'by_kind': dict(sorted(Counter(sig[r['class']] for r in rows if r['family'] == f).items())),
                   'by_cause': dict(sorted(Counter(r['cause'] for r in rows if r['family'] == f).items())),
                   'by_instance': dict(sorted(Counter(r['instance'] for r in rows if r['family'] == f).items(), key=lambda kv: L.natural(kv[0])))}
               for f in L.FAMILIES}
    outside = [r for r in rows if r['family'] == 'outside the families']
    # --- open edges
    pin_row = {r['pin']: r for r in rows}
    erows = []
    for e in oe['edges']:
        if e['sort'] == 'no via site':
            pins = [b['pin'] for b in e['bare_pins']]
            ws = []
            for pn in pins:
                ref, pad = pn.rsplit('.', 1)
                w = where(ref, pad)
                pr = pin_row.get(pn)
                ws.append({'pin': pn, **w, 'cause': pr['cause'] if pr else 'not in the class 6 unsited list',
                           'fanout': next(b['fanout'] for b in e['bare_pins'] if b['pin'] == pn)})
            fam = ws[0]['family'] if ws else 'outside the families'
            erows.append({'net': e['net'], 'sort': e['sort'], 'region': e['region'], 'family': fam, 'pins': ws, 'length_mm': e['length_mm']})
        else:
            fam = inst_family.get(e['region'], 'outside the families')
            iy, ix = e['cell'][1], e['cell'][0]
            use = {l: v['grid'][iy][ix] for l, v in cu['layers'].items()}
            erows.append({'net': e['net'], 'sort': e['sort'], 'region': e['region'], 'family': fam, 'cell': e['cell'], 'cell_mm': e['cell_mm'],
                          'cell_copper_use': use, 'length_mm': e['length_mm']})
    edge_tot = {'open_edges': len(erows), 'by_sort': dict(Counter(e['sort'] for e in erows)),
                'by_family_and_sort': {f: dict(Counter(e['sort'] for e in erows if e['family'] == f)) for f in list(L.FAMILIES) + ['outside the families']},
                'assigned': sum(1 for e in erows if e['family']), 'edges_with_two_bare_pins': sum(1 for e in erows if len(e.get('pins', [])) == 2)}
    edge_tot['all_assigned'] = edge_tot['assigned'] == len(erows) == oe['open_edges']
    # no channel by region with copper use of their cells
    ncr = defaultdict(lambda: {'edges': 0, 'cells': {}})
    for e in erows:
        if e['sort'] != 'no channel':
            continue
        x = ncr[e['region']]
        x['edges'] += 1
        k = f"{e['cell'][0]},{e['cell'][1]}"
        x['cells'][k] = {'cell_mm': e['cell_mm'], 'copper_use': e['cell_copper_use'],
                         'edges': x['cells'].get(k, {}).get('edges', 0) + 1, 'max_layer_use': max(e['cell_copper_use'].values())}
    no_channel = [{'region': r, 'family': inst_family.get(r, 'outside the families'), 'edges': v['edges'], 'cells': len(v['cells']),
                   'mean_max_layer_use': round(sum(c['max_layer_use'] for c in v['cells'].values()) / len(v['cells']), 4),
                   'cell_rows': [dict(cell=k, **c) for k, c in sorted(v['cells'].items(), key=lambda kv: -kv[1]['edges'])]}
                  for r, v in sorted(ncr.items(), key=lambda kv: (-kv[1]['edges'], kv[0]))]
    # --- fine-pitch parts: vias needed against sites the ring offers (base census)
    cp = defaultdict(list)
    for r in cen['pins']:
        cp[r['pin'].rsplit('.', 1)[0]].append(r)
    fine = []
    for ref in sorted(B.parts, key=L.natural):
        if not B.is_fine_pitch(ref):
            continue
        p = B.parts[ref]
        cr = cp.get(ref, [])
        unp = [r for r in rows if r['part'] == ref]
        fine.append({'part': ref, 'fpid': p['fpid'], 'face': p['side'], 'pitch_mm': B.pitch(ref), 'family': p['block_type'] if p['block_type'] in L.FAMILIES else 'outside the families',
                     'instance': p['instance'], 'role': p['role'], 'movable': B.movable(ref)[0],
                     'smd_pins': sum(1 for q in p['pads'] if q['smd']), 'pins_needing_a_via': len(cr),
                     'free_sites': {k: sum(1 for r in cr if r['free'][k]['site']) for k in ('1.0', '2.0', '3.0')},
                     'greedy_sites': {k: sum(1 for r in cr if r['greedy'][k]['placed']) for k in ('1.0', '2.0', '3.0')},
                     'unsited_after_class_6': len(unp), 'unsited_by_cause': dict(Counter(r['cause'] for r in unp)),
                     'open_edges_at_its_pins': sum(1 for e in erows if any(w['pin'].rsplit('.', 1)[0] == ref for w in e.get('pins', [])))})
    # --- ranking
    edges_at = Counter()
    for e in erows:
        for w in e.get('pins', []):
            if w['family'] in L.FAMILIES:
                edges_at[(w['family'], w['role'])] += 1
    ra_scope = defaultdict(Counter)
    for p in ra['pins']:
        if p.get('role'):
            ra_scope[(p['block_type'], p['role'])][p['shift_scope'] or 'none'] += 1
    roles = []
    for f, rr in by_fam.items():
        for role, x in rr.items():
            roles.append({'family': f, 'role': role, 'open_edges': edges_at.get((f, role), 0), 'unsited_pins': x['pins'],
                          'instances': dict(sorted(x['instances'].items(), key=lambda kv: L.natural(kv[0]))),
                          'by_cause': dict(x['by_cause']), 'by_class': dict(x['by_class']),
                          'relief_analysis_shift_scope': dict(ra_scope.get((f, role), {}))})
    roles.sort(key=lambda r: (-r['open_edges'], -r['unsited_pins'], r['family'], r['role']))
    blk = defaultdict(lambda: {'edges': 0, 'pins': set()})
    for e in erows:
        for w in e.get('pins', []):
            pr = pin_row.get(w['pin'])
            if not pr:
                continue
            ident = pr['cause_identity'] or ''
            part = pr['part'] if pr['cause'] == 'own part' else (ident if ident in B.parts else None)
            key = part or f"{pr['cause']}: {ident}"
            blk[key]['edges'] += 1
            blk[key]['pins'].add(w['pin'])
    parts_rank = []
    for k, v in blk.items():
        p = B.parts.get(k)
        parts_rank.append({'blocker': k, 'is_part': p is not None, 'family': (p['block_type'] if p and p['block_type'] in L.FAMILIES else ('outside the families' if p else None)),
                           'instance': p['instance'] if p else None, 'fine_pitch': B.is_fine_pitch(k) if p else None,
                           'movable': B.movable(k)[0] if p else None, 'open_edges': v['edges'], 'pins': sorted(v['pins'], key=L.natural)})
    parts_rank.sort(key=lambda r: (-r['open_edges'], r['blocker']))
    res = {'schema_version': 1, 'brief': 'DS-327 Revision 1, JR block relief study, stage 1', 'status': 'UNVALIDATED DRAFT',
           'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'inputs': {'fanout_record': 'jr-relief-guard/p6/rec-6-fanout.json (pilot 6 class 6, 8L)', 'open_edges': 'jr_pilot6b/open-edges-final.json at d23e1bc1',
                      'copper_use': 'jr_pilot6b/copper-use.json at d23e1bc1', 'relief_analysis': 'jr_relief_analysis/pins-8l.json at c01732d1',
                      'census': census_p,
                      'census_board_sha256': cen['board_sha256']},
           'unsited_pins': {'total': len(rows), 'by_kind': dict(Counter(sig[r['class']] for r in rows)),
                            'by_cause': dict(Counter(r['cause'] for r in rows)),
                            'in_families': len(rows) - len(outside), 'outside_the_families': len(outside),
                            'outside_rows': outside, 'per_family': fam_tot, 'all_assigned': all(r['family'] for r in rows)},
           'open_edges': edge_tot, 'no_channel_by_region': no_channel,
           'fine_pitch_parts': {'threshold_mm': L.FINE_PITCH_MM, 'count': len(fine),
                                'in_families': sum(1 for f in fine if f['family'] in L.FAMILIES), 'rows': fine},
           'ranked_roles': roles, 'ranked_blockers': parts_rank, 'pin_rows': rows, 'edge_rows': erows}
    Path(out_p).write_text(json.dumps(res, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)) + '\n')
    print('unsited', len(rows), 'outside', len(outside), 'edges', edge_tot['by_family_and_sort'], 'fine', len(fine),
          'top roles', [(r['family'], r['role'], r['open_edges'], r['unsited_pins']) for r in roles[:5]])


if __name__ == '__main__':
    main(*sys.argv[1:4])
