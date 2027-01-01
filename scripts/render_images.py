"""render_images.py - professional documentation images.

* SOLIDWORKS renders on a plain white viewport (user preference set for the run and restored),
  reference geometry hidden, auto-cropped to the content and centred on a 16:10 canvas.
* Simulation plots re-exported with the model kept clear of the legend, the SOLIDWORKS
  title block removed, and a typeset caption (Segoe UI) added.

usage: python render_images.py [part|asm|fea|all] [--hero-variants]
"""
import os, sys, glob, time, math
import win32com.client, pythoncom
from win32com.client import VARIANT
from PIL import Image, ImageDraw, ImageFont, ImageChops

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
RAW = os.path.join(OUT, "_raw"); os.makedirs(RAW, exist_ok=True)
NOTHING = VARIANT(pythoncom.VT_DISPATCH, None)
def L(): return VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
HIDE_ALL_TYPES, BG_APPEARANCE, BG_COLOR = 198, 305, 99
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"; FONT_SEMI = r"C:\Windows\Fonts\segoeuisl.ttf"; FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
INK, INK2 = (26, 29, 32), (76, 84, 90)

# ------------------------------------------------------------------ compositing
def autocrop(im, thresh=244, margin=0):
    g = im.convert("L").point(lambda v: 255 if v < thresh else 0)
    bb = g.getbbox()
    if not bb: return im
    x0, y0, x1, y1 = bb
    return im.crop((max(0, x0 - margin), max(0, y0 - margin), min(im.width, x1 + margin), min(im.height, y1 + margin)))

