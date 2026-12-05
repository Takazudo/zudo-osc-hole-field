"""JR pilot 7 branch A (copied from JR pilot 2 stage 1 step 3): remove the 44 neck-down rule areas from an attempt copy as text,
because the DSN export writes them as keep-outs (brief: removed on the copy, as the earlier pilots did).

Host python. Usage: a_drop_neckdown.py BOARD OUT.json. Each removed top-level zone block is recorded with its UUID,
layers and rectangle; every other byte of the board is kept. neckdown_areas.py is not run.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import top_level_spans  # noqa: E402

NAME = '(name "pcbgen:osc-jack-right:neckdown")'


def main(board_p, out_p):
    path = Path(board_p)
    if not str(path.resolve().relative_to(ROOT)).startswith('.circuit-cache/jr-pilot7-a'):
        raise SystemExit('refusing a board outside .circuit-cache/jr-pilot7-a*/')
    text = path.read_text()
    keep, drops = [], []
    cursor = 0
    for a, b in top_level_spans(text):
        block = text[a:b]
        if block.startswith('(zone') and NAME in block:
            uid = re.search(r'\(uuid "([^"]+)"\)', block)[1]
            layers = re.search(r'\(layers ([^)]*)\)', block)
            pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', block)]
            drops.append({'uuid': uid, 'layers': re.findall(r'"([^"]+)"', layers[1]) if layers else [],
                          'rect': [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]})
            # drop the block and the whitespace before it, up to the previous newline
            start = text.rfind('\n', 0, a)
            keep.append(text[cursor:start])
            cursor = b
    keep.append(text[cursor:])
    if len(drops) != 44:
        raise SystemExit(f'expected 44 neck-down areas, found {len(drops)}')
    path.write_text(''.join(keep))
    Path(out_p).write_text(json.dumps({'count': len(drops), 'areas': sorted(drops, key=lambda r: r['uuid']),
                                       'method': 'top-level zone blocks named pcbgen:osc-jack-right:neckdown removed as text',
                                       'neckdown_areas_py': 'not run'}, indent=1) + '\n')
    print('removed', len(drops), 'neck-down areas')


if __name__ == '__main__':
    main(*sys.argv[1:3])
