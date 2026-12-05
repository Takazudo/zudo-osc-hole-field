"""JR pilot stage 1 steps 1, 2, 3 and 5 on the preparation copy (brief Revision 3, DS-299). Oracle.

Usage: python3 s1_prep_edit.py BOARD OUT.json
  1 clean base: remove every track, arc and via (expected none) and record the counts; zones stay
  2 trim BCu-19, BCu-31 and BCu-1 by the native B.CrtYd polygon of J701901, J701701 and J701801 (no margin) and add
    one replacement keep-out, REPLACEMENT_BOARD (board frame), with the same properties as the other 43
  (3, the neck-down removal, is not done in JR pilot 6: the 44 areas are kept; pilot 2 removed them as text)
  5 add jr-pilot:no-signal:In1.Cu and :In4.Cu over the definition outline, tracks disallowed only
Refuses a board outside .circuit-cache/jr-relief-guard/*/. Checks that no footprint pose changes. Unvalidated draft tooling.
"""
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
# Inside stage 0's first candidate [202.6, 146.9, 217.4, 153.1] (panel frame) = [302.6, 196.9, 317.4, 203.1] (board).
REPLACEMENT_NAME = 'jr-pilot:future-output-protection-BCu-replacement:B.Cu'
REPLACEMENT_BOARD = (302.6, 199.2, 317.4, 203.1)   # 14.8 x 3.9 mm = 57.72 mm2
MM = 1e6


def poses(board):
    return {fp.GetReference(): (fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, fp.GetLayer(),
                                fp.GetOrientationDegrees(), fp.IsLocked()) for fp in board.GetFootprints()}


def rings(sps):
    return [[[round(r.CPoint(k).x / MM, 4), round(r.CPoint(k).y / MM, 4)] for k in range(r.PointCount())]
            for r in (sps.Outline(i) for i in range(sps.OutlineCount()))]


def rule_area(board, name, layer, pts, disallow_all):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    z.SetLayer(board.GetLayerID(layer))
    z.SetDoNotAllowTracks(True)
    for m in ('SetDoNotAllowVias', 'SetDoNotAllowPads', 'SetDoNotAllowZoneFills', 'SetDoNotAllowFootprints'):
        getattr(z, m)(disallow_all)
    o = z.Outline()
    idx = o.NewOutline()
    for x, y in pts:
        o.Append(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), idx)
    z.SetUuid(pcbnew.KIID(stable_uuid(BOARD_ID, 'jr-pilot', name)))
    board.Add(z)
    return z


