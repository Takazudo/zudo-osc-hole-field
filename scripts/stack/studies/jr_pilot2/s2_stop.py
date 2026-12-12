"""JR pilot 2 stage 2 STOP record (brief Revision 2, DS-307, STOPs: "An inverting node cannot be completed under rungs 1
to 3. List every pad with its distance and face."). Host python, read only.

Usage: s2_stop.py STAGE2_DIR CRITICAL.json OUT_STOP.json
Lists every pad of every incomplete M2 node (distance from pad centre to the inverting-input pin centre, face, rung tried,
result), the s2_m2diag.py result for each open pad, the stacked rail-pin pairs that involve an open node's pads, the
nodes' placement requests (pads over 10 mm) and the -12V In3.Cu islands left after class 4.
"""
import json
import sys
from pathlib import Path


def main(s2, crit_p, out_p):
    s2 = Path(s2)
    rec = json.loads((s2 / 'rec-4-m2.json').read_text())
    diag = {(x['node'], x['pad']): x['with rail plan keep-out'] for x in json.loads((s2 / 'm2diag.json').read_text())}
    crit = json.loads(Path(crit_p).read_text())
    stacked = crit['class_records']['rails']['stacked_pairs_placement_requests']
    nodes = []
    for n in rec['nodes']:
        if n['complete']:
            continue
        pads = []
        for x in n['pads']:
            p = {k: x.get(k) for k in ('pad', 'distance_mm', 'face', 'pin_face', 'rung', 'ok', 'method', 'rung3_reason')}
            if x.get('ok') is False:
                g = diag.get((n['amp_pin'], x['pad']))
                p['any_path_diagnostic'] = g
                p['finding'] = ('no path on any signal layer with any number of vias (search exhausted): enclosed on this board'
                                if g and not g['connected'] else
                                f"a path exists only outside rung 3 ({g['vias']} vias, layers {', '.join(g['layers'])})" if g else 'not diagnosed')
            p['stacked_rail_pins'] = [s['rail_pad'] for s in stacked if s['inverting_node_pad'] in (x['pad'], n['amp_pin'])]
            pads.append(p)
        nodes.append({'amp_pin': n['amp_pin'], 'net': n['net'], 'source_net': n.get('source_net'), 'pin_face': n['pin_face'], 'pads': pads,
                      'open_pads': sum(1 for p in pads if p['ok'] is False)})
    isl = crit['minus12v_in3_islands'].get('after 4', {}).get('islands', [])
    res = {'schema_version': 1, 'status': 'STOP at stage 2 class 4 (inverting nodes, M2); unvalidated draft',
           'brief_stop': 'An inverting node cannot be completed under rungs 1 to 3. List every pad with its distance and face.',
           'nodes_total': len(rec['nodes']), 'nodes_complete': len(rec['nodes']) - len(nodes), 'nodes_open': len(nodes),
           'open_pads': sum(n['open_pads'] for n in nodes), 'rung_counts_all_nodes': rec['rung_counts'],
           'open_nodes': nodes,
           'placement_requests_over_10mm': rec['placement_requests'],
           'minus12v_in3_islands_after_class4': [{'area_mm2': i['area_mm2'], 'bbox_mm': i['bbox_mm'], 'holds_minus12v_items': i.get('needs_join'),
                                                  'items': len(i.get('minus12v_items', []))} for i in isl],
           'not_done_after_stop': ['joining the -12V In3.Cu islands that hold -12V items (M2 term)', 'stage 2 replay', 'stage 2b',
                                   'branch B', 'branch A', 'result board, pictures, durable copy']}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('nodes_open', 'open_pads', 'nodes_complete')}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
