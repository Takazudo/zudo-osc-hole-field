"""JR pilot 3 result-review fix (2717f72b): K's four zones added to a scratch copy of the K board, for the refilled K
count (oracle).

Usage: python3 s3_kzones.py K_BOARD   (through scripts/kicad/run.sh; K_BOARD is a cache copy, changed in place)
The net classes and zones of design/boards/osc-core.json are applied as scripts/pcbgen/route_kicad.py prepare does
(apply_classes, ensure_zones); the zones are filled and the copy is saved. Tracks are not locked and nothing else is
done, so no candidate is written and no tracked file changes. Unvalidated draft tooling.
"""
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.definition import load_definition  # noqa: E402
from scripts.pcbgen.route_kicad import apply_classes, ensure_zones  # noqa: E402


def main(board_path):
    p = Path(board_path).resolve()
    assert '.circuit-cache/jr-pilot3-k' in str(p), p
    definition = load_definition(ROOT / 'design/boards/osc-core.json')
    board = pcbnew.LoadBoard(str(p))
    board.SetFileName(str(p))
    apply_classes(board, definition.routing)
    ensure_zones(board, 'osc-core', definition)
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise RuntimeError('zone refill failed')
    pcbnew.SaveBoard(str(p), board)
    print('zones', sorted(z.GetZoneName() for z in board.Zones()))


if __name__ == '__main__':
    main(sys.argv[1])