def main(board_path, out_path):
    path = Path(board_path).resolve()
    rel = str(path.relative_to(ROOT))
    if not rel.startswith('.circuit-cache/jr-relief-guard/'):
        raise SystemExit('refusing a board outside .circuit-cache/jr-relief-guard/*/')
    board = pcbnew.LoadBoard(str(path))
    before = poses(board)
    rec = {'board': rel}
    tracks = list(board.GetTracks())
    rec['step1_clean_base'] = {'tracks': sum(t.Type() == pcbnew.PCB_TRACE_T for t in tracks),
                               'arcs': sum(t.Type() == pcbnew.PCB_ARC_T for t in tracks),
                               'vias': sum(t.Type() == pcbnew.PCB_VIA_T for t in tracks), 'removed': len(tracks)}
    if tracks:
        raise SystemExit('copper present on the base copy: remove it as text first (pcbnew Remove is not used)')
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    trims = []
    props = None
    for z in board.Zones():
        name = z.GetZoneName()
        kid = name.split(':')[3] if name.startswith('pcbgen:osc-jack-right:keepout:') else None
        if kid not in TRIM:
            continue
        props = {'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(), 'pads': z.GetDoNotAllowPads(),
                 'zone_fills': z.GetDoNotAllowZoneFills(), 'footprints': z.GetDoNotAllowFootprints()}
        a0 = z.Outline().Area() / MM / MM
        z.Outline().BooleanSubtract(fps[TRIM[kid]].GetCourtyard(pcbnew.B_CrtYd))
        a1 = z.Outline().Area() / MM / MM
        trims.append({'keepout': kid, 'uuid': z.m_Uuid.AsString(), 'footprint': TRIM[kid], 'area_before_mm2': round(a0, 4),
                      'area_after_mm2': round(a1, 4), 'removed_mm2': round(a0 - a1, 4), 'outline_after': rings(z.Outline())})
    assert len(trims) == 3 and all(props.values()), (trims, props)
    x0, y0, x1, y1 = REPLACEMENT_BOARD
    rz = rule_area(board, REPLACEMENT_NAME, 'B.Cu', [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)
    rep = {'name': REPLACEMENT_NAME, 'uuid': rz.m_Uuid.AsString(), 'layer': 'B.Cu', 'board_rect': list(REPLACEMENT_BOARD),
           'panel_rect': [round(x0 - 100, 4), round(y0 - 50, 4), round(x1 - 100, 4), round(y1 - 50, 4)],
           'area_mm2': round(rz.Outline().Area() / MM / MM, 4),
           'disallow': {'tracks': rz.GetDoNotAllowTracks(), 'vias': rz.GetDoNotAllowVias(), 'pads': rz.GetDoNotAllowPads(),
                        'zone_fills': rz.GetDoNotAllowZoneFills(), 'footprints': rz.GetDoNotAllowFootprints()}}
    assert rep['disallow'] == props and 54.0 <= rep['area_mm2'] <= 60.0, rep
    debit = round(sum(t['removed_mm2'] for t in trims), 4)
    rec['step2_keepout_trim'] = {'basis': 'native B.CrtYd polygon (line centre), no margin', 'trimmed': trims, 'debit_mm2': debit,
                                 'debit_by_courtyard_boxes_mm2_reference': 53.97, 'replacement': rep,
                                 'allowance_whole': rep['area_mm2'] >= debit}
    left = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == 'pcbgen:osc-jack-right:neckdown']
    # JR pilot 6 (DS-317): the 44 neck-down areas are kept and used; pilot 2 removed them as text before this step
    assert len(left) == 44, f'expected the 44 neck-down areas, found {len(left)}'
    rec['neckdown_areas_kept'] = len(left)
    d = json.loads((ROOT / 'design/boards' / f'{BOARD_ID}.json').read_text())
    outline = [to_kicad(x, y) for x, y in d['outline']]
    added = []
    for layer in ('In1.Cu', 'In4.Cu'):
        z = rule_area(board, f'jr-pilot:no-signal:{layer}', layer, outline, False)
        added.append({'name': z.GetZoneName(), 'uuid': z.m_Uuid.AsString(), 'layer': layer, 'outline': rings(z.Outline()),
                      'disallow': {'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(), 'pads': z.GetDoNotAllowPads(),
                                   'zone_fills': z.GetDoNotAllowZoneFills(), 'footprints': z.GetDoNotAllowFootprints()}})
    rec['step5_no_signal_areas'] = {'added': added, 'layer_types': {board.GetLayerName(l): pcbnew.LAYER.ShowType(board.GetLayerType(l))
                                                                    for l in board.GetEnabledLayers().CuStack()},
                                    'power_layer_type': 'not used: stage 0 item 9 showed the DSN carries both wire keep-outs'}
    if poses(board) != before:
        raise SystemExit('a footprint pose changed; nothing saved')
    pcbnew.SaveBoard(str(path), board)
    # Expected rule areas after the edits (the DSN check of stage 3 step 1 reads this list).
    exp = []
    for z in board.Zones():
        if z.GetIsRuleArea():
            bb = z.Outline().BBox()
            exp.append({'name': z.GetZoneName(), 'uuid': z.m_Uuid.AsString(),
                        'layers': [board.GetLayerName(l) for l in z.GetLayerSet().Seq()],
                        'bbox': [round(bb.GetLeft() / MM, 4), round(bb.GetTop() / MM, 4), round(bb.GetRight() / MM, 4), round(bb.GetBottom() / MM, 4)],
                        'disallow': {'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(), 'pads': z.GetDoNotAllowPads(),
                                     'zone_fills': z.GetDoNotAllowZoneFills(), 'footprints': z.GetDoNotAllowFootprints()}})
    rec['expected_rule_areas'] = sorted(exp, key=lambda r: r['name'] + r['uuid'])
    Path(out_path).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'removed_copper': rec['step1_clean_base'], 'debit': debit, 'replacement': rep['area_mm2'],
                      'rule_areas': len(exp)}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
