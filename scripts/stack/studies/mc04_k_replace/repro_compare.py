"""Byte-for-byte comparison of two run folders (DS-254). Every file is compared as bytes, with one exception: in a
KiCad DRC report (drc.json) the single line that holds the report's run date ("date": "...") is removed from both
files before the bytes are compared; the line must occur exactly once in each. Nothing else is removed or masked.
Usage: repro_compare.py DIR_A DIR_B [OUT.json]"""
import json
import os
import re
import sys

DATE = re.compile(rb'^[ \t]*"date": "[^"]*",?[ \t]*$', re.M)


def read(path):
    b = open(path, 'rb').read()
    if os.path.basename(path) == 'drc.json':
        hits = DATE.findall(b)
        if len(hits) != 1:
            raise SystemExit(f'{path}: {len(hits)} date lines, expected 1')
        b = DATE.sub(b'', b, count=1)
    return b


def main(a, b, out=None):
    rels = sorted({os.path.relpath(os.path.join(r, f), a) for r, _, fs in os.walk(a) for f in fs}
                  | {os.path.relpath(os.path.join(r, f), b) for r, _, fs in os.walk(b) for f in fs})
    same, diff, only = [], [], []
    for rel in rels:
        pa, pb = os.path.join(a, rel), os.path.join(b, rel)
        if not (os.path.exists(pa) and os.path.exists(pb)):
            only.append(rel)
        elif read(pa) == read(pb):
            same.append(rel)
        else:
            diff.append(rel)
    res = {'a': a, 'b': b, 'files': len(rels), 'identical': len(same), 'differing': diff, 'only_in_one': only,
           'drc_date_line_removed': [r for r in same + diff if os.path.basename(r) == 'drc.json'],
           'rule': __doc__.split('Usage')[0].strip(), 'byte_identical': not diff and not only}
    if out:
        open(out, 'w').write(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('files', 'identical', 'differing', 'only_in_one', 'byte_identical')}))
    return res


if __name__ == '__main__':
    main(*sys.argv[1:4])
