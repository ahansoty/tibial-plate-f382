# Tibial Fracture Fixation Plate — ASTM F382

Design and validation of a 10-hole Ti-6Al-4V locking compression plate (LCP) for mid-shaft tibial fractures. The plate is modelled in SOLIDWORKS, tested in simulation against the ASTM F382 four-point-bend standard and a torsion case, and followed through 12 weeks of bone healing with a Simulink load-sharing model. The CAD model, the studies, the figures and the report are all built by scripts, so every result here can be regenerated.

![Locking compression plate](output/plate_hero.png)

## Overview

| Part of the project | What it is |
|---|---|
| Plate | Parametric SOLIDWORKS part built by an API macro: 17 global variables, every feature dimension driven by an equation |
| Assembly | Fractured tibia, plate and locking screw models joined with 11 mates |
| Finite-element analysis | SOLIDWORKS Simulation: ASTM F382 four-point bending and 10 N·m torsion, with a three-level mesh-convergence study |
| Healing model | Simulink model of how load moves from the plate to the callus as the bone heals |
| Report | [`output/report.docx`](output/report.docx), generated from the result files |

Material (project specification): Ti-6Al-4V, E = 114 GPa, ν = 0.34, σy = 880 MPa, τy = 440 MPa (Tresca, 0.5 × σy), ρ = 4430 kg/m³.

![Plate on the fractured tibia](output/assembly_iso.png)

## Method

**Geometry.** `plate_macro.swb` builds `plate.SLDPRT` from an empty document. It writes the global variables, sketches and extrudes the base body, and adds each feature with its dimensions linked to the variables. The macro checks its own output by probing the finished solid with ray casts and comparing the volume with an analytical estimate. `assembly_macro.swb` builds the bone and screw parts and the assembly.

**Four-point bending.** The set-up follows ASTM F382 Annex A1: knife-edge supports at ±50 mm (split-line edges, left pinned, right free to slide) and a 500 N load split over four 1 mm roller-contact strips at ±10 mm, so that M = P·h/2 with h = 40 mm. Peak stresses are read on the screw-hole faces, which excludes the numerical singularity at the support lines. That singularity is reported separately.

**Torsion.** A 10 N·m torque is applied as a rigid remote moment at the centroid of the end section, with the opposite end fixed, so the load is a pure couple. A torque applied directly to the unequal chamfer faces produced bending instead of torsion.

**Mesh convergence.** Curvature-based second-order tetrahedra at 3, 2 and 1 mm maximum element size.

**Healing model.** The Simulink chain is load / total stiffness → deflection → strain (3T/L_w²) → stress (E). The plate stiffness is 1.2 × 10⁶ N/m = 12EI/L_w³ with L_w = 49.5 mm, and the callus stiffness follows a sigmoid that reaches 30 % of intact tibial stiffness.

![Simulink block diagram](output/simulink_block_diagram.png)

## Results

| Load case | Set-up | Peak stress | Factor of safety | Deflection / twist |
|---|---|---|---|---|
| ASTM F382 four-point bending | support span 100 mm, loading span 20 mm, P = 500 N (M = 10 N·m) | 509.5 MPa von Mises at the hole nearest the loading roller (x = −9 mm) | **1.73** vs σy = 880 MPa | mid-span 1.004 mm; K = 498 N/mm, EIₑ = 9.30 N·m² |
| Torsion | 10 N·m rigid remote moment about the plate axis, opposite end fixed | 467 MPa stress intensity (233 MPa max shear, 404 MPa von Mises) | **1.88** vs σy = 880 MPa (Tresca) | 10.3° over 200 mm |

The torsion factor of safety is yield-based, on the Tresca criterion: the stress intensity (2 × maximum shear) of 467 MPa against the 880 MPa yield strength gives 880 / 467 = 1.88. Equivalently, the 233 MPa maximum shear is compared with a Tresca shear yield of 440 MPa (0.5 × 880 MPa). An earlier revision quoted 2.36, which compared the maximum shear with 550 MPa. That value is the ultimate shear strength of Ti-6Al-4V, not a yield strength.

