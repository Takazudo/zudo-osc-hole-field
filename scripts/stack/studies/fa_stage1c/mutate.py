"""FA1m: sync one board copy with a pose file in which ten poses are altered (through scripts/kicad/run.sh).

Usage: mutate.py BOARD_ID BOARD_COPY RECORD.json
Ten references, every tenth of the sorted pose file, are altered in turn: x +0.5 mm, angle +90 degrees, face
flipped. A pose file with fewer than ten poses (the route 1 link-part files of EL and the O boards) has one pose moved
x +0.5 mm (DS-376 (3)). The tracked pose file is not changed: sync reads the altered copy through a patched default path.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import retained_placement as rp  # noqa: E402
from scripts.pcbgen import sync as sy  # noqa: E402


def main(board_id, board_copy, record):
    doc = json.loads(rp.default_path(board_id).read_text())
    refs = sorted(doc['poses'])[::max(1, len(doc['poses']) // 10)][:10] if len(doc['poses']) >= 10 else sorted(doc['poses'])[:1]
    changes = {}
    for n, ref in enumerate(refs):
        p = dict(doc['poses'][ref])
        kind = ('x', 'angle', 'face')[n % 3]
        if kind == 'x':
            p['x_mm'] = round(p['x_mm'] + 0.5, 6)
        elif kind == 'angle':
            p['kicad_orientation_deg'] = (p['kicad_orientation_deg'] + 90) % 360
        else:
            p['side'] = 'B.Cu' if p['side'] == 'F.Cu' else 'F.Cu'
        doc['poses'][ref] = p
        changes[ref] = kind
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f'{board_id}.json'
        path.write_text(json.dumps(doc))
        rp.default_path = lambda b, root=ROOT: path if b == board_id else Path(tmp) / 'absent.json'
        sy.sync(board_id, Path(board_copy))
    Path(record).write_text(json.dumps({'board_id': board_id, 'altered': changes}, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:4])
