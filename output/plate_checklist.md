# Plate macro verification checklist — `plate_macro.swb` → `plate.SLDPRT`

Every item below is confirmed by the macro's own self-checks (`plate_build_log.txt`, written during the run in SOLIDWORKS 2025 SP5) or by re-opening the saved part through the API (`scripts/inspect_part.py`). Probes use ray casts against the finished solid, so each check is against the actual geometry, not the intended API call.

## 1. Global variables (Equation Manager)

| Specified | In model | Value | Note |
|---|---|---|---|
| LENGTH = 200 mm | `"LENGTH" = 200` | 200 | ✔ |
| WIDTH = 14 mm | `"WIDTH" = 14` | 14 | ✔ |
| THICKNESS = 4.5 mm | `"PLATE_THICKNESS" = 4.5` | 4.5 | ✔ name changed: `Thickness` is reserved by SOLIDWORKS for sheet metal (see blockers.md S1) |
| HOLE_SPACING = 18 mm | `"HOLE_SPACING" = 18` | 18 | ✔ |
| HOLE_COUNT = 10 | `"HOLE_COUNT" = 10` | 10 | ✔ |
| HOLE_DIAMETER = 4.5 mm | `"HOLE_DIAMETER" = 4.5` | 4.5 | ✔ |
| COUNTERSINK_ANGLE = 82° | `"COUNTERSINK_ANGLE" = 82` | 82 | ✔ |
| (added) | `"CSK_DEPTH" = 1`, `"END_CHAMFER" = 2`, `"CHANNEL_WIDTH" = 3`, `"CHANNEL_DEPTH" = 1` | | ✔ secondary design parameters |
| (added) | `"SUPPORT_SPAN" = 100`, `"LOAD_SPAN" = 20`, `"ROLLER_CONTACT" = 1` | | ✔ ASTM F382 fixture geometry for the FEA split lines (support lines, loading-strip width) |
| (derived) | `"FIRST_HOLE_OFFSET" = ("HOLE_COUNT"-1)*"HOLE_SPACING"/2` | 81 | ✔ |
| (derived) | `"CSK_TOP_DIA" = "HOLE_DIAMETER" + 2*"CSK_DEPTH"*tan("COUNTERSINK_ANGLE"/2)` | 6.239 | ✔ (equation units: degrees) |
| (derived) | `"CHANNEL_RADIUS" = "CHANNEL_WIDTH"^2/(8*"CHANNEL_DEPTH") + "CHANNEL_DEPTH"/2` | 1.625 | ✔ |

39 equations in total: 17 global variables and 22 dimension links. Every feature dimension is driven by an equation (renamed dimensions such as `PlateLength@Plate_Profile`, `HoleSpacing@Hole_Pattern`, `HoleCount@Hole_Pattern`, `CskHalfAngle@Countersink_Seed`), so changing a global variable rebuilds the whole plate.

## 2. Features (feature tree of `plate.SLDPRT`)

