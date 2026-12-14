#!/usr/bin/env python3
"""Addendum 11 T3 (DS-389, R7): every value fixings.py changes in design/stack/fixings/fixing-sites.json, with its cause.

Three generations of scripts/stack/fixings/fixings.py are compared:
- retained: fixing-sites.json as last regenerated (RETAINED_AT);
- base: a fresh generation on BASE (the tree before the T3 sleeve change), in a temporary worktree;
- current: a fresh generation on this tree (the DS-385 sleeve set, the site-plan post and the verdict rule).
The retained -> base changes are attributed by a replay: BASE with the board and partition inputs of RETAINED_AT
swapped in reproduces the retained file except its provenance, so every such change is caused by those input
changes. The base -> current changes are caused by the T3 edits named in CAUSES. A change in neither class is a STOP.

    python3 scripts/stack/studies/a11_t3_5b/fixings_changes.py          # write records/fixings-changes.json
Unvalidated draft tooling; nothing adopted; #318 HOLD.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = HERE / 'records/fixings-changes.json'
RETAINED_AT = '73771f3f'
BASE = 'd874b46e'
SWAPPED = ['boards/osc-core/osc-core.kicad_pcb', 'boards/osc-jack-left/osc-jack-left.kicad_pcb',
           'boards/osc-jack-right/osc-jack-right.kicad_pcb', 'boards/osc-stage-optical/osc-stage-optical.kicad_pcb',
           'design/partition/partition.json']
# P was read from the routed draft at RETAINED_AT and from the synced layout board since 5c53fafc (DS-376, DS-377)
SWAPPED_AS = {'boards/osc-control/osc-control-layout.kicad_pcb': 'boards/osc-control/osc-control-routed-draft.kicad_pcb'}
INPUT_CAUSE = ('board and partition inputs changed since %s: FA stage 1c syncs of the tracked boards (DS-376, DS-377), '
               'the P reader moved to the synced layout board (5c53fafc), the Addendum 11 T2 S3 relocation of 357 JR '
               'parts to K (DS-344, DS-387); replay: these inputs at %s reproduce the retained file' % (RETAINED_AT, RETAINED_AT))
CAUSES = {
    'sleeves': 'DS-383 (2), DS-385, DS-389: ruled-list.json sleeves are the DS-385 set; SLV-U1 retired, SLV-R1 (159, 38) '
               'active (reserve emptied)',
    'post': 'DS-385, DS-389: joint-design.json POWER-P-AGND3 at the site-plan post (110.0, 175.0), was (110.0, 174.5)',
    'verdict': 'DS-389: SLV-R1 keeps its true verdict until the T4 move of U8103; fixings.py counts undecided part moves '
               '(ruled_move_findings) in the verdict and reports the retired list',
}
GEN = ("import sys, json; sys.path.insert(0, 'scripts/stack/fixings'); import fixings; d, _ = fixings.generate(); "
       "sys.stdout.write(fixings.render(d))")


def generate(tree):
    return json.loads(subprocess.run([sys.executable, '-c', GEN], cwd=tree, check=True, capture_output=True,
                                     text=True).stdout)


def in_worktree(commit, swap=False):
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / 'wt'
        subprocess.run(['git', '-C', str(ROOT), 'worktree', 'add', '--detach', '-q', str(wt), commit], check=True)
        try:
            if swap:
                for p in SWAPPED:
                    (wt / p).write_bytes(subprocess.run(['git', '-C', str(ROOT), 'show', '%s:%s' % (RETAINED_AT, p)],
                                                        check=True, capture_output=True).stdout)
                for p, src in SWAPPED_AS.items():
                    (wt / p).write_bytes(subprocess.run(['git', '-C', str(ROOT), 'show', '%s:%s' % (RETAINED_AT, src)],
                                                        check=True, capture_output=True).stdout)
            return generate(wt)
        finally:
            subprocess.run(['git', '-C', str(ROOT), 'worktree', 'remove', '--force', str(wt)], check=True)


def diff(a, b, p=''):
    out = []
    if type(a) is not type(b):
        return [(p, a, b)]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((p + '/' + k, a.get(k), b.get(k)))
            else:
                out += diff(a[k], b[k], p + '/' + k)
    elif isinstance(a, list):
        if all(isinstance(x, dict) and 'id' in x for x in a + b) and (a or b):
            A, B = {x['id']: x for x in a}, {x['id']: x for x in b}
            for k in sorted(set(A) | set(B)):
                if k not in A or k not in B:
                    out.append(('%s[%s]' % (p, k), A.get(k), B.get(k)))
                else:
                    out += diff(A[k], B[k], '%s[%s]' % (p, k))
        elif len(a) != len(b):
            out.append((p, a, b))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += diff(x, y, '%s[%d]' % (p, i))
    elif a != b:
        out.append((p, a, b))
    return out


def t3_cause(path, base=None, current=None):
    if '/nearest_other_fixing' in path and base is not None:
        fid = path.split('[', 1)[1].split(']', 1)[0]
        ids = {f['id']: f for f in base['fixings']}, {f['id']: f for f in current['fixings']}
        near = {d[fid]['nearest_other_fixing']['id'] for d in ids if fid in d and d[fid].get('nearest_other_fixing')}
        return CAUSES['post'] if 'POWER-P-AGND3' in near | {fid} else CAUSES['sleeves']
    if path.startswith('/provenance'):
        return 'pins of the changed inputs and program (fixings.py pins)'
    if 'SLV-U1' in path or 'SLV-R1' in path or path.startswith(('/reserve', '/alternatives', '/coverage', '/region_scans',
                                                              '/counts', '/parts', '/retired')):
        return CAUSES['sleeves']
    if 'POWER-P-AGND3' in path or '/fixings[' in path:
        return CAUSES['post'] if 'AGND3' in path else CAUSES['sleeves']
    if path in ('/verdict', '/ruled_findings', '/ruled_move_findings'):
        return CAUSES['verdict']
    return None


def main():
    retained = json.loads(subprocess.run(['git', '-C', str(ROOT), 'show', '%s:design/stack/fixings/fixing-sites.json'
                                          % BASE], check=True, capture_output=True, text=True).stdout)
    replay = in_worktree(BASE, swap=True)
    residual = [d for d in diff(retained, replay) if not d[0].startswith('/provenance')]
    if residual:
        raise SystemExit('STOP: the input replay does not reproduce the retained file: %s' % residual[:5])
    base = in_worktree(BASE)
    current = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
    if current != generate(ROOT):
        raise SystemExit('STOP: fixing-sites.json is not a fresh generation of this tree')
    rows1 = [{'path': p, 'old': a, 'new': b, 'cause': INPUT_CAUSE} for p, a, b in diff(retained, base)]
    rows2 = []
    for p, a, b in diff(base, current):
        c = t3_cause(p, base, current)
        if c is None:
            raise SystemExit('STOP: %s changes with no listed cause' % p)
        rows2.append({'path': p, 'old': a, 'new': b, 'cause': c})
    doc = {'record': 'Addendum 11 T3: fixing-sites.json regenerated under R7 (DS-389)', 'tool': str(Path(__file__).relative_to(ROOT)),
           'status': 'unvalidated draft; nothing adopted; #318 HOLD',
           'retained_at': RETAINED_AT, 'base': BASE,
           'replay': {'swapped_inputs': SWAPPED + ['%s (from %s)' % (k, v) for k, v in SWAPPED_AS.items()],
                      'reproduces_retained_except_provenance': True},
           'counts': {'retained_to_base': len(rows1), 'base_to_current': len(rows2)},
           'verdict': {'retained': retained['verdict'], 'current': current['verdict'],
                       'ruled_findings': current['ruled_findings'], 'ruled_move_findings': current['ruled_move_findings']},
           'changes_from_inputs': rows1, 'changes_from_t3': rows2}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps(doc['counts']), doc['verdict']['current'])


if __name__ == '__main__':
    main()
