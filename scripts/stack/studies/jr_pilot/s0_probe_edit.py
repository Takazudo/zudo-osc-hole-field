"""JR pilot stage 0 probes 9 and 10: apply stage 1 edits to a scratch copy only (brief Revision 2, DS-298).

Usage (oracle): python3 s0_probe_edit.py BOARD OUT.json [--trim] [--no-signal-areas] [--power-layers]
  --trim             cut keep-outs BCu-19, BCu-31 and BCu-1 back by the native B.CrtYd courtyard polygon of J701901,
                     J701701 and J701801, no margin (stage 1 step 2)
  --no-signal-areas  add rule areas jr-pilot:no-signal:In1.Cu and :In4.Cu over the definition outline, disallowing
                     tracks only (stage 1 step 5)
  --power-layers     set In1.Cu and In4.Cu to layer type power (the stage 1 step 5 alternative)
Refuses any path outside .circuit-cache/jr-pilot-s0*/. No footprint is touched; the script checks that every
footprint pose is unchanged. Unvalidated draft tooling.
"""
import argparse
import json
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.geometry.panel_frame import to_kicad  # noqa: E402
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402

BOARD_ID = 'osc-jack-right'
TRIM = {'future-output-protection-BCu-19': 'J701901', 'future-output-protection-BCu-31': 'J701701',
        'future-output-protection-BCu-1': 'J701801'}
MM = 1e6


def poses(board):
    return {fp.GetReference(): (fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, fp.GetLayer(),
                                fp.GetOrientationDegrees(), fp.IsLocked()) for fp in board.GetFootprints()}


def rings(sps):
    out = []
    for i in range(sps.OutlineCount()):
        r = sps.Outline(i)
        out.append([[round(r.CPoint(k).x / MM, 4), round(r.CPoint(k).y / MM, 4)] for k in range(r.PointCount())])
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('board')
    p.add_argument('out')
    p.add_argument('--trim', action='store_true')
    p.add_argument('--no-signal-areas', action='store_true')
    p.add_argument('--power-layers', action='store_true')
    a = p.parse_args()
    path = Path(a.board).resolve()
    rel = path.relative_to(ROOT)
    if not str(rel).startswith('.circuit-cache/jr-pilot-s0'):
        raise SystemExit('refusing a board outside .circuit-cache/jr-pilot-s0*/')
    board = pcbnew.LoadBoard(str(path))
    before = poses(board)
    rec = {'board': str(rel), 'trim': [], 'added_rule_areas': [], 'layer_types': {}}
    if a.trim:
        fps = {f.GetReference(): f for f in board.GetFootprints()}
        for z in board.Zones():
            name = z.GetZoneName()
            kid = name.split(':')[3] if name.startswith('pcbgen:osc-jack-right:keepout:') else None
            if kid not in TRIM:
                continue
            area0 = z.Outline().Area() / MM / MM
            cy = fps[TRIM[kid]].GetCourtyard(pcbnew.B_CrtYd)
            outline = z.Outline()
            outline.BooleanSubtract(cy)
            area1 = outline.Area() / MM / MM
            rec['trim'].append({'keepout': kid, 'uuid': z.m_Uuid.AsString(), 'footprint': TRIM[kid], 'area_before_mm2': round(area0, 4),
                                'area_after_mm2': round(area1, 4), 'removed_mm2': round(area0 - area1, 4), 'outline_after': rings(outline)})
        assert len(rec['trim']) == 3, rec['trim']
    if a.no_signal_areas:
        d = json.loads((ROOT / 'design/boards' / f'{BOARD_ID}.json').read_text())
        for layer in ('In1.Cu', 'In4.Cu'):
            name = f'jr-pilot:no-signal:{layer}'
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetZoneName(name)
            z.SetLayer(board.GetLayerID(layer))
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowZoneFills(False)
            z.SetDoNotAllowFootprints(False)
            o = z.Outline()
            idx = o.NewOutline()
            for x, y in d['outline']:
                kx, ky = to_kicad(x, y)
                o.Append(pcbnew.VECTOR2I(pcbnew.FromMM(kx), pcbnew.FromMM(ky)), idx)
            z.SetUuid(pcbnew.KIID(stable_uuid(BOARD_ID, 'jr-pilot', name)))
            board.Add(z)
            rec['added_rule_areas'].append({'name': name, 'uuid': z.m_Uuid.AsString(), 'layer': layer, 'outline': rings(o),
                                            'disallow': {'tracks': True, 'vias': False, 'pads': False, 'zone_fills': False, 'footprints': False}})
    if a.power_layers:
        for layer in ('In1.Cu', 'In4.Cu'):
            lid = board.GetLayerID(layer)
            board.SetLayerType(lid, pcbnew.LT_POWER)
    for lid in board.GetEnabledLayers().CuStack():
        rec['layer_types'][board.GetLayerName(lid)] = pcbnew.LAYER.ShowType(board.GetLayerType(lid))
    if poses(board) != before:
        raise SystemExit('a footprint pose changed; nothing saved')
    pcbnew.SaveBoard(str(path), board)
    Path(a.out).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'trim': [(t['keepout'], t['removed_mm2']) for t in rec['trim']], 'added': [r['name'] for r in rec['added_rule_areas']],
                      'layer_types': rec['layer_types']}))


if __name__ == '__main__':
    main()
