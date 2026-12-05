"""JR block relief study (DS-327): write one scratch board from the unchanged base and a level's move list (oracle).

Usage: python3 apply_moves.py BASE_BOARD MOVES.json OUT_BOARD RECORD.json   (through scripts/kicad/run.sh; OUT_BOARD's
folder already holds a copy of the base's project, rule, schematic and library files, which the caller compares)
For each moved footprint, in reference order: a face change is KiCad's own left-right flip at the footprint position
(FOOTPRINT.Flip(position, LEFT_RIGHT)), then the translation (FOOTPRINT.Move by dx, dy in nm). Nothing else is touched.
The saved board is reloaded and compared with the base: every footprint not in the list keeps reference, UUID, position,
face, orientation and lock; every pad keeps net, attribute, size, drill and layer count; the moved footprints' pad
centres and faces equal the host prediction of levels.py (0.0001 mm); nets, Edge.Cuts shapes, zones and rule areas
(name, net, layers, outline) and tracks are identical. Any difference is a STOP (exit 1). Refuses an output outside
.circuit-cache/jr-relief-guard/scratch/. Unvalidated draft tooling; the board is a scratch study board, not a candidate.
"""
import hashlib
import json
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]


def snapshot(b):
    fps = {fp.GetReference(): [fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, b.GetLayerName(fp.GetLayer()),
                               round(fp.GetOrientationDegrees(), 6), fp.IsLocked(), fp.GetFPIDAsString()] for fp in b.GetFootprints()}
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            k = f'{fp.GetReference()}.{p.GetNumber()}.{p.m_Uuid.AsString()}'
            pads[k] = {'net': p.GetNetname(), 'attr': int(p.GetAttribute()), 'size': [p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y],
                       'drill': p.GetDrillSize().x, 'layers': len(list(p.GetLayerSet().Seq())),
                       'cu': sorted(b.GetLayerName(l) for l in p.GetLayerSet().Seq() if l in (pcbnew.F_Cu, pcbnew.B_Cu)),
                       'xy': [p.GetPosition().x, p.GetPosition().y]}
    nets = sorted(str(n) for n in b.GetNetsByName().keys())
    edge = sorted([d.GetShape(), d.GetStart().x, d.GetStart().y, d.GetEnd().x, d.GetEnd().y] for d in b.GetDrawings()
                  if d.GetLayer() == pcbnew.Edge_Cuts and d.Type() == pcbnew.PCB_SHAPE_T)
    zones = {z.m_Uuid.AsString(): [z.GetZoneName(), z.GetNetname(), sorted(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), z.GetIsRuleArea(),
                                   [[z.Outline().CVertex(i).x, z.Outline().CVertex(i).y] for i in range(z.Outline().TotalVertices())],
                                   [z.GetDoNotAllowTracks(), z.GetDoNotAllowVias(), z.GetDoNotAllowPads(), z.GetDoNotAllowZoneFills(),
                                    z.GetDoNotAllowFootprints()] if z.GetIsRuleArea() else None]
             for z in b.Zones()}
    tracks = sorted([t.m_Uuid.AsString(), t.GetNetname(), t.Type()] for t in b.GetTracks())
    ds = b.GetDesignSettings()
    rules = {'copper_layers': b.GetCopperLayerCount(), 'min_clearance': ds.m_MinClearance, 'track_min': ds.m_TrackMinWidth,
             'via_min': ds.m_ViasMinSize, 'hole_clearance': ds.m_HoleClearance, 'hole_to_hole': ds.m_HoleToHoleMin,
             'edge_clearance': ds.m_CopperEdgeClearance}
    return {'footprints': fps, 'pads': pads, 'nets': nets, 'edge': edge, 'zones': zones, 'tracks': tracks, 'rules': rules}


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def main(src, moves_p, out, rec_p):
    o = Path(out).resolve()
    if not str(o.relative_to(ROOT)).startswith('.circuit-cache/jr-relief-guard/scratch/'):
        raise SystemExit('refusing an output outside .circuit-cache/jr-relief-guard/scratch/')
    mv = json.loads(Path(moves_p).read_text())
    b = pcbnew.LoadBoard(src)
    before = snapshot(b)
    applied = []
    for ref in sorted(mv['moves'], key=lambda r: [int(x) if x.isdigit() else x for x in __import__('re').split(r'(\d+)', r)]):
        m = mv['moves'][ref]
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            raise SystemExit(f'STOP: {ref} not on the board')
        if m.get('flip'):
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        dx, dy = int(round(m['dx'] * 1e6)), int(round(m['dy'] * 1e6))
        fp.Move(pcbnew.VECTOR2I(dx, dy))
        applied.append({'ref': ref, 'dx_nm': dx, 'dy_nm': dy, 'flip': bool(m.get('flip'))})
    pcbnew.SaveBoard(str(o), b)
    a = snapshot(pcbnew.LoadBoard(str(o)))
    moved = set(mv['moves'])
    fails = []
    for r, v in before['footprints'].items():
        w = a['footprints'].get(r)
        if w is None:
            fails.append(f'{r} missing')
        elif r not in moved and w != v:
            fails.append(f'fixed or unmoved footprint {r} changed: {v} -> {w}')
        elif r in moved and (w[0], w[5], w[6]) != (v[0], v[5], v[6]):
            fails.append(f'moved footprint {r} changed identity, UUID or lock')
    if set(a['footprints']) != set(before['footprints']):
        fails.append('footprint set differs')
    if set(a['pads']) != set(before['pads']):
        fails.append('pad set differs')
    for k, v in before['pads'].items():
        w = a['pads'].get(k)
        if w is None:
            continue
        ref = k.split('.')[0]
        for f in ('net', 'attr', 'size', 'drill', 'layers'):
            if v[f] != w[f]:
                fails.append(f'pad {k} {f} changed')
        if ref not in moved and (v['xy'] != w['xy'] or v['cu'] != w['cu']):
            fails.append(f'pad {k} of an unmoved footprint moved')
    pred_bad = []
    for ref, pr in mv['predicted'].items():
        got = sorted([[k.split('.')[1], round(w['xy'][0] / 1e6, 4), round(w['xy'][1] / 1e6, 4), w['cu']] for k, w in a['pads'].items()
                      if k.split('.')[0] == ref], key=lambda x: ([int(t) if t.isdigit() else t for t in __import__('re').split(r'(\d+)', x[0])], x[1], x[2]))
        exp = pr['pads']
        if len(got) != len(exp):
            pred_bad.append(ref)
            continue
        for g, e in zip(got, exp):
            ecu = [l for l in e[3] if l in ('F.Cu', 'B.Cu')]
            if g[0] != e[0] or abs(g[1] - e[1]) > 1e-4 or abs(g[2] - e[2]) > 1e-4 or (len(ecu) == 1 and g[3] != ecu):
                pred_bad.append(ref)
                break
        if a['footprints'][ref][3] != pr['side']:
            pred_bad.append(ref)
    if pred_bad:
        fails.append(f'moved pads differ from the host prediction: {sorted(set(pred_bad))}')
    cmp = {k: before[k] == a[k] for k in ('nets', 'edge', 'zones', 'tracks', 'rules')}
    for k, v in cmp.items():
        if not v:
            fails.append(f'{k} changed')
    rec = {'brief': 'DS-327 Revision 1, JR block relief study', 'status': 'UNVALIDATED DRAFT; scratch, not a candidate', 'source': src,
           'moves': moves_p, 'level': mv['level'], 'output': str(o.relative_to(ROOT)), 'applied': applied, 'unchanged': cmp,
           'snapshot_sha256': {k: h(before[k]) for k in ('nets', 'edge', 'zones', 'rules')},
           'footprints_moved': len(moved), 'face_changes': sum(1 for x in applied if x['flip']), 'failures': fails[:50],
           'failure_count': len(fails), 'verdict': 'PASS' if not fails else 'STOP'}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'moved': len(moved), 'flips': rec['face_changes'], 'failures': fails[:5]}))
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main(*sys.argv[1:5])
