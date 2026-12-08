#!/usr/bin/env python3
"""Remove the wire-harness-era copper named in `design/partition/retained-copper-strip.json` (FA stage 1c, DS-350).

For each listed board it removes every track and arc (`tracks`), every via (`vias`) and every zone whose name starts
with a listed prefix, through `sync.discard()` (the KiCad 10.0.6 Remove quirk), saves the board and prints one
JSON count line per board. A second run removes nothing. Run only through scripts/kicad/run.sh.
Usage: strip_retained_copper.py [--spec FILE] [--board-file BOARD_ID=PATH ...] [BOARD_ID ...]
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
SPEC = ROOT / 'design/partition/retained-copper-strip.json'


def load_spec(path: Path = SPEC) -> dict:
    data = json.loads(Path(path).read_text())
    if data.get('schema_version') != 1 or data.get('kind') != 'retained copper strip':
        raise ValueError('retained copper strip: wrong schema or kind')
    for board, row in data['boards'].items():
        if not isinstance(row.get('tracks'), bool) or not isinstance(row.get('vias'), bool):
            raise ValueError(f'{board}: tracks and vias must be true or false')
        if not isinstance(row.get('zone_prefixes'), list) or any(not isinstance(p, str) or not p for p in row['zone_prefixes']):
            raise ValueError(f'{board}: zone_prefixes must be non-empty strings')
    return data['boards']


def selected(items, row, is_via, zone_name):
    """Split board items into (tracks, vias, zones) to remove under one spec row; pure, for tests."""
    tracks, vias, zones = [], [], []
    for kind, item in items:
        if kind == 'track' and not is_via(item) and row['tracks']:
            tracks.append(item)
        elif kind == 'track' and is_via(item) and row['vias']:
            vias.append(item)
        elif kind == 'zone' and any(zone_name(item).startswith(p) for p in row['zone_prefixes']):
            zones.append(item)
    return tracks, vias, zones


def strip(board, row, pcbnew, discard):
    items = [('track', t) for t in board.GetTracks()] + [('zone', z) for z in board.Zones()]
    tracks, vias, zones = selected(items, row, lambda t: t.GetClass() == 'PCB_VIA', lambda z: z.GetZoneName())
    for item in tracks + vias + zones:
        discard(board, item)
    return {'tracks': len(tracks), 'vias': len(vias), 'zones': len(zones)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument('--spec', type=Path, default=SPEC)
    p.add_argument('--board-file', action='append', default=[], help='BOARD_ID=PATH: strip a copy instead')
    p.add_argument('boards', nargs='*')
    a = p.parse_args(argv)
    import pcbnew
    from scripts.pcbgen.sync import discard
    spec = load_spec(a.spec)
    files = dict(x.split('=', 1) for x in a.board_file)
    for board_id in a.boards or sorted(spec):
        row = spec[board_id]
        path = Path(files.get(board_id, ROOT / row['path']))
        board = pcbnew.LoadBoard(str(path))
        counts = strip(board, row, pcbnew, discard)
        pcbnew.SaveBoard(str(path), board)
        print(json.dumps({'board': board_id, 'path': str(path), 'removed': counts}), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
