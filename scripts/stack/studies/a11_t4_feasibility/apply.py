"""A11 T4 feasibility (DS-390): write the scratch JL board from the unchanged base and a move list (oracle).
Usage: python3 apply.py BASE MOVES.json OUT RECORD.json   (through scripts/kicad/run.sh)
Per moved footprint: Flip at its own position (left-right), Rotate at its own position, Move by (dx, dy). The L07
connector is set to its absolute site. Every other footprint, pad net, edge, zone and track is compared with the base
after reload; a difference is a STOP. Scratch only; unvalidated draft."""
import json, sys, pcbnew
from pathlib import Path
def snap(b):
    fps = {f.GetReference(): [f.m_Uuid.AsString(), f.GetPosition().x, f.GetPosition().y, b.GetLayerName(f.GetLayer()), round(f.GetOrientationDegrees(), 6), f.IsLocked()] for f in b.GetFootprints()}
    nets = {f'{f.GetReference()}.{p.GetNumber()}.{p.m_Uuid.AsString()}': p.GetNetname() for f in b.GetFootprints() for p in f.Pads()}
    edge = sorted([d.GetShape(), d.GetStart().x, d.GetStart().y, d.GetEnd().x, d.GetEnd().y] for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
    zones = sorted([z.m_Uuid.AsString(), z.GetZoneName(), z.GetNetname(), z.Outline().TotalVertices()] for z in b.Zones())
    return fps, nets, edge, zones, len(b.GetTracks())
def geo(b, f):
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.GetLayer() == pcbnew.B_Cu else pcbnew.F_CrtYd).BBox()
    return {'side': b.GetLayerName(f.GetLayer()), 'xy': [f.GetPosition().x / 1e6 - 100, f.GetPosition().y / 1e6 - 50], 'rot': round(f.GetOrientationDegrees(), 4),
            'courtyard_bbox': [cy.GetLeft() / 1e6 - 100, cy.GetTop() / 1e6 - 50, cy.GetRight() / 1e6 - 100, cy.GetBottom() / 1e6 - 50],
            'pads': {p.GetNumber() or f'#{i}': [round(p.GetPosition().x / 1e6 - 100, 4), round(p.GetPosition().y / 1e6 - 50, 4)] for i, p in enumerate(f.Pads())}}
src, mvp, out, recp = sys.argv[1:5]
mv = json.loads(Path(mvp).read_text())
b = pcbnew.LoadBoard(src); before = snap(b)
for ref, m in sorted(mv['moves'].items()):
    f = b.FindFootprintByReference(ref)
    if f is None: raise SystemExit('STOP: no ' + ref)
    if m.get('flip'): f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    if m.get('rot'): f.Rotate(f.GetPosition(), pcbnew.EDA_ANGLE(float(m['rot']), pcbnew.DEGREES_T))
    f.Move(pcbnew.VECTOR2I(int(round(m['dx'] * 1e6)), int(round(m['dy'] * 1e6))))
for ref, a in mv.get('absolute', {}).items():
    f = b.FindFootprintByReference(ref)
    if a['side'] != b.GetLayerName(f.GetLayer()): raise SystemExit('STOP: absolute pose changes face of ' + ref)
    f.SetPosition(pcbnew.VECTOR2I(int(round(a['x'] * 1e6)), int(round(a['y'] * 1e6))))
    f.SetOrientationDegrees(a['rot'])
pcbnew.SaveBoard(out, b)
b2 = pcbnew.LoadBoard(out); after = snap(b2)
moved = set(mv['moves']) | set(mv.get('absolute', {}))
fails = [r for r in before[0] if r not in moved and before[0][r] != after[0].get(r)]
fails += ['nets differ'] if before[1] != after[1] else []
fails += ['edges differ'] if before[2] != after[2] else []
fails += ['zones differ'] if before[3] != after[3] else []
fails += ['tracks differ'] if before[4] != after[4] else []
rec = {'moved': {r: geo(b2, b2.FindFootprintByReference(r)) for r in sorted(moved)}, 'fails': fails}
Path(recp).write_text(json.dumps(rec, indent=1))
print('moved', len(moved), 'fails', fails)
if fails: raise SystemExit(1)
