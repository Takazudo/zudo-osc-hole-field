"""JR ways out (DS-343, brief Addendum 1) stage 3 and stage 4 figures: open edges by kind and region beside C6 (293) and
stage 2, the removed instances' edges, the tie edges, the change on the remaining regions, and the ties completed. Host
python, desk only.

Usage: s3m_report.py PLAN.json ROUTE_STAGE2_DIR S3M_FINAL.json OUT.json [L10_FINAL.json]   (repository root)
C6 is jr_relief_cap/c6/open-edges-final.json (the C4 board, 8 layers, 293 refilled open edges). Kinds are the sort's
("no via site", "no channel", "other"). A tie edge is an open edge on one of the plan's 75 tie nets; the sort gives such
an edge the region of its net (no S3 instance is in stage 0 item 4 after the move), so ties are counted apart from the
remaining regions; any other open edge whose region is an S3 instance (locked hardware left on JR) is counted apart.
Ties completed: a tie net with no open edge on the final refilled ratsnest; class 7 alone: every class 7
connection of the net completed. Earlier link nets: the same two counts for the link nets that were link nets before the
move. Gate C: at most 140 open edges (ASSUMED). Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ('no via site', 'no channel', 'other')


def by_region(oe, ties=frozenset()):
    out = {}
    for e in oe['edges']:
        r = 'ties' if e['net'] in ties else e['region']
        d = out.setdefault(r, Counter())
        d['open_edges'] += 1
        d[e['sort']] += 1
    return {r: dict(v) for r, v in sorted(out.items())}


def main(plan_p, s2_p, fin_p, out_p, l10_p=None):
    plan = json.loads(Path(plan_p).read_text())
    ties = set(plan['tie_nets'])
    c6 = json.loads((HERE.parent / 'jr_relief_cap/c6/open-edges-final.json').read_text())
    fin = json.loads(Path(fin_p).read_text())
    l10 = json.loads(Path(l10_p).read_text()) if l10_p and Path(l10_p).exists() else None
    rc6, rs3 = by_region(c6), by_region(fin, ties)
    rl = by_region(l10) if l10 else {}
    s3i = plan['instances']
    gone = {r: v for r, v in rc6.items() if r in s3i}
    regions = sorted(set(rc6) | set(rs3) - {'ties'})
    rows = []
    for r in regions:
        rows.append({'region': r, 'C6': rc6.get(r, {}).get('open_edges', 0), 'stage2_10l': rl.get(r, {}).get('open_edges') if l10 else None,
                     'stage3_S3': rs3.get(r, {}).get('open_edges', 0), 'removed': r in s3i,
                     'C6_kinds': {k: rc6.get(r, {}).get(k, 0) for k in KINDS},
                     'stage3_kinds': {k: rs3.get(r, {}).get(k, 0) for k in KINDS}})
    remain = [x for x in rows if not x['removed']]
    rec7 = json.loads((Path(s2_p) / 'rec-7-link.json').read_text())
    by_net = {}
    for c in rec7['connections_list']:
        by_net.setdefault(c['net'], []).append(c['ok'])
    open_nets = Counter(e['net'] for e in fin['edges'])
    st0_links = set()
    c4 = json.loads((HERE.parents[3] / '.circuit-cache/jr-relief-cap/trial/D/jr-L2/stage0.json').read_text())
    for n in c4['item7_critical_nets']['link_nets']['nets']:
        st0_links.add(n['net'])
    earlier = sorted(n for n in st0_links if n not in set(plan['freed_link_nets']) and n not in ties)
    fig = lambda ns: {'nets': len(ns), 'no_open_edge_final': sum(1 for n in ns if not open_nets.get(n)),
                      'class7_all_connections_completed': sum(1 for n in ns if by_net.get(n) and all(by_net[n])),
                      'class7_connections': sum(len(by_net.get(n, [])) for n in ns),
                      'class7_connections_completed': sum(sum(by_net.get(n, [])) for n in ns)}
    tie_edges = [e for e in fin['edges'] if e['net'] in ties]
    # manager rulings for the stage 3 measurement run: class 1 and 2 shortfalls (shortfall-N.json) are tagged and counted
    st0 = json.loads((Path(s2_p).parents[1] / 'stage0.json').read_text())
    pairs = {f"{p['cap']}-{p['ic']}": p for p in st0['item7_critical_nets']['bypass_pairs_M1']['pairs']}
    short = []
    for f in sorted(Path(s2_p).glob('shortfall-*.json')):
        sf = json.loads(f.read_text())
        for it in sf['items']:
            if sf['class'] == 'escapes':
                ends = {it}
                tag = 'tie land without escape' if any(it in v for v in plan['tie_lands'].values()) else 'land without escape'
            else:
                kind, pr = it.split(' ', 1) if it.startswith('link') else ('plane via', it.split(' ', 2)[2])
                p = pairs[pr]
                ends, tag = {f"{p['cap']}.{p['cap_pad']}", f"{p['ic']}.{p['ic_pad']}"}, ('plane via without site' if kind == 'plane via' else 'M1 link without route')
            hit = [e for e in fin['edges'] if e['a']['item'] in ends or e['b']['item'] in ends]
            for e in hit:
                e['tag'] = tag
            short.append({'class': sf['class'], 'item': it, 'tag': tag, 'open_edges_final': len(hit),
                          'note': None if hit else 'no open edge at these pads on the final refilled ratsnest (routed later or joined)'})
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'basis': 'refilled open edges after the swap pass (s3_sort.py); parity against a scratch netlist with the set removed',
           'totals': {'C6': c6['open_edges'], 'stage2_10l': l10['open_edges'] if l10 else None, 'stage3_S3': fin['open_edges']},
           'kinds': {'C6': c6['sort_counts'], 'stage2_10l': l10['sort_counts'] if l10 else None, 'stage3_S3': fin['sort_counts']},
           'removed_instances_edges_gone': {'total': sum(v['open_edges'] for v in gone.values()),
                                            'kinds': {k: sum(v.get(k, 0) for v in gone.values()) for k in KINDS}, 'per_instance': gone},
           'ruled_shortfalls': short,
           'tie_land_without_escape_class7': {n: {'connections': len(by_net.get(n, [])), 'completed': sum(by_net.get(n, []))}
                                              for n in [plan['connectors']['J701901']['pads']['24']]},
           'tie_edges_new': {'total': len(tie_edges), 'kinds': dict(Counter(e['sort'] for e in tie_edges))},
           'non_tie_edges_on_removed_instance_hardware': {'total': sum(x['stage3_S3'] for x in rows if x['removed']),
                                                          'note': 'open edges after the move, not on a tie net, whose first pad end is locked hardware of an S3 instance'},
           'remaining_regions': {'count': len(remain), 'C6': sum(x['C6'] for x in remain), 'stage3_S3': sum(x['stage3_S3'] for x in remain),
                                 'change': sum(x['stage3_S3'] for x in remain) - sum(x['C6'] for x in remain)},
           'ties_completed': fig(sorted(ties)), 'earlier_link_nets': fig(earlier), 'class7': {k: rec7[k] for k in ('connections', 'completed', 'open_by_cause', 'process_sec')},
           'gate_C': {'threshold': 140, 'assumed': True, 'value': fin['open_edges'], 'passed': fin['open_edges'] <= 140},
           'run_S2_after': {'threshold': 100, 'assumed': True, 'eligible': fin['open_edges'] <= 100},
           'regions': rows}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: out[k] for k in ('totals', 'kinds', 'removed_instances_edges_gone', 'ruled_shortfalls', 'tie_land_without_escape_class7', 'tie_edges_new', 'remaining_regions', 'ties_completed', 'earlier_link_nets', 'gate_C')}, indent=0)[:3000])


if __name__ == '__main__':
    main(*sys.argv[1:6])
