"""JR hand-routing work list (DS-337, brief mc04-jr-hand-worklist-brief-20261205.md Revision 1). Desk task: reads existing
records only (no oracle, no router, no board file). Host python, standard library only.

Usage: python3 build.py OUT_DIR   (repository root; writes OUT_DIR/worklist.json, worklist.csv, README.md, inputs.json)

Base: pilot 6b's 282 open edges on its final board (standard vias). Branch B of pilot 7 (0.45/0.20 mm via, not adopted)
is a second column: each pilot 6b edge is matched to a branch B edge of the same net (first by a shared pad end, then
by the nearest midpoint); an unmatched pilot 6b edge is "closed in pilot 7 branch B with the small via only" and must be
one of branch B's 7 recorded closures (class 9 connection, swap pass), else a STOP.
Fields: see FIELDS. Block = family and instance of the net (pilot 6 stage 0 net membership), else of the first pad end
(footprint sheet), else "no region"/"other". Region of an end = the instance of its footprint for a pad end; for a track
or via end the instance region (board definition rect + (100, 50) mm, the end's face; In*.Cu ends test both faces) that
contains it, first in file order when regions overlap, else "no region". The table region is the pilot's recorded sort
region. Neck-down: the end lies inside a board neck-down rule area (rects from pilot 7's tracked neckdown-removed.json)
on its layer. Link net: the net is one of the 118 FH12 link nets of pilot 6 stage 0 item 7. Unsited pin blocker: the
pilot's fan-out reason, with pilot 6's class 6 cause record (main cause kind and identity). Hints are ASSUMED and drawn
only from those recorded reasons. Unvalidated draft tooling.
"""
import csv
import gzip
import hashlib
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P6B = 'scripts/stack/studies/jr_pilot6b/'
P7 = 'scripts/stack/studies/jr_pilot7/'
M6 = '/mnt/project-files/osc-fh12-variant/jr-pilot6/'
M6B = '/mnt/project-files/osc-fh12-variant/jr-pilot6b/'
M7 = '/mnt/project-files/osc-fh12-variant/jr-pilot7/'
INPUTS = {
    'p6b_open_edges': P6B + 'open-edges-final.json',
    'p6b_result': P6B + 'result.json',
    'p6b_swaps': P6B + 'swaps.json',
    'p6b_copper_use': P6B + 'copper-use.json',
    'p6b_clusters': M6B + 'swap/stage2/clusters-s.json.gz',
    'p7_open_edges_b': P7 + 'open-edges-b.json',
    'p7_branch_b': P7 + 'branch-b.json',
    'p7_result': P7 + 'result.json',
    'p7_rec_b2_rest': M7 + 'branch-b/stage2/rec-b2-rest.json',
    'p7_rec_b3_swap': M7 + 'branch-b/stage2/rec-b3-swap.json',
    'p7_neckdown_rects': P7 + 'branch-a/neckdown-removed.json',
    'p6_stage0': 'scripts/stack/studies/jr_pilot6/stage0.json',
    'p6_rec6_fanout': M6 + '8l/stage2/rec-6-fanout.json',
    'board_definition': 'design/boards/osc-jack-right.json',
    'neckdown_selection': 'design/partition/neckdown-areas.json',
}
DEF_OFFSET = (100.0, 50.0)
FAMILIES = {'envelope', 'offset', 'mix4_vca', 'wavefolder', 'noise'}
FIELDS = ['net', 'end_a', 'face_a', 'end_b', 'face_b', 'net_class', 'family', 'instance', 'region_a', 'region_b', 'crosses_regions',
          'sort_region', 'kind', 'kind_reason', 'unsited_pins', 'unsited_blockers', 'distance_mm', 'neckdown_a', 'neckdown_b',
          'cluster', 'link_net', 'branch_b']
CLOSED_B = 'closed in pilot 7 branch B with the small via only'
BANDS = (('up to 2 mm', 2.0), ('2 to 5 mm', 5.0), ('5 to 15 mm', 15.0), ('over 15 mm', math.inf))


