"""Collect one DS-276 run into the record kept with the study (result-ds276.json): per board the round-1 gate and STOP
items, ICs kept and moved, face changes, bypass poses, patches, fills and pairs, and the hashes of every run file.
Host python. Usage: result276.py RUN_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(run, out):
    run = Path(run)
    res = {'brief': C.BRIEF, 'revision': 5, 'decision': 'DS-276', 'status': 'unvalidated draft seats and patches; nothing applied to a board',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        t = C.jload(run / b / 'seats.json')
        res['boards'][b] = {k: t[k] for k in ('gate', 'stop', 'ics_kept', 'ics_moved', 'face_changes', 'bypass', 'fills', 'pairs', 'faces')}
    res['round_1'] = ('may start' if all(x['gate']['pass'] for x in res['boards'].values())
                      else 'not started: STOP under DS-276 step 9; returned to the design authority')
    res['run_files'] = [{'path': str(p.relative_to(run)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in sorted(run.rglob('*')) if p.is_file()]
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
