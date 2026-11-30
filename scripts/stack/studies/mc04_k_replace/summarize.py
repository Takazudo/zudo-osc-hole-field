"""Compact summary of one candidate: plan rounds, DRC counts, pose verification, C1-C8 figures. Host Python.
Usage: summarize.py RUN_DIR BOARD_DIR [OUT.json]"""
import json
import sys
from collections import Counter
from pathlib import Path


def main(run, board, out=None):
    run, board = Path(run), Path(board)
    plan = json.loads((run / 'plan-draft.json').read_text())
    poses = json.loads((run / 'poses.json').read_text())
    drc = json.loads((board / 'drc.json').read_text())
    ver = json.loads((board / 'pose-verify.json').read_text())
    m = json.loads((board / 'metrics.json').read_text())
    vt = Counter(v['type'] for v in drc['violations'])
    s = {
        'kicad_version': drc.get('kicad_version'),
        'rounds': [(r['round'], r['parts_outside_their_area'], r['unplaced']) if 'round' in r else r for r in plan.get('rounds', [])],
        'placement_how': plan['placement_how'],
        'parts_posed': len(poses['poses']), 'unplaced': poses['unplaced'], 'flipped': len(poses['flipped']),
        'unlocked': len(poses['unlocked']),
        'drc_violation_types': dict(vt), 'drc_unconnected_items': len(drc['unconnected_items']),
        'drc_schematic_parity_items': len(drc['schematic_parity']),
        'courtyards_overlap': [[i['description'] for i in v['items']] for v in drc['violations'] if v['type'] == 'courtyards_overlap'],
        'pth_inside_courtyard': vt.get('pth_inside_courtyard', 0),
        'pose_verify': {k: ver[k] for k in ('pads_compared', 'worst_mm', 'mismatches', 'pass')},
        'C1': {k: (len(v) if isinstance(v, list) else v) for k, v in m['C1'].items()},
        'C3': {k: (len(v) if isinstance(v, list) else v) for k, v in m['C3'].items()},
        'C3_hits': m['C3']['hits'],
        'C4': {k: (len(v) if isinstance(v, list) else v) for k, v in m['C4'].items()},
        'M1': {'pairs': m['C6']['M1']['pairs'], 'met': m['C6']['M1']['met']},
        'M2': {'pads': m['C6']['M2']['pads'], 'met': m['C6']['M2']['met']},
        'today': m['C6']['today'],
        'C7': m['C7'],
        'PD20': m['PD20'],
        'protected': {'grow': m['protected_nets']['grow'], 'over_C_lim': m['protected_nets']['over_C_lim']},
        'goals_roles': m['goals'].get('role_pad_to_owner_pin_mm'),
    }
    if 'outside_area_geometric' in m:
        s['run2'] = {'ics_outside_their_area_placer': plan.get('ics_outside_their_area'),
                     'spilled_passives_counted': plan.get('spilled_passives'),
                     'outside_area_geometric': {k: v for k, v in m['outside_area_geometric'].items() if not k.endswith('refs')},
                     'C3_independent': {'pass': m['C3']['independent']['pass'], 'hits': len(m['C3']['independent']['hits'])},
                     'nets_on_both_faces': m['nets_on_both_faces'],
                     'M2_unmet_by_class': {k: {'count': v['count'], 'other_face': v['other_face']} for k, v in m['C6']['M2']['unmet_by_class'].items()},
                     'M1_unmet': [{k: x.get(k) for k in ('cap', 'ic', 'distance_mm', 'blocked_by')} for x in m['C6']['M1']['unmet']],
                     'ics_not_at_angle_0': sorted(r for r, v in poses['poses'].items() if r.startswith('U') and v[2] % 360 not in (0, 180)
                                                  and plan['how'].get(r) != 'fixed (locked)')}
    txt = json.dumps(s, indent=1)
    if out:
        Path(out).write_text(txt + '\n')
    print(txt)


if __name__ == '__main__':
    main(*sys.argv[1:4])
