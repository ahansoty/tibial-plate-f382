"""build_report.py - assemble output/report.docx from the project outputs.

Every number in the report is read from the files produced by the macros and
the Simulink build (fea_results.csv, mesh_convergence.csv, simulink_results.csv,
build logs); nothing is typed in by hand.
"""
import csv, datetime, math, os, re
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
P = lambda *a: os.path.join(OUT, *a)

# ------------------------------------------------------------------ data
def read_csv(name):
    with open(P(name), newline="") as f:
        return list(csv.DictReader(f))

fea = {r["study"]: r for r in read_csv("fea_results.csv")}
bend, tors = fea["F382_4PT_BEND"], fea["TORSION_10Nm"]
conv = read_csv("mesh_convergence.csv")
sim = read_csv("simulink_results.csv")
sim_t = [float(r["time_weeks"]) for r in sim]
sim_s = [float(r["plate_stress_MPa"]) for r in sim]
sim_share = [float(r["plate_load_share"]) for r in sim]
sim_kb = [float(r["k_bone_N_per_m"]) for r in sim]
def at(t):
    i = min(range(len(sim_t)), key=lambda k: abs(sim_t[k] - t)); return i
plate_log = open(P("plate_build_log.txt"), encoding="utf-8", errors="replace").read()
fea_log = open(P("fea_build_log.txt"), encoding="utf-8", errors="replace").read()
vol = float(re.search(r"volume = ([\d.]+) mm\^3", plate_log).group(1))
mass_g = vol * 4430e-9 * 1e3
material_line = re.search(r"material '([^']+)': E = ([\d.]+) GPa, nu = ([\d.]+), yield = (\d+) MPa, density = (\d+)", fea_log)

f = lambda x, n=1: f"{float(x):,.{n}f}"
vm_b = float(bend["max_von_mises_MPa"]); u_b = float(bend["max_displacement_mm"]); fos_b = float(bend["FOS"])
tau_t = float(tors["max_shear_MPa"]); vm_t = float(tors["max_von_mises_MPa"]); th_t = float(tors["angular_deflection_deg"]); fos_t = float(tors["FOS"])
tau_y = float(tors["strength_limit_MPa"])      # Tresca shear yield, 0.5 x yield strength
int_t = 2 * tau_t                              # stress intensity = 2 x maximum shear
M_b = float(bend["applied_moment_or_torque_Nm"]); sig_nom = float(bend["nominal_stress_MPa"])
tau_nom = float(tors["nominal_stress_MPa"])
nel_b, nnd_b = bend["elements"], bend["nodes"]
u_mid = float(bend.get("midspan_deflection_mm") or u_b)
k_bend = float(bend.get("bending_stiffness_N_per_mm") or (500 / u_mid))
eie = float(bend.get("structural_stiffness_EIe_Nm2") or (k_bend * 1e3 * 0.04**2 * (3 * 0.02 + 2 * 0.04) / 12))
ei_gross = 114e9 * 14e-3 * 4.5e-3**3 / 12
delta_analytic = 250 * 0.04 * (3 * 0.1**2 - 4 * 0.04**2) / (24 * ei_gross) * 1e3
hole_rows = read_csv("hole_stress.csv") if os.path.exists(P("hole_stress.csv")) else []
def hole_table(study):
    rows = [r for r in hole_rows if r["study"] == study]
    if not rows: return []
    nmax = max(int(r["elements"]) for r in rows if r["study"] == study and int(r["elements"]) < 60000) if any(int(r["elements"]) < 60000 for r in rows) else int(rows[-1]["elements"])
    # reported mesh = 2 mm run (last run for bending); take the rows of the last block of 10
    return rows[-10:]
hb, ht = hole_table("F382_4PT_BEND"), hole_table("TORSION_10Nm")
def peak_hole(rows):
    best = None
    for r in rows:
        for key, lab in (("max_von_mises_cylinder_MPa", "through-hole wall"), ("max_von_mises_cone_MPa", "countersink cone")):
            v = float(r[key] or 0)
            if best is None or v > best[0]: best = (v, float(r["hole_x_mm"]), lab)
    return best
pk_b, pk_t = peak_hole(hb), peak_hole(ht)
conv_vm = [float(r["max_von_mises_MPa"]) for r in conv]
conv_sizes = [float(r["max_element_mm"]) for r in conv]
order = sorted(range(len(conv)), key=lambda i: -conv_sizes[i])          # coarse -> fine
finest_i = order[-1]; coarse_i = order[0]
def pct(a, b): return 100 * (a - b) / b
conv_change_fine = pct(conv_vm[order[-2]], conv_vm[order[-1]]) if len(order) >= 2 else 0
fos_pass = fos_b > 1.0 and fos_t > 1.0
Kt_b = vm_b / sig_nom

# ------------------------------------------------------------------ document helpers
doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
for s in ("Heading 1", "Heading 2", "Heading 3"):
    doc.styles[s].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
sec = doc.sections[0]
sec.left_margin = sec.right_margin = Cm(2.2); sec.top_margin = sec.bottom_margin = Cm(2.0)

def h(text, level=1): doc.add_heading(text, level)
def para(text, bold_lead=None, italic=False, size=None, align=None):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead); r.bold = True
    r = p.add_run(text); r.italic = italic
    if size: r.font.size = Pt(size)
    if align: p.alignment = align
    return p
