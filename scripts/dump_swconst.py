import pythoncom, os
tlb_path = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\swconst.tlb"
print("exists", os.path.exists(tlb_path))
tlb = pythoncom.LoadTypeLib(tlb_path)
n = tlb.GetTypeInfoCount()
with open("enums_swconst.txt","w") as f:
    for i in range(n):
        try:
            name = tlb.GetDocumentation(i)[0]
            ti = tlb.GetTypeInfo(i); ta = ti.GetTypeAttr()
            if ta.typekind != pythoncom.TKIND_ENUM: continue
            f.write(f"== {name}\n")
            for j in range(ta.cVars):
                vd = ti.GetVarDesc(j); f.write(f"  {ti.GetNames(vd.memid)[0]} = {vd.value}\n")
        except Exception: pass
print("lines", sum(1 for _ in open("enums_swconst.txt")))