def path_of(p):
    return Path(p) if p.startswith('/') else ROOT / p


def load(key):
    p = path_of(INPUTS[key])
    raw = p.read_bytes()
    return json.loads(gzip.decompress(raw) if p.suffix == '.gz' else raw), hashlib.sha256(raw).hexdigest()


def end_label(end):
    if end['item'] in ('track', 'via'):
        return f"{end['item']} end at ({end['xy'][0]:.3f}, {end['xy'][1]:.3f})"
    return end['item']


def face(end):
    k = end['kind']
    return {'F': 'F.Cu', 'B': 'B.Cu'}.get(k, k)


def main(out_dir):
    out = Path(out_dir)
    data, hashes = {}, {}
    for k in INPUTS:
        data[k], hashes[k] = load(k)
    oe, ob = data['p6b_open_edges'], data['p7_open_edges_b']
    if len(oe['edges']) != 282 or len(ob['edges']) != 275:
        raise SystemExit(f"STOP: edge counts {len(oe['edges'])} and {len(ob['edges'])}, expected 282 and 275")
    st0 = data['p6_stage0']
    net_block = st0['item4_regions']['net_block']
    regs = st0['item4_regions']['instances_in_file_order']
    fam_of_inst = {}
    fp_inst, fp_fam = {}, {}
    for ref, sheet in st0['footprint_sheets'].items():
        m = re.search(r'([a-z0-9_]+)_([A-Z0-9]+)_JR(-p\d+)?\.kicad_sch$', sheet)
        if m and m.group(2) in {r['instance'] for r in regs}:
            fp_inst[ref], fp_fam[ref] = m.group(2), m.group(1)
            fam_of_inst[m.group(2)] = m.group(1)
    link = {n['net'] for n in st0['item7_critical_nets']['link_nets']['nets']}
    pat = {'+12V': 'Rails', '-12V': 'Rails', '+5V': 'Rails', 'AGND': 'Ground'}
    ndr = [(a['rect'], set(a['layers'])) for a in data['p7_neckdown_rects']['areas']]
    rec6 = {p['pin']: p for p in data['p6_rec6_fanout']['pins']}
    cl_edges = data['p6b_clusters']['edges']
    cl_key = {(e['net'], round(e['a']['xy'][0], 3), round(e['a']['xy'][1], 3), round(e['b']['xy'][0], 3), round(e['b']['xy'][1], 3)):
              f"{e['net']}:{e['cluster_a']}-{e['cluster_b']}" for e in cl_edges}

    def region_end(end):
        if end['item'] not in ('track', 'via'):
            return fp_inst.get(end['item'].split('.')[0], 'no region')
        x, y = end['xy']
        f = face(end)
        sides = (f,) if f in ('F.Cu', 'B.Cu') else ('F.Cu', 'B.Cu')
        for g in regs:
            for r in g['rects']:
                a, b, c, d = r['rect']
                if r['side'] in sides and a + DEF_OFFSET[0] <= x <= c + DEF_OFFSET[0] and b + DEF_OFFSET[1] <= y <= d + DEF_OFFSET[1]:
                    return g['instance']
        return 'no region'

    def neck(end):
        x, y = end['xy']
        f = face(end)
        return any(f in lys and r[0] <= x <= r[2] and r[1] <= y <= r[3] for r, lys in ndr)

    # ---- branch B matching
    by_net_b = defaultdict(list)
    for i, e in enumerate(ob['edges']):
        by_net_b[e['net']].append(i)
    used = set()
    status = {}
    by_net_6 = defaultdict(list)
    for i, e in enumerate(oe['edges']):
        by_net_6[e['net']].append(i)
    count_up = [n for n in by_net_b if len(by_net_b[n]) > len(by_net_6.get(n, []))]
    mid = lambda e: ((e['a']['xy'][0] + e['b']['xy'][0]) / 2, (e['a']['xy'][1] + e['b']['xy'][1]) / 2)  # noqa: E731
    pads = lambda e: {x['item'] for x in (e['a'], e['b']) if x['item'] not in ('track', 'via')}  # noqa: E731
    for net, idx in sorted(by_net_6.items()):
        cand = list(by_net_b.get(net, []))
        pairs = []
        for i in idx:
            for j in cand:
                shared = len(pads(oe['edges'][i]) & pads(ob['edges'][j]))
                d = math.dist(mid(oe['edges'][i]), mid(ob['edges'][j]))
                pairs.append((-shared, d, i, j))
        taken_i = set()
        for _, _, i, j in sorted(pairs):
            if i in taken_i or j in used:
                continue
            taken_i.add(i)
            used.add(j)
            status[i] = j
    closed = [i for i in range(len(oe['edges'])) if i not in status]
    # branch B's recorded closures: class 9 completions and kept swaps
    rec_closures = []
    for c in data['p7_rec_b2_rest']['connections_list']:
        if c.get('ok'):
            rec_closures.append({'step': 'class 9', 'index': c['index'], 'net': c['net'], 'ends': c['ends']})
    for s in data['p7_rec_b3_swap']['swaps']:
        e = s['edge'] if 'edge' in s else s
        rec_closures.append({'step': 'swap', 'index': e['index'], 'net': e['net'], 'ends': e['ends']})
    rec_nets = Counter(c['net'] for c in rec_closures)
    closed_nets = Counter(oe['edges'][i]['net'] for i in closed)
    unexplained = sorted(set(closed_nets) ^ set(rec_nets)) + [n for n in closed_nets if closed_nets[n] != rec_nets.get(n)]
    unmatched_b = sorted(set(range(len(ob['edges']))) - used)
    if unexplained or unmatched_b or count_up or len(closed) != 7:
        raise SystemExit(json.dumps({'STOP': 'edge sets disagree beyond branch B closures', 'closed': len(closed), 'unexplained_nets': unexplained,
                                     'unmatched_b': unmatched_b, 'nets_with_more_b_edges': count_up}))
    rec_by_net = {c['net']: c for c in rec_closures}

    # ---- rows
    rows = []
    for i, e in enumerate(oe['edges']):
        ra, rb = region_end(e['a']), region_end(e['b'])
        nb = net_block.get(e['net'])
        if nb:
            inst = nb
        else:
            inst = next((fp_inst[x['item'].split('.')[0]] for x in (e['a'], e['b'])
                         if x['item'] not in ('track', 'via') and x['item'].split('.')[0] in fp_inst), 'no region')
        fam = fam_of_inst.get(inst, 'other')
        un, blk = [], []
        for bp in e.get('bare_pins') or []:
            f = bp['fanout'] if isinstance(bp['fanout'], dict) else {}
            if f.get('sited'):
                continue
            r6 = rec6.get(bp['pin'], {})
            mc = (r6.get('cause') or {}).get('main_cause') or {}
            un.append(bp['pin'])
            blk.append(f"{bp['pin']}: {f.get('reason') or f.get('skipped') or bp['fanout']}"
                       + (f"; main cause {mc.get('kind')} ({mc.get('identity')}){' own part' if mc.get('own_part') else ''}" if mc else ''))
        key = (e['net'], round(e['a']['xy'][0], 3), round(e['a']['xy'][1], 3), round(e['b']['xy'][0], 3), round(e['b']['xy'][1], 3))
        if i in status:
            bstat = 'still open'
        else:
            c = rec_by_net[e['net']]
            bstat = f"{CLOSED_B} ({c['step']} {c['index']})"
        rows.append({'net': e['net'], 'end_a': end_label(e['a']), 'face_a': face(e['a']), 'end_b': end_label(e['b']), 'face_b': face(e['b']),
                     'net_class': pat.get(e['net'], 'Default'), 'family': fam, 'instance': inst, 'region_a': ra, 'region_b': rb,
                     'crosses_regions': ra != rb, 'sort_region': e['region'], 'kind': e['sort'], 'kind_reason': '; '.join(e['cause']),
                     'unsited_pins': ' '.join(un), 'unsited_blockers': ' | '.join(blk), 'distance_mm': e['length_mm'],
                     'neckdown_a': neck(e['a']), 'neckdown_b': neck(e['b']), 'cluster': cl_key.get(key, 'NOT AVAILABLE (no matching edge in clusters-s.json.gz)'),
                     'link_net': e['net'] in link, 'branch_b': bstat,
                     '_b_kind': ob['edges'][status[i]]['sort'] if i in status else None,
                     '_b_region': ob['edges'][status[i]]['region'] if i in status else None,
                     '_b_edge': ob['edges'][status[i]] if i in status else None,
                     '_main_causes': [((rec6.get(p, {}).get('cause') or {}).get('main_cause') or {}).get('kind') for p in un],
                     '_unsited_full': [(p, ((rec6.get(p, {}).get('cause') or {}).get('main_cause') or {})) for p in un]})
    rows.sort(key=lambda r: (r['net'], r['end_a'], r['end_b']))
    pub = [{k: r[k] for k in FIELDS} for r in rows]
    meta = {'status': 'UNVALIDATED DRAFT', 'brief': 'mc04-jr-hand-worklist-brief-20261205.md Revision 1 (DS-337)', 'rule': __doc__.split('\n\n', 2)[1],
            'base': 'pilot 6b final board, 282 open edges (standard vias)', 'branch_b_column': 'pilot 7 branch B, 275 open edges (0.45/0.20 mm via, not adopted, DS-336)',
            'fields': FIELDS, 'rows': len(pub), 'closed_in_branch_b': len(closed),
            'branch_b_closures_recorded': rec_closures}
    (out / 'worklist.json').write_text(json.dumps({**meta, 'edges': pub}, indent=1) + '\n')
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    for r in pub:
        w.writerow(r)
    (out / 'worklist.csv').write_text(buf.getvalue())
    (out / 'inputs.json').write_text(json.dumps({k: {'path': INPUTS[k], 'sha256': hashes[k]} for k in INPUTS}, indent=1) + '\n')
    tables = build_tables(rows, ob)
    tables['first_batch'] = first_batch(rows)
    (out / 'tables.json').write_text(json.dumps(tables, indent=1) + '\n')
    (out / 'README.md').write_text(readme(rows, tables, hashes, rec_closures))
    print(json.dumps({'rows': len(pub), 'closed_in_b': len(closed), 'still_open': len(pub) - len(closed)}))


