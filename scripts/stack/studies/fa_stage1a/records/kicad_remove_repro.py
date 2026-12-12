import sys,pcbnew
path,kind=sys.argv[1],sys.argv[2]
board=pcbnew.LoadBoard(path)
pick={'zone':lambda:list(board.Zones())[-2:],'fp':lambda:list(board.GetFootprints())[-2:],'track':lambda:list(board.GetTracks())[-2:]}[kind]()
for x in pick:(board.Delete(x) if len(sys.argv)>3 else board.Remove(x))
del pick,x
zs=list(board.Zones());fps=list(board.GetFootprints())
print(kind,'badzones',[i for i,z in enumerate(zs) if type(z).__name__!='ZONE'][:5],'badfps',[i for i,f in enumerate(fps) if type(f).__name__!='FOOTPRINT'][:5],flush=True)
