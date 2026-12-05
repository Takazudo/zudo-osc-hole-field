import pcbnew,sys,collections
b=pcbnew.LoadBoard(sys.argv[1])
print('copper layers', b.GetCopperLayerCount())
c=collections.Counter()
for z in b.Zones():
    ls=[b.GetLayerName(l) for l in z.GetLayerSet().Seq()]
    if z.GetIsRuleArea():
        c[(tuple(ls), z.GetDoNotAllowTracks(), z.GetDoNotAllowVias(), z.GetZoneName().split(':')[2] if z.GetZoneName().count(':')>2 else z.GetZoneName()[:30])]+=1
    else:
        print('ZONE', z.GetZoneName(), z.GetNetname(), ls, z.GetAssignedPriority(), pcbnew.ToMM(z.GetLocalClearance() or 0), z.GetPadConnection(), z.GetIslandRemovalMode(), z.Outline().OutlineCount())
for k,v in sorted(c.items(), key=str)[:40]: print('RULE',k,v)
fpk=collections.Counter()
for fp in b.GetFootprints():
    for z in fp.Zones():
        fpk[tuple(b.GetLayerName(l) for l in z.GetLayerSet().Seq())]+=1
print('footprint rule areas', fpk)
pk=collections.Counter()
for fp in b.GetFootprints():
    for p in fp.Pads():
        ls=p.GetLayerSet()
        if p.HasHole(): pk[(p.GetAttribute(), tuple(b.GetLayerName(l) for l in ls.CuStack()))]+=1
print('TH pads', pk)
