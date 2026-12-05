"""JR pilot 2 stage 0 record: stage0.json, items 1 to 6 (brief Revision 2, DS-307). Host python with shapely.

Usage: s0_assemble.py OUT_DIR START_COMMIT STAGE0.json
Reads the outputs of s0_run.sh in OUT_DIR. Item 6 counts come from s0_counts.py, one script for the base and K.
The sections item6_fh12 and item7_critical_nets (pilot 1's s0_analyze.py on the new base) are carried for stage 2.
Unvalidated draft tooling.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from shapely.geometry import Point, box

ROOT = Path(__file__).resolve().parents[4]
PILOT1_RESULT = ROOT / 'scripts/stack/studies/jr_pilot/result.json'
IC_ROW_MM = 2.0
KNOWN_KEEPOUTS = ('future-output-protection-BCu-31:', 'future-output-protection-BCu-19:', 'future-output-protection-BCu-1:')
KNOWN_PARTS = ('J701701', 'J701901', 'J701801')


def jl(p):
    return json.loads(Path(p).read_text())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def router_entry():
    py = (ROOT / 'scripts/pcbgen/route.py').read_text().split('\n')
    sh = (ROOT / 'scripts/pcbgen/route.sh').read_text()
    hit = lambda pat: [i + 1 for i, l in enumerate(py) if re.search(pat, l)]
    no_fanout, max_passes = hit(r"add_argument\('--no-fanout'"), hit(r"add_argument\('--max-passes'")
    return {'route_sh_passes_arguments': '"$@"' in sh and 'route.py' in sh,
            'no_fanout_flag_lines': no_fanout, 'no_fanout_to_freerouting_lines': hit(r"router\.fanout\.enabled=false"),
            'max_passes_flag_lines': max_passes, 'max_passes_to_freerouting_lines': hit(r"'-mp',str\(max_passes\)"),
            'timeout_lines': hit(r"TIMEOUT DRAFT';exit_code=3"), 'import_lines': hit(r"route_kicad.py','finish'"),
            'resource_bound_lines': hit(r"invalid resource bounds"),
            'reading': 'a session is imported only in route.py after Freerouting exits 0 with output.ses present (route_kicad.py finish); '
                       'exit 124 (time-out) sets TIMEOUT DRAFT, exit 3, and imports nothing; threads above half the CPU count are refused',
            'stop': not (no_fanout and max_passes)}


def classes(pro):
    p = jl(pro)
    return {c['name']: {'track_width_mm': c['track_width'], 'clearance_mm': c['clearance'], 'via_diameter_mm': c['via_diameter'],
                        'via_drill_mm': c['via_drill']} for c in p['net_settings']['classes']}, p['net_settings'].get('netclass_patterns')


def regions(ex, counts):
    d = jl(ROOT / 'design/boards/osc-jack-right.json')
    if 'regions' not in d:
        return {'present': False, 'stop': True}
    inst = []
    for r in d['regions']:
        if r['instance'] not in inst:
            inst.append(r['instance'])
    sheets = counts['boards'][0]['footprint_sheets']
    of = {}
    for ref, sf in sheets.items():
        m = [i for i in inst if re.search(rf'_{re.escape(i)}_JR(-p\d+)?\.kicad_sch$', Path(sf).name)]
        of[ref] = m[0] if len(m) == 1 else None
    nets = {}
    for f in ex['footprints']:
        for p in f['pads']:
            if p['net'] and not p['net'].startswith('unconnected-'):
                nets.setdefault(p['net'], set()).add(of.get(f['ref']))
    block = {n: (next(iter(s)) if len(s) == 1 and None not in s else None) for n, s in nets.items()}
    rows = [{'instance': i, 'rects': [{'side': r['side'], 'rect': r['rect']} for r in d['regions'] if r['instance'] == i],
             'footprints': sum(v == i for v in of.values()), 'nets': sum(v == i for v in block.values())} for i in inst]
    return {'present': True, 'stop': False, 'instances_in_file_order': rows, 'instance_count': len(inst),
            'footprints_in_no_region': sum(v is None for v in of.values()),
            'nets_in_no_region': sum(v is None for v in block.values()), 'nets_total': len(block),
            'membership_rule': "a footprint belongs to the instance named in its schematic sheet file (<family>_<instance>_JR.kicad_sch); "
                               "a net belongs to an instance when every pad on it is on a footprint of that instance; any other net is in no region",
            'net_block': dict(sorted(block.items()))}


def pilot1_open(edges, ex, an):
    i7 = an['item7_critical_nets']
    link = {n['net'] for n in i7['link_nets']['nets']}
    m2 = {s['net'] for s in i7['inverting_nodes_M2']['pad_sets']}
    m3 = {n['net'] for n in i7['jack_pot_nets_M3']['nets']}
    ic = [box(*p['bbox']) for f in ex['footprints'] if f['ref'].startswith('U') for p in f['pads']]
    from shapely.strtree import STRtree
    tree = STRtree(ic)

    def near_ic(xy):
        pt = Point(xy)
        return any(ic[i].distance(pt) <= IC_ROW_MM for i in tree.query(pt.buffer(IC_ROW_MM)))

    def klass(n):
        if n == '-12V':
            return '-12V edge'
        if n in m2:
            return 'inverting nodes (M2)'
        if n in link:
            return 'link nets'
        if n in m3:
            return 'M3 remainders'
        return 'all other nets'

    def need(a, b):
        k = {a['kind'], b['kind']}
        if 'TH' in k or 'via' in k:
            return 'through-hole or via end'
        if k == {'F'}:
            return 'one face, F.Cu'
        if k == {'B'}:
            return 'one face, B.Cu'
        if k == {'F', 'B'}:
            return 'opposite faces (via needed)'
        return 'track end on an inner layer'
    by_class, by_need, cross = {}, {}, {}
    near = 0
    for e in edges['edges']:
        c, nd = klass(e['net']), need(e['a'], e['b'])
        nr = near_ic(e['a']['xy']) or near_ic(e['b']['xy'])
        near += nr
        for dct, key in ((by_class, c), (by_need, nd)):
            x = dct.setdefault(key, {'edges': 0, 'nets': set(), 'end_within_2mm_of_ic_pad': 0})
            x['edges'] += 1
            x['nets'].add(e['net'])
            x['end_within_2mm_of_ic_pad'] += nr
        cross.setdefault(c, {}).setdefault(nd, 0)
        cross[c][nd] += 1
    for dct in (by_class, by_need):
        for x in dct.values():
            x['nets'] = len(x['nets'])
    total = len(edges['edges'])
    p1 = jl(PILOT1_RESULT)['acceptance']['Completion']['evidence']
    return {'source': 'pilot 1 result board from the durable copy jr-pilot/board/ (by SHA256SUMS), edges by s0_edges.py; '
                      'pilot 1 result.json gives per-net counts only',
            'pilot1_result_json_edges': p1['native_unconnected_edges'], 'edges': total, 'board_sha256': edges['board_sha256'],
            'by_class': dict(sorted(by_class.items())), 'by_layer_need': dict(sorted(by_need.items())), 'class_by_layer_need': cross,
            'class_rule': 'first match: -12V net; M2 net; link net; M3 net; else all other nets (net sets from this stage 0 item 7)',
            'ic_pad_row_rule': f'an end within {IC_ROW_MM} mm (plan) of any pad of a U-reference footprint',
            'with_an_end_within_2mm_of_an_ic_pad_row': near, 'share': round(near / total, 4),
            'ds299_neckdown_trigger': {'term': 'open connections mainly at IC pin rows', 'reading': 'more than half have an end within 2 mm of an IC pad',
                                       'met': near * 2 > total}}


def main(o, start, out):
    o = Path(o)
    an = jl(o / 'analysis.json')
    ex = jl(o / 'extract.json')
    counts = jl(o / 'counts.json')
    drc = jl(o / 'drc-base/drc-summary.json')
    before, after = jl(o / 'inputs-before.json'), jl(o / 'inputs-after.json')
    net = (o / 'osc-jack-right.net').read_bytes()
    nodate = re.sub(rb'\n\s*\(date "[^"]*"\)', b'', net, count=1)
    mps = [dict(p, ref=c['ref']) for c in an['item6_fh12']['connectors'] for p in c['mounting_pads']]
    cls, pats = classes(ROOT / '.circuit-cache/jr-pilot2-base/osc-jack-right.kicad_pro')
    item1 = {'inputs_before': before, 'inputs_after_stage0': after,
             'copper': {k: an['item1_copper'][k] for k in ('tracks', 'arcs', 'vias')}, 'zones_unfilled_on_copy': True,
             'mounting_pads': {'count': len(mps), 'on_agnd': sum(p['net'] == 'AGND' for p in mps),
                               'pads': [f"{p['ref']}.{p['pad']}" for p in mps]},
             'drc': {'command': 'kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all (scripts/kicad/run.sh), on a copy',
                     **{k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
                     'error_items': drc['errors'],
                     'error_reading': 'all 14 are items_not_allowed: FH12 footprints J701701, J701901 and J701801 and their AGND lands inside '
                                      'output-protection keep-outs BCu-31, BCu-19 and BCu-1, the three that stage 1 trims; pilot 1 stage 0 probe 0 '
                                      'showed the same 14 on the rule copy'},
             'netlist': {'export': 'kicad-cli sch export netlist through scripts/kicad/run.sh, from the base copy schematic',
                         'sha256_raw': sha(net), 'sha256_without_date_line': sha(nodate), 'bytes': len(net)},
             'expected': {'copper_zero': True, 'mounting_pads_on_agnd': 14, 'parity': 0, 'drc_error_items': 0}}
    item1['matches_brief'] = {'copper_zero': not any(item1['copper'].values()), 'mounting_pads_on_agnd': item1['mounting_pads']['on_agnd'] == 14,
                              'parity_zero': drc['schematic_parity_issues'] == 0, 'drc_error_items_zero': drc['rule_errors'] == 0}
    known = [e for e in drc['errors'] if e['type'] == 'items_not_allowed' and any(k in e['description'] for k in KNOWN_KEEPOUTS)
             and all(any(r in i for r in KNOWN_PARTS) for i in e['items'])]
    item1['coordinator_ruling'] = {'ruling': 'stage 0 accepted (3c2654cf); "DRC error items 0" reads as the 14 known items_not_allowed of '
                                             'J701701/J701901/J701801 against BCu-31/19/1 and nothing else; the gate is stage 1 (0 parity, 0 errors)',
                                   'known_items': len(known), 'other_error_items': drc['rule_errors'] - len(known),
                                   'holds': len(known) == 14 and drc['rule_errors'] == 14}
    st = {'schema_version': 1, 'brief': 'mc04-jr-pilot2-routing-brief-20261201.md Revision 2 (DS-307)', 'status': 'stage 0 inventory; unvalidated draft; limits ASSUMED',
          'start_commit': start, 'base': '.circuit-cache/jr-pilot2-base', 'k_copy': '.circuit-cache/jr-pilot2-k',
          'metrics_path': str((o / 'metrics.json').relative_to(ROOT)) if o.is_absolute() else str(o / 'metrics.json'),
          'item1_base': item1, 'item2_router_entry': router_entry(),
          'item3_class_vias': {'classes': cls, 'patterns': pats,
                               'class_via': {n: [c['via_diameter_mm'], c['via_drill_mm']] for n, c in cls.items()}},
          'item4_regions': regions(ex, counts),
          'item5_pilot1_open': pilot1_open(jl(o / 'pilot1-edges.json'), ex, an),
          'item6_counts': {'rule': counts['rule'],
                           'boards': [{k: v for k, v in b.items() if k != 'footprint_sheets'} for b in counts['boards']],
                           'fh12_link_contacts_jr': counts['boards'][0]['fh12_link_contacts'], 'expected': 118,
                           'k_copy_named': 'mount-agnd mnta-osc-core (the list has a K copy)'},
          'item6_fh12': an['item6_fh12'], 'item7_critical_nets': an['item7_critical_nets'],
          'carried_from_pilot1_analysis': 'item6_fh12 and item7_critical_nets: pilot 1 s0_analyze.py on this base (analysis.json)'}
    Path(out).write_text(json.dumps(st, indent=1) + '\n')
    r = st['item4_regions']
    print(json.dumps({'item1': item1['matches_brief'], 'drc_errors': drc['rule_errors'], 'item2_stop': st['item2_router_entry']['stop'],
                      'item3': st['item3_class_vias']['class_via'], 'regions': r.get('instance_count'), 'no_region_nets': r.get('nets_in_no_region'),
                      'item5': {k: st['item5_pilot1_open'][k] for k in ('edges', 'with_an_end_within_2mm_of_an_ic_pad_row', 'share')},
                      'trigger': st['item5_pilot1_open']['ds299_neckdown_trigger']['met'],
                      'item6': [(b['smd_pins'], b['fh12_link_contacts'], b['native_unconnected_edges']) for b in counts['boards']]}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
