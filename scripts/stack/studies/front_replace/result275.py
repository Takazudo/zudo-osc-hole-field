"""Collect one DS-275 run into the record kept with the study (result-ds275.json): the round-1 gate and STOP items per
board, every territory's record (quota, shape, offsets, seats), the pairs, and the hashes of every run file.
Host python. Usage: result275.py RUN_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(run, out):
    run = Path(run)
    res = {'brief': C.BRIEF, 'revision': 4, 'decision': 'DS-275', 'status': 'unvalidated draft territories; no part placed',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        t = C.jload(run / b / 'territories.json')
        res['boards'][b] = {k: t[k] for k in ('gate', 'reported', 'pairs', 'parts_without_block')}
        res['boards'][b]['faces'] = t['faces']
    res['round_1'] = ('may start' if all(x['gate']['pass'] for x in res['boards'].values())
                      else 'not started: STOP under DS-275; the territories return to the design authority')
    res['run_files'] = [{'path': str(p.relative_to(run)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in sorted(run.rglob('*')) if p.is_file()]
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
