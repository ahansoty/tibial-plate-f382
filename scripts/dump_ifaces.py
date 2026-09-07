import pythoncom, sys
VT = {pythoncom.VT_I4:"Long", pythoncom.VT_I2:"Integer", pythoncom.VT_R8:"Double", pythoncom.VT_R4:"Single", pythoncom.VT_BSTR:"String", pythoncom.VT_BOOL:"Boolean", pythoncom.VT_VARIANT:"Variant", pythoncom.VT_DISPATCH:"Object", pythoncom.VT_VOID:"void", pythoncom.VT_HRESULT:"HRESULT", pythoncom.VT_UNKNOWN:"IUnknown", pythoncom.VT_UI1:"Byte", pythoncom.VT_UI4:"ULong", pythoncom.VT_I8:"LongLong", pythoncom.VT_PTR:"ptr", pythoncom.VT_USERDEFINED:"UserDef", pythoncom.VT_SAFEARRAY:"SafeArray", pythoncom.VT_CARRAY:"CArray", pythoncom.VT_INT:"Int", pythoncom.VT_UINT:"UInt", pythoncom.VT_DATE:"Date"}
def tname(td, ti):
    t = td[0] if isinstance(td, tuple) else td
    if isinstance(t, tuple):  # (vt, subtype)
        vt, sub = t[0], t[1]
        if vt == pythoncom.VT_PTR: return tname(sub, ti)+"*"
        if vt == pythoncom.VT_SAFEARRAY: return "SafeArray<"+tname(sub, ti)+">"
        if vt == pythoncom.VT_USERDEFINED:
            try:
                rti = ti.GetRefTypeInfo(sub); return rti.GetDocumentation(-1)[0]
            except Exception: return "UserDef"
        return VT.get(vt, str(vt))
    return VT.get(t, str(t))
def dump(tlb_path, out, only=None):
    tlb = pythoncom.LoadTypeLib(tlb_path)
    with open(out, "w", encoding="utf-8") as f:
        for i in range(tlb.GetTypeInfoCount()):
            try:
                name = tlb.GetDocumentation(i)[0]
                ti = tlb.GetTypeInfo(i); ta = ti.GetTypeAttr()
                if ta.typekind not in (pythoncom.TKIND_DISPATCH, pythoncom.TKIND_INTERFACE): continue
                if only and name not in only: continue
                f.write(f"\n#### {name}\n")
                for j in range(ta.cFuncs):
                    fd = ti.GetFuncDesc(j)
                    names = ti.GetNames(fd.memid)
                    kind = {1:"", 2:"get ", 4:"put ", 8:"putref "}.get(fd.invkind, "")
                    params = []
                    for k, ed in enumerate(fd.args):
                        pn = names[k+1] if k+1 < len(names) else f"p{k}"
                        flags = ed[1] if len(ed) > 1 else 0
                        io = []
                        if flags & 1: io.append("in")
                        if flags & 2: io.append("out")
                        if flags & 8: io.append("retval")
                        params.append(f"{pn}:{tname(ed, ti)}[{','.join(io)}]")
                    f.write(f"  {kind}{names[0]}({', '.join(params)}) -> {tname(fd.rettype, ti)}\n")
            except Exception as e:
                f.write(f"  !! {e}\n")
dump(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.tlb", "ifaces_cosworks.txt")
sw_only = {"ISldWorks","IModelDoc2","IModelDocExtension","IFeatureManager","ISketchManager","IPartDoc","IAssemblyDoc","IEquationMgr","IFeature","ISketchSegment","ISketchLine","ISketchArc","ISketchPoint","IBody2","IFace2","IComponent2","IMathUtility","IMathTransform","IConfigurationManager","IDimension","IDisplayDimension","ISelectionMgr","IView","IModelView","ILinearPatternFeatureData","IRefPlaneFeatureData","ISplitLineFeatureData","IChamferFeatureData2","IExtrudeFeatureData2","IMate2","IEntity","IMassProperty","ISketch","IPropertyManagerPage2"}
dump(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\sldworks.tlb", "ifaces_sldworks.txt", sw_only)
print("cosworks:", sum(1 for _ in open("ifaces_cosworks.txt", encoding="utf-8")), "sldworks:", sum(1 for _ in open("ifaces_sldworks.txt", encoding="utf-8")))
