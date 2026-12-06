"""JR fixed-cap relief trial (DS-339): rebuild the copied scripts from scripts/stack/studies/jr_relief_guard/ at SOURCE and
apply the edit table, then write scripts-diff.json. Host python; writes only into this folder.

Copy rule: 'jr-relief-guard' -> 'jr-relief-cap' (scratch under .circuit-cache/jr-relief-cap/) and 'jr_relief_guard' ->
'jr_relief_cap' (script folder). Nothing else is substituted. Each edit has file, source line, old and new text, reason and
class, and must apply exactly once. Classes: 'board data', 'correctness', 'defect fix (DS-339)', 'ruled method change
(DS-339)'. Exit 1 when an edit does not apply exactly once or a change has another class ('other').
Usage: apply_changes.py   (any directory). Unvalidated draft tooling.
"""
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = '739e6255'
SRC = 'scripts/stack/studies/jr_relief_guard'
CLASSES = {'board data': 'a value from the board data', 'correctness': 'output byte-identical with the edit alone',
           'defect fix (DS-339)': 'DS-339: the seat-search touch-tolerance defect is fixed first',
           'ruled method change (DS-339)': 'DS-339 (brief mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md Revision 1)'}
COPY_RULE = [('jr-relief-guard', 'jr-relief-cap'), ('jr_relief_guard', 'jr_relief_cap')]
# study records and study-specific runners of the source folder are not copied
SKIP = {'apply_changes.py', 'result.py', 'durable.sh', 'resume_ds338.sh', 'README.md'}
FIX = 'defect fix (DS-339)'
R_FIX = ('DS-339 defect fix: touch() counts a courtyard gap up to 1e-4 mm as an overlap, but the STRtree query that selects '
         'the parts to test used the bare envelope, so envelopes 2e-14 mm apart were never tested (R8405/U8402 in R1 and R3 '
         'of jr_relief_guard). The query envelope is widened by TOUCH_MM')

EDITS = [
    ('rb_lib.py', "EPS = 1e-6\n", "EPS = 1e-6\nTOUCH_MM = 1e-4  # touch() tolerance; courtyard STRtree queries are widened by it (DS-339 defect fix)\n", R_FIX, FIX),
    ('rb_lib.py', "    return a.distance(b) <= 1e-4\n", "    return a.distance(b) <= TOUCH_MM\n", 'one constant for the tolerance', 'correctness'),
    ('rb_lib.py', "                for o in self.cy_tree[side].query(g):\n", "                for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('rb_lib.py', "            for o in self.cy_tree[side].query(g):\n", "            for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('rb_lib.py', "                for o in self.cy_tree[side].query(hg):\n", "                for o in self.cy_tree[side].query(hg.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('levels.py', "            for o in S.cy_tree[side].query(h):\n", "            for o in S.cy_tree[side].query(h.buffer(L.TOUCH_MM)):\n", R_FIX, FIX),
]


def git_show(p):
    return subprocess.run(['git', 'show', f'{SOURCE}:{p}'], cwd=ROOT, capture_output=True, check=True).stdout.decode()


def main():
    names = subprocess.run(['git', 'ls-tree', '--name-only', SOURCE, SRC + '/'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    files = {}
    for n in names:
        b = Path(n).name
        if b in SKIP or not b.endswith(('.py', '.sh', '.mjs')):
            continue
        t = git_show(n)
        for a, z in COPY_RULE:
            t = t.replace(a, z)
        files[b] = t
    orig = dict(files)
    rows, bad = [], []
    for f, old, new, why, cls in EDITS:
        t = files[f]
        n = t.count(old)
        if n < 1:
            bad.append((f, old[:60], n))
            continue
        line = t[:t.index(old)].count('\n') + 1
        files[f] = t.replace(old, new)
        rows.append({'file': f, 'line': line, 'occurrences': n, 'old': old, 'new': new, 'reason': why, 'class': cls})
    if bad:
        print('STOP: edits that do not apply', bad)
        sys.exit(1)
    other = [r for r in rows if r['class'] not in CLASSES]
    for b, t in files.items():
        (HERE / b).write_text(t)
        if b.endswith('.sh'):
            (HERE / b).chmod(0o755)
    diff = {b: ''.join(difflib.unified_diff(orig[b].splitlines(True), files[b].splitlines(True), b, b)) for b in files if orig[b] != files[b]}
    out = {'status': 'UNVALIDATED DRAFT', 'source_commit': SOURCE, 'source_folder': SRC, 'copy_rule': COPY_RULE, 'skipped_files': sorted(SKIP),
           'classes': CLASSES, 'class_counts': {c: sum(1 for r in rows if r['class'] == c) for c in CLASSES}, 'other': other,
           'files': {b: {'sha256': hashlib.sha256(files[b].encode()).hexdigest(), 'edited': b in diff} for b in sorted(files)},
           'edits': rows, 'diff': diff}
    (HERE / 'scripts-diff.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'files': len(files), 'edits': len(rows), 'class_counts': out['class_counts'], 'other': len(other)}))
    sys.exit(1 if other else 0)


if __name__ == '__main__':
    main()
