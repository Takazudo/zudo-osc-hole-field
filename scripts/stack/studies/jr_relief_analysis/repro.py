"""JR relief analysis (DS-314): compare the records of two complete runs byte for byte. Host python.

Usage: repro.py STUDY_DIR SECOND_OUT_DIR
Compares the records and pictures of run.sh in STUDY_DIR with those of a second run.sh into SECOND_OUT_DIR, including
the hash list of each run's durable folder (without its `logs/` lines: the attempt logs are copied into the first
run's durable folder only), and writes STUDY_DIR/reproducibility.json. Exit 1 on any difference.
Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

FILES = ['analysis.json', 'pins-6l.json', 'pins-8l.json', 'shifts.json', 'via-sizes.json', 'relief-6l.svgz', 'relief-8l.svgz',
         'durable-files.sha256']


def body(p):
    raw = p.read_bytes()
    if p.name != 'durable-files.sha256':
        return raw
    return b''.join(ln for ln in raw.splitlines(keepends=True) if not ln.split(b'  ', 1)[-1].startswith(b'logs/'))


def main(study, second):
    a, b = Path(study), Path(second)
    rows = {}
    for f in FILES:
        ha = hashlib.sha256(body(a / f)).hexdigest()
        hb = hashlib.sha256(body(b / f)).hexdigest()
        rows[f] = {'sha256': ha, 'equal': ha == hb}
    same = all(r['equal'] for r in rows.values())
    (a / 'reproducibility.json').write_text(json.dumps({'second_run_out': str(b), 'identical': same, 'files': FILES,
                                                    'excluded': 'logs/ lines of durable-files.sha256', 'rows': rows}, indent=1) + '\n')
    print('byte-identical' if same else 'DIFFERENT', [f for f, r in rows.items() if not r['equal']])
    sys.exit(0 if same else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
