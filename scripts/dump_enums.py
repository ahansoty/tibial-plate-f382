import pythoncom, sys, os
from win32com.client import gencache
def dump(tlb_path, wanted_prefixes, out):
    tlb = pythoncom.LoadTypeLib(tlb_path)
    n = tlb.GetTypeInfoCount()
    with open(out, "w") as f:
        for i in range(n):
            try:
                name = tlb.GetDocumentation(i)[0]
                ti = tlb.GetTypeInfo(i)
                ta = ti.GetTypeAttr()
                if ta.typekind != pythoncom.TKIND_ENUM: continue
                if wanted_prefixes and not any(name.startswith(p) or p in name for p in wanted_prefixes): continue
                f.write(f"== {name}\n")
                for j in range(ta.cVars):
                    vd = ti.GetVarDesc(j)
                    vname = ti.GetNames(vd.memid)[0]
                    f.write(f"  {vname} = {vd.value}\n")
            except Exception as e:
                pass
sim = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.tlb"
sw  = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\sldworks.tlb"
print("cosworks tlb exists", os.path.exists(sim), "sldworks tlb exists", os.path.exists(sw))
dump(sim, [], "enums_cosworks.txt")
dump(sw, ["swEndConditions","swDocumentTypes","swSelectType","swRunMacro","swMateType","swMateAlign","swUserPreference","swFeatureChamfer","swChamfer","swSaveAsOptions","swSaveAsVersion","swSketchSegments","swEquationType","swSelectionOptions","swDimensionParamType","swChamferType","swPatternDirection","swSplitLine","swAddComponent","swSaveAsVersion_e","swMate","swMateDistance","swFeatureFilletType","swFilletType","swDocTemplate","swDefaultTemplate","swSettingsType","swImageQuality","swExportData","swBodyType","swEndConditions"], "enums_sldworks.txt")
print("cosworks lines:", sum(1 for _ in open("enums_cosworks.txt")))
print("sldworks lines:", sum(1 for _ in open("enums_sldworks.txt")))
