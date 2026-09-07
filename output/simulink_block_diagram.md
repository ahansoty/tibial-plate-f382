# Simulink Healing Model — Block Diagram Description

**Model file:** `output/healing_model.slx` (built programmatically by `scripts/build_healing_model.m` with the `add_block` / `add_line` API, MATLAB R2026a)
**Rendered diagram:** `output/simulink_block_diagram.png`
**Simulation output:** `output/simulink_stress_vs_time.png`, `output/simulink_results.csv`
**Build log:** `output/simulink_build_log.txt`

## 1. Purpose

A lumped-parameter model of load sharing between a tibial locking compression plate (LCP) and the healing bone (callus) that bridges the fracture. The plate and the callus act as two springs in parallel across the fracture gap. As the callus stiffens over the 12-week healing period, an increasing share of the axial load is transferred from the plate to the bone and the plate stress falls. The model quantifies this stress-transfer curve.

## 2. Governing equations

| Quantity | Expression | Value / source |
|---|---|---|
| Axial load | F | 400 N (partial weight bearing, about 0.6 body weight for a 70 kg patient) |
| Plate stiffness | k_plate = 12·E·I / L_w³ | 1.2 × 10⁶ N/m (spec value; calculated 1.199 × 10⁶ N/m) |
| Plate second moment of area | I = W·T³/12 = 14 × 4.5³/12 | 1.063 × 10⁻¹⁰ m⁴ (106.3 mm⁴) |
| Working length | L_w = 3 × HOLE_SPACING − HOLE_DIAMETER | 49.5 mm (clear span between the inner screw-hole edges when holes ±27 mm are the innermost occupied holes) |
| Callus stiffness | k_bone(t) = 0.3 × 3.5 × 10⁶ / (1 + e^(−0.8 (t − 6))) | logistic curve, t in weeks; plateau 1.05 × 10⁶ N/m = 30 % of intact tibia reference stiffness (3.5 × 10⁶ N/m) |
| Construct deflection | δ(t) = F / (k_plate + k_bone(t)) | m |
| Plate fibre strain | ε(t) = κ·δ(t), κ = 3·T / L_w² | κ = 5.51 m⁻¹ (fixed-guided beam: end moment M = 6EIδ/L², σ = M(T/2)/I = 3ETδ/L²) |
| Plate stress | σ(t) = E·ε(t) | E = 114 GPa (Ti-6Al-4V) |

The plate stiffness derivation uses a fixed-guided beam between locked screws, which is the appropriate idealisation for a locking plate (locked screws are moment-resisting, so both ends of the bridging segment are rotationally fixed and displace relative to each other). With L_w = 49.5 mm the formula reproduces the specified 1.2 × 10⁶ N/m to 0.1 %.

The additional `Deflection_to_Strain` gain is the one departure from the literal block list in the project specification. Dividing load by stiffness gives a deflection in metres, not a strain; multiplying that directly by E would give a quantity in Pa·m. The κ gain converts the construct deflection to the maximum fibre strain of the plate segment so that the `Plate_Stress` gain can keep its specified value of E = 114 × 10⁹ and produce a dimensionally correct stress in Pa.

## 3. Blocks

All numerical parameters are stored as named variables in the model workspace (`E_plate`, `T_plate`, `Lw`, `k_plate`, `F_axial`, `k_intact`, `k_frac`, `kappa`) so that no block contains an unexplained number.

| # | Block name | Library block | Parameters | Output signal |
|---|---|---|---|---|
| 1 | `Axial_Load` | Sources / Constant | Value = `F_axial` = 400 | `F [N]` |
| 2 | `Plate_Stiffness` | Sources / Constant | Value = `k_plate` = 1.2e6 | `k_plate [N/m]` |
| 3 | `Clock` | Sources / Clock | simulation time | `t [weeks]` |
| 4 | `Bone_Stiffness` | User-Defined Functions / MATLAB Function | `k_bone = 0.3 * 3.5e6 * (1 / (1 + exp(-0.8 * (t - 6))))` | `k_bone(t) [N/m]` |
| 5 | `Total_Stiffness` | Math Operations / Sum | Inputs = `++`, rectangular icon | `k_total [N/m]` |
| 6 | `Construct_Deflection` | Math Operations / Divide | Inputs = `*/` (port 1 numerator = F, port 2 denominator = k_total) | `delta [m]` |
| 7 | `Deflection_to_Strain` | Math Operations / Gain | Gain = `kappa` = 3·T/L_w² = 5.51 m⁻¹ | `eps [-]` |
| 8 | `Plate_Stress` | Math Operations / Gain | Gain = `E_plate` = 114e9 | `sigma_plate [Pa]` |
| 9 | `Stress_Scope` | Sinks / Scope | 1 input, plots plate stress vs. time | — |
| 10 | `Stress_Log` | Sinks / To Workspace | VariableName = `plate_stress`, timeseries | — |
| 11 | `Bone_Stiffness_Log` | Sinks / To Workspace | VariableName = `bone_stiffness`, timeseries | — |
| 12 | `Total_Stiffness_Log` | Sinks / To Workspace | VariableName = `total_stiffness`, timeseries | — |

