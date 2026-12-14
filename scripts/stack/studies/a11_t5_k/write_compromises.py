"""Addendum 11 T5 (DS-401 (2)): write the record of the T5 compromise rows that the E20 package lists.

Usage (repository root): python3 write_compromises.py PLAN_K.json AUDIT_ROWS_K.json FRONT_MOVES.json... OUT.json
From the K planner record (plan-k.json `compromise`, `unseated`) and the K row audit (audit_rows.py): per seated
named part, its group, followers, seating stage, worst overage and every C2 row over its 5.0 mm cap (part, partner,
pin, distance, cap, the 10.0 mm bound); RV5105's in-plane distance to the U5109 pin; the parts returned alone; the
rows that already missed their cap on the base and stay within the DS-340 bound; the front-board parts the front
re-seat left unseated. Electrical effect NOT RUN; T9 reports the routed lengths. Scratch study writer; unvalidated
draft.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
plan_path, audit_path, *fronts, out_path = sys.argv[1:]
plan = json.loads(Path(plan_path).read_text())
audit = json.loads(Path(audit_path).read_text())
NAMED = ('U2115', 'U8110', 'U2209', 'U2216', 'U2316', 'D8414', 'RV5105', 'D5222', 'D5227', 'U116', 'U213', 'U215')
rel = lambda p: str(Path(p).resolve().relative_to(ROOT))  # noqa: E731
seated = []
for ref in NAMED:
    c = plan['compromise'].get(ref)
    if c is None:
        continue
    if not c['within_bound']:
        raise SystemExit(f'STOP: {ref} is seated beyond the 10.0 mm bound or its face rule')
    seated.append({'part': ref, 'group': c['group'], 'followers': c.get('followers', []), 'seated_by': c['seated_by'],
                   'worst_overage_mm': c['worst_overage_mm'], 'rows_over_cap': c['rows_over_cap']})
rv = next((r for s in seated if s['part'] == 'RV5105' for r in s['rows_over_cap']), None)
returned = []
for ref in plan['unseated']:
    returned.append({'part': ref, 'named': ref in NAMED, 'reason': 'no legal site with every C2 row within 10.0 mm '
                     'and on the same face where the base is (bypass capacitors with the IC, C1 hard); returned alone',
                     'placed_at': 'a legal site with its rows not met (planner fallback), off every static obstacle',
                     'rows_not_met': plan['unseated_fallback'].get(ref, [])})
front = []
for path in fronts:
    m = json.loads(Path(path).read_text())
    front.append({'board': m['board'], 'named': len(m['named']), 'moved': len(m['moves']), 'unseated': m['unseated'],
                  'source': rel(path)})
doc = {
    'schema_version': 1,
    'kind': 'T5 compromise record',
    'decision': 'DS-401 (1), DS-401 (2), DS-340',
    'status': 'recorded compromises for the E20 package; electrical effect NOT RUN; T9 reports the routed lengths; '
              'unvalidated draft; #318 HOLD',
    'package': 'E20',
    'rule': 'C1 stays hard (bypass capacitors with their IC, within 3.0 mm, same face); for the nine named parts each '
            'C2 row over 5.0 mm is recorded up to the 10.0 mm bound, a row beyond it returns that part alone; RV5105 '
            'stays on the rear face with its same-face term waived and its in-plane distance to the U5109 pin measured '
            'against 5.0 mm',
    'source': {'plan': rel(plan_path), 'rows_audit': rel(audit_path)},
    'compromises': seated,
    'rv5105_in_plane': rv,
    'returned_alone': returned,
    'ds340_rows': audit['ds340'],
    'front_reseat': front,
    'counts': {'named': len(NAMED), 'seated_compromises': len(seated),
               'rows_over_cap': sum(len(s['rows_over_cap']) for s in seated),
               'max_row_mm': max((r['distance_mm'] for s in seated for r in s['rows_over_cap']), default=0.0),
               'returned_alone': len(returned), 'ds340_rows': len(audit['ds340'])},
}
Path(out_path).write_text(json.dumps(doc, indent=1) + '\n')
print(doc['counts'])
