"""Scratch: for each candidate group pose, the silkscreen conflicts (silk vs pad, text vs silk) that the moved
footprints have with any footprint and that the base board does not have. Through scripts/kicad/run.sh."""
import json, sys, pcbnew
board_path, cands_path, out_path = sys.argv[1:4]
b = pcbnew.LoadBoard(board_path)
fps = {f.GetReference(): f for f in b.GetFootprints()}
SILK = {pcbnew.F_SilkS: pcbnew.F_Cu, pcbnew.B_SilkS: pcbnew.B_Cu}

def silk_items(f):
    out = []
    for i, it in enumerate([f.Reference(), f.Value()] + list(f.GraphicalItems())):
        ly = it.GetLayer()
        if ly in SILK and (not hasattr(it, 'IsVisible') or it.IsVisible()):
            out.append((i, ly, isinstance(it, (pcbnew.PCB_TEXT, pcbnew.PCB_FIELD)), it))
    return out

def pairs(refs):
    """Conflicts involving any footprint in refs, keyed by (kind, refA, itemA, refB, itemB)."""
    res = set()
    for r in refs:
        f = fps[r]
        fb = f.GetBoundingBox(True)
        fb.Inflate(pcbnew.FromMM(12))
        mine = silk_items(f)
        for o, g in fps.items():
            if o == r or not fb.Intersects(g.GetBoundingBox(True)):
                continue
            theirs = silk_items(g)
            for i, ly, txt, it in mine:
                sh = it.GetEffectiveShape(ly)
                for p in g.Pads():
                    if p.IsOnLayer(SILK[ly]) and sh.Collide(p.GetEffectiveShape(SILK[ly]), 0):
                        res.add(('silk_over_copper', r, i, o, 'pad' + p.GetNumber()))
                for j, lo, txto, ito in theirs:
                    if lo == ly and (txt or txto) and sh.Collide(ito.GetEffectiveShape(lo), 0):
                        res.add(('silk_overlap', min((r, i), (o, j)), max((r, i), (o, j))))
            for j, lo, txto, ito in theirs:
                sh = ito.GetEffectiveShape(lo)
                for p in f.Pads():
                    if p.IsOnLayer(SILK[lo]) and sh.Collide(p.GetEffectiveShape(SILK[lo]), 0):
                        res.add(('silk_over_copper', o, j, r, 'pad' + p.GetNumber()))
    return res

cands = json.load(open(cands_path))
refs = sorted({m for c in cands for m in c['moves']})
orig = {r: (fps[r].GetPosition(), fps[r].GetOrientation()) for r in refs}
base = pairs(refs)
res = []
for c in cands:
    for m, d in c['moves'].items():
        f = fps[m]
        if d.get('rot'):
            f.Rotate(f.GetPosition(), pcbnew.EDA_ANGLE(float(d['rot']), pcbnew.DEGREES_T))
        f.Move(pcbnew.VECTOR2I(int(round(d['dx'] * 1e6)), int(round(d['dy'] * 1e6))))
    new = pairs(list(c['moves'])) - base
    res.append({'pose': c['pose'], 'new': sorted(map(str, new))})
    for m in c['moves']:
        fps[m].SetOrientation(orig[m][1]); fps[m].SetPosition(orig[m][0])
json.dump(res, open(out_path, 'w'), indent=1)
ok = [r['pose'] for r in res if not r['new']]
print('candidates', len(res), 'clean', len(ok), ok[:5])
