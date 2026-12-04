"""JR pilot 6 (brief Revision 1, DS-317): a board against pilot 5's, apart from the 44 neck-down areas. Host python.

Usage: s1_diff.py BOARD PILOT5_BOARD PILOT5_SHA256 OUT.json
The top-level zone blocks named pcbgen:osc-jack-right:neckdown are taken out of BOARD as text, with the whitespace
before each up to the previous newline (pilot 2's s1_drop_neckdown.py method); the rest must equal pilot 5's board
byte for byte. PILOT5_BOARD is pilot 5's durable copy, checked against PILOT5_SHA256 (its durable hash list at
d583550e). Every top-level block that differs is listed. Exit 1 on any other difference (a STOP).
Unvalidated draft tooling.
"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import top_level_spans  # noqa: E402

NAME = '(name "pcbgen:osc-jack-right:neckdown")'


def main(board, p5, p5_sha, out):
    text = Path(board).read_text()
    ref = Path(p5).read_bytes()
    ref_ok = hashlib.sha256(ref).hexdigest() == p5_sha
    keep, areas, cursor = [], [], 0
    for a, b in top_level_spans(text):
        block = text[a:b]
        if block.startswith('(zone') and NAME in block:
            layers = re.search(r'\(layers ([^)]*)\)', block)
            pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', block)]
            areas.append({'uuid': re.search(r'\(uuid "([^"]+)"\)', block)[1],
                          'layers': re.findall(r'"([^"]+)"', layers[1]) if layers else [],
                          'rect_mm': [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]})
            start = text.rfind('\n', 0, a)
            keep.append(text[cursor:start])
            cursor = b
    keep.append(text[cursor:])
    rest = ''.join(keep)
    equal = rest.encode() == ref
    diff = []
    if not equal:
        r = ref.decode()
        ca = collections.Counter(rest[a:b] for a, b in top_level_spans(rest))
        cb = collections.Counter(r[a:b] for a, b in top_level_spans(r))
        for blk, n in (ca - cb).items():
            diff.append({'only_in': 'pilot 6', 'count': n, 'head': blk[:160]})
        for blk, n in (cb - ca).items():
            diff.append({'only_in': 'pilot 5', 'count': n, 'head': blk[:160]})
    res = {'board': board, 'board_sha256': hashlib.sha256(text.encode()).hexdigest(), 'pilot5_board': p5, 'pilot5_sha256': p5_sha,
           'pilot5_copy_matches_its_hash_list': ref_ok, 'neckdown_areas': len(areas), 'areas': sorted(areas, key=lambda x: x['uuid']),
           'equal_apart_from_the_areas': equal, 'other_differences': diff[:50], 'other_difference_count': len(diff),
           'method': __doc__.split('\n\n')[1].split('Unvalidated')[0].strip()}
    res['pass'] = ref_ok and equal and len(areas) == 44
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('diff', 'PASS' if res['pass'] else 'STOP', 'areas', len(areas), 'equal', equal, 'other', len(diff))
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:5])
