"""DS-372: oracle hole extract of the target boards (run inside the pinned KiCad image through scripts/kicad/run.sh).

  bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1b/ds76_holes.py OUT.json BOARD=PATH ...

Writes, per board, every pad with a drill and every LoadWireTerminal power land: reference, footprint, pad number and type, centre (KiCad mm), drill size
and net, plus the Edge.Cuts bounding box. Read-only on the boards."""
import json
import sys

import pcbnew


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def extract(path):
    board = pcbnew.LoadBoard(path)
    holes = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetDrillSizeX() <= 0:
                continue
            p = pad.GetPosition()
            holes.append({'ref': fp.GetReference(), 'footprint': str(fp.GetFPID().GetLibItemName()),
                          'pad': pad.GetNumber(), 'attribute': {pcbnew.PAD_ATTRIB_PTH: 'PTH',
                                                                pcbnew.PAD_ATTRIB_NPTH: 'NPTH'}.get(pad.GetAttribute(), 'other'),
                          'xy': [mm(p.x), mm(p.y)], 'drill_mm': [mm(pad.GetDrillSizeX()), mm(pad.GetDrillSizeY())],
                          'net': pad.GetNetname()})
    # power posts land on LoadWireTerminal pads (no drill): DS-43, DS-44 load-side factory solder lands
    lands = sorted([{'ref': fp.GetReference(), 'footprint': str(fp.GetFPID().GetLibItemName()),
                     'xy': [mm(fp.GetPosition().x), mm(fp.GetPosition().y)], 'layer': fp.GetLayerName(),
                     'nets': sorted({pd.GetNetname() for pd in fp.Pads()})}
                    for fp in board.GetFootprints() if 'LoadWireTerminal' in str(fp.GetFPID().GetLibItemName())],
                   key=lambda r: r['ref'])
    bb = board.GetBoardEdgesBoundingBox()
    return {'kicad_version': pcbnew.Version(), 'edge_bbox': [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()),
                                                            mm(bb.GetBottom())],
            'holes': sorted(holes, key=lambda h: (h['ref'], h['pad'])), 'power_lands': lands}


def main(argv):
    out, boards = argv[0], dict(a.split('=', 1) for a in argv[1:])
    doc = {k: extract(v) for k, v in boards.items()}
    with open(out, 'w') as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.write('\n')
    print({k: (len(v['holes']), len(v['power_lands'])) for k, v in doc.items()})


if __name__ == '__main__':
    main(sys.argv[1:])
