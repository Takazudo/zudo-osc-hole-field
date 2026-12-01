"""SUB toggle source task, stage 3 (brief D Revision 5, DS-300): the SUB parts on new copies of the K and tabbed P
boards. Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root.

- K: the 17 added parts per SUB oscillator at the positions of PLAN.json (written by plan_sub.py on the host);
  P: SW201 and SW401 at the lock coordinates, rotation 0, F.Cu.
- Every pad of every footprint whose net in the SUB variant netlist differs from the board is re-netted (the declared
  pin changes and the L08 contact pads); each change is listed. Nothing is removed or moved.
Board frame = panel frame + (100, 50) mm.

Usage: place_sub.py BOARD_IN BOARD_OUT BOARD_KEY VARIANT_NETLIST PLAN.json OUT.json
       place_sub.py --read BOARD OUT.json      (geometry for the planner and the checks)
       place_sub.py --probe OUT.json           (library footprints at the origin, both faces, four rotations)
       place_sub.py --refill BOARD_IN BOARD_OUT (DS-301 (3): every zone refilled, on a scratch copy)"""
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
MM = 1e6
PROBE = ['SOIC-14_3.9x8.7mm_P1.27mm', 'R0603', 'C0603', 'Toggle_Dailywell_2MS_T1B1M2']


def xy(v):
    return [round(v.x / MM, 6), round(v.y / MM, 6)]


def poly_pts(shape):
    out = []
    for i in range(shape.OutlineCount()):
        o = shape.Outline(i)
        out.append([xy(o.CPoint(k)) for k in range(o.PointCount())])
    return out


def pad_row(p):
    bb = p.GetBoundingBox()
    lay = p.GetLayerSet()
    return {'number': p.GetNumber(), 'at': xy(p.GetPosition()), 'net': p.GetNetname(),
            'attr': {pcbnew.PAD_ATTRIB_PTH: 'pth', pcbnew.PAD_ATTRIB_NPTH: 'npth', pcbnew.PAD_ATTRIB_SMD: 'smd'}.get(
                p.GetAttribute(), 'other'),
            'F': lay.Contains(pcbnew.F_Cu), 'B': lay.Contains(pcbnew.B_Cu),
            'drill': [round(p.GetDrillSize().x / MM, 6), round(p.GetDrillSize().y / MM, 6)],
            'bbox': [bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM]}


def fp_row(fp):
    court = {}
    for lay, name in ((pcbnew.F_CrtYd, 'F'), (pcbnew.B_CrtYd, 'B')):
        s = fp.GetCourtyard(lay)
        if s.OutlineCount():
            court[name] = poly_pts(s)
    return {'ref': fp.GetReference(), 'lib': fp.GetFPID().GetLibItemName().wx_str(), 'pose': pose(fp),
            'uuid': fp.m_Uuid.AsString(), 'courtyard': court, 'pads': [pad_row(p) for p in fp.Pads()]}


def read(board_path, out):
    board = pcbnew.LoadBoard(board_path)
    zones = []
    for z in board.Zones():
        zones.append({'name': z.GetZoneName(), 'keepout': z.GetIsRuleArea(), 'net': z.GetNetname(),
                      'layers': [board.GetLayerName(l) for l in z.GetLayerSet().Seq()],
                      'no_footprints': z.GetIsRuleArea() and z.GetDoNotAllowFootprints(),
                      'no_copper': z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowPads()),
                      'outline': poly_pts(z.Outline())})
    edge = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(edge, False)
    holes = []
    for i in range(edge.OutlineCount()):
        for h in range(edge.HoleCount(i)):
            o = edge.Hole(i, h)
            holes.append([xy(o.CPoint(k)) for k in range(o.PointCount())])
    vias = [[*xy(t.GetPosition()), t.GetWidth(pcbnew.F_Cu) / MM, t.GetDrillValue() / MM, t.GetNetname(), t.m_Uuid.AsString()]
            for t in board.GetTracks() if t.GetClass() == 'PCB_VIA']
    res = {'footprints': [fp_row(fp) for fp in board.GetFootprints()], 'zones': zones,
           'edge_outlines': poly_pts(edge), 'edge_holes': holes, 'vias': vias,
           'tracks': sum(1 for t in board.GetTracks() if t.GetClass() != 'PCB_VIA')}
    Path(out).write_text(json.dumps(res, indent=0, sort_keys=True) + '\n')
    print(f'{board_path}: {len(res["footprints"])} footprints, {len(zones)} zones, {len(holes)} board holes')


