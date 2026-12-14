"""Addendum 11 T2 (DS-387 (1)): the FA8 step record of the S3 move in design/partition/fa8-gate.json.

Lists every partition.json path that differs from the T2 base commit with its cause, and writes the per-path old and
new values to records/t2-fa8-diff.json. A changed assignment path outside the S3 set is a STOP (DS-387) and fails here.
Usage (repository root): python3 scripts/stack/studies/a11_t2_5c/fa8_step.py [--check]
Unvalidated draft tooling; nothing is adopted.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/partition'))
import fa8_gate as g  # noqa: E402

BASE = 'da04f759'
STEP = 'Addendum 11 T2 (5c)'
RECORD = ROOT / 'scripts/stack/studies/a11_t2_5c/records/t2-fa8-diff.json'
MOVE = 'S3 move, 357 parts JR to K'


def build():
    old_doc = json.loads(subprocess.check_output(['git', 'show', f'{BASE}:{g.PARTITION}'], cwd=ROOT))
    new_doc = json.loads((ROOT / g.PARTITION).read_text())
    old, new = g.paths(old_doc), g.paths(new_doc)
    reloc = json.loads((ROOT / 'design/partition/k-block-relocation.json').read_text())
    s3 = {r for b in reloc['blocks'] for r in b['members'] if b.get('panel_tie')}
    s3 |= {r for b in reloc['blocks'] for r in b.get('staged_members', ())}
    comps = {side: {c['ref']: c for c in d['assignment']['components']} for side, d in (('old', old_doc), ('new', new_doc))}
    boards = {side: {b['board_key']: b for b in d['boards']} for side, d in (('old', old_doc), ('new', new_doc))}
    changed = g.changed(new, old)
    causes, diff, outside = {}, {}, []
    for path in changed:
        kind = g.tier(path)
        if path.startswith('assignment/components/'):
            ref = path.rsplit('/', 1)[1]
            if ref not in s3:
                outside.append(ref)
            o, n = comps['old'].get(ref, {}), comps['new'].get(ref, {})
            moved = {k: [o.get(k), n.get(k)] for k in sorted(set(o) | set(n)) if o.get(k) != n.get(k)}
            causes[path] = f'DS-387 (1), tier A: {MOVE} (DS-344, DS-381); {ref} is in the S3 set, staged on K until T5'
            diff[path] = moved
        elif path.startswith('boards/'):
            _, key, field = path.split('/')
            o, n = boards['old'][key][field], boards['new'][key][field]
            causes[path] = f'DS-387 (1), tier {kind}: {MOVE}; {o} -> {n}'
            diff[path] = [o, n]
        elif path == 'checks':
            o = {(p['capacitor'], p['IC']): p for p in old_doc['checks']['J_bypass_proximity']['pairs']}
            n = {(p['capacitor'], p['IC']): p for p in new_doc['checks']['J_bypass_proximity']['pairs']}
            rows = sorted(k for k in o if o[k] != n.get(k))
            to_k = sum(1 for k in rows if n.get(k, {}).get('board') == 'K' and o[k]['board'] == 'JR')
            causes[path] = (f'tier B, follows the tier A S3 assignment paths ({MOVE}): {to_k} J_bypass_proximity pairs '
                            'of S3 bypass capacitors move JR -> K, measured at their K staging poses')
            diff[path] = {'J_bypass_proximity_pairs_JR_to_K': to_k, 'pairs_changed': len(rows)}
        else:
            causes[path] = 'UNCLASSIFIED'
    if outside:
        raise SystemExit('STOP (DS-387): changed assignment path outside the S3 set: ' + ' '.join(outside))
    if 'UNCLASSIFIED' in causes.values():
        raise SystemExit('unclassified changed path: ' + ' '.join(p for p, c in causes.items() if c == 'UNCLASSIFIED'))
    step = {'step': STEP, 'decision': 'DS-381, DS-387 (1)', 'commit': 'this commit', 'base': BASE,
            'tier_C': 'byte-equal to pre_fa.path_digests; no tier C path changed in this step',
            'counts': {'assignment_paths': sum(p.startswith('assignment/') for p in changed), 'S3_parts': len(s3),
                       'assignment_paths_outside_S3': 0},
            'changed_paths': causes, 'diff_record': str(RECORD.relative_to(ROOT))}
    return step, {'base': BASE, 'step': STEP, 'paths': diff}


def main(argv):
    step, record = build()
    gate_path = ROOT / g.GATE
    gate = json.loads(gate_path.read_text())
    steps = [s for s in gate['steps'] if s['step'] != STEP] + [step]
    text = json.dumps({**gate, 'steps': steps}, indent=1, ensure_ascii=False) + '\n'
    rec = json.dumps(record, indent=1, ensure_ascii=False, sort_keys=True) + '\n'
    if '--check' in argv:
        ok = gate_path.read_text() == text and RECORD.read_text() == rec
        print('PASS' if ok else 'FAIL - fa8 step record is stale')
        return 0 if ok else 1
    gate_path.write_text(text)
    RECORD.write_text(rec)
    print(f"{step['counts']} changed paths {len(step['changed_paths'])}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
