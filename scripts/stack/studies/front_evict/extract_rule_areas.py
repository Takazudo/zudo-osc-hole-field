"""DS-269: rule areas of a front board under the pinned oracle (pcbnew): every board-level rule area with its name,
layers, keep-out flags and outline box. A rear-face rule area that disallows footprints, or that a custom rule of the
board's .kicad_dru names as a keep-out (pcbgen ...:keepout:...), is a fixed obstacle for a moved rear part.
Usage (oracle): python3 extract_rule_areas.py BOARD OUT.json"""
import json
import sys

import pcbnew


def mm(v):
    return round(v / 1e6, 4)


def main(board_path, out_path):
    board = pcbnew.LoadBoard(board_path)
    out = []
    for z in board.Zones():
        if not z.GetIsRuleArea():
            continue
        b = z.GetBoundingBox()
        layers = [board.GetLayerName(l) for l in z.GetLayerSet().Seq()]
        out.append({'name': z.GetZoneName(), 'layers': layers, 'box': [mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())],
                    'no_footprints': z.GetDoNotAllowFootprints(), 'no_pads': z.GetDoNotAllowPads(),
                    'no_tracks': z.GetDoNotAllowTracks(), 'no_vias': z.GetDoNotAllowVias()})
    out.sort(key=lambda r: (r['name'], r['box']))
    with open(out_path, 'w') as f:
        json.dump({'board': board_path, 'rule_areas': out}, f, indent=1)
        f.write('\n')
    print('rule areas', len(out))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