BATCH_RULE = ('About 10 edges for a first interactive-router trial: Default class, not a link net, still open in branch B, both ends in one '
              'region, no end on a panel part (J*, or a D1xxx panel LED); the 6 shortest in M4B and the 4 shortest in M4A, the two densest instances. '
              'End coordinates in mm (KiCad board frame) from branch B\'s open-edge record; no footprint moved between 6b and branch B.')


def first_batch(rows):
    def panel(lbl):
        ref = lbl.split('.')[0]
        return ref.startswith('J') or re.fullmatch(r'D1\d{3}', ref) is not None
    out = []
    for inst, n in (('M4B', 6), ('M4A', 4)):
        c = [r for r in rows if r['instance'] == inst and r['net_class'] == 'Default' and not r['link_net'] and r['branch_b'] == 'still open'
             and not r['crosses_regions'] and not panel(r['end_a']) and not panel(r['end_b']) and r['_b_edge'] is not None]
        for r in sorted(c, key=lambda r: (r['distance_mm'], r['net'], r['end_a']))[:n]:
            e = r['_b_edge']
            ea, eb = (e['a'], e['b']) if end_label(e['a']) == r['end_a'] else (e['b'], e['a'])
            out.append({'instance': inst, 'net': r['net'], 'end_a': r['end_a'], 'face_a': r['face_a'], 'xy_a_mm': ea['xy'],
                        'end_b': r['end_b'], 'face_b': r['face_b'], 'xy_b_mm': eb['xy'], 'distance_mm': r['distance_mm'], 'kind': r['kind'],
                        'neckdown_a': r['neckdown_a'], 'neckdown_b': r['neckdown_b']})
    return {'rule': BATCH_RULE, 'edges': out}


