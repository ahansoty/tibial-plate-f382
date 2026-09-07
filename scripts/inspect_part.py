import win32com.client, pythoncom, os, sys
from win32com.client import VARIANT
sw = win32com.client.Dispatch("SldWorks.Application")
p = r"C:\Users\ahans\tibial-plate-f382\output\plate.SLDPRT"
errs = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0); warns = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
m = sw.OpenDoc6(p, 1, 1, "", errs, warns)
print("opened:", m is not None, "errs", errs.value)
f = m.FirstFeature
print("--- features ---")
while f is not None:
    def cg(obj, name, *a):
        try:
            v = getattr(obj, name)
            return v(*a) if callable(v) else v
        except Exception as e:
            return "?" + str(e)[:30]
    print(f"  {str(cg(f,'Name')):28s} {str(cg(f,'GetTypeName2')):22s} suppressed={cg(f,'IsSuppressed')} err={cg(f,'GetErrorCode2', True)}")
    f = f.GetNextFeature
print("--- bodies/faces ---")
bodies = m.GetBodies2(0, True)
def cg(obj, name, *a):
    v = getattr(obj, name)
    if callable(v):
        try:
            return v(*a)
        except Exception:
            return v
    return v
for b in bodies or []:
    print("body faces:", cg(b, "GetFaceCount"))
    fc = cg(b, "GetFirstFace")
    i = 0
    while fc is not None:
        s = cg(fc, "GetSurface")
        typ = "PLANE" if cg(s, "IsPlane") else "CYL" if cg(s, "IsCylinder") else "CONE" if cg(s, "IsCone") else "OTHER"
        box = cg(fc, "GetBox")
        print(f"   face{i:2d} {typ:5s} box x[{box[0]*1e3:7.2f},{box[3]*1e3:7.2f}] y[{box[1]*1e3:6.2f},{box[4]*1e3:6.2f}] z[{box[2]*1e3:6.2f},{box[5]*1e3:6.2f}]")
        i += 1
        fc = cg(fc, 'GetNextFace')
print("--- equations ---")
eq = m.GetEquationMgr
for i in range(eq.GetCount):
    print(f"  [{i}] {eq.Equation(i)}  => {eq.Value(i)}")
m.ShowNamedView2("*Isometric", 7); m.ViewZoomtofit2()
m.SaveBMP(r"C:\Users\ahans\tibial-plate-f382\scripts\plate_iso.bmp", 1200, 700)
m.ShowNamedView2("*Top", 5); m.ViewZoomtofit2()
m.SaveBMP(r"C:\Users\ahans\tibial-plate-f382\scripts\plate_top.bmp", 1600, 400)
sw.CloseDoc(m.GetTitle)
# --- material DB test on a scratch part
print("--- material db test ---")
tmpl = sw.GetUserPreferenceStringValue(8)
d = sw.NewDocument(tmpl, 0, 0, 0)
db8 = r"C:\Users\ahans\tibial-plate-f382\output\tibial_plate_materials.sldmat"
raw = open(db8, "rb").read()
print("sldmat bytes:", len(raw), "starts:", raw[:60])
d.SetMaterialPropertyName2("", db8, "Ti-6Al-4V Grade 5 (ASTM B265)")
dbv = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
print("utf8 result:", repr(d.GetMaterialPropertyName2("", dbv)), dbv.value)
# write utf-16 variant
txt = raw.decode("utf-8").replace('encoding="utf-8"', 'encoding="utf-16"')
db16 = r"C:\Users\ahans\tibial-plate-f382\output\tibial_plate_materials_u16.sldmat"
open(db16, "wb").write(txt.encode("utf-16"))
d.SetMaterialPropertyName2("", db16, "Ti-6Al-4V Grade 5 (ASTM B265)")
dbv = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
print("utf16 result:", repr(d.GetMaterialPropertyName2("", dbv)), dbv.value)
d.SetMaterialPropertyName2("", r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\lang\english\sldmaterials\solidworks materials.sldmat", "Ti-6Al-4VSolution treated and aged (SS)")
dbv = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
print("builtin result:", repr(d.GetMaterialPropertyName2("", dbv)), dbv.value)
sw.CloseDoc(d.GetTitle)
