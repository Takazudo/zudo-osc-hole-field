"""JR ways out (DS-342): rebuild the copied scripts from scripts/stack/studies/jr_relief_cap/ at SOURCE and apply the edit
table, then write scripts-diff.json. Host python; writes only into this folder.

Copy rule: 'jr-relief-cap' -> 'jr-ways-out' (scratch under .circuit-cache/jr-ways-out/) and 'jr_relief_cap' ->
'jr_ways_out' (script folder). Nothing else is substituted. Each edit has file, old and new text, reason and class, and
must apply at least once (every occurrence is replaced). Classes: 'adaptation', 'ruled method change (DS-342)', 'ruled method change (DS-343)', 'manager ruling (stage 3 measurement run)'.
Exit 1 when an edit does not apply or a change has another class ('other').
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
SOURCE = 'b6ee8b42'
SRC = 'scripts/stack/studies/jr_relief_cap'
CLASSES = {'adaptation': 'a folder name or a layer-count lookup; no routing or check decision changes on 6 or 8 layers',
           'ruled method change (DS-342)': 'DS-342 (brief mc04-jr-ways-out-brief-20261207.md Revision 1, stage 2: 10 layers)',
           'ruled method change (DS-343)': 'DS-343 (brief Addendum 1, stage 3: S3 removed; parity against a scratch netlist with '
                                           'the set removed; link land counts from the stage 0 record)',
           'manager ruling (stage 3 measurement run)': 'manager ruling for the stage 3 measurement run (not a DS row): class 1 '
                                                       'completeness relaxed for one tie land, J701901.24; then any class 1 or 2 shortfall of 3 items or fewer'}
COPY_RULE = [('jr-relief-cap', 'jr-ways-out'), ('jr_relief_cap', 'jr_ways_out')]
SKIP = {'apply_changes.py', 'README.md'}
# files of this study with no source in jr_relief_cap are not touched: s3m_*.py, s1*_*.py, s10_make.py, l10_run.sh, s3m_run.sh
ADAPT = 'adaptation'
L10 = 'ruled method change (DS-342)'
R10 = ('DS-342 stage 2: the 10-layer branch (10l): signals F.Cu, In2.Cu, In3.Cu, In6.Cu, In7.Cu, In8.Cu, B.Cu; AGND In1.Cu, '
       '-12V In4.Cu and +12V In5.Cu planes kept; link layer cost of In7.Cu and In8.Cu as In6.Cu (2.0, ASSUMED)')
M3 = 'ruled method change (DS-343)'
RUL = 'manager ruling (stage 3 measurement run)'
RULING = ('manager rulings for the stage 3 measurement run (not DS rows): a class 1 or 2 shortfall of at most JRW_SHORT_MAX '
          'items (3) is accepted and listed in shortfall-N.json; more is a STOP')
R3P = ('DS-343 stage 3: with JRW_PARITY_PLAN set, the parity half of the gate is s3m_parity.py (parity against a scratch '
       'netlist with the set removed); DRC errors still must be 0; unset, the gate is unchanged')
R3C = ('DS-343 stage 3: the class 1 and 2 completeness counts (280 lands, 118 signal vias, 194 M1 pairs) read from the '
       'stage 0 record; on an unchanged board they are the same numbers')
OLDG = "python3 -c \"import json,sys; s=json.load(open('$S/drc-{L}/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)\""
NEWG = ("{{ if [[ -n ${{JRW_PARITY_PLAN:-}} ]]; then python3 -c \"import json,sys; sys.exit(1 if json.load(open('$S/drc-{L}/drc-summary.json'))['rule_errors'] else 0)\" "
        "&& python3 $D/s3m_parity.py \"$S/drc-{L}/drc-summary.json\" \"$JRW_PARITY_PLAN\" \"$S/parity-{L}.json\" | tail -3; else " + OLDG + "; fi; }}")
ROLE = "S.roles({6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()])"

EDITS = [
    ('stack.py', "    assert stack in ('6l', '8l'), stack\n", "    assert stack in ('6l', '8l', '10l'), stack\n", R10, L10),
    ('stack.py', "    return {k: v for k, v in locals().items() if k.isupper()}\n",
     "    if stack == '10l':   # DS-342: two signal layers added after In6.Cu; planes as 8l\n"
     "        CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu', 'B.Cu']\n"
     "        SIGNAL_LAYERS = ['F.Cu', 'In2.Cu', 'In3.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu', 'B.Cu']\n"
     "        INNER = ['In2.Cu', 'In3.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu']\n"
     "        LINK_COST = {**LINK_COST, 'In7.Cu': 2.0, 'In8.Cu': 2.0}\n"
     "    return {k: v for k, v in locals().items() if k.isupper()}\n", R10, L10),
    ('s2_islands.py', "    ROLE = S.roles('8l' if b.GetCopperLayerCount() == 8 else '6l')", "    ROLE = " + ROLE, R10, L10),
    ('s2_islands.py', "'stack': '8l' if b.GetCopperLayerCount() == 8 else '6l'",
     "'stack': {6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()]", R10, L10),
    ('s2_joins.py', "    stack = '8l' if b.GetCopperLayerCount() == 8 else '6l'",
     "    stack = {6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()]", R10, L10),
    ('s3_figures.py', "S.roles('8l' if board.GetCopperLayerCount() == 8 else '6l')",
     "S.roles({6: '6l', 8: '8l', 10: '10l'}[board.GetCopperLayerCount()])", R10, L10),
    ('s2_run.sh', '[[ $JR4_STACK == 6l || $JR4_STACK == 8l ]] || { echo "bad JR4_STACK" >&2; exit 2; }',
     '[[ $JR4_STACK == 6l || $JR4_STACK == 8l || $JR4_STACK == 10l ]] || { echo "bad JR4_STACK" >&2; exit 2; }', R10, L10),
    ('s2_run.sh', '[[ $JR4_STACK == 8l ]] || { echo "JR pilot 6 runs on eight layers only" >&2; exit 2; }',
     '[[ $JR4_STACK == 8l || $JR4_STACK == 10l ]] || { echo "runs on eight or ten layers only" >&2; exit 2; }', R10, L10),
    ('s2b_run.sh', 'export JR4_STACK=8l\n', 'export JR4_STACK=${JR4_STACK:-8l}\n', R10, L10),
    ('s3_pictures.sh', '[[ ${JR4_STACK:-6l} == 8l ]] && LAYERS="F.Cu In1.Cu In2.Cu In3.Cu In4.Cu In5.Cu In6.Cu B.Cu"',
     '[[ ${JR4_STACK:-6l} == 8l ]] && LAYERS="F.Cu In1.Cu In2.Cu In3.Cu In4.Cu In5.Cu In6.Cu B.Cu"\n'
     '[[ ${JR4_STACK:-6l} == 10l ]] && LAYERS="F.Cu In1.Cu In2.Cu In3.Cu In4.Cu In5.Cu In6.Cu In7.Cu In8.Cu B.Cu"', R10, L10),
    ('s2_run.sh', OLDG.format(L='$1'), NEWG.format(L='$1'), R3P, M3),
    ('s2b_run.sh', OLDG.format(L='s'), NEWG.format(L='s'), R3P, M3),
    ('s2_run.sh', 'python3 - "$S/rec-$n-$c.json" "$c" <<\'PY\'', 'python3 - "$S/rec-$n-$c.json" "$c" "$ST0" <<\'PY\'', R3C, M3),
    ('s2_run.sh', "r = json.load(open(sys.argv[1]))\n",
     "r = json.load(open(sys.argv[1]))\nst = json.load(open(sys.argv[3]))\n"
     "NL = sum(c['lands'] for c in st['item6_fh12']['connectors']); NS = sum(c['signal_lands'] for c in st['item6_fh12']['connectors'])\n"
     "NP = len(st['item7_critical_nets']['bypass_pairs_M1']['pairs'])\n", R3C, M3),
    ('s2_run.sh', "len(r['lands']) == 280 and sum(1 for l in r['lands'] if l['kind'] == 'signal' and l.get('via')) == 118",
     "len(r['lands']) == NL and sum(1 for l in r['lands'] if l['kind'] == 'signal' and l.get('via')) == NS", R3C, M3),
    ('s2_run.sh', "len(r['pairs']) == 194", "len(r['pairs']) == NP", R3C, M3),
    ('s2_run.sh', "    ok = not r['failed'] and len(r['lands']) == NL and sum(1 for l in r['lands'] if l['kind'] == 'signal' and l.get('via')) == NS\n",
     "    # JRW_SHORT_MAX (manager rulings, stage 3 measurement run): up to that many items may fall short; unset, unchanged\n"
     "    short = [f\"{f['ref']}.{f['land']}\" for f in r['failed']]\n"
     "    sig = sum(1 for f in r['failed'] if f['kind'] == 'signal')\n"
     "    ok = len(short) <= MAXS and len(r['lands']) == NL and sum(1 for l in r['lands'] if l['kind'] == 'signal' and l.get('via')) == NS - sig\n",
     RULING, RUL),
    ('s2_run.sh', "    ok = not r['link_failed'] and not r['via_failed'] and len(r['pairs']) == NP\n",
     "    short = [f'link {x}' for x in r['link_failed']] + [f'plane via {x}' for x in r['via_failed']]\n"
     "    ok = len(short) <= MAXS and len(r['pairs']) == NP\n", RULING, RUL),
    ('s2_run.sh', "print('class complete' if ok else 'class INCOMPLETE')\n",
     "if short:\n    print('shortfall', len(short), 'accepted' if ok else 'over the ruling', short)\n"
     "    json.dump({'class': sys.argv[2], 'max': MAXS, 'items': short, 'accepted': ok}, open(sys.argv[1].replace('/rec-', '/shortfall-'), 'w'))\n"
     "print('class complete' if ok else 'class INCOMPLETE')\n", RULING, RUL),
    ('s2_run.sh', "import json, sys\nr = json.load(open(sys.argv[1]))\nst = ", "import json, os, sys\nr = json.load(open(sys.argv[1]))\nst = ",
     'manager ruling for the stage 3 measurement run: os for JRW_SHORT_MAX', RUL),
    ('s2_run.sh', "NP = len(st['item7_critical_nets']['bypass_pairs_M1']['pairs'])\n",
     "NP = len(st['item7_critical_nets']['bypass_pairs_M1']['pairs'])\nMAXS = int(os.environ.get('JRW_SHORT_MAX', '0'))\n", RULING, RUL),
]


def main():
    names = subprocess.run(['git', 'ls-tree', '--name-only', SOURCE, SRC + '/'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    files = {}
    for n in names:
        b = Path(n).name
        if b in SKIP or not b.endswith(('.py', '.sh', '.mjs')):
            continue
        t = subprocess.run(['git', 'show', f'{SOURCE}:{n}'], cwd=ROOT, capture_output=True, check=True).stdout.decode()
        for a, z in COPY_RULE:
            t = t.replace(a, z)
        files[b] = t
    orig = dict(files)
    rows, bad = [], []
    for f, old, new, why, cls in EDITS:
        t = files[f]
        n = t.count(old)
        if n < 1:
            bad.append((f, old[:60]))
            continue
        files[f] = t.replace(old, new)
        rows.append({'file': f, 'line': t[:t.index(old)].count('\n') + 1, 'occurrences': n, 'old': old, 'new': new, 'reason': why, 'class': cls})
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
