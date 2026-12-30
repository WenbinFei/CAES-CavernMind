---
name: abaqus-elements-mesh
description: Select elements, plan local refinement and investigate mesh sensitivity. Determine resolution from target quantities, procedure and comparisons.
---

# Elements and mesh density

Screen by dimension, objective, solver and material. Check version support, applicability and actual responses. These are starting points, not acceptance rules.

| Problem | Preferred | Alternatives and cautions |
|---|---|---|
| 3D bending | `C3D8I` on regular bricks or `C3D20R` | Use at least four `C3D8R` layers in bending. `C3D8` may shear-lock and over-stiffen. One or two reduced layers risk hourglassing. |
| Tetrahedra only | `C3D10` | `C3D10M` at contact. `C3D4` may be too stiff for reliable stresses. |
| Holes, notches, fillets | `C3D20R`, `CPS8R`, `CPE8R`, `CAX8R` | Finer linear mesh possible. Linear reduced elements sample centrally and may underestimate peaks. |
| Plane stress, strain or axisymmetry | `CPS4R`, `CPE4R`, `CAX4R`, `…8R` for peaks or `CPS4I`/`CPE4I` for bending | Consider `CPS6M`. Use `CPS3`/`CPE3`/`CAX3` for transitions only. |
| Contact | Refined linear `C3D8R`, `C3D8I`, `CPE4R`, `CAX4R` | `C3D10M` for tetrahedra. For `C3D20` or `C3D10` check pressure oscillation with surface-to-surface discretization and refinement. |
| Metal plasticity or large deformation | `C3D8R`, `CPE4R`, `CAX4R` | `C3D8I` for moderate deformation. Fully integrated quadratic elements may lock volumetrically. |
| Nearly incompressible (ν>0.475, rubber) | Hybrid `H` types such as `C3D8RH` | Standard elements risk volumetric locking. |
| Plates and shells | `S4R` for thin and thick shells | `S3` transitions only. Very thin solid plates can be costly and lock. |
| Beams | `B31` includes shear; `B33` for slender Euler comparisons | Quadratic `B32`. Define orientation per `abaqus-beams-shells`. |
| Trusses or cables | `T3D2`, `T2D2` | Axial force only, pinned nodes. |
| Explicit | `C3D8R` with `hourglassControl=ENHANCED`, `S4R`, `B31`, `CPE4R`, `CAX4R` | `C3D10M`; no `C3D20` family. Use `elemLibrary=EXPLICIT`. |

Example: `p.setElementType(regions=(p.cells,), elemTypes=(mesh.ElemType(elemCode=C3D8I, elemLibrary=STANDARD),))`.

## Initial estimates, not acceptance criteria

- Bending solids: ≥4 layers of `C3D8R`; 1–2 of `C3D8I`/`C3D20R` may suffice. Keep enough longitudinal divisions, e.g. ≥20 across a span.
- Concentrations: local edges about 1/8–1/10 of the characteristic radius or smaller; at least roughly 40–60 around a hole. Partition and `seedEdgeBySize` locally. Coarsen farther away.
- Contact: estimate half-width a analytically first, then place at least 8–10 elements within it. Secondary surfaces should not be coarser than main surfaces.
- Modes: ≥6 linear or 3 quadratic elements per half-wave of the highest mode of interest.
- Explicit waves: size ≤1/10 shortest wavelength (speed / highest relevant frequency). Keep size nearly uniform along propagation.
- Plastic zones, crack tips and soil failure bands: at least 5–10 elements across the zone.
- Aspect ratios below 5 generally and 2 in high gradients. Avoid quadrilateral angles below 45° or above 135°.

## Convergence

Define comparable locations, times, targets and error measures first. Check invariants across existing meshes. With only one mesh report that convergence is unchecked and propose refinement. Obtain permission before extra runs. Agreement on two meshes alone does not establish convergence of all local peaks.

Confirm region and quantities. Use the [batch skill](../abaqus-batch/SKILL.md) only after explicit batch authorization and baseline qualification. Otherwise submit each model for separate approval. Allow external parameter overrides:

```python
import json, os
PARAMS = json.loads(os.environ.get('ABQ_PARAMS', '{}'))
JOB  = str(PARAMS.get('JOB', 'myjob'))        # abq supplies the sweep job name
SEED = float(PARAMS.get('SEED', 0.01))        # example size; use task units and baseline
```

On a verified baseline, example `SEED` values are 0.02, 0.01 and 0.005. Create separate decks, approve, solve and verify each. Compare matched targets and consecutive differences. Examine singular peaks. Summaries are not acceptance criteria. Report element type, critical sizes, counts and before/after results.

## Diagnosis

Low displacement: check locking, coarseness, extra restraints and reference assumptions. Large or jagged displacement: check restraints, layers and hourglass modes with energy histories rather than summary ratios alone. Low peak stress: inspect local resolution and central sampling. For drifting peaks check singularities and location. Jagged contact pressure suggests quadratic surfaces or coarse resolution. Excessive frequency may indicate coarseness or locking. Low frequency may indicate underconstraint or hourglassing.
