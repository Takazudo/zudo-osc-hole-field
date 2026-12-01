"""JR pilot 2 prefan.json: the stage 2b record (brief Revision 3, DS-309) from the preparation folder and its replay.
Host python.

Usage: s2b_publish.py PREP REPLAY OUT.json
Reads PREP/stage2b (rec-7-prefan.json, drc-7, critical-check.json, islands-7.json, the join after it when present, counts-common.json,
edges-common.json, files.sha256) and compares the proposal, the common base and the critical set record with REPLAY's
byte for byte. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def main(prep, rep, out):
    s, r = Path(prep) / 'stage2b', Path(rep) / 'stage2b'
    rec = json.loads((s / 'rec-7-prefan.json').read_text())
    drc = json.loads((s / 'drc-7/drc-summary.json').read_text())
    cc = json.loads((s / 'critical-check.json').read_text())
    isl = json.loads((s / 'islands-7.json').read_text())
    join = json.loads((s / 'rec-7j-join12.json').read_text()) if (s / 'rec-7j-join12.json').exists() else None
    isl_j = json.loads((s / 'islands-7j.json').read_text()) if (s / 'islands-7j.json').exists() else None
    drc_j = json.loads((s / 'drc-7j/drc-summary.json').read_text()) if (s / 'drc-7j/drc-summary.json').exists() else None
    counts = json.loads((s / 'counts-common.json').read_text())['boards'][0]
    edges = json.loads((s / 'edges-common.json').read_text())
    files = ['prop-7-prefan.json'] + (['prop-7j-join12.json'] if join else []) + [ 'rec-7-prefan.json', 'board-common.kicad_pcb', 'critical-common.json', 'edges-common.json']
    replay = {f: {'prep': sha(s / f), 'replay': sha(r / f)} for f in files}
    for f, v in replay.items():
        if f == 'edges-common.json' and v['replay']:
            # the edge record names its board path; compare without it
            a, b = (json.loads((x / f).read_text()) for x in (s, r))
            a.pop('board'), b.pop('board')
            v['basis'] = 'JSON without the board path'
            v['byte_identical'] = a == b
        else:
            v['byte_identical'] = v['prep'] is not None and v['prep'] == v['replay']
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot2-routing-brief-20261201.md Revision 3 (DS-309)', 'status': 'UNVALIDATED DRAFT',
           'rule': rec['rule'], 'max_via_beyond_pad_edge_mm': rec['max_via_beyond_pad_edge_mm'], 'limit': rec['limit'],
           'turn_order_deg': rec['turn_order_deg'], 'length_step_mm': rec['length_step_mm'],
           'ratsnest_ends': rec['ratsnest_ends'], 'set_size': rec['set_size'], 'vias_placed': rec['vias_placed'], 'pins_not_placed': rec['pins_not_placed'],
           'not_placed_by_reason': rec['not_placed_by_reason'], 'segments': rec['segments'], 'vias': rec['vias'],
           'drc': {k: drc[k] for k in ('rule_errors', 'schematic_parity_issues', 'per_type')},
           'critical_unchanged': cc['present_unchanged'] == cc['critical'] and not cc['missing_by_uuid'] and not cc['changed'],
           'critical_check': {k: cc[k] for k in ('critical', 'present_unchanged')},
           'minus12v_In3_islands': {'after_prefan': {'count': isl['count'], 'needing_join': isl['needing_join']},
                                    'join': join and {k: join[k] for k in ('islands', 'segments', 'vias', 'failed')},
                                    'drc_after_join': drc_j and {k: drc_j[k] for k in ('rule_errors', 'schematic_parity_issues')},
                                    'after_join': isl_j and {'count': isl_j['count'], 'needing_join': isl_j['needing_join']}},
           'common_base': {'board_sha256': sha(s / 'board-common.kicad_pcb'), 'native_open_edges': edges['native_unconnected_edges'],
                           'smd_pins': {k: v for k, v in counts.items() if k.startswith('smd')}},
           'replay': replay, 'replay_byte_identical': all(v['byte_identical'] for v in replay.values()),
           'not_placed': rec['not_placed'], 'placed': rec['placed']}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('set_size', 'vias_placed', 'pins_not_placed', 'not_placed_by_reason', 'critical_unchanged', 'replay_byte_identical')}
                     | {'open_edges': edges['native_unconnected_edges']}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
