"""JR pilot 7 branch A: the expected DSN keep-out set, read from the board's own rule areas (brief: structure keep-outs
equal to the board's rule areas; wire keep-outs on the plane layers In1.Cu, In4.Cu and In5.Cu; neck-down areas not
exported). Host python, text parse of the board.

Usage: a_keepouts.py BOARD.kicad_pcb OUT.json
Every rule area (a zone with a keepout block) is listed with its name, UUID, layers, polygon bounding box (board mm) and
disallow flags. Groups, in the form s3_dsncheck.py reads: no-signal (jr-pilot:no-signal), output-protection
(future-output-protection areas and their replacement), board-definition (every other area that disallows anything).
Areas that disallow nothing (the 44 neck-down areas) are listed apart: they must not appear in the DSN.
Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import top_level_spans  # noqa: E402

FLAGS = ('tracks', 'vias', 'pads', 'copperpour', 'footprints')


def main(board_p, out_p):
    text = Path(board_p).read_text()
    groups = {'no_signal': [], 'output_protection': [], 'board_definition': [], 'allows_everything': []}
    for a, b in top_level_spans(text):
        blk = text[a:b]
        if not blk.startswith('(zone') or '(keepout' not in blk:
            continue
        name = re.search(r'\(name "([^"]*)"\)', blk)
        name = name[1] if name else ''
        uid = re.search(r'\(uuid "([^"]+)"\)', blk)[1]
        lay = re.search(r'\(layers? ((?:"[^"]+"\s*)+)\)', blk)[1]
        layers = re.findall(r'"([^"]+)"', lay)
        keep = re.search(r'\(keepout(.*?)\n\t\t\)', blk, re.S)[1]
        dis = {f: bool(re.search(r'\(' + f + r' not_allowed\)', keep)) for f in FLAGS}
        pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', blk)]
        row = {'name': name, 'uuid': uid, 'layers': layers, 'disallow': dis,
               'bbox': [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)], 'points': len(pts)}
        if not any(dis.values()):
            groups['allows_everything'].append(row)
        elif 'no-signal' in name:
            groups['no_signal'].append(row)
        elif 'future-output-protection' in name:
            groups['output_protection'].append(row)
        else:
            groups['board_definition'].append(row)
    out = {'board': str(board_p), 'rule': __doc__.split('\n\n', 2)[1].strip(),
           'counts': {k: len(v) for k, v in groups.items()},
           'expected_keepouts': {'no_signal': groups['no_signal'], 'output_protection': {'areas': groups['output_protection']},
                                 'board_definition_other': {'areas': groups['board_definition']}},
           'not_exported_expected': groups['allows_everything'],
           'plane_layers': ['In1.Cu', 'In4.Cu', 'In5.Cu']}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['counts']), 'no-signal layers', sorted(l for a in groups['no_signal'] for l in a['layers']))


if __name__ == '__main__':
    main(*sys.argv[1:3])
