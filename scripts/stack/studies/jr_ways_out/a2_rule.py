"""JR fixed-cap relief trial (DS-340, brief Addendum 1 part A): one limit per row of placement-distance-rule.json.

Usage: a2_rule.py   (any directory; host python). Rewrites placement-distance-rule.json in place (A0's rows kept) with
group, limit_mm and face per row, and exits 1 (STOP) when a group count differs from the Addendum 1 table.
Row groups ("over cap" is A0's over-cap list: distance over the cap or on the other face on the base):
  C1 at or under cap      3.0 mm, same face
  C1 over cap             base distance, face as on base
  C2 at or under cap      5.0 mm, same face
  C2 over cap, same face  base + 1.0 mm (ASSUMED), same face
  C2 over cap, other face base + 1.0 mm (ASSUMED), either face
  C3 reported             no limit; distances reported
Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE / 'placement-distance-rule.json'
TABLE = {'C1 at or under cap': 189, 'C1 over cap': 5, 'C2 at or under cap': 71, 'C2 over cap, same face': 45,
         'C2 over cap, other face': 40, 'C3 reported': 41}
C2_SLACK = 1.0  # DS-340, ASSUMED


def group(r):
    if r['class'] == 'C3':
        return 'C3 reported', None, None
    if r['class'] == 'C1':
        return ('C1 at or under cap', 3.0, 'same face') if r['base_within'] else ('C1 over cap', r['base_mm'], 'as on base')
    if r['base_within']:
        return 'C2 at or under cap', 5.0, 'same face'
    if r['base_same_face']:
        return 'C2 over cap, same face', round(r['base_mm'] + C2_SLACK, 4), 'same face'
    return 'C2 over cap, other face', round(r['base_mm'] + C2_SLACK, 4), 'either'


def main():
    d = json.loads(P.read_text())
    for r in d['rows']:
        r['group'], r['limit_mm'], r['face'] = group(r)
    n = Counter(r['group'] for r in d['rows'])
    diff = {g: {'table': TABLE[g], 'found': n.get(g, 0)} for g in TABLE if n.get(g, 0) != TABLE[g]}
    labels = {'C1 over cap rows at or under 3.0 mm on the other face': sum(1 for r in d['rows'] if r['group'] == 'C1 over cap' and r['base_mm'] <= 3.0),
              'C2 over cap, other face rows at or under 5.0 mm': sum(1 for r in d['rows'] if r['group'] == 'C2 over cap, other face' and r['base_mm'] <= 5.0)}
    d['decision'] = 'DS-339, DS-340'
    d['status'] = 'UNVALIDATED DRAFT; DS-340 trial rule on JR scratch (run C), not adopted'
    d['groups'] = {g: {'rows': n.get(g, 0), 'table': TABLE[g], 'limit': {'C1 at or under cap': '3.0 mm', 'C1 over cap': 'base distance',
                                                                       'C2 at or under cap': '5.0 mm', 'C2 over cap, same face': 'base + 1.0 mm (ASSUMED)',
                                                                       'C2 over cap, other face': 'base + 1.0 mm (ASSUMED)', 'C3 reported': 'none'}[g],
                       'face': {'C1 at or under cap': 'same face', 'C1 over cap': 'as on base', 'C2 at or under cap': 'same face',
                                'C2 over cap, same face': 'same face', 'C2 over cap, other face': 'either', 'C3 reported': 'free'}[g]}
                   for g in TABLE}
    d['group_basis'] = ("'over cap' is A0's over-cap list (distance over the cap, or the other face, on the base); the table's "
                        "'base over the cap' wording also covers rows within the distance on the other face: " + json.dumps(labels))
    d['over_cap_rule'] = 'DS-340: one limit per row (groups); C3 is reported, not capped; M3 reported, not guarded'
    d['other_parts'] = ('all other parts may seat in their own instance regions or in unassigned board area (outline less every '
                        'instance region of that face); seat window: the region box grown by 5.0 mm')
    P.write_text(json.dumps(d, indent=1) + '\n')
    print(json.dumps({'groups': dict(n), 'differs': diff, 'labels': labels}))
    sys.exit(1 if diff else 0)


if __name__ == '__main__':
    main()
