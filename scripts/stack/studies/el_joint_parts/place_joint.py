"""EL joint parts task, stage 4 (brief C Revision 4, DS-297): the joint parts on copies of the stage 3 EL and P boards.
Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root.

- EL: the six CLT sockets J60101..J60601 on B.Cu (KiCad orientation 180, the left-right mirror of the footprint),
  P: the six TW stackers J60102..J60602 on F.Cu (orientation 0), each at its site centre of stack-candidate.json with
  the long axis along x; pad nets and fields from the variant netlist.
- P only: Edge.Cuts is replaced by OUTLINE.json, the union of the present outline and the five tab rectangles,
  computed outside the oracle (tab_outline.py). Nothing else is added, removed, moved or re-netted.
Board frame = panel frame + (100, 50) mm.

Usage: place_joint.py BOARD_IN BOARD_OUT BOARD_KEY VARIANT_NETLIST OUT.json [OUTLINE.json]
       place_joint.py --read BOARD OUT.json
       place_joint.py --resave BOARD_IN BOARD_OUT   (load and save with no change: the oracle's own save normalisation)"""
import json
import os
import sys
import uuid
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
from place_s3 import netlist, pose  # noqa: E402

LIB = str(ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty')
OFF = (100.0, 50.0)
MM = 1e6
SITES = {'EL': ('front', 'J6{:02d}01', True), 'P': ('back', 'J6{:02d}02', False)}


def fresh_uuids(fp, key, ref):
    items = [fp] + list(fp.GetFields()) + list(fp.Pads()) + list(fp.GraphicalItems()) + list(fp.Zones())
    for i, item in enumerate(items):
        item.SetUuid(pcbnew.KIID(str(uuid.uuid5(uuid.NAMESPACE_URL, f'zudo-osc-hole-field/el-joint-stage4/{key}/{ref}/{i}'))))


def main(board_in, board_out, key, net_path, out, outline=None):
    pcbnew.KIID.SeedGenerator(sum(key.encode()) + 297)
    comps, nodes = netlist(net_path)
    want = {r: c for r, c in comps.items() if r.startswith('J6') and len(r) == 6}
    proto = {c['footprint'].split(':')[1]: None for c in want.values()}
    for name in proto:
        proto[name] = pcbnew.FootprintLoad(LIB, name)
    board = pcbnew.LoadBoard(board_in)
    before = {fp.GetReference(): pose(fp) for fp in board.GetFootprints()}
    side, fmt, back = SITES[key]
    stack = json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']['pairs']
    placed, problems = [], []
    for q in sorted((q for q in stack if q['id'].startswith('EL-P-E')), key=lambda q: q['id']):
        i = int(q['id'][-1])
        ref = fmt.format(i)
        if ref not in want:
            problems.append(f'{ref}: not in the {key} netlist')
            continue
        c = want[ref]
        lib, name = c['footprint'].split(':')
        fp = pcbnew.FOOTPRINT(proto[name])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        for k, v in c['fields'].items():
            if k != 'Footprint':
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
        fresh_uuids(fp, key, ref)
        board.Add(fp)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        # B.Cu: the KiCad left-right flip of the footprint, which KiCad shows as orientation 180 (a pure mirror in x);
        # F.Cu: orientation 0. Both keep the long axis along x (brief C stage 4).
        if back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(180 if back else 0)
        cx, cy = q['sites'][side]['center']
        fp.SetPosition(pcbnew.VECTOR2I(round((cx + OFF[0]) * MM), round((cy + OFF[1]) * MM)))
        for p in fp.Pads():
            net = nodes.get(ref, {}).get(p.GetNumber())
            if net is None:
                continue
            ni = board.FindNet(net)
            if ni is None:
                ni = pcbnew.NETINFO_ITEM(board, net)
                board.Add(ni)
            p.SetNet(ni)
        if fp.GetLayerName() != q['sites'][side]['side']:
            problems.append(f'{ref}: on {fp.GetLayerName()}, the record says {q["sites"][side]["side"]}')
        placed.append({'ref': ref, 'site': q['id'], 'pose': pose(fp), 'nets_assigned': sum(1 for p in fp.Pads() if p.GetNetname())})
    edges_before, edges_after = [], []
    if outline:
        loop = json.loads(Path(outline).read_text())['loop']
        old = [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
        edges_before = [[d.GetShapeStr(), [d.GetStart().x / MM, d.GetStart().y / MM], [d.GetEnd().x / MM, d.GetEnd().y / MM]] for d in old]
        for k, (a, b) in enumerate(zip(loop, loop[1:] + loop[:1])):
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(old[0].GetWidth())
            s.SetStart(pcbnew.VECTOR2I(round(a[0] * MM), round(a[1] * MM)))
            s.SetEnd(pcbnew.VECTOR2I(round(b[0] * MM), round(b[1] * MM)))
            s.SetUuid(pcbnew.KIID(str(uuid.uuid5(uuid.NAMESPACE_URL, f'zudo-osc-hole-field/el-joint-stage4/{key}/edge/{k}'))))
            board.Add(s)
            edges_after.append([a, b])
        # removed last: in this oracle a board.Remove() leaves later proxies untyped
        for d in old:
            board.Remove(d)
    pcbnew.SaveBoard(board_out, board)
    res = {'board_key': key, 'board_in': board_in, 'footprints_before': len(before), 'placed': placed, 'problems': problems,
           'poses_before': before, 'edge_cuts_before': edges_before, 'edge_cuts_written': edges_after}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'{key}: placed {len(placed)} joint parts, edge segments {len(edges_before)} -> {len(edges_after)}, problems {len(problems)}')


def read(board_path, out):
    """A fresh oracle read of a saved board: poses, the joint pads (number, position, net), joint courtyards, every
    Edge.Cuts segment and the UUID census, for the checks in check_joint.py and pad_check.py."""
    board = pcbnew.LoadBoard(board_path)
    fps = list(board.GetFootprints())
    pads, court = {}, {}
    for fp in fps:
        r = fp.GetReference()
        if r.startswith('J6') and len(r) == 6:
            pads[r] = {p.GetNumber() or f'npth{k}': [round(p.GetPosition().x / MM, 6), round(p.GetPosition().y / MM, 6), p.GetNetname(),
                                                       p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
                       for k, p in enumerate(fp.Pads())}
            for lay, name in ((pcbnew.F_CrtYd, 'F'), (pcbnew.B_CrtYd, 'B')):
                s = fp.GetCourtyard(lay)
                if s.OutlineCount():
                    b = s.BBox()
                    court[r] = [name, b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM]
    edges = [[[d.GetStart().x / MM, d.GetStart().y / MM], [d.GetEnd().x / MM, d.GetEnd().y / MM], d.GetShapeStr()]
             for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    Path(out).write_text(json.dumps({'poses': {fp.GetReference(): pose(fp) for fp in fps}, 'joint_pads': pads,
                                     'joint_courtyards': court, 'edge_cuts': edges}, indent=0, sort_keys=True) + '\n')


def resave(board_in, board_out):
    pcbnew.SaveBoard(board_out, pcbnew.LoadBoard(board_in))


if __name__ == '__main__':
    if sys.argv[1] == '--read':
        read(*sys.argv[2:4])
    elif sys.argv[1] == '--resave':
        resave(*sys.argv[2:4])
    else:
        main(*sys.argv[1:7])
    sys.stdout.flush()
    os._exit(0)
