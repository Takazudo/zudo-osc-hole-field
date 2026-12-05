import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1])
assert pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c=b.GetConnectivity()
print([m for m in dir(c) if 'angl' in m.lower()])
vias=[t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
n=0
for v in vias:
    try:
        if c.TestTrackEndpointDangling(v, False): n+=1
    except TypeError as e:
        print('sig', e); break
print('vias', len(vias), 'dangling', n)
