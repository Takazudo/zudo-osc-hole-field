#!/usr/bin/env python3
"""Route 1 link-part poses (DS-375): retained-placement files for the link parts only of EL and O1, O3, O5.

Route 1 boards keep their own placement; only the parts FA creates on them (one FH12 on each O board, the six CLT
sockets on EL) take their pose from the DS-350 target board, whose SHA-256 is pinned below and checked. The files
use the `scripts/pcbgen/retained_placement.py` schema. Pure Python, no KiCad.
Usage: python3 scripts/pcbgen/extract_link_part_poses.py [--check]
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.extract_retained_placement import read_poses  # noqa: E402
from scripts.pcbgen.retained_placement import KIND, default_path, sha256  # noqa: E402

DURABLE = Path('/mnt/project-files/osc-fh12-variant')
BOARDS = {
    'osc-octave-1': ('mount-agnd/boards/mnta-osc-octave-1/osc-octave-1.kicad_pcb',
                     '22dc0ca733ff0374a48ce8af97be83c3394480af0f5841ae1322c02f419175e6', ['J702001']),
    'osc-octave-3': ('mount-agnd/boards/mnta-osc-octave-3/osc-octave-3.kicad_pcb',
                     '2fbd970314a1db3cc6f2c864acb8c53d143510e7a15ad39efeb9308dfca7fad2', ['J702101']),
    'osc-octave-5': ('mount-agnd/boards/mnta-osc-octave-5/osc-octave-5.kicad_pcb',
                     '38fa9699969cfbc0e6c7052cb3a6b1288826d82e443d4a0c6526fece8bfbd30e', ['J702201']),
    'osc-stage-optical': ('clt-pad-trim/boards/cltptm-osc-stage-optical/osc-stage-optical.kicad_pcb',
                          'd0f450b0da5062de581b5641cf6de2f1277a17adec68ec87cd41f158fd978577',
                          [f'J60{n}01' for n in range(1, 7)]),
}


def build(board_id: str, root: Path = DURABLE) -> dict:
    rel, pin, refs = BOARDS[board_id]
    path = root / rel
    digest = sha256(path)
    if digest != pin:
        raise ValueError(f'{board_id}: target {rel} is {digest}, not the pinned {pin}')
    poses = read_poses(path)
    return {'schema_version': 1, 'kind': KIND, 'board_id': board_id,
            'source': {'path': rel, 'sha256': digest, 'durable_root': str(root)},
            'note': 'route 1 link parts only (DS-375); poses from the DS-350 target board; unvalidated draft',
            'poses': {r: {k: poses[r][k] for k in ('x_mm', 'y_mm', 'side', 'kicad_orientation_deg')} for r in refs}}


def main(argv=None) -> int:
    check = '--check' in (argv or sys.argv[1:])
    drift = []
    for board_id in BOARDS:
        text = json.dumps(build(board_id), indent=1, sort_keys=True) + '\n'
        path = default_path(board_id)
        if not path.exists() or path.read_text() != text:
            drift.append(board_id)
            if not check:
                path.write_text(text)
    print(('drift: ' + ', '.join(drift)) if check and drift else f'{len(BOARDS)} link-part pose files ' + ('checked' if check else 'written'))
    return 1 if check and drift else 0


if __name__ == '__main__':
    sys.exit(main())
