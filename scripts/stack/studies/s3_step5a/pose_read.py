import sys, pcbnew
a = pcbnew.LoadBoard(sys.argv[1]); b = pcbnew.LoadBoard(sys.argv[2])
def poses(bd):
    return {f.GetReference(): (f.GetPosition().x, f.GetPosition().y, f.GetLayer(), round(f.GetOrientationDegrees(), 3)) for f in bd.GetFootprints()}
pa, pb = poses(a), poses(b)
changed = sorted(r for r in pa if pa[r] != pb.get(r))
print('changed', changed)
for r in changed:
    print(r, pa[r], '->', pb[r], 'mm', pcbnew.ToMM(pb[r][0]), pcbnew.ToMM(pb[r][1]))
print('tracks', len(a.GetTracks()), len(b.GetTracks()))
