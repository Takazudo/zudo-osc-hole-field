import pcbnew,sys
for p in sys.argv[1:]:
    b=pcbnew.LoadBoard(p)
    assert pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity(); c=b.GetConnectivity()
    vias=[t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
    print(p.split('/')[-3], p.split('/')[-1], 'vias', len(vias), 'F', sum(c.TestTrackEndpointDangling(v, False) for v in vias), 'T', sum(c.TestTrackEndpointDangling(v, True) for v in vias))