def probe(out):
    board = pcbnew.BOARD()
    res = {}
    for name in PROBE:
        proto = pcbnew.FootprintLoad(LIB, name)
        for back in (False, True):
            for rot in (0, 90, 180, 270):
                fp = pcbnew.FOOTPRINT(proto)
                board.Add(fp)
                fp.SetPosition(pcbnew.VECTOR2I(0, 0))
                if back:
                    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
                fp.SetOrientationDegrees(rot)
                r = fp_row(fp)
                res[f'{name}|{"B" if back else "F"}|{rot}'] = {'pads': {p['number']: p for p in r['pads']},
                                                              'courtyard': r['courtyard'], 'pose': r['pose']}
    Path(out).write_text(json.dumps(res, indent=0, sort_keys=True) + '\n')


def fresh_uuids(fp, key, ref):
    items = [fp] + list(fp.GetFields()) + list(fp.Pads()) + list(fp.GraphicalItems()) + list(fp.Zones())
    for i, item in enumerate(items):
        item.SetUuid(pcbnew.KIID(str(uuid.uuid5(uuid.NAMESPACE_URL, f'zudo-osc-hole-field/sub-toggle-stage3/{key}/{ref}/{i}'))))


def main(board_in, board_out, key, net_path, plan_path, out):
    pcbnew.KIID.SeedGenerator(sum(key.encode()) + 300)
    comps, nodes = netlist(net_path)
    plan = json.loads(Path(plan_path).read_text())['boards'][key]
    board = pcbnew.LoadBoard(board_in)
    before = {fp.GetReference(): pose(fp) for fp in board.GetFootprints()}

    def net_of(name):
        ni = board.FindNet(name)
        if ni is None:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
        return ni
    # existing pads first, so that the list of changes holds only existing parts; the symbol fields of the existing
    # footprints follow the variant schematic (field values only; nothing is moved)
    changed, absent_in_netlist, fields_synced = [], [], []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in nodes:
            if ref in comps:
                continue
            absent_in_netlist.append(ref)
            continue
        for k, v in comps[ref]['fields'].items():
            if k in ('Footprint', 'Datasheet', 'Description'):
                continue
            have = fp.GetFieldText(k) if fp.HasField(k) else None
            if have != v and not (have is None and v == ''):
                fields_synced.append({'ref': ref, 'field': k, 'from': have, 'to': v})
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
        for p in fp.Pads():
            want = nodes[ref].get(p.GetNumber())
            if want is None or want == p.GetNetname():
                continue
            changed.append({'ref': ref, 'pad': p.GetNumber(), 'from': p.GetNetname(), 'to': want})
            p.SetNet(net_of(want))
    placed, problems = [], []
    protos = {}
    for row in plan['parts']:
        ref = row['ref']
        if ref in before:
            problems.append(f'{ref}: already on the board')
            continue
        c = comps.get(ref)
        if c is None:
            problems.append(f'{ref}: not in the {key} netlist')
            continue
        lib, name = c['footprint'].split(':')
        if name not in protos:
            protos[name] = pcbnew.FootprintLoad(LIB, name)
        fp = pcbnew.FOOTPRINT(protos[name])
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
        if row['layer'] == 'B.Cu':
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(row['rot'])
        fp.SetPosition(pcbnew.VECTOR2I(round(row['x'] * MM), round(row['y'] * MM)))
        for p in fp.Pads():
            n = nodes.get(ref, {}).get(p.GetNumber())
            if n is not None:
                p.SetNet(net_of(n))
        placed.append({'ref': ref, 'pose': pose(fp), 'nets_assigned': sum(1 for p in fp.Pads() if p.GetNetname())})
    pcbnew.SaveBoard(board_out, board)
    res = {'board_key': key, 'board_in': board_in, 'footprints_before': len(before), 'placed': placed,
           'problems': problems, 'pads_renetted': changed, 'fields_synced': fields_synced, 'board_refs_absent_from_netlist': sorted(absent_in_netlist),
           'poses_before': before}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'{key}: placed {len(placed)}, pads re-netted {len(changed)}, fields synced {len(fields_synced)}, problems {len(problems)}')


def refill(board_in, board_out):
    board = pcbnew.LoadBoard(board_in)
    zones = board.Zones()
    pcbnew.ZONE_FILLER(board).Fill(zones)
    pcbnew.SaveBoard(board_out, board)
    print(f'{board_in}: {len(zones)} zones refilled')


if __name__ == '__main__':
    if sys.argv[1] == '--refill':
        refill(*sys.argv[2:4])
    elif sys.argv[1] == '--read':
        read(*sys.argv[2:4])
    elif sys.argv[1] == '--probe':
        probe(sys.argv[2])
    else:
        main(*sys.argv[1:7])
    sys.stdout.flush()
    os._exit(0)