def compose(src, dst, size=(1600, 1000), caption=None, sub=None, whiten=None, pad=0.05, max_fill=0.9):
    im = Image.open(src).convert("RGB")
    if whiten:                                   # blank the SOLIDWORKS plot title block
        x0, y0, x1, y1 = whiten
        ImageDraw.Draw(im).rectangle((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)), fill="white")
    im = autocrop(im, margin=6)
    W, H = size
    canvas = Image.new("RGB", size, "white")
    top = 0
    if caption:
        d = ImageDraw.Draw(canvas)
        f1 = ImageFont.truetype(FONT_SEMI, 34); f2 = ImageFont.truetype(FONT_REG, 22)
        d.text((int(0.05 * W), int(0.045 * H)), caption, font=f1, fill=INK)
        top = int(0.045 * H) + 48
        if sub:
            d.text((int(0.05 * W), top), sub, font=f2, fill=INK2); top += 36
    ax0, ay0 = int(pad * W), top + int(pad * H) if caption else int(pad * H)
    ax1, ay1 = W - int(pad * W), H - int(pad * H)
    aw, ah = ax1 - ax0, ay1 - ay0
    s = min(aw / im.width, ah / im.height) * (max_fill if not caption else 1.0)
    s = min(s, 1.0) if im.width >= aw else s                     # never upscale small rasters beyond 1:1 unless needed
    nw, nh = max(1, int(im.width * s)), max(1, int(im.height * s))
    im2 = im.resize((nw, nh), Image.LANCZOS)
    canvas.paste(im2, (ax0 + (aw - nw) // 2, ay0 + (ah - nh) // 2))
    canvas.save(dst, optimize=True)
    return canvas.size

# ------------------------------------------------------------------ SOLIDWORKS
def connect():
    sw = win32com.client.Dispatch("SldWorks.Application"); sw.Visible = True
    d = sw.ActiveDoc; n = 0
    while d is not None and n < 10:
        sw.CloseDoc(d.GetTitle); n += 1; d = sw.ActiveDoc
    return sw

class WhiteViewport:
    """plain white viewport background for the duration of the run; user setting restored afterwards"""
    def __init__(self, sw): self.sw = sw
    def __enter__(self):
        self.app = self.sw.GetUserPreferenceIntegerValue(BG_APPEARANCE)
        self.col = self.sw.GetUserPreferenceIntegerValue(BG_COLOR)
        self.sw.SetUserPreferenceIntegerValue(BG_APPEARANCE, 0)
        self.sw.SetUserPreferenceIntegerValue(BG_COLOR, 0xFFFFFF)
        return self
    def __exit__(self, *a):
        self.sw.SetUserPreferenceIntegerValue(BG_APPEARANCE, self.app)
        self.sw.SetUserPreferenceIntegerValue(BG_COLOR, self.col)

def open_doc(sw, path, kind):
    errs, warns = L(), L()
    m = sw.OpenDoc6(path, kind, 1, "", errs, warns)
    sw.ActivateDoc2(m.GetTitle, True, errs)
    m.Extension.SetUserPreferenceToggle(HIDE_ALL_TYPES, 0, True)
    return m

def view(m, named, vid, rot=None, scale=0.92):
    m.ShowNamedView2(named, vid)
    if rot:
        m.ActiveView.RotateAboutCenter(rot[0], rot[1])
    m.ViewZoomtofit2()
    if scale != 1.0:                            # NB: the Scale2 setter blanks SaveBMP output in assembly documents
        v = m.ActiveView; v.Scale2 = v.Scale2 * scale
    m.GraphicsRedraw2()

def snap(m, name, w=2400, h=1500):
    p = os.path.join(RAW, name + ".bmp")
    m.GraphicsRedraw2(); m.SaveBMP(p, w, h)
    return p

def face_at(m, ox, oy, oz, dx, dy, dz):
    m.ClearSelection2(True)
    ok = m.Extension.SelectByRay(ox, oy, oz, dx, dy, dz, 0.0003, 2, False, 0, 0)
    f = m.SelectionManager.GetSelectedObject6(1, -1) if ok else None
    m.ClearSelection2(True); return f

# ------------------------------------------------------------------ part / assembly renders
HERO_VARIANTS = {          # (named view, id, rotation about screen X / Y in radians)
    "A": ("*Top", 5, (-0.75, 0.32)),
    "B": ("*Top", 5, (-0.95, 0.20)),
    "C": ("*Isometric", 7, (0.15, -0.55)),
}
TITANIUM = (0.80, 0.81, 0.83, 1.0, 1.0, 0.75, 0.45, 0.0, 0.0)   # r g b ambient diffuse specular shininess transparency emission

def detail(src, dst, centre, size=(1600, 1000)):
    """full-bleed crop of a high-resolution render: `centre` is (fx, fy) in fractions of the content bbox"""
    im = Image.open(src).convert("RGB")
    g = im.convert("L").point(lambda v: 255 if v < 244 else 0); x0, y0, x1, y1 = g.getbbox()
    cx, cy = x0 + centre[0] * (x1 - x0), y0 + centre[1] * (y1 - y0)
    W, H = size
    left = int(min(max(cx - W / 2, 0), im.width - W)); top = int(min(max(cy - H / 2, 0), im.height - H))
    im.crop((left, top, left + W, top + H)).save(dst, optimize=True)

def hero_studio(src, dst, size=(1600, 1000), span=1.16, centre=(0.5, 0.5)):
    """product-shot hero: the high-resolution render framed so the whole plate spans the width (span > 1 keeps
    the ends inside the frame) on a soft studio gradient with a drop shadow, so the card is not mostly empty white"""
    from PIL import ImageFilter
    W, H = size
    im = Image.open(src).convert("RGB")
    lum = im.convert("L")
    mask = lum.point(lambda v: 255 if v < 242 else 0)
    x0, y0, x1, y1 = mask.getbbox()
    ww = int(span * (x1 - x0)); wh = min(im.height, int(ww * H / W))     # a canvas taller than the render is padded with gradient
    cx, cy = x0 + centre[0] * (x1 - x0), y0 + centre[1] * (y1 - y0)
    left = int(min(max(cx - ww / 2, 0), im.width - ww)); top = int(min(max(cy - wh / 2, 0), im.height - wh))
    box = (left, top, left + ww, top + wh)
    ph = max(1, round(wh * W / ww)); py = (H - ph) // 2                     # plate strip scaled to the canvas width, centred vertically
    strip = im.crop(box).resize((W, ph), Image.LANCZOS)
    plate = Image.new("RGB", size, "white"); plate.paste(strip, (0, py))
    # soft alpha from luminance so the anti-aliased edge blends instead of leaving a white fringe
    a_strip = lum.crop(box).resize((W, ph), Image.LANCZOS).point(lambda v: 255 if v < 236 else max(0, min(255, int((250 - v) * 255 / 14))))
    a = Image.new("L", size, 0); a.paste(a_strip, (0, py))
    # studio sweep: light at the top, a little darker towards the bottom, slight warm-neutral tint
    bg = Image.new("RGB", size)
    px = bg.load()
    for y in range(H):
        t = y / (H - 1)
        c = (int(247 - 26 * t), int(247 - 26 * t), int(244 - 26 * t))
        for x in range(W): px[x, y] = c
    # drop shadow: blurred silhouette, offset down and slightly right
    sh = a.filter(ImageFilter.GaussianBlur(radius=28))
    shadow = Image.new("RGB", size, (60, 62, 66))
    sh_layer = Image.new("L", size, 0); sh_layer.paste(sh, (0, 52))      # vertical offset only: the silhouette is cut by the frame, a sideways shift would show its edge
    sh_layer = sh_layer.point(lambda v: int(v * 0.36))
    bg.paste(shadow, (0, 0), sh_layer)
    bg.paste(plate, (0, 0), a)
    bg.save(dst, optimize=True)

def set_appearance(m, rgba):
    m.MaterialPropertyValues = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, rgba)

def hide_roller_lines(m):
    """suppress the F382 roller split lines for the documentation views (document is never saved)"""
    for ft in m.FeatureManager.GetFeatures(True):
        if ft.Name in ("F382_Roller_Sketch", "F382_Roller_Lines"): ft.SetSuppression2(0, 2, NOTHING)
    _ = m.EditRebuild3

def render_part(sw, variants_only=False):
    m = open_doc(sw, os.path.join(OUT, "plate.SLDPRT"), 1)
    hide_roller_lines(m); set_appearance(m, TITANIUM)
    if variants_only:
        for k, (nv, vid, rot) in HERO_VARIANTS.items():
            view(m, nv, vid, rot); compose(snap(m, f"hero_{k}"), os.path.join(RAW, f"hero_{k}.png"))
        sw.CloseDoc(m.GetTitle); return
    nv, vid, rot = HERO_VARIANTS[os.environ.get("HERO", "A")]
    view(m, nv, vid, rot);            compose(snap(m, "plate_iso", 4800, 3000), os.path.join(OUT, "plate_iso.png"))
    view(m, "*Top", 5);               compose(snap(m, "plate_top", 4800, 2400), os.path.join(OUT, "plate_top.png"))
    view(m, "*Front", 1);             compose(snap(m, "plate_front", 4800, 2400), os.path.join(OUT, "plate_front.png"))
    view(m, nv, vid, rot, scale=1.0); raw = snap(m, "plate_hole_detail", 7200, 4500)
    detail(raw, os.path.join(OUT, "plate_hole_detail.png"), (0.19, 0.22))
    hero_studio(raw, os.path.join(OUT, "plate_hero.png"))                 # website card cover
    sw.CloseDoc(m.GetTitle)

def render_asm(sw):
    a = open_doc(sw, os.path.join(OUT, "tibia_assembly.SLDASM"), 2)
    for c in a.GetComponents(True):
        if c.Name2.lower().startswith("plate"):
            pm = c.GetModelDoc2; hide_roller_lines(pm); set_appearance(pm, TITANIUM)
    _ = a.EditRebuild3
    nv, vid, rot = HERO_VARIANTS[os.environ.get("HERO", "A")]
    view(a, nv, vid, rot, scale=1.0);  compose(snap(a, "assembly_iso", 4800, 3000), os.path.join(OUT, "assembly_iso.png"))
    view(a, "*Front", 1, scale=1.0);   compose(snap(a, "assembly_front", 4800, 2400), os.path.join(OUT, "assembly_front.png"))
    view(a, "*Right", 4, scale=1.0);   compose(snap(a, "assembly_end", 3000, 3000), os.path.join(OUT, "assembly_end.png"))
    view(a, nv, vid, rot, scale=1.0);  detail(snap(a, "assembly_fracture_detail", 7200, 4500), os.path.join(OUT, "assembly_fracture_detail.png"), (0.47, 0.58))
    sw.CloseDoc(a.GetTitle)

# ------------------------------------------------------------------ FEA plots
SIM = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.dll"
# SOLIDWORKS Simulation rainbow legend, sampled top (maximum, red) to bottom (minimum, blue)
RAINBOW = [(255, 4, 0), (255, 22, 0), (255, 42, 0), (255, 62, 0), (255, 83, 0), (255, 103, 0), (255, 124, 0), (255, 144, 0), (255, 164, 0), (255, 185, 0), (255, 205, 0), (255, 223, 0), (255, 244, 0), (249, 255, 0), (235, 255, 0), (222, 255, 0), (208, 255, 0), (195, 255, 0), (181, 255, 0), (167, 255, 0), (154, 255, 0), (141, 255, 0), (129, 255, 0), (116, 255, 0), (102, 255, 0), (89, 255, 0), (75, 255, 0), (62, 255, 0), (48, 255, 0), (34, 255, 0), (20, 255, 0), (6, 255, 0), (0, 255, 9), (0, 255, 29), (0, 255, 50), (0, 255, 70), (0, 255, 91), (0, 255, 111), (0, 255, 131), (0, 255, 151), (0, 255, 171), (0, 255, 191), (0, 255, 211), (0, 255, 229), (0, 255, 249), (0, 245, 255), (0, 232, 255), (0, 218, 255), (0, 204, 255), (0, 190, 255), (0, 176, 255), (0, 162, 255), (0, 149, 255), (0, 137, 255), (0, 123, 255), (0, 110, 255), (0, 96, 255), (0, 82, 255), (0, 69, 255), (0, 55, 255), (0, 42, 255), (0, 28, 255), (0, 14, 255), (0, 1, 255)]
# Simulation default-option toggles (swsUserPreferenceToggle_e): min/max annotations, colour chart, plot details
SIM_TOGGLES = (4, 5, 10, 11)
PLOTS = [
    # study, file, result type, component, units, deformed scale, view, legend title, range cap, caption, subcaption
    ("F382_4PT_BEND", "fea_bending_stress",     2, 9, 3, 15, "iso", "von Mises, MPa", None, "Four-point bending (ASTM F382) — von Mises stress", "500 N total, support span 100 mm, loading span 20 mm · deformation ×15"),
    ("F382_4PT_BEND", "fea_bending_stress_top", 2, 9, 3, 0,  "top", "von Mises, MPa", None, "Four-point bending (ASTM F382) — von Mises stress, top view", "peak 509.5 MPa at the holes inside the loading span"),
    ("F382_4PT_BEND", "fea_bending_deflection", 1, 3, 0, 15, "iso", "Displacement, mm", None, "Four-point bending (ASTM F382) — resultant displacement", "mid-span 1.004 mm, plate ends 1.519 mm · deformation ×15"),
    ("F382_4PT_BEND", "fea_bending_fos",        4, 0, 0, 0,  "top", "Factor of safety", 10.0, "Four-point bending (ASTM F382) — factor of safety against yield", "yield strength 880 MPa · minimum 1.73 at the screw holes"),
    ("TORSION_10Nm",  "fea_torsion_stress",     2, 10, 3, 15, "iso", "Stress intensity, MPa", None, "Torsion, 10 N·m — stress intensity (2 × maximum shear)", "maximum shear 233 MPa · deformation ×15"),
    ("TORSION_10Nm",  "fea_torsion_vonmises",   2, 9, 3, 15, "iso", "von Mises, MPa", None, "Torsion, 10 N·m — von Mises stress", "peak 404 MPa · deformation ×15"),
    ("TORSION_10Nm",  "fea_torsion_deflection", 1, 3, 0, 15, "iso", "Displacement, mm", None, "Torsion, 10 N·m — resultant displacement", "twist 10.3° over 200 mm · deformation ×15"),
    ("TORSION_10Nm",  "fea_torsion_fos",        4, 0, 0, 0,  "top", "Factor of safety", 10.0, "Torsion, 10 N·m — factor of safety against yield", "yield strength 880 MPa · minimum 2.18 (von Mises basis), 1.88 (Tresca basis, stress intensity 467 MPa)"),
]

def fmt(v, vmax):
    if abs(v) < 1e-3 * vmax: return "0"
    if vmax >= 100: return f"{v:.0f}"
    if vmax >= 10: return f"{v:.1f}"
    return f"{v:.2f}"

def nice_ticks(vmin, vmax, n=5):
    span = vmax - vmin
    if span <= 0: return []
    mag = 10 ** math.floor(math.log10(span / n))
    for f in (1, 2, 2.5, 5, 10):
        step = f * mag
        if span / step <= n + 1: break
    t = math.ceil(vmin / step - 1e-9) * step; ticks = []
    while t <= vmax + 1e-9:
        ticks.append(round(t, 10)); t += step
    return ticks

def compose_fea(src, dst, caption, sub, legend, vmin, vmax, flip=False, size=(1600, 1000)):
    """model-only Simulation render + typeset caption + a clean legend drawn from the same rainbow scale"""
    W, H = size
    im = Image.open(src).convert("RGB")
    ImageDraw.Draw(im).rectangle((0, int(0.9 * im.height), im.width, im.height), fill="white")   # viewport watermark band
    im = autocrop(im, margin=8)
    canvas = Image.new("RGB", size, "white"); d = ImageDraw.Draw(canvas)
    f1 = ImageFont.truetype(FONT_SEMI, 34); f2 = ImageFont.truetype(FONT_REG, 22); f3 = ImageFont.truetype(FONT_BOLD, 21)
    mx, my = int(0.05 * W), int(0.045 * H)
    d.text((mx, my), caption, font=f1, fill=INK); top = my + 48
    if sub: d.text((mx, top), sub, font=f2, fill=INK2); top += 36
    # legend: bar on the right with labels beside it
    bar_w, lab_w = 34, 120
    bar_x1 = W - mx - lab_w; bar_x0 = bar_x1 - bar_w
    bar_y0 = top + int(0.09 * H); bar_y1 = H - my - int(0.05 * H)
    # model first (pasted with its white background), then the legend so no text is ever painted over
    ax0, ay0, ax1, ay1 = mx, top + int(0.03 * H), bar_x0 - 60, H - my
    aw, ah = ax1 - ax0, ay1 - ay0
    s = min(aw / im.width, ah / im.height)
    nw, nh = max(1, int(im.width * s)), max(1, int(im.height * s))
    canvas.paste(im.resize((nw, nh), Image.LANCZOS), (ax0 + (aw - nw) // 2, ay0 + (ah - nh) // 2))
    tx = bar_x0 if d.textlength(legend, font=f3) <= W - mx - bar_x0 else W - mx - d.textlength(legend, font=f3)
    d.text((tx, bar_y0 - 18), legend, font=f3, fill=INK, anchor="ls")
    n = len(RAINBOW)
    for y in range(bar_y0, bar_y1):
        t = (y - bar_y0) / max(1, bar_y1 - bar_y0 - 1)          # 0 at top
        idx = (n - 1) * (1 - t) if flip else (n - 1) * t
        i0 = int(idx); i1 = min(n - 1, i0 + 1); a = idx - i0
        c = tuple(int(RAINBOW[i0][k] * (1 - a) + RAINBOW[i1][k] * a) for k in range(3))
        d.line((bar_x0, y, bar_x1 - 1, y), fill=c)
    d.rectangle((bar_x0, bar_y0, bar_x1 - 1, bar_y1 - 1), outline=(120, 124, 128))
    def ypos(v): return bar_y1 - 1 - (v - vmin) / (vmax - vmin) * (bar_y1 - 1 - bar_y0)
    def fmt_end(v):                                              # range ends: the exact values, trailing zeros trimmed
        if abs(v) < 1e-3 * vmax: return "0"
        return f"{v:.0f}" if vmax >= 100 else f"{v:.2f}".rstrip("0").rstrip(".")
    labels = [(vmin, fmt_end(vmin)), (vmax, fmt_end(vmax))]
    for t in nice_ticks(vmin, vmax):
        if abs(ypos(t) - ypos(vmin)) > 26 and abs(ypos(t) - ypos(vmax)) > 26: labels.append((t, fmt(t, vmax)))
    for v, txt in labels:
        y = ypos(v); d.line((bar_x1, y, bar_x1 + 8, y), fill=INK, width=2)
        d.text((bar_x1 + 14, y), txt, font=f2, fill=INK, anchor="lm")
    canvas.save(dst, optimize=True)

def render_fea(sw):
    r = sw.LoadAddIn(SIM); ao = sw.GetAddInObject("SldWorks.Simulation")
    if ao is None:
        sw.UnloadAddIn(SIM); sw.LoadAddIn(SIM); ao = sw.GetAddInObject("SldWorks.Simulation")
    cw = ao.CosmosWorks
    m = open_doc(sw, os.path.join(OUT, "plate.SLDPRT"), 1)
    cwd = cw.ActiveDoc                                     # ICWModelDoc carries the Simulation default-option toggles
    saved = {t: cwd.GetSimulationOptionToggle(t) for t in SIM_TOGGLES}
    for t in SIM_TOGGLES: cwd.SetSimulationOptionToggle(t, False)
    try:
        sm = cwd.StudyManager
        studies = {}
        for i in range(sm.StudyCount):
            s = sm.GetStudy(i); studies[s.Name] = (i, s)
        for study_name, fname, rtype, comp, units, deform, vw, legend, cap_max, cap, sub in PLOTS:
            idx, study = studies[study_name]; sm.ActiveStudy = idx
            res = study.Results; e = L()
            plot = res.CreatePlot(rtype, comp, units, False, e)
            if plot is None or e.value != 0:
                print("  !! plot failed", fname, e.value); continue
            if rtype == 1:
                target = res.GetMinMaxDisplacement(3, 1, NOTHING, 0, L())[3]
                for u in range(0, 11):
                    plot.SetComponentUnitAndValueByElem(comp, u, False)
                    v = plot.GetMinMaxResultValues(L())
                    if v and abs(v[-1] - target) < 1e-3 * target: break
            plot.SetPlotTitle(" ")
            if deform: plot.ShowDeformedPlot(True, 2, float(deform), True)
            else: plot.ShowDeformedPlot(False, 0, 0, True)
            _ = plot.ActivatePlot                      # late-bound: no-arg method resolves as a property get
            pn = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, ""); plot.GetPlotName(pn); pn = pn.value
            opts = list(res.GetPlotDisplayOptions(pn, L())); vmin, vmax = opts[-2], opts[-1]
            if cap_max is not None and vmax > cap_max:
                opts[5] = 1; opts[-1] = cap_max                # flag 5 = user-defined maximum
                rc = res.SetPlotDisplayOptions(pn, VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, opts))
                opts2 = list(res.GetPlotDisplayOptions(pn, L())); print("  range cap", fname, rc, opts2); vmax = opts2[-1]
            m.ShowNamedView2("*Top" if vw == "top" else "*Isometric", 5 if vw == "top" else 7)
            m.ViewZoomtofit2(); v = m.ActiveView; v.Scale2 = v.Scale2 * 0.8; m.GraphicsRedraw2()
            raw = snap(m, fname, 3600, 2000)
            compose_fea(raw, os.path.join(OUT, fname + ".png"), cap, sub, legend, vmin, vmax, flip=(rtype == 4))
            print("  plot", fname, pn, "range", vmin, vmax)
    finally:
        for t, val in saved.items(): cwd.SetSimulationOptionToggle(t, val)
        sw.CloseDoc(m.GetTitle)

if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    sw = connect()
    with WhiteViewport(sw):
        if "--hero-variants" in sys.argv: render_part(sw, variants_only=True)
        else:
            if stage in ("part", "all"): render_part(sw)
            if stage in ("asm", "all"): render_asm(sw)
            if stage in ("fea", "all"): render_fea(sw)
    print("done")
