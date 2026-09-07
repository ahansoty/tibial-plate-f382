"""render_images.py - documentation renders of the plate part and the assembly
(reference geometry hidden, views framed and scaled, fixed bitmap sizes).
Run only when no macro is using SOLIDWORKS."""
import os, time
import win32com.client, pythoncom
from win32com.client import VARIANT
from PIL import Image

OUT = r"C:\Users\ahans\tibial-plate-f382\output"
NOTHING = VARIANT(pythoncom.VT_DISPATCH, None)
def L(): return VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
HIDE_ALL_TYPES = 198

sw = win32com.client.Dispatch("SldWorks.Application")
sw.Visible = True
d = sw.ActiveDoc; n = 0
while d is not None and n < 10:
    sw.CloseDoc(d.GetTitle); n += 1; d = sw.ActiveDoc

def save(model, name, w, h):
    model.GraphicsRedraw2()
    ok = model.SaveBMP(os.path.join(OUT, name + ".bmp"), w, h)
    im = Image.open(os.path.join(OUT, name + ".bmp")); im.save(os.path.join(OUT, name + ".png"))
    print(f"  {name}.png {im.size} ok={ok}")

def view(model, named, vid, scale_mult=1.0):
    model.ShowNamedView2(named, vid)
    model.ViewZoomtofit2()
    if scale_mult != 1.0:
        v = model.ActiveView
        v.Scale2 = v.Scale2 * scale_mult
    model.GraphicsRedraw2()

def zoom_to_ray(model, ox, oy, oz, dx, dy, dz, zoom_out=0):
    model.ClearSelection2(True)
    ok = model.Extension.SelectByRay(ox, oy, oz, dx, dy, dz, 0.0003, 2, False, 0, 0)
    if ok:
        model.ViewZoomToSelection()
    model.ClearSelection2(True)
    for _ in range(zoom_out):
        model.ViewZoomOut()
    model.GraphicsRedraw2()
    return ok

errs, warns = L(), L()
# ---------------- plate
p = sw.OpenDoc6(os.path.join(OUT, "plate.SLDPRT"), 1, 1, "", errs, warns)
sw.ActivateDoc2(p.GetTitle, True, errs)
ext = p.Extension
ext.SetUserPreferenceToggle(HIDE_ALL_TYPES, 0, True)
view(p, "*Isometric", 7, 1.15); save(p, "plate_iso", 1600, 700)
view(p, "*Top", 5, 3.2);        save(p, "plate_top", 1600, 300)
view(p, "*Isometric", 7)
zoom_to_ray(p, -0.063, 0.004, 0, 0, 0, 1, 2)      # countersink cone of the hole at x = -63 mm, then zoom out twice
save(p, "plate_hole_detail", 1000, 700)
view(p, "*Front", 1, 3.0);      save(p, "plate_front", 1600, 300)
ext.SetUserPreferenceToggle(HIDE_ALL_TYPES, 0, False)
sw.CloseDoc(p.GetTitle)

# ---------------- assembly
a = sw.OpenDoc6(os.path.join(OUT, "tibia_assembly.SLDASM"), 2, 1, "", errs, warns)
sw.ActivateDoc2(a.GetTitle, True, errs)
ext = a.Extension
ext.SetUserPreferenceToggle(HIDE_ALL_TYPES, 0, True)
view(a, "*Isometric", 7, 1.15); save(a, "assembly_iso", 1600, 800)
view(a, "*Front", 1, 1.6);      save(a, "assembly_front", 1600, 500)
view(a, "*Right", 4, 1.0);      save(a, "assembly_end", 700, 700)
view(a, "*Isometric", 7)
zoom_to_ray(a, 0.02, -0.014, 0, -1, 0, 0, 1)       # fracture face of the distal fragment (ray along the medullary canal)
save(a, "assembly_fracture_detail", 1000, 700)
ext.SetUserPreferenceToggle(HIDE_ALL_TYPES, 0, False)
sw.CloseDoc(a.GetTitle)
print("done")