![Von Mises stress under the ASTM F382 four-point-bend load](output/fea_bending_stress.png)

![Stress intensity under 10 N·m torsion](output/fea_torsion_stress.png)

Mesh convergence:

| Maximum element size | Elements | Peak von Mises | Mid-span deflection |
|---|---|---|---|
| 3 mm | 12.7k | 477.5 MPa | 1.003 mm |
| 2 mm | 21.7k | 509.5 MPa | 1.004 mm |
| 1 mm | 118.8k | 494.2 MPa | 1.006 mm |

The support reactions sum to 500.0 N.

The healing model predicts the plate stress falling from 208 MPa at fixation to 112 MPa at week 12 (a 46 % reduction) as the plate's share of the load drops from 99 % to 54 %.

![Plate stress and load share over 12 weeks of healing](output/simulink_stress_vs_time.png)

## How to run

Requirements: SOLIDWORKS 2025 with the Simulation add-in, MATLAB R2026a with Simulink, and Python 3.13.

```
pip install -r requirements.txt
```

1. Set the `OUT_DIR` constant at the top of the three macros in `output/` to the `output` folder of your clone (the default is `C:\tibial-plate-f382\output\`). The Python and MATLAB scripts find the folder from their own location.
2. In SOLIDWORKS, use Tools > Macro > Run in this order: `plate_macro`, `assembly_macro`, `fea_macro` (module `<name>1`, procedure `main`). From a shell the same is `python scripts/swrun.py output/plate_macro.swb plate_macro1 main output/plate_build_log.txt`. Each macro writes a timestamped log with PASS/FAIL self-checks.
3. `python scripts/post_fea.py` converts the exported bitmaps and checks the CSV files. `python scripts/render_images.py all` renders the part, assembly and Simulation images.
4. In MATLAB, `run scripts/build_healing_model.m` (batch mode: `matlab -batch "cd scripts; build_healing_model"`), then `matlab -batch "cd scripts; export_diagram"` and `python scripts/plot_simulink.py`.
5. `python scripts/build_report.py` regenerates the report. It reads the result CSVs and the plate and FEA logs written in step 2.

## Repository layout

```
output/
  plate_macro.swb               builds plate.SLDPRT and checks it
  assembly_macro.swb            builds tibia_bone.SLDPRT, locking_screw.SLDPRT and tibia_assembly.SLDASM
  fea_macro.swb                 Simulation studies F382_4PT_BEND and TORSION_10Nm, mesh convergence,
                                per-hole stress extraction, plots and CSV results (studies are saved in plate.SLDPRT)
  *.SLDPRT, *.SLDASM            the generated CAD models
  tibial_plate_materials.sldmat project material database
  fea_results.csv, mesh_convergence.csv, hole_stress.csv, simulink_results.csv
  healing_model.slx, simulink_block_diagram.md
  *.png                         renders, Simulation plots and Simulink figures
  report.docx                   the engineering report
scripts/
  swrun.py                      runs a macro through ISldWorks::RunMacro2 with a modal-dialog watchdog
  sw_health.py                  checks or restarts the SOLIDWORKS session (VBA host and Simulation add-in)
  post_fea.py                   bitmap to PNG conversion of the macro exports, CSV checks
  render_images.py              white-viewport renders and Simulation plots with a typeset caption and legend
  build_healing_model.m         builds, saves and simulates healing_model.slx with the add_block API
  export_diagram.m              exports simulink_block_diagram.png from the model at 220 dpi
  plot_simulink.py              plots the Simulink results
  build_report.py               generates output/report.docx (python-docx)
  make_swp2.py, make_swp.py, ovba_compress.py, dump_swp.py
                                build binary .swp macro files from the .swb sources
```

The `.swb` files are plain-text VBA and run directly from Tools > Macro > Run.

## Notes on the figures

The SOLIDWORKS images are rendered on a plain white viewport with the F382 roller split lines hidden. The Simulation plots are exported without the built-in chart and composed with a legend drawn from the plot's own range on the same rainbow scale. The factor-of-safety plots cap the displayed range at 10.

## License

MIT. See [LICENSE](LICENSE).