MATLAB Function block source (set through the `Stateflow.EMChart` `Script` property):

```matlab
function k_bone = bone_stiffness(t)
%#codegen
% Callus (healing bone) axial stiffness vs. time in weeks.
% Logistic curve: mid-point at week 6, rate 0.8/week, plateau at
% 30 % of the intact-tibia reference stiffness (3.5e6 N/m).
k_bone = 0.3 * 3.5e6 * (1 / (1 + exp(-0.8 * (t - 6))));
end
```

## 4. Connections (signal flow)

```
Clock ──t──▶ Bone_Stiffness ──k_bone(t)──┬──▶ Total_Stiffness (port 2)
                                         └──▶ Bone_Stiffness_Log
Plate_Stiffness ──k_plate────────────────────▶ Total_Stiffness (port 1)
Total_Stiffness ──k_total────────────────┬──▶ Construct_Deflection (port 2, denominator)
                                         └──▶ Total_Stiffness_Log
Axial_Load ──F───────────────────────────────▶ Construct_Deflection (port 1, numerator)
Construct_Deflection ──delta─────────────────▶ Deflection_to_Strain
Deflection_to_Strain ──eps───────────────────▶ Plate_Stress
Plate_Stress ──sigma_plate───────────────┬──▶ Stress_Scope
                                         └──▶ Stress_Log
```

| From | To |
|---|---|
| Clock/1 | Bone_Stiffness/1 |
| Plate_Stiffness/1 | Total_Stiffness/1 |
| Bone_Stiffness/1 | Total_Stiffness/2 |
| Bone_Stiffness/1 | Bone_Stiffness_Log/1 |
| Axial_Load/1 | Construct_Deflection/1 |
| Total_Stiffness/1 | Construct_Deflection/2 |
| Total_Stiffness/1 | Total_Stiffness_Log/1 |
| Construct_Deflection/1 | Deflection_to_Strain/1 |
| Deflection_to_Strain/1 | Plate_Stress/1 |
| Plate_Stress/1 | Stress_Scope/1 |
| Plate_Stress/1 | Stress_Log/1 |

## 5. Solver and simulation settings

| Setting | Value |
|---|---|
| Stop time | 12 (weeks) |
| Solver | ode45 (Dormand-Prince), variable step |
| Max step | 0.05 week |
| Relative tolerance | 1 × 10⁻⁶ |
| Logged signals | plate_stress, bone_stiffness, total_stiffness (timeseries in `out`) |

## 6. Results (from `simulink_results.csv`)

| Time (weeks) | k_bone (N/m) | k_total (N/m) | Plate load share | Plate stress (MPa) |
|---|---|---|---|---|
| 0 | 8.57 × 10³ | 1.209 × 10⁶ | 0.993 | 207.9 |
| 6 | 5.25 × 10⁵ | 1.725 × 10⁶ | 0.696 | 145.6 |
| 12 | 1.041 × 10⁶ | 2.241 × 10⁶ | 0.535 | 112.1 |

Interpretation: immediately after fixation the plate carries essentially the whole axial load (99 %) at a nominal stress of 208 MPa, a factor of safety of 4.2 against the 880 MPa yield strength of Ti-6Al-4V. As the callus stiffens through the logistic curve, the plate's load share falls to 54 % at week 12 and the plate stress drops by 46 % to 112 MPa. The steepest transfer occurs between weeks 4 and 8, the period over which the callus passes through its inflection point. The plateau at 30 % of intact stiffness means the plate is never fully unloaded within 12 weeks: continued stress shielding of the bone under the plate is expected until remodelling is complete, which is the clinical motivation for the relief channel and for the eventual removal of the plate in young patients.