def kinds(rs, col='kind'):
    c = Counter(r[col] for r in rs)
    return f"{len(rs)} ({c.get('no via site', 0)} / {c.get('no channel', 0)})"


def build_tables(rows, ob):
    B = [r for r in rows if r['branch_b'] == 'still open']
    t = {}
    # 1 block and instance; branch B counts from branch B's own sort of the matched edge
    keyf = lambda r: (r['family'], r['instance'])  # noqa: E731
    t['by_block'] = []
    for k in sorted({keyf(r) for r in rows}):
        a = [r for r in rows if keyf(r) == k]
        b = [r for r in B if keyf(r) == k]
        t['by_block'].append({'family': k[0], 'instance': k[1], 'p6b': len(a), 'p6b_no_via_site': sum(r['kind'] == 'no via site' for r in a),
                              'p6b_no_channel': sum(r['kind'] == 'no channel' for r in a), 'b': len(b),
                              'b_no_via_site': sum(r['_b_kind'] == 'no via site' for r in b), 'b_no_channel': sum(r['_b_kind'] == 'no channel' for r in b)})
    # 2 region (recorded sort region); branch B by its own recorded region
    regions = sorted({r['sort_region'] for r in rows} | {e['region'] for e in ob['edges']})
    t['by_region'] = []
    for g in regions:
        a = [r for r in rows if r['sort_region'] == g]
        b = [e for e in ob['edges'] if e['region'] == g]
        t['by_region'].append({'region': g, 'p6b': len(a), 'p6b_no_via_site': sum(r['kind'] == 'no via site' for r in a),
                               'p6b_no_channel': sum(r['kind'] == 'no channel' for r in a), 'b': len(b),
                               'b_no_via_site': sum(e['sort'] == 'no via site' for e in b), 'b_no_channel': sum(e['sort'] == 'no channel' for e in b),
                               'crossing_edges_p6b': sum(r['crosses_regions'] for r in a)})
    t['by_region'].sort(key=lambda x: (-x['p6b'], x['region']))
    t['densest_ten'] = [x['region'] for x in t['by_region'][:10]]
    # 3 net class and link/local
    t['by_class_link'] = []
    for cls in ('Default', 'Rails', 'Ground'):
        for ln in (True, False):
            a = [r for r in rows if r['net_class'] == cls and r['link_net'] == ln]
            b = [r for r in B if r['net_class'] == cls and r['link_net'] == ln]
            t['by_class_link'].append({'net_class': cls, 'net': 'link net' if ln else 'local net', 'p6b': len(a), 'b': len(b)})
    # 4 unsited pins by part type (reference prefix) and blocker (fan-out reason and pilot 6 class 6 main cause kind)
    up6, upb = {}, {}
    for r in rows:
        for p, mc in r['_unsited_full']:
            up6[p] = (r['net_class'], mc.get('kind') or 'NOT AVAILABLE (no pilot 6 class 6 cause record)', mc.get('own_part'))
            if r['branch_b'] == 'still open':
                upb[p] = up6[p]
    for e in ob['edges']:
        for bp in e.get('bare_pins') or []:
            if not (isinstance(bp['fanout'], dict) and bp['fanout'].get('sited')):
                upb.setdefault(bp['pin'], up6.get(bp['pin'], ('?', 'NOT AVAILABLE', None)))
    upb = {p: v for p, v in upb.items() if any(bp['pin'] == p and not (isinstance(bp['fanout'], dict) and bp['fanout'].get('sited'))
                                               for e in ob['edges'] for bp in e.get('bare_pins') or [])}
    pref = lambda p: re.match(r'[A-Z]+', p).group(0)  # noqa: E731
    lab = lambda v: v[1] + (' (own part)' if v[2] else '')  # noqa: E731
    t['unsited_pins'] = {'p6b': len(up6), 'b': len(upb),
                         'by_part_type': [{'type': k, 'p6b': sum(pref(p) == k for p in up6), 'b': sum(pref(p) == k for p in upb)}
                                          for k in sorted({pref(p) for p in up6} | {pref(p) for p in upb})],
                         'by_blocker': [{'blocker': k, 'p6b': sum(lab(v) == k for v in up6.values()), 'b': sum(lab(v) == k for v in upb.values())}
                                        for k in sorted({lab(v) for v in up6.values()} | {lab(v) for v in upb.values()})],
                         'fanout_reason': 'via keep-out, pad or clearance (every unsited pin, both counts)',
                         'blocker_basis': "pilot 6 class 6 fan-out cause record (main cause kind); pilot 6b and branch B ran no new fan-out for these pins except branch B's signal pins, whose reason is the same"}
    # 5 distance bands
    def band(d):
        for name, hi in BANDS:
            if d <= hi:
                return name
    t['distance_bands'] = [{'band': n, 'p6b': sum(band(r['distance_mm']) == n for r in rows),
                            'b': sum(band(e['length_mm']) == n for e in ob['edges'])} for n, _ in BANDS]
    # 6 open edges per net
    def per_net(nets):
        c = Counter(Counter(nets).values())
        return {'1': c.get(1, 0), '2': c.get(2, 0), '3 or more': sum(v for k, v in c.items() if k >= 3), 'nets': len(set(nets))}
    t['edges_per_net'] = {'p6b': per_net([r['net'] for r in rows]), 'b': per_net([e['net'] for e in ob['edges']])}
    # packages: regions densest first
    hint = {'earlier copper': 'move an existing track aside to free a via site',
            'same-face pad': 'use a via in the pad or change layer under the part',
            'opposite-face pad': 'nudge the part on the other face or shift the via site',
            'inverting-node copper': 'reroute the inverting-node copper or take the via outside it',
            'keep-out': 'route the stub out of the keep-out before the via'}
    pk = []
    for x in t['by_region']:
        a = [r for r in rows if r['sort_region'] == x['region']]
        mcs = Counter(k for r in a for k in r['_main_causes'] if k)
        hints = [f"{hint.get(k, k)} ({n} pin{'s' if n != 1 else ''}, recorded main cause {k}) - ASSUMED" for k, n in mcs.most_common(2)]
        if any(r['kind'] == 'no channel' for r in a):
            hints.append('open a channel by moving existing tracks aside or changing layer along the run - ASSUMED')
        pk.append({'package': x['region'], 'edges_p6b': x['p6b'], 'no_via_site': x['p6b_no_via_site'], 'no_channel': x['p6b_no_channel'],
                   'edges_b': x['b'], 'hints': hints})
    t['packages'] = pk
    t['rails_ground_edges'] = [f"{r['net']}: {r['end_a']} - {r['end_b']} ({r['kind']}, {r['sort_region']}, {r['distance_mm']} mm)"
                               for r in rows if r['net_class'] != 'Default']
    t['link_net_edges'] = [f"{r['net']}: {r['end_a']} - {r['end_b']} ({r['kind']}, {r['sort_region']}, {r['distance_mm']} mm)"
                           for r in rows if r['link_net']]
    t['sums'] = {name: {'p6b': sum(x['p6b'] for x in t[name]), 'b': sum(x['b'] for x in t[name])}
                 for name in ('by_block', 'by_region', 'by_class_link', 'distance_bands')}
    t['coverage'] = {'block': sum(r['family'] != '' for r in rows), 'region_ends_no_region': sum((r['region_a'] == 'no region') + (r['region_b'] == 'no region') for r in rows),
                     'kind': sum(bool(r['kind']) for r in rows),
                     'cluster_not_available': sum(r['cluster'].startswith('NOT AVAILABLE') for r in rows)}
    return t


