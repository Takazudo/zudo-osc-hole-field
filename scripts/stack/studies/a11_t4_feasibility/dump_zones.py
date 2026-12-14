import sys,json,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); out=[]
for z in b.Zones():
    o=z.Outline()
    pts=[[o.CVertex(i).x/1e6-100,o.CVertex(i).y/1e6-50] for i in range(o.TotalVertices())]
    out.append({'name':z.GetZoneName(),'net':z.GetNetname(),'rule':z.GetIsRuleArea(),'layers':[b.GetLayerName(l) for l in z.GetLayerSet().Seq()],
      'no_fp':z.GetIsRuleArea() and z.GetDoNotAllowFootprints(),'no_pads':z.GetIsRuleArea() and z.GetDoNotAllowPads(),'no_tracks':z.GetIsRuleArea() and z.GetDoNotAllowTracks(),'pts':pts})
json.dump(out,open(sys.argv[2],'w'))
print(len(out), sum(1 for z in out if z['rule']), sum(1 for z in out if z['no_fp'] or z['no_pads']))
