import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1])
ds=b.GetDesignSettings()
print([m for m in dir(ds) if 'tack' in m.lower()])
print([m for m in dir(b) if 'tack' in m.lower() or 'CopperLayer' in m])
b.SetCopperLayerCount(8)
print(b.GetCopperLayerCount(), [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()])
pcbnew.SaveBoard(sys.argv[2], b)