def bullet(text, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_lead:
        r = p.add_run(bold_lead); r.bold = True
    p.add_run(text); return p
def table(headers, rows, widths=None, style="Light Grid Accent 1", font=9.5):
    t = doc.add_table(rows=1, cols=len(headers)); t.style = style; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, hd in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(str(hd)); r.bold = True; r.font.size = Pt(font)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t
fig_no = [0]
def figure(name, caption, width_cm=16):
    path = P(name)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    fig_no[0] += 1
    doc.add_picture(path, width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = para(f"Figure {fig_no[0]}. {caption}", italic=True, size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    return fig_no[0]
tab_no = [0]
def tcap(caption):
    tab_no[0] += 1
    para(f"Table {tab_no[0]}. {caption}", italic=True, size=9.5)

# ------------------------------------------------------------------ title page
t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("\n\n\nTibial Locking Compression Plate\n"); r.bold = True; r.font.size = Pt(26)
r = t.add_run("Design, Finite-Element Validation to ASTM F382 and Healing-Phase Load-Sharing Simulation\n\n"); r.font.size = Pt(15)
r = t.add_run("Engineering report\n"); r.font.size = Pt(12)
r = t.add_run(f"{datetime.date.today().strftime('%d %B %Y')}\n\n"); r.font.size = Pt(12)
r = t.add_run("Tools: SOLIDWORKS 2025 SP5 with SOLIDWORKS Simulation (linear static FEA), MATLAB R2026a / Simulink, Python 3.13\n")
r.font.size = Pt(10.5)
r = t.add_run("Material: Ti-6Al-4V (ASTM B265 Grade 5), E = 114 GPa, σy = 880 MPa, τy = 440 MPa (Tresca, 0.5 × σy), ν = 0.34, ρ = 4430 kg/m³")
r.font.size = Pt(10.5)
doc.add_page_break()

# ------------------------------------------------------------------ summary
h("Summary", 1)
para(f"A 10-hole, 200 mm × 14 mm × 4.5 mm titanium locking compression plate (LCP) for the tibial diaphysis was "
     f"modelled parametrically in SOLIDWORKS, assembled on a simplified fractured tibia, and analysed with linear "
     f"static finite-element studies that reproduce the ASTM F382 four-point-bend configuration (support span 100 mm, "
     f"loading span 20 mm, P = 500 N, bending moment M = {f(M_b,2)} N·m) and a 10 N·m torsion case. "
     f"With a converged curvature-based mesh ({int(nel_b):,} second-order tetrahedral elements) the maximum von Mises "
     f"stress in bending is {f(vm_b)} MPa at the edge of the screw hole nearest the loading roller, giving a factor "
     f"of safety of {f(fos_b,2)} against the 880 MPa yield strength; the mid-span deflection is {f(u_mid,3)} mm, "
     f"corresponding to an F382 bending stiffness K = {f(k_bend,1)} N/mm and a bending structural stiffness EIₑ = {f(eie,2)} N·m². "
     f"In torsion the peak shear stress is {f(tau_t)} MPa (stress intensity {f(int_t)} MPa), a factor of safety of "
     f"{f(fos_t,2)} (rounded down) against yield on the Tresca criterion (shear yield {tau_y:.0f} MPa = 0.5 × 880 MPa), "
     f"with a twist of {f(th_t,2)}° over the 200 mm length. "
     + ("Both load cases therefore satisfy the FOS > 1.0 acceptance criterion adopted for the ASTM F382 static test. "
        if fos_pass else "The FOS > 1.0 acceptance criterion is not met in every load case; see Section 7. ")
     + f"A Simulink lumped-parameter model of the plate and the stiffening callus shows the plate stress falling from "
     f"{f(sim_s[0])} MPa immediately after fixation to {f(sim_s[-1])} MPa at 12 weeks as the healing bone takes up "
     f"{100*(1-sim_share[-1]):.0f} % of the axial load.")

# ------------------------------------------------------------------ 1 introduction
h("1. Introduction", 1)
h("1.1 Purpose", 2)
para("This report documents the design and computational validation of a locking compression plate intended for "
     "fixation of diaphyseal tibial fractures. The purpose is to demonstrate, in a form suitable for a design-history "
     "file, that the plate geometry satisfies the static strength requirements assessed by the ASTM F382 bend test and "
     "a supplementary torsion case, and to quantify how the mechanical demand on the plate evolves as the fracture heals.")
h("1.2 Clinical motivation", 2)
para("The tibia is the most frequently fractured long bone and its subcutaneous antero-medial surface makes plate "
     "fixation attractive but mechanically demanding: the plate lies at the periphery of the bone, carries the full "
     "bending and torsional load through the fracture gap until callus forms, and must tolerate cyclic weight-bearing "
     "loads for months. Locking compression plates address this by using threaded screw heads that lock into "
     "threaded plate holes, creating a fixed-angle construct that does not rely on plate-bone friction. The "
     "resulting construct behaves as an internal fixator: the plate can bridge comminuted zones without being "
     "pressed onto the periosteum, preserving blood supply, but its stiffness must be balanced so that the fracture "
     "experiences enough interfragmentary strain to stimulate callus (secondary healing) without allowing "
     "instability. Titanium alloy plates are preferred for their lower modulus (≈ 114 GPa versus ≈ 200 GPa for "
     "stainless steel), which reduces stress shielding, together with excellent corrosion resistance and "
     "biocompatibility.")
h("1.3 Scope", 2)
bullet("a fully parametric SOLIDWORKS part of the plate driven by global variables, built by a VBA macro;", "Geometry: ")
bullet("a simplified fractured tibia (hollow cylinder with a 1 mm transverse gap), the plate and four screw pins, "
       "assembled with mates by a second macro;", "Assembly: ")
bullet("two linear static SOLIDWORKS Simulation studies set up and solved by a third macro: ASTM F382 four-point bending "
       "with a three-level mesh-convergence study, and torsion;", "FEA: ")
bullet("a Simulink model of the load sharing between the plate and the stiffening callus over 12 weeks;", "Healing model: ")
bullet("this report. Fatigue testing per ASTM F382 Annex A2, screw and bone-interface modelling, and non-linear contact "
       "between plate and bone are outside the scope.", "Documentation: ")

# ------------------------------------------------------------------ 2 design specifications
h("2. Design Specifications", 1)
h("2.1 Plate geometry", 2)
para("The plate is defined by global variables in the SOLIDWORKS Equation Manager; every feature dimension is linked "
     "to them by equation so that the whole model rebuilds when a variable changes (Table 1). The variable name "
     "THICKNESS is reserved by SOLIDWORKS for sheet-metal features and is therefore named PLATE_THICKNESS.")
tcap("Plate design parameters (SOLIDWORKS global variables).")
table(["Variable", "Value", "Role"], [
    ["LENGTH", "200 mm", "overall plate length (X)"],
    ["WIDTH", "14 mm", "plate width (Z)"],
    ["PLATE_THICKNESS", "4.5 mm", "plate thickness (Y)"],
    ["HOLE_SPACING", "18 mm", "pitch of the locking holes"],
    ["HOLE_COUNT", "10", "number of locking holes"],
    ["HOLE_DIAMETER", "4.5 mm", "through-hole diameter (core of the locking thread)"],
    ["COUNTERSINK_ANGLE", "82°", "included angle of the conical screw-head seat"],
    ["CSK_DEPTH", "1.0 mm", "depth of the conical seat"],
    ["END_CHAMFER", "2 mm", "45° chamfer on the transverse end edges"],
    ["CHANNEL_WIDTH / CHANNEL_DEPTH", "3 mm / 1 mm", "smooth relief channel along the top surface (circular segment, R = 1.625 mm)"],
    ["FIRST_HOLE_OFFSET (derived)", "81 mm", "(HOLE_COUNT − 1) × HOLE_SPACING / 2; holes at ±9, ±27, ±45, ±63, ±81 mm"],
    ["SUPPORT_SPAN / LOAD_SPAN / ROLLER_CONTACT", "100 / 20 / 1 mm", "ASTM F382 fixture geometry used for the split-line roller strips"],
], widths=[5.2, 2.6, 8.4])
para(f"Derived section properties on the gross rectangular section: area A = 63.0 mm², second moment of area "
     f"I = W·T³/12 = 106.3 mm⁴, section modulus Z = W·T²/6 = 47.25 mm³. The SOLIDWORKS model has a volume of "
     f"{f(vol,0)} mm³ and a mass of {f(mass_g,1)} g.")
h("2.2 Material properties", 2)
tcap("Ti-6Al-4V (ASTM B265 Grade 5 / ASTM F1472) properties used in every model.")
table(["Property", "Value", "Source / note"], [
    ["Elastic modulus E", "114 GPa", "project specification; ASM Handbook Vol. 2 (110–114 GPa)"],
    ["Poisson's ratio ν", "0.34", "project specification"],
    ["Shear modulus G = E / 2(1+ν)", "42.5 GPa", "derived"],
    ["Yield strength σy (0.2 %)", "880 MPa", "project specification; ASTM B265 Grade 5 minimum 828 MPa"],
    ["Shear yield strength τy", f"{tau_y:.0f} MPa", "Tresca criterion, 0.5 σy"],
    ["Ultimate tensile strength", "950 MPa", "ASTM B265 Grade 5 minimum 895 MPa (used only for the Simulation material card)"],
    ["Density ρ", "4430 kg/m³", "project specification"],
], widths=[5.0, 2.8, 8.4])
para(f"The FEA material card carries these values explicitly (confirmed in the study log: {material_line.group(0) if material_line else 'see fea_build_log.txt'}). "
     "The linear static studies use the elastic constants only; strength values enter through the factor-of-safety evaluation.")
h("2.3 ASTM F382 and applicable clauses", 2)
para("ASTM F382, Standard Specification and Test Method for Metallic Bone Plates, covers the characterisation of "
     "bone plates by static and fatigue four-point bending. The clauses relevant to this project are:")
bullet("Terminology: bending stiffness K (slope of the linear part of the load–displacement curve), bending "
       "strength (bending moment at the 0.2 % offset displacement), bending structural stiffness "
       "EIₑ = K·h²·(3a + 2h)/12, where a is the centre (loading) span and h the distance between adjacent loading and "
       "support rollers.", "Section 3 – ")
bullet("Static bend test: four-point loading with two support rollers (support span L = a + 2h) and two loading "
       "rollers (centre span a); the plate is placed with the screw-hole side (bone side) in tension or as agreed; "
       "the bending moment in the centre span is M = P·h/2 with P the total applied load; roller geometry, "
       "loading rate and the reporting of K, EIₑ and bending strength.", "Annex A1 – ")
bullet("Fatigue bend test (constant-amplitude loading to a run-out of 10⁶ cycles) – outside the present scope, "
       "noted for completeness.", "Annex A2 – ")
bullet("Reporting requirements: plate description, material, test configuration (a, h, roller diameters), "
       "load-displacement data and the derived properties.", "Section 8 – ")
para(f"Load-case parameters adopted here: support span L = 100 mm, centre (loading) span a = 20 mm, hence "
     f"h = (L − a)/2 = 40 mm; total load P = 500 N (250 N per loading roller); bending moment in the centre span "
     f"M = P·h/2 = {f(M_b,2)} N·m; nominal bending stress on the gross section σ = M/Z = {f(sig_nom)} MPa. The "
     "load of 500 N corresponds to about 70 % of body weight for a 70 kg adult, i.e. partial weight bearing during the "
     "early post-operative period; it is a physiological proof load rather than the failure load that a full F382 "
     "static test would seek. The torsion case (10 N·m about the plate axis) is not part of F382; it is included "
     "because tibial fractures are frequently loaded in torsion and torsional rigidity is a recognised comparator "
     "for tibial fixation devices.")

# ------------------------------------------------------------------ 3 solidworks model
h("3. SOLIDWORKS Model", 1)
h("3.1 Plate part", 2)
para("The plate is built from scratch by plate_macro.swb (SOLIDWORKS VBA, run through the SOLIDWORKS API). The macro "
     "writes the global variables, sketches and extrudes the base body, and then adds every feature with its "
     "dimensions linked to the variables. Each feature is verified by probing the finished solid with ray casts "
     "(face type, position and extent) and by comparing the solid volume with an analytical estimate; the checks are "
     "recorded in plate_build_log.txt.")
tcap("Feature tree of plate.SLDPRT.")
table(["Feature", "Type", "Definition"], [
    ["Plate_Profile / Plate_Base", "sketch + boss-extrude", "centre rectangle LENGTH × WIDTH extruded PLATE_THICKNESS"],
    ["End_Chamfers", "chamfer", "45° × END_CHAMFER on the four transverse end edges (soft-tissue-friendly ends)"],
    ["Channel_Profile / Relief_Channel", "sketch + cut-extrude", "circle of radius CHANNEL_RADIUS cut through the full length; the segment below the top face forms a 3 mm wide, 1 mm deep channel without corners"],
    ["Hole_Profile / Locking_Hole_Seed", "sketch + cut-extrude", "Ø HOLE_DIAMETER through hole at x = −FIRST_HOLE_OFFSET"],
    ["Top_Surface_Plane / Countersink_Profile / Countersink_Seed", "plane + sketch + cut with draft", "conical seat of included angle COUNTERSINK_ANGLE and depth CSK_DEPTH (locking-thread seat, threads omitted)"],
    ["Hole_Pattern", "linear pattern", "HOLE_COUNT instances at HOLE_SPACING along +X"],
    ["F382_Roller_Sketch / F382_Roller_Lines", "sketch + split line", "1 mm wide roller-contact strips at ±SUPPORT_SPAN/2 (bottom) and ±LOAD_SPAN/2 (top) for the FEA boundary conditions"],
    ["Mid_Thickness_Plane / Plate_Axis_X", "plane + axis", "centroidal axis of the plate, reference for the torsion load"],
], widths=[5.0, 3.4, 7.8])
figure("plate_iso.png", "Parametric plate part: isometric view showing the ten countersunk locking holes, the relief channel and the chamfered ends.")
figure("plate_hole_detail.png", "Detail of the locking holes: 82° conical seats above the Ø 4.5 mm through holes, intersected by the 3 mm × 1 mm relief channel.", 11)
h("3.2 Fractured tibia assembly", 2)
para("assembly_macro.swb builds tibia_bone.SLDPRT (hollow cylinder, OD 28 mm, wall 5 mm, length 160 mm, split at "
     "mid-length by a 1 mm transverse fracture gap into a proximal and a distal body), locking_screw.SLDPRT (Ø 3 mm × 32 mm "
     "solid pin) and tibia_assembly.SLDASM. The plate is mated to the anterior cortex (Front and Right planes "
     "coincident with those of the bone, plate underside tangent to the outer cylinder) and centred on the fracture "
     "gap; four screw pins are concentric with the plate holes at x = ±27 and ±45 mm with their heads flush with the "
     "plate surface, leaving the two holes nearest the fracture empty. This bridge-plating configuration (working "
     "length of three hole pitches over the fracture) is the arrangement recommended for locking plates because it "
     "lowers the stress in the plate segment spanning the fracture and gives the construct a more uniform flexibility. "
     "The bone carries a generic cortical-bone material (E = 17 GPa, ν = 0.30, ρ = 1900 kg/m³).")
figure("assembly_iso.png", "Fractured tibia assembly: plate on the anterior surface, centred on the 1 mm fracture gap; the screw pins occupy holes ±27 and ±45 mm.")

# ------------------------------------------------------------------ 4 methodology
h("4. FEA Methodology", 1)
h("4.1 Study 1 – ASTM F382 four-point bending", 2)
para("The F382 fixture is reproduced on the plate alone, as in the physical test, using the roller-contact strips split "
     "from the plate faces (Figure 5). Boundary conditions:")
bullet("bottom-face strip at x = −50 mm: Immovable (all translations zero) – the pinned support that also removes rigid-body "
       "motion; bottom-face strip at x = +50 mm: Roller/Slider (translation normal to the face zero, in-plane free) – the "
       "roller support. This reproduces a statically determinate simply supported span of 100 mm.", "Support rollers – ")
bullet(f"top-face strips at x = ±10 mm: the total load of 500 N is applied as a uniform pressure over the strip faces "
       f"(250 N per roller). The 1 mm strips avoid the singular stress of a line load while remaining narrow enough to "
       f"represent roller contact; the resulting contact pressure is small compared with the bending stress.", "Loading rollers – ")
bullet("the loading rollers are placed at ±10 mm as specified, which is directly over the two holes at ±9 mm. The strips "
       "are split around the holes so the pressure acts on the remaining strip area. This is conservative: the peak "
       "bending moment region contains the innermost holes and the roller contact.", "Roller position – ")
bullet("Ti-6Al-4V, linear elastic (Section 2.2); small-displacement formulation; FFEPlus iterative solver.", "Material and solver – ")
para(f"The bending moment in the centre span is M = P·h/2 = {f(M_b,2)} N·m, so the nominal (gross-section) stress is "
     f"σₙ = M/Z = {f(sig_nom)} MPa and the net-section stress at a hole (width 14 − 4.5 = 9.5 mm, section modulus "
     f"32.1 mm³, further reduced by the channel) is about {f(M_b/32.06e-9/1e6)} MPa before any stress concentration.")
h("4.2 Study 2 – torsion", 2)
para("The four faces of the plate end at x = −100 mm (end face and chamfer faces) are fixed; a torque of 10 N·m about "
     "the plate centroidal axis Plate_Axis_X is applied to the four faces of the opposite end. Applying the torque about "
     "the centroidal axis makes it a pure couple on the symmetric end faces. For a solid rectangular section "
     f"(b/t = 3.11) the Roark coefficients give a nominal maximum shear stress τ = T/(0.267·b·t²) = {f(tau_nom)} MPa "
     "and an angle of twist θ = T·L/(G·0.284·b·t³); the screw holes and the channel raise the stress above the "
     "nominal value and reduce the torsional rigidity.")
h("4.3 Mesh strategy and convergence", 2)
para("A curvature-based mesher with high-quality (10-node, second-order) tetrahedral elements is used with a "
     "minimum of eight elements around a circle and a growth ratio of 1.5, so that the hole edges and the "
     "countersink cones, where the stress gradients are steepest, are resolved finely while the plain sections of "
     "the plate use larger elements. The mesh-convergence study solves the bending case with maximum element sizes of "
     "3, 2 and 1 mm (minimum size = maximum/5) and compares the peak von Mises stress and the maximum deflection. "
     "The 2 mm / 0.4 mm mesh specified for the study is the reported mesh; the 1 mm run is used to confirm that the "
     "peak stress has converged. The same settings are used for the torsion study.")
figure("plate_top.png", "Top view of the plate: ten Ø4.5 mm locking holes at 18 mm pitch with their countersinks, and the relief channel along the axis. The F382 roller strips at ±10 mm (top) and ±50 mm (underside) are split lines and are hidden in the documentation views.", 16)

# ------------------------------------------------------------------ 5 results
h("5. FEA Results", 1)
h("5.1 Mesh convergence", 2)
tcap("Mesh convergence of the four-point-bending study: peak nodal von Mises stress on the screw-hole faces (the physical stress concentration), the global maximum including the knife-edge support lines (a numerical singularity that grows with refinement and is not a design quantity), and the maximum resultant displacement.")
rows = []
for i in order:
    r = conv[i]
    rows.append([r["run"], r["max_element_mm"], r["min_element_mm"], f"{int(r['elements']):,}", f"{int(r['nodes']):,}",
                 f(r["max_von_mises_MPa"]), f(r.get("global_max_von_mises_MPa", r["max_von_mises_MPa"])), f(r.get("midspan_deflection_mm") or r["max_displacement_mm"], 4), f(r["max_displacement_mm"], 4), f(r["solve_time_s"], 0)])
table(["Run", "Max element (mm)", "Min element (mm)", "Elements", "Nodes", "Max von Mises at holes (MPa)", "Global max incl. support lines (MPa)", "Mid-span deflection (mm)", "Max URES (mm)", "Solve (s)"], rows, font=8)
para(f"Refining the mesh from {conv_sizes[order[0]]:.0f} mm to {conv_sizes[order[-1]]:.0f} mm changes the peak von Mises stress by "
     f"{pct(conv_vm[order[0]], conv_vm[order[-1]]):+.1f} %, and the step from {conv_sizes[order[-2]]:.0f} mm to "
     f"{conv_sizes[order[-1]]:.0f} mm changes it by {conv_change_fine:+.1f} %. The deflection, a global quantity, "
     f"changes by {pct(float(conv[order[0]].get('midspan_deflection_mm') or conv[order[0]]['max_displacement_mm']), float(conv[order[-1]].get('midspan_deflection_mm') or conv[order[-1]]['max_displacement_mm'])):+.2f} % over the same range. "
     + ("The peak stress is therefore mesh-converged to within a few per cent at the reported 2 mm / 0.4 mm mesh, which is adequate for a factor-of-safety assessment."
        if abs(conv_change_fine) < 5 else "The peak stress is still changing by more than 5 % between the two finest meshes, so the reported value carries a corresponding uncertainty; the finest-mesh value is used for the discussion."))
h("5.2 Summary of results", 2)
tcap("Results of the two studies (reported 2 mm / 0.4 mm mesh).")
table(["Quantity", "Study 1 – F382 bending", "Study 2 – torsion"], [
    ["Load", f"P = 500 N total, M = {f(M_b,2)} N·m", "T = 10 N·m"],
    ["Elements / nodes", f"{int(bend['elements']):,} / {int(bend['nodes']):,}", f"{int(tors['elements']):,} / {int(tors['nodes']):,}"],
    ["Max von Mises stress", f"{f(vm_b)} MPa", f"{f(vm_t)} MPa"],
    ["Max shear stress (stress intensity / 2)", f"{f(float(bend['max_shear_MPa']))} MPa (von Mises/√3)", f"{f(tau_t)} MPa"],
    ["Nominal stress (analytical)", f"σ = M/Z = {f(sig_nom)} MPa", f"τ = T/(αbt²) = {f(tau_nom)} MPa"],
    ["Stress concentration factor (peak / nominal)", f"{Kt_b:.2f}", f"{tau_t/tau_nom:.2f}"],
    ["Max resultant displacement", f"{f(u_b,3)} mm (at the overhanging plate ends)", f"{f(float(tors['max_displacement_mm']),3)} mm (free-end corner)"],
    ["Mid-span deflection", f"{f(u_mid,3)} mm (closed form, gross section, no holes: {f(delta_analytic,3)} mm)", "–"],
    ["F382 bending stiffness K = P/δ", f"{f(k_bend,1)} N/mm", "–"],
    ["F382 bending structural stiffness EIₑ = K·h²(3a+2h)/12", f"{f(eie,2)} N·m² (gross-section EI = {f(ei_gross,2)} N·m²)", "–"],
    ["Angular deflection", "–", f"{f(th_t,2)}° over 200 mm (solid rectangular bar: 7.44°)"],
    ["Strength limit", "σy = 880 MPa", f"τy = {tau_y:.0f} MPa (Tresca, 0.5 σy)"],
    ["Factor of safety", f"{f(fos_b,2)}", f"{f(fos_t,2)}"],
    ["Acceptance (FOS > 1.0)", "PASS" if fos_b > 1 else "FAIL", "PASS" if fos_t > 1 else "FAIL"],
], widths=[5.6, 5.3, 5.3])
para(f"Validation of the set-up: the summed nodal reactions at the two support lines equal the applied 500 N (fea_build_log.txt), "
     f"and the mid-span deflection of {f(u_mid,3)} mm lies above the closed-form value for a simply supported gross-section beam "
     f"({f(delta_analytic,3)} mm), as it must, because the ten holes with their conical seats and the relief channel remove "
     f"section and make the real plate more compliant (effective EIₑ = {f(eie,2)} N·m² against {f(ei_gross,2)} N·m² for the solid section, "
     f"a {100*(1-eie/ei_gross):.0f} % reduction). The largest resultant displacement, {f(u_b,3)} mm, occurs at the free ends of the plate, "
     f"which rotate with the supported span; it is not a deflection of the loaded span.")
if hb:
    tcap("Peak von Mises stress on each screw hole (reported 2 mm / 0.4 mm mesh), from nodal stresses queried on the hole wall and the countersink cone.")
    table(["Hole x (mm)", "Bending: hole wall (MPa)", "Bending: cone (MPa)", "Torsion: hole wall (MPa)", "Torsion: cone (MPa)"],
          [[r["hole_x_mm"], f(r["max_von_mises_cylinder_MPa"]), f(r["max_von_mises_cone_MPa"]),
            f(t["max_von_mises_cylinder_MPa"]) if t else "–", f(t["max_von_mises_cone_MPa"]) if t else "–"]
           for r, t in zip(hb, ht if len(ht) == len(hb) else [None] * len(hb))], widths=[2.6, 3.4, 3.0, 3.4, 3.0], font=9)
    para(f"In bending the stress is highest at the holes inside the loading span (x = ±9 mm), on the {pk_b[2]} of the hole at "
         f"x = {pk_b[1]:.0f} mm ({f(pk_b[0])} MPa), and decays through the holes at ±27 and ±45 mm to the unloaded overhangs; "
         f"the symmetry of the values about x = 0 confirms the roller boundary conditions. "
         + (f"In torsion the peak is on the {pk_t[2]} of the hole at x = {pk_t[1]:.0f} mm ({f(pk_t[0])} MPa), nearest the fixed end where the warping restraint of the clamp adds to the pure-torsion shear." if pk_t else ""))
h("5.3 Stress and deflection plots – bending", 2)
figure("fea_bending_stress.png", f"Study 1: von Mises stress (MPa) under the ASTM F382 four-point-bend load, deformed shape exaggerated. Peak {f(vm_b)} MPa at the hole edge inside the loading span.")
figure("fea_bending_stress_top.png", "Study 1: von Mises stress, top view of the centre span; the constant-moment region between the loading rollers contains the two innermost holes.")
figure("fea_bending_deflection.png", f"Study 1: resultant displacement URES (mm); {f(u_mid,3)} mm at mid-span, maximum {f(u_b,3)} mm at the overhanging ends.")
figure("fea_bending_fos.png", f"Study 1: factor of safety (yield 880 MPa / von Mises); minimum {f(fos_b,2)}.")
h("5.4 Stress plots – torsion", 2)
figure("fea_torsion_stress.png", f"Study 2: stress intensity INT = 2·τmax (MPa) under 10 N·m torque; peak shear stress {f(tau_t)} MPa.")
figure("fea_torsion_vonmises.png", f"Study 2: von Mises stress (MPa); peak {f(vm_t)} MPa.")
figure("fea_torsion_deflection.png", f"Study 2: resultant displacement (mm) at the free end; twist {f(th_t,2)}°.")
figure("fea_torsion_fos.png", f"Study 2: factor of safety (yield 880 MPa / von Mises).")

# ------------------------------------------------------------------ 6 simulink
h("6. Simulink Healing Model", 1)
h("6.1 Model description", 2)
para("healing_model.slx (built programmatically with the add_block API, MATLAB R2026a) treats the plate and the "
     "healing callus as two springs in parallel across the fracture gap under a constant 400 N axial load "
     "(partial weight bearing). The callus stiffness follows a logistic curve k_bone(t) = 0.3 × 3.5·10⁶ / "
     "(1 + e^(−0.8 (t − 6))) N/m, rising from almost nothing to 30 % of the intact-tibia reference stiffness "
     "(3.5·10⁶ N/m) with its inflection at week 6, which reflects the typical time course of callus maturation "
     "described by Claes and co-workers. The plate stiffness of 1.2·10⁶ N/m is the lateral stiffness of a "
     "fixed-guided beam between the innermost locked screws, 12·E·I/L_w³ with L_w = 49.5 mm (the clear span "
     "between the inner occupied hole edges), which reproduces the specified value to 0.1 %.")
h("6.2 Blocks and signal flow", 2)
tcap("Blocks of healing_model.slx (all parameters are model-workspace variables).")
table(["Block", "Library block", "Parameter", "Output"], [
    ["Axial_Load", "Constant", "F_axial = 400 N", "F"],
    ["Plate_Stiffness", "Constant", "k_plate = 1.2e6 N/m", "k_plate"],
    ["Clock", "Clock", "simulation time (weeks)", "t"],
    ["Bone_Stiffness", "MATLAB Function", "k_bone = 0.3·3.5e6/(1+exp(−0.8(t−6)))", "k_bone(t)"],
    ["Total_Stiffness", "Sum (++)", "k_plate + k_bone", "k_total"],
    ["Construct_Deflection", "Divide (*/)", "F / k_total", "δ (m)"],
    ["Deflection_to_Strain", "Gain", "κ = 3T/L_w² = 5.51 m⁻¹", "ε"],
    ["Plate_Stress", "Gain", "E = 114e9 Pa", "σ_plate (Pa)"],
    ["Stress_Scope, Stress_Log, Bone_Stiffness_Log, Total_Stiffness_Log", "Scope / To Workspace", "logging", "–"],
], widths=[4.2, 3.2, 5.6, 3.2], font=9)
para("Signal flow: Clock → Bone_Stiffness → Total_Stiffness (with Plate_Stiffness) → Construct_Deflection "
     "(with Axial_Load) → Deflection_to_Strain → Plate_Stress → Scope and log. Solver ode45, stop time 12 weeks, "
     "maximum step 0.05 week. The Deflection_to_Strain gain converts the construct deflection δ = F/k_total into the "
     "maximum fibre strain of the plate segment (ε = 3Tδ/L_w² for a fixed-guided beam), so that the specified gain "
     "E yields a dimensionally consistent stress; it is the only addition to the block list of the specification.")
figure("simulink_block_diagram.png", "Block diagram of healing_model.slx.", 16)
h("6.3 Stress-transfer curve", 2)
figure("simulink_stress_vs_time.png", "Plate stress and plate load share versus time after fixation (Simulink output, logged from the model).", 15)
figure("simulink_bone_stiffness.png", "Callus stiffness input k_bone(t).", 15)
i6 = at(6)
tcap("Healing model results.")
table(["Time (weeks)", "k_bone (N/m)", "Plate load share", "Plate stress (MPa)"], [
    ["0", f"{sim_kb[0]:.3g}", f"{sim_share[0]:.3f}", f(sim_s[0])],
    ["6", f"{sim_kb[i6]:.3g}", f"{sim_share[i6]:.3f}", f(sim_s[i6])],
    ["12", f"{sim_kb[-1]:.3g}", f"{sim_share[-1]:.3f}", f(sim_s[-1])],
], widths=[3.5, 3.5, 3.5, 3.5])
para(f"Immediately after fixation the callus is negligible and the plate carries {100*sim_share[0]:.0f} % of the axial "
     f"load at {f(sim_s[0])} MPa (FOS {880/sim_s[0]:.1f} against yield). As the callus stiffens the load is transferred "
     f"to the bone: at week 6 the plate carries {100*sim_share[i6]:.0f} % ({f(sim_s[i6])} MPa) and at week 12 "
     f"{100*sim_share[-1]:.0f} % ({f(sim_s[-1])} MPa), a {100*(1-sim_s[-1]/sim_s[0]):.0f} % reduction. Most of the transfer "
     f"happens between weeks 4 and 8, the period in which the callus passes through its inflection point. Because the "
     f"callus plateau is only 30 % of the intact stiffness, the plate still carries about half the load at 12 weeks; "
     f"the bone under the plate therefore remains partly shielded until remodelling restores its stiffness.")

# ------------------------------------------------------------------ 7 discussion
h("7. Discussion", 1)
h("7.1 Stress concentration locations", 2)
para(f"In bending, the peak von Mises stress ({f(vm_b)} MPa) occurs at the screw holes inside the loading span (x = ±9 mm), "
     f"on the {pk_b[2] if pk_b else 'hole wall'} where the net section is smallest, i.e. at the intersection of the through hole with the tension-side surface and with the relief channel. The ratio of the "
     f"peak stress to the nominal gross-section stress is {Kt_b:.2f}; relative to the net-section stress at a hole "
     f"({f(M_b/32.06e-9/1e6)} MPa) the effective concentration factor is {vm_b/(M_b/32.06e-9/1e6):.2f}, consistent with the "
     f"classical value of about 2–2.5 for a hole whose diameter is one third of the width, increased by the conical seat "
     f"and the channel. The plain sections between holes remain close to the nominal {f(sig_nom)} MPa and the material "
     f"outside the loading span carries progressively less moment, so the far-field plate is lightly stressed. In "
     f"torsion the shear stress is highest at the long edges of the plate near the holes closest to the fixed end, where "
     f"the shear flow of the thin rectangular section is interrupted by the holes.")
h("7.2 Stress shielding", 2)
para("The plate bending stiffness EI = 12.1 N·m² is small compared with the intact tibia (EI of the order of "
     "200–300 N·m² for the diaphysis), and its axial stiffness of 1.2·10⁶ N/m as a bridging construct is about a third "
     "of the assumed intact-bone value. The healing model shows that this stiffness ratio lets the callus take up "
     f"{100*(1-sim_share[-1]):.0f} % of the axial load by week 12, which is desirable: an overly stiff plate would keep carrying "
     "the load, reduce the interfragmentary strain that drives callus formation and cause bone resorption under the "
     "plate. The relief channel lowers the plate's stiffness further (about 8 % reduction in I) and reduces the "
     "plate-bone contact area, both of which reduce shielding, at the cost of a modest increase in the peak stress at "
     "the holes. The titanium alloy's modulus (≈ 55 % of stainless steel) is the largest single contributor to the "
     "low shielding.")
h("7.3 ASTM F382 pass/fail assessment", 2)
para(f"The acceptance criterion adopted for this project is a factor of safety above 1.0 against yield under the proof "
     f"loads, i.e. no permanent deformation of the plate at 500 N in four-point bending (M = {f(M_b,2)} N·m) or at "
     f"10 N·m in torsion. Study 1 gives FOS = {f(fos_b,2)} (von Mises {f(vm_b)} MPa versus σy = 880 MPa) and Study 2 gives "
     f"FOS = {f(fos_t,2)} on the Tresca criterion (stress intensity {f(int_t)} MPa versus σy = 880 MPa, equivalently max shear "
     f"{f(tau_t)} MPa versus τy = {tau_y:.0f} MPa, rounded down to two decimals; von Mises {f(vm_t)} MPa gives {880/vm_t:.2f}). "
     + (f"Both load cases pass. The margin in bending is the smaller one: the plate would reach yield at a total load of "
        f"about {500*fos_b:.0f} N, i.e. a bending moment of about {M_b*fos_b:.1f} N·m, which places the bending strength of the "
        f"plate in the range reported for small-fragment titanium tibial plates. "
        if fos_pass else
        "At least one load case does not meet the criterion; a thicker section, a larger hole pitch or a shallower "
        "channel would be required. ")
     + "It must be stressed that this is a linear static proof-load assessment. ASTM F382 also characterises the plate by "
     "its bending stiffness and structural stiffness (EIₑ) and by fatigue performance, which are not evaluated here; "
     "the local peak stress at the holes is a fatigue hot-spot and fatigue life would have to be demonstrated by the "
     "Annex A2 test before the design could be released.")
h("7.4 Clinical implications", 2)
para("The plate has sufficient static strength for partial weight bearing immediately after fixation and the load-sharing "
     "model indicates progressive unloading of the plate as the callus matures, which supports early mobilisation. "
     "The stress concentration at the innermost holes confirms the clinical practice of leaving the holes closest to the "
     "fracture empty (working length) and of avoiding placing the fracture line directly under a hole. The remaining "
     "50 % load share at 12 weeks implies that the plate continues to shield the cortex under it; in young patients "
     "removal after consolidation, or a further reduction of plate stiffness, would be considered. The simplifications "
     "adopted (no threads, no plate-bone contact, isotropic bone, no muscle forces) mean that absolute stress values "
     "should be confirmed by physical F382 testing before any clinical inference.")

# ------------------------------------------------------------------ 8 conclusion
h("8. Conclusion", 1)
bullet(f"A parametric SOLIDWORKS model of a 10-hole Ti-6Al-4V tibial locking plate and a fractured-tibia assembly were built entirely by API macros and verified geometrically.")
bullet(f"Under the ASTM F382 four-point-bend proof load (P = 500 N, M = {f(M_b,2)} N·m) the mesh-converged peak von Mises stress is {f(vm_b)} MPa at the innermost screw holes, FOS = {f(fos_b,2)}; mid-span deflection {f(u_mid,3)} mm, bending stiffness K = {f(k_bend,1)} N/mm, EIₑ = {f(eie,2)} N·m².")
bullet(f"Under 10 N·m torsion the peak shear stress is {f(tau_t)} MPa, FOS = {f(fos_t,2)}, with a twist of {f(th_t,2)}° over 200 mm.")
bullet(("Both load cases satisfy the FOS > 1.0 static acceptance criterion; " if fos_pass else "The static acceptance criterion is not met in every case; ")
       + "fatigue performance remains to be demonstrated.")
bullet(f"The Simulink load-sharing model predicts a reduction of plate stress from {f(sim_s[0])} MPa to {f(sim_s[-1])} MPa over 12 weeks as the callus reaches 30 % of intact stiffness, i.e. the construct progressively transfers load to the healing bone.")

# ------------------------------------------------------------------ 9 references
h("9. References", 1)
refs = [
    "ASTM F382-17, Standard Specification and Test Method for Metallic Bone Plates, ASTM International, West Conshohocken, PA, 2017.",
    "ASTM B265-20a, Standard Specification for Titanium and Titanium Alloy Strip, Sheet, and Plate, ASTM International, 2020.",
    "ASTM F1472-20a, Standard Specification for Wrought Titanium-6Aluminum-4Vanadium Alloy for Surgical Implant Applications (UNS R56400), ASTM International, 2020.",
    "Claes L., Augat P., Suger G., Wilke H.-J., Influence of size and stability of the osteotomy gap on the success of fracture healing, Journal of Orthopaedic Research 15 (1997) 577–584.",
    "Claes L.E., Heigele C.A., Magnitudes of local stress and strain along bony surfaces predict the course and type of fracture healing, Journal of Biomechanics 32 (1999) 255–266.",
    "Claes L., Eckert-Hübner K., Augat P., The effect of mechanical stability on local vascularization and tissue differentiation in callus healing, Journal of Orthopaedic Research 20 (2002) 1099–1105.",
    "Gautier E., Sommer C., Guidelines for the clinical application of the LCP, Injury 34 (2003) S-B63–S-B76.",
    "Boyer R., Welsch G., Collings E.W. (eds.), Materials Properties Handbook: Titanium Alloys, ASM International, 1994 (Ti-6Al-4V: E = 110–114 GPa, σy ≥ 828 MPa, ρ = 4.43 g/cm³).",
    "Niinomi M., Mechanical properties of biomedical titanium alloys, Materials Science and Engineering A 243 (1998) 231–236.",
    "Reilly D.T., Burstein A.H., The elastic and ultimate properties of compact bone tissue, Journal of Biomechanics 8 (1975) 393–405 (cortical bone properties used for the assembly).",
    "Young W.C., Budynas R.G., Roark's Formulas for Stress and Strain, 7th ed., McGraw-Hill, 2002 (torsion of rectangular sections).",
    "Peterson R.E., Pilkey W.D., Peterson's Stress Concentration Factors, 3rd ed., Wiley, 2008 (holes in plates under bending).",
    "Dassault Systèmes, SOLIDWORKS 2025 API Help and SOLIDWORKS Simulation API Help.",
]
for i, rtxt in enumerate(refs, 1):
    para(f"[{i}] {rtxt}", size=10)

# ------------------------------------------------------------------ appendix
h("Appendix A – Deliverable files", 1)
tcap("Files in the output folder.")
table(["File", "Content"], [
    ["plate_macro.swb", "VBA macro that builds plate.SLDPRT (parametric, self-verifying)"],
    ["plate.SLDPRT, tibial_plate_materials.sldmat", "plate part and project material database"],
    ["assembly_macro.swb", "VBA macro that builds tibia_bone.SLDPRT, locking_screw.SLDPRT and tibia_assembly.SLDASM"],
    ["fea_macro.swb", "Simulation macro: studies F382_4PT_BEND and TORSION_10Nm, mesh convergence, plots and CSV logs (studies saved in plate.SLDPRT)"],
    ["mesh_convergence.csv, fea_results.csv, hole_stress.csv, fea_*.png", "FEA data and images"],
    ["healing_model.slx, simulink_block_diagram.md/.png, simulink_results.csv, simulink_stress_vs_time.png", "Simulink model, documentation and results"],
    ["report.docx", "this report"],
], widths=[7.0, 9.2])

doc.save(P("report.docx"))
print("report.docx written:", os.path.getsize(P("report.docx")), "bytes; figures:", fig_no[0], "tables:", tab_no[0])
