# Staged stress release and nodal force provenance

For underground excavation and support, identify retained and excavated regions, constraints and actual construction sequence before selecting an equivalent method. Historical inputs document practice, not defaults.

## 1. Distinguish support substitution from unloading

Replacing an interface action with a controllable equivalent and progressively reducing that action are separate operations. Compare forces and deformation across replacement. For unloading specify release fractions, path and installation time. Ramping replacement from zero to full is not releasing from zero to full.

| Evidence | Confirm | Do not assume |
|---|---|---|
| Existing input or nodal table | Original variant, units, direction, instance, node set and degrees of freedom | An existing table does not require a new reaction solve or establish label compatibility. |
| Dedicated restraints for extraction | Restrained side and components, symmetry, step/frame and removal | Not all support reactions represent excavation loads. |
| Internal section of a continuum | Which model or checked calculation supplies interface forces | Requesting RF on an internal node set does not demonstrate section load transfer. |
| Known equivalent traction | Distribution, direction, boundaries and omitted components | Normal pressure is not generally equivalent to nodal forces containing shear. |

Stop dependent steps on uncertain provenance and review existing force and equilibrium evidence. Additional trials or sensitivity studies require permission. Do not prescribe an INP count or reaction route.

## 2. Three implementation examples

### A. Apply equivalent nodal forces while removing elements

```
*Step, name=REMOVE-0, nlgeom=YES, inc=1000, unsymm=YES
*Static
0.01, 1., 1e-08, 0.2
*Cload, amplitude=REL
EXC_NODE_1, 1, 12345.6
EXC_NODE_1, 2, -2345.6
...
*Model Change, remove
EXC_ELEMS
*End Step
```

- Define and apply replacement loads in the removal step. Check for unintended unsupported intervals.
- For gradual replacement `REL` rises from 0 to 1. For instantaneous replacement demonstrate force and time alignment separately (§4).
- Never repeat `*Cload` without justification. Check existing, modified and removed loads, amplitudes and actual resultants at each step to avoid duplicates or missed unloading.
- For the total-time example in §4 define the entire history first and check continuation, modification, removal or duplication at every step.
- Record support element and contact pair activation separately. Check installation geometry and intended contact extent. They need not activate together in every plan.

### B. Define support early and apply it at excavation

Define `*Cload, amplitude=REL` in GEO with `REL(0)=0` and zero load through the end of GEO. Ramp `REL` from 0 to 1 in the first excavation step while removing the first rock layer. Unload later according to confirmed cumulative release.

Early definition helps inspect a common timeline but does not guarantee continuity. Check the whole GEO amplitude, replacement onset and support removal.

### C. Substitute pressure for nodal forces

Define the excavation face as `*Surface` and apply `*Dsload` for known smooth pressure distributions such as a circular opening under hydrostatic stress. Pressure loses local force variations and shear. Equivalent nodal forces on curved surfaces need not exactly match pressure. Simple pressure cannot express tangential forces on sliding or contact surfaces.

Justify the force representation. Historical nodal loads do not reveal their extraction method.

## 3. Checks for constraint reactions

### 3.1 Extraction model

Specify constrained region, retained side, restrained degrees of freedom, equilibrium and frame. The [B01 generator](../../cases/benchmarks/b01_kirsch_tunnel/gen_b01.py) fixes the wall in HOLD. Its [extractor](../../cases/benchmarks/b01_kirsch_tunnel/extract_b01_rf.py) distinguishes components at symmetry corners. This does not verify arbitrary internal sections.

### 3.2 Nodal values from an ODB

Record variant, file, instance, set, step, frame and units. `abq odb ... --set ... --series RF` gives an aggregate. The general exporter uses explicit sets and degrees of freedom to produce a long table with provenance. The converter checks coverage before generating nodal loads. See [tools and limits](../../tools/underground/README.md). Stop before conversion if sets, nodes, coordinates or components are uncertain.

### 3.3 Target mapping

Compare source and target instances, node labels, coordinates and degrees of freedom. For mesh changes construct and validate mapping separately. Check missing and duplicate matches, maximum distance and directional totals before and after conversion. Use components appropriate to the output dimension, not padded zeros. No automatic cross-mesh mapping is provided.

### 3.4 Verify signs independently

`RF` denotes restraint reaction. Specify sampled side, target body, coordinate directions, restrained components and other existing loads. Compare a small model, boundary balance and responses before and after replacement. Never flip a sign experimentally to obtain a plausible result. See §7 for the 2D gravity check.

## 4. Release fraction and amplitude

### 4.1 Definition

