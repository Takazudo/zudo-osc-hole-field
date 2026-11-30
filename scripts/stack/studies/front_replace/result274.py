"""Collect one DS-274 run into the record kept with the study (result-ds274.json): the round-1 gate per board, the
named exceptions, the swaps, each rectangle's record, the alone-siting diagnostic and the hashes of every run file.
Host python. Usage: result274.py RUN_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(run, out):
    run = Path(run)
    res = {'brief': C.BRIEF, 'revision': 3, 'decision': 'DS-274',
           'status': 'unvalidated draft re-planned area plan; no part placed', 'inputs': C.jload(run / 'inputs.json')['files'],
           'boards': {}}
    for b in C.BOARDS:
        p = C.jload(run / b / 'plan.json')
        dg = C.jload(run / b / 'diag.json')['faces']
        res['boards'][b] = {'gate': p['gate'], 'exceptions': p['exceptions'], 'unplanned': p['unplanned'], 'swaps': p['swaps'],
                            'face_today': p['face_today'], 'rectangles': p['rectangles'],
                            'alone_siting': {f: {k: v for k, v in x.items() if k != 'rows'} for f, x in dg.items()}}
    res['round_1'] = ('may start' if all(x['gate']['pass'] for x in res['boards'].values())
                      else 'not started: the gate fails; the plan returns to the design authority')
    res['run_files'] = [{'path': str(p.relative_to(run)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in sorted(run.rglob('*')) if p.is_file()]
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