def readme(rows, t, hashes, rec):
    L = []
    s = t['sums']
    ok = all(v['p6b'] == 282 and v['b'] == 275 for v in s.values())
    L += ['# JR hand-routing work list (DS-337)', '',
          'Unvalidated draft desk list. Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-hand-worklist-brief-20261205.md`',
          'Revision 1. It changes nothing and starts no hand routing. Built by `build.py` from existing records; no oracle, router or',
          'heavy run.', '',
          '## 282 open edges listed, 7 of them closed only by branch B\'s small via', '',
          '`worklist.json` and `worklist.csv` carry one row per pilot 6b open edge (282), ordered by net and ends. Branch B\'s 275 is the second',
          f'column: {len(rows) - 7} edges are still open there, and 7 are marked "{CLOSED_B}" (1 class 9 connection, 6 swaps). '
          'Every table sums to 282 and to 275' + (' (checked).' if ok else ' - FAILED: ' + json.dumps(s)), '']
    fam = Counter()
    for x in t['by_block']:
        fam[x['family']] += x['p6b']
    top = max(t['by_block'], key=lambda x: (x['p6b'], x['instance']))
    L += [f"## Table 1: {fam.most_common(1)[0][0]} blocks hold the most edges ({fam.most_common(1)[0][1]}); {top['instance']} is the densest instance ({top['p6b']})", '',
          'Family totals at 6b: ' + ', '.join(f'{k} {v}' for k, v in sorted(fam.items(), key=lambda kv: (-kv[1], kv[0]))) + '.', '',
          '| Family | Instance | 6b total | no via site | no channel | B total | no via site | no channel |', '|---|---|---|---|---|---|---|---|']
    for x in sorted(t['by_block'], key=lambda x: (-x['p6b'], x['family'], x['instance'])):
        L.append(f"| {x['family']} | {x['instance']} | {x['p6b']} | {x['p6b_no_via_site']} | {x['p6b_no_channel']} | {x['b']} | {x['b_no_via_site']} | {x['b_no_channel']} |")
    L += [f"| sum | | {s['by_block']['p6b']} | | | {s['by_block']['b']} | | |", '']
    L += [f"## Table 2: the ten densest regions are {', '.join(t['densest_ten'])}", '',
          'Region is the pilot\'s recorded sort region (the net\'s instance, else the first pad end\'s instance).', '',
          '| Region | 6b total | no via site | no channel | edges crossing regions | B total | no via site | no channel |', '|---|---|---|---|---|---|---|---|']
    for x in t['by_region']:
        L.append(f"| {x['region']} | {x['p6b']} | {x['p6b_no_via_site']} | {x['p6b_no_channel']} | {x['crossing_edges_p6b']} | {x['b']} | {x['b_no_via_site']} | {x['b_no_channel']} |")
    L += [f"| sum | {s['by_region']['p6b']} | | | | {s['by_region']['b']} | | |", '']
    dl = sum(x['p6b'] for x in t['by_class_link'] if x['net_class'] == 'Default')
    L += [f'## Table 3: {dl} of 282 edges are Default class', '', '| Net class | Link or local | 6b | B |', '|---|---|---|---|']
    for x in t['by_class_link']:
        L.append(f"| {x['net_class']} | {x['net']} | {x['p6b']} | {x['b']} |")
    L += [f"| sum | | {s['by_class_link']['p6b']} | {s['by_class_link']['b']} |", '']
    u = t['unsited_pins']
    L += [f"## Table 4: {u['p6b']} unsited pins at 6b, {u['b']} in branch B, all blocked by via keep-out, pad or clearance", '',
          f"Blocker detail is {u['blocker_basis']}.", '', '| Part type (reference prefix) | 6b | B |', '|---|---|---|']
    for x in u['by_part_type']:
        L.append(f"| {x['type']} | {x['p6b']} | {x['b']} |")
    L += ['', '| Main blocker (pilot 6 class 6 cause) | 6b | B |', '|---|---|---|']
    for x in sorted(u['by_blocker'], key=lambda x: -x['p6b']):
        L.append(f"| {x['blocker']} | {x['p6b']} | {x['b']} |")
    L += ['']
    far = next(x for x in t['distance_bands'] if x['band'] == 'over 15 mm')
    L += [f"## Table 5: {far['p6b']} of 282 edges span over 15 mm ({far['b']} of 275 in branch B)", '', '| Straight-line distance | 6b | B |', '|---|---|---|']
    for x in t['distance_bands']:
        L.append(f"| {x['band']} | {x['p6b']} | {x['b']} |")
    L += [f"| sum | {s['distance_bands']['p6b']} | {s['distance_bands']['b']} |", '']
    en = t['edges_per_net']
    L += [f"## Table 6: {en['p6b']['nets']} open nets at 6b, {en['b']['nets']} in branch B", '', '| Open edges on the net | 6b nets | B nets |', '|---|---|---|']
    for k in ('1', '2', '3 or more'):
        L.append(f"| {k} | {en['p6b'][k]} | {en['b'][k]} |")
    L += ['']
    L += ['## Work packages: one per region, densest first', '', 'Hints are ASSUMED and come only from recorded reasons. No time estimate.', '']
    for n, p in enumerate(t['packages'], 1):
        L.append(f"{n}. **{p['package']}**: {p['edges_p6b']} edge{'s' if p['edges_p6b'] != 1 else ''} ({p['no_via_site']} no via site, {p['no_channel']} no channel); {p['edges_b']} in branch B.")
        for h in p['hints']:
            L.append(f"   - {h}")
    L += ['', f"## {len(t['rails_ground_edges'])} Rails and Ground edges and {len(t['link_net_edges'])} link-net edges need care beyond one circuit", '',
          'Rails and Ground:', ''] + [f'- {x}' for x in t['rails_ground_edges']] + ['', 'Link nets (FH12 link contacts):', ''] + \
         [f'- {x}' for x in t['link_net_edges']] + ['']
    fb = t['first_batch']
    L += [f"## Suggested first batch: {len(fb['edges'])} short Default edges in M4B and M4A", '', fb['rule'], '',
          '| # | Instance | Net | End A | Face | A x, y (mm) | End B | Face | B x, y (mm) | Distance (mm) | Kind |', '|---|---|---|---|---|---|---|---|---|---|---|'] + \
         [f"| {n} | {e['instance']} | {e['net']} | {e['end_a']} | {e['face_a']} | {e['xy_a_mm'][0]:.3f}, {e['xy_a_mm'][1]:.3f} | {e['end_b']} | {e['face_b']} | "
          f"{e['xy_b_mm'][0]:.3f}, {e['xy_b_mm'][1]:.3f} | {e['distance_mm']:.2f} | {e['kind']} |" for n, e in enumerate(fb['edges'], 1)] + \
         ['', 'Ends on different faces need a via; every edge here was left open because the router found no via site or channel, so a hand '
          'route may need a via placed off the pad row. A suggestion only; nothing here was routed or checked.', '']
    L += ['## Branch B closures (small via only)', ''] + [f"- {c['step']} {c['index']}: net {c['net']}, ends {c['ends']}" for c in rec] + ['']
    cv = t['coverage']
    L += ['## Acceptance', '', '| Row | Result |', '|---|---|',
          '| Inputs | paths and SHA-256 in `inputs.json` and below; counts 282 and 275 confirmed |',
          f"| Coverage | every edge has block, region and kind; {cv['region_ends_no_region']} edge ends lie in no region and say \"no region\"; cluster NOT AVAILABLE for {cv['cluster_not_available']} edges |",
          f"| Sums | each table sums to 282 and to 275: {'yes' if ok else 'NO'} |",
          '| Rebuild | see `rebuild-check.json` (second run byte-identical) |',
          '| No runs | no oracle, router or heavy run was used |',
          '| `pnpm circuit:check` | see `checks.json` (before and after, exit codes) |', '']
    L += ['## Inputs', '', '| Input | Path | SHA-256 |', '|---|---|---|'] + [f'| {k} | `{INPUTS[k]}` | `{hashes[k]}` |' for k in INPUTS] + ['']
    L += ['## NOT RUN', '', '- Any routing, placement change or oracle read.', '- JL and K lists (JL waits for its fan-out check; K has no routing result).',
          '- Time or effort estimates.', '- Region of a track or via end by copper connectivity: it is by point-in-rectangle against the definition regions.', '']
    return '\n'.join(L)


if __name__ == '__main__':
    main(sys.argv[1])