For remaining equivalent support fraction R, cumulative load release λ = 1 − R **only after substitution is complete**. Zero equivalent load before substitution does not mean fully unloaded. Determine lining participation from actual response. Displacement and load release fractions are not generally interchangeable.

### 4.2 Teaching timeline, not construction advice

No nodal force from t=0 to 1. Gradual replacement from t=1 to 2. Cumulative release reaches 40% at t=3, holds through t=4 and finishes at t=5.

```text
*Amplitude, name=REL, time=TOTAL TIME
0, 0, 1, 0, 2, 1, 3, 0.6, 4, 0.6, 5, 0
```

See the [amplitude generator](../../tools/underground/README.md). Align amplitude time with load application, then check initial jumps, reaction continuity and increment sensitivity. For instantaneous replacement show when nodal forces take over. Determine the actual path from excavation method, support timing, monitoring or spatial analysis and document uncertainty.

## 5. Support activation

Record pre-installation configuration, stiffness, released fraction, activation time, normal and tangential interface conditions. Support, contact and loads may activate separately. Do not impose a default order.

If installation follows existing deformation, see [dependencies](multi_stage_dependencies.md). Distinguish intentional voids, clearances and unintended interference. Inspect gap distributions before and after fitting, mesh distortion, instantaneous stresses and contact pressure. Then decide whether to regenerate or split the analysis.

## 6. Staged excavation and face effects

Explain how a 2D model approximates spatial face effects and where that applies. In 3D, determine advance, support lag and release from construction, monitoring or justified comparisons. Mark unsupported choices as assumptions rather than defaulting to a diameter ratio or release rate.

Only for nodal-force stages check load origin, retained side, mesh, constraints, stage state and remaining action. Checking each stage does not mean creating a reaction job for each. Justify table reuse. Stop if compatibility cannot be established after changes. Never copy the first table to all stages blindly.

## 7. Quantitative checks

### 7.1 Vertical resultant for a closed 2D opening

For unit thickness and a complete closed contour with self-weight as the relevant resultant source and consistent signs, screen with `ΣFy ≈ −γ · A` (upward positive). Account separately for layered unit weights, symmetry restraints and other forces.

Synthetic example: A = 20 m², γ = 25 kN/m³ and thickness 1 m give −500 kN. Reverse signs for the opposite side. Reformulate balance first if other forces act. This catches reversed signs, missing nodes and factor-of-1000 unit errors, not incorrect local stress distributions in general.

### 7.2 3D resultants

In quarter and half models symmetry restraints contribute to balance. Nodal force sums need not equal weight. Do not reject on `ΣF` alone. Compare total fixed-boundary `RF` against applied forces, excavation resultant against integrated in situ traction, and displacement direction at corresponding nodes across removal.

### 7.3 Analytical comparison

For an unsupported circular hole in an infinite linear elastic medium under isotropic far-field compression of magnitude σ0 and no internal pressure, compare magnitudes using consistent signs and reference geometry:

- Wall hoop stress `σθ = 2σ0`.
- Inward wall displacement `u_a = σ0·a/(2G)`, with `G=E/[2(1+ν)]`.
- Far away `σr→σ0` and `σθ→σ0`.

Use `u(λ)≈λ·u_a` only for screening linear proportional unloading with unchanged boundaries. Remaining equivalent support is not lining contact pressure. Check installation time, stiffness, gap and actual contact response separately.

## 8. Diagnosis

| Symptom | Possible cause | Check |
|---|---|---|
| Reversed wall displacement | Nodal sign | Side, §7 conditions and simplified test |
| First-step failure or discontinuity | Unsynchronized removal and loading; initial amplitude 1 | Gradual versus instantaneous change, starting values and removal timing |
| Zero lining pressure | Late activation, missing contact or completed unloading | `*Model Change, add` and contact activation steps |
| Excessive lining pressure | Early activation or retained nodal forces | λ and actual `*Cload` behavior in later steps |
| Wall stress singularity | Point forces or mesh/geometry discontinuity | Load extent and sampling. Confirm physical equivalence and plan before changing loads or geometry. |
| Strong mesh sensitivity | Concentrated nodal loads | Consistent nodal forces or pressure. Compare forces and displacements across meshes. |
| 3D resultant differs from weight | Symmetry reactions | Boundary reactions and energy rather than total force alone |
| Negative volume or distortion after removal | Crushing or penetration | Smaller increments, contact and convergence before `*Model Change` |

## 9. Unverified aspects

- Without independent calibration document the path as an assumption and discuss consequences. Propose sensitivity work and obtain permission first.
- Resultant agreement does not establish local load, contact stress or fitting quality. For point loads with contact and large deformation, assess mesh, increments and convergence separately.
