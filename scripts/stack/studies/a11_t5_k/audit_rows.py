"""Addendum 11 T5 (DS-339, DS-340, DS-401): audit every DS-339 row on K that has a moved end, from the planner's moves.

Usage: audit_rows.py MOVES.json PLAN.json OUT.json
A row is measured on the final poses (model.pose of each move) against its cap: a row within its cap on the base
stays within the cap (same face where the base is same face); a row over its cap on the base falls under DS-340
(C1 not growing, C2 within base + 1.0 mm); an S3 row is at the cap; a C2 row of a DS-401 compromise part is recorded
up to 10.0 mm. A row of a part the planner returned (unseated) is listed as returned. Anything else is a FAIL.
Scratch study; unvalidated draft.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

MOVES, PLAN, OUT = sys.argv[1:4]
mv = json.loads(Path(MOVES).read_text())['moves']
plan = json.loads(Path(PLAN).read_text())
COMP = ('U2115', 'U8110', 'U2209', 'U2216', 'U2316', 'D8414', 'RV5105', 'D5222', 'D5227', 'U116', 'U213', 'U215')
S3 = set(M.staged())
returned = set(plan['unseated'])
base = dict(M.parts)
final = dict(M.parts)
for ref, m in mv.items():
    final[ref] = M.pose(M.parts[ref], m['dx'], m['dy'], m['flip'], m['rot'])
rows = M.group_rows(list(final))
out = {'ok': 0, 'ds340': [], 'compromise': [], 'returned': [], 'fail': [], 's3_unmoved_rows': 0}
for row in sorted(rows, key=str):
    a, b_ = row[1], row[3]
    if a not in mv and b_ not in mv:
        if a in S3 or b_ in S3:
            out['s3_unmoved_rows'] += 1
        continue
    d, same = M.row_dist(final, row)
    b, bsame = M.row_dist(base, row)
    rec = {'class': row[0], 'part': b_, 'partner': a, 'pin': row[2], 'distance_mm': round(d, 3), 'cap_mm': row[4],
           'base_mm': round(b, 3), 'same_face': same, 'same_face_on_base': bsame}
    if a in returned or b_ in returned:
        out['returned'].append(rec)
        continue
    waived = a == 'RV5105' or b_ == 'RV5105'
    if row[0] == 'C2' and (a in COMP or b_ in COMP):
        rec['bound_mm'] = 10.0
        ok = d <= 10.0 + 1e-9 and (same or not bsame or waived)
        if ok and d <= row[4] + 1e-9:
            out['ok'] += 1
        else:
            (out['compromise'] if ok else out['fail']).append(rec)
        continue
    s3row = a in S3 or b_ in S3
    if s3row or (b <= row[4] + 1e-9 and (bsame or row[0] == 'C1')):
        ok = d <= row[4] + 1e-9 and (same or not (bsame or s3row))
        if ok:
            out['ok'] += 1
        else:
            out['fail'].append(rec)
        continue
    cap = max(row[4], b) if row[0] == 'C1' else max(row[4], b + 1.0)
    rec['ds340_bound_mm'] = round(cap, 3)
    ok = d <= cap + 1e-9 and (same or not bsame)
    (out['ds340'] if ok else out['fail']).append(rec)
out['counts'] = {k: (v if isinstance(v, int) else len(v)) for k, v in out.items() if k != 'counts'}
Path(OUT).write_text(json.dumps(out, indent=1) + '\n')
print(out['counts'])