| # | Spec item | Feature(s) | Self-check in log | Status |
|---|---|---|---|---|
| 1 | Extruded base body from sketch | `Plate_Profile` (centre rectangle, dims `PlateLength`, `PlateWidth`) → `Plate_Base` (blind boss 4.5 mm, dim `PlateThickness`) | top face found at Y = 4.5 mm by ray probe | ✔ |
| 2 | Chamfered plate ends (2 mm) | `End_Chamfers`: 45° × 2 mm on the four transverse end edges (dim `ChamferDist`) | chamfer faces at ±X ends span 2.00 mm in Y; long-edge side face still spans the full 4.5 mm | ✔ |
| 3 | Smooth top-surface relief channel 3 mm × 1 mm, full length | `Channel_Profile` (circle R 1.625 mm centred 5.125 mm above the bottom face) → `Relief_Channel` (through-all both directions). Chord 3.0 mm, sagitta 1.0 mm, no corners | channel floor is a cylinder whose lowest point is at Y = 3.500 mm; floor face spans 198 mm (the 2 mm end chamfers trim the ends); top face outside the channel still at Y = 4.5 | ✔ |
| 4 | Locking screw holes with countersink | `Hole_Profile` → `Locking_Hole_Seed` (Ø 4.5 through, dims `HoleDia`, `HoleOffset`); `Top_Surface_Plane` (offset = PLATE_THICKNESS) → `Countersink_Profile` → `Countersink_Seed` (blind 1 mm, inward draft 41° = COUNTERSINK_ANGLE/2, dims `CskTopDia`, `CskOffset`, `CskDepth`, `CskHalfAngle`) | seed hole cylinder Ø 4.50 mm through the full thickness; countersink cone spans Y = 3.50…4.50 mm with x-span 5.68 mm (nominal top Ø 6.24 mm trimmed by the channel); single solid body | ✔ |
| 5 | Holes patterned along length | `Hole_Pattern`: linear pattern of `Locking_Hole_Seed` + `Countersink_Seed`, 10 × 18 mm along +X (dims `HoleSpacing`, `HoleCount`) | last hole found at x = +81 mm; probe at all 10 positions: 10/10 holes, 10/10 countersinks | ✔ |
| 6 | (FEA preparation) ASTM F382 roller split lines | `F382_Roller_Sketch`: two support lines at x = ±SUPPORT_SPAN/2 (knife-edge rollers, dims `SupportL_Pos`, `SupportR_Pos`) and two loading strips ROLLER_CONTACT wide at x = ±LOAD_SPAN/2 (dims `LoadL/R_Width`, `LoadL/R_Pos`) → `F382_Roller_Lines` projected onto both halves of the channel-divided top face and onto the bottom face | body faces 52 → 72; bottom-face centre piece 19.00 mm wide between the projected loading strips; bottom-face piece bounded by the support line at x = −50.0 mm; top loading strips at x = ±10 mm each 1.00 mm wide | ✔ |
| 7 | (FEA preparation) torsion reference axis | `Mid_Thickness_Plane` (offset = PLATE_THICKNESS/2, dim `MidPlaneOffset`) and `Plate_Axis_X` (Mid_Thickness_Plane ∩ Front Plane = plate centroidal axis) | plane at Y = 2.25 mm; feature type RefAxis | ✔ |
| 8 | Material | `Ti-6Al-4V Grade 5 (ASTM B265)` from the project database `tibial_plate_materials.sldmat` (E 114 GPa, ν 0.34, ρ 4430 kg/m³, σ_y 880 MPa, σ_u 950 MPa) | material name confirmed; density 4430 kg/m³ and mass 50.47 g confirmed on the reopened part | ✔ |

## 3. Whole-part checks

| Check | Result |
|---|---|
| Solid bodies | 1 |
| Volume (SOLIDWORKS) | 11 392 mm³ (analytical estimate 11 367 mm³, +0.2 %) |
| Mass at 4430 kg/m³ | 50.47 g |
| Faces | 72 (after split lines) |
| Features (incl. sketches, planes, axis) | 32 |
| Macro self-checks | 29 PASS, 1 FAIL |
| The single FAIL | `IMassProperty::Density` read inside the same macro session returns 1 kg/m³ after the material-database registration is restored (SOLIDWORKS resolves the property lazily). The saved part reports 4430 kg/m³ when reopened (`scripts/inspect_part.py`), so the deliverable is correct; recorded in blockers.md S5. |

## 4. Files produced by the macro

| File | Content |
|---|---|
| `plate.SLDPRT` | the parametric part (SOLIDWORKS 2025 format), material applied |
| `tibial_plate_materials.sldmat` | project material database (Ti-6Al-4V per specification; generic cortical bone for the assembly) |
| `plate_build_log.txt` | timestamped build and self-check log |
| `plate_iso.bmp/.png`, `plate_top.bmp/.png`, `plate_hole_detail.bmp/.png` | documentation images (reference geometry hidden) |

## 5. How to re-run

1. Open SOLIDWORKS 2025, Tools > Macro > Run…, select `plate_macro.swb` (or `plate_macro.swp`), module `plate_macro1`, procedure `main`.
2. The macro creates a new part from the default template, builds all features, applies the material, verifies the geometry, saves `plate.SLDPRT` into the output folder and writes the log. Run time ≈ 30 s.
3. To change the design, edit the constants at the top of the macro (or the global variables in the Equation Manager of the saved part) and rebuild.
