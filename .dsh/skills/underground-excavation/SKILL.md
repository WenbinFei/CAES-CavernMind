---
name: underground-excavation
description: Plan staged excavation and support of tunnels, caverns and shafts. Check geostatic stress, staged release, nodal reactions, lining activation, convergence–confinement, dimensionality, contact and validation. Never replace human review.
---

# Underground excavation and support

Select relevant points from the existing summary. Do not send this entire checklist to the engineer. Follow the [release method](../../../knowledge/methods/stress_release.md) for sources, signs, timing and applicability. Ask only about omissions that change the plan.

## 0. Applicability

1. Objective: wall displacement, lining forces, plastic zone, settlement, stability, seepage or thermomechanics?
2. Depth H and groundwater: total versus effective stress and pore pressure profile?
3. In situ stress: is σv=γH applicable? K0, measurements, back-analysis and tectonic stress?
4. Span, height, length, shape (circle, horseshoe, straight-wall arch or shaft) and symmetry?
5. Rock: layers, weak seams, faults, dikes, joints, elasticity, Mohr–Coulomb, Hoek–Brown or creep?
6. Excavation: full face, bench, ring, CD/CRD or shield? Advance per step?
7. Support: bolts, shotcrete, ribs, secondary lining or segments? Timing and distance from face?
8. Is a release coefficient needed? Define it, justify its basis and calibration range and state uncertainty if uncalibrated.
9. Lining–rock interface: Tie, contact or clearance? Friction or cohesion?
10. Drainage, undrained behavior or dewatering? Pore-pressure boundaries?
11. Dynamics or cycles: blasting, earthquake or compressed air cycling? Explicit or implicit?
12. Acceptance: analytical solution, monitoring or design code? Permitted deviation?

## 1. Dimensionality

| Problem | Route | Rationale |
|---|---|---|
| Long uniform cavern section with longitudinally uniform support | 2D plane strain | Efficient; represent face effects through a justified release coefficient |
| Portal, junction, variable cross section, advancing face or staggered joints | 3D | Explicit advance and support lag |
| Shaft or circular cavity under axisymmetric loading | Axisymmetric | Lower cost; check axial constraints |
| Shield tunnel, segments and grout | 3D or equivalent 2D | 3D for explicit joints and staggering; 2D for equivalent stiffness only |
| Rockburst, blast or impact | Explicit dynamics | Implicit convergence can be difficult; inspect energy |

Do not equate 2D plane strain away from the face with 3D displacement near the face. Use 3D or a calibrated release approximation near the face.

## 2. Initial stress

### 2.1 Example

```
*Initial Conditions, type=STRESS, GEOSTATIC
ROCK, 0., 200., -4606000., 0., 1.0, 1.0
```

Linear vertical stress between two elevations. Fields are element set, stress and elevation at the first point, stress and elevation at the second, then lateral coefficients. Illustrative only.

- Record vertical axis, positive direction, stress sign, gravity and lateral coefficients. Do not copy a component between 2D and 3D blindly.
- For pore pressure identify total/effective meanings of initial and output stresses, pressure sign and boundaries. Compare consistent definitions only.

### 2.2 Equilibrium

For a nominally balanced field check displacement, reactions and residuals in the equilibration step. For substantial adjustment inspect initial stress, gravity and boundaries. Along a vertical path read the appropriate global component, e.g. `S22` for vertical axis 2 or `S33` for axis 3. For homogeneous ground under gravity alone compare total vertical stress to `−γH` with compression negative. Check tractions on actual free surfaces and prescribed overburden at truncated boundaries. Do not require every stress component to vanish.

### 2.3 Unequal stress, slopes and tectonic loads

- For K0≠1 consider `*Initial Conditions, type=STRESS, GEOSTATIC` with K0x/K0y.
- A linear field is unsuitable for complex slopes. Consider spatial `*Initial Conditions, type=STRESS` or a user subroutine. Not verified in this library.
- Balance any superposed horizontal tectonic stress to avoid unintended movement during equilibration.

## 3. Establish provenance first

- **Existing nodal loads:** check source, retained side, instance, node labels, direction, units and resultant. Confirm current mesh compatibility. Do not add a reaction job for completeness.
- **Dedicated reaction analysis:** document constrained degrees of freedom and extraction and release times. Check support and boundaries. See [B01](../../../cases/benchmarks/b01_kirsch_tunnel/README.md) HOLD. An internal node set's RF is not automatically a face load without defined constraints.
- **Other equivalents:** consider pressure for known distributions and directions. Identify omitted local or tangential effects. Refer insufficient inputs to the engineer.

## 4. Conversion and checks

Export reactions with the [general interface](../../../tools/underground/README.md) using explicit sets and degrees of freedom. Check the long table before conversion. Verify instances, node coverage, direction, units and mesh correspondence. Stop for missing sets, ambiguous instances, unverified coordinates or changed meshes lacking reliable mapping. Neither guess signs nor pad zeros.

## 5. Construction sequence

Determine release, installation and contact activation from the project. Document support substitution separately from unloading. Check remaining support and cumulative release at each step instead of inferring them from names. See [amplitude examples](../../../knowledge/methods/stress_release.md).

For significant pre-installation deformation distinguish designed gaps, actual voids and unintended interference. If fitting a new layer to upstream deformation, register source instance, target nodes, step/frame, reference configuration and checks per [geometry dependencies](../../../knowledge/methods/multi_stage_dependencies.md). Task scripts perform the update, not the batch tool.

## 6. Excavation stages and face

- For a 2D section justify any equivalent face release coefficient. A cross section cannot directly reproduce advance.
- In 3D specify segments, advance, support lag and activation from actual construction. If evidence is missing propose a plan for confirmation, not a fixed step length.
- Record displacement and load release separately. A relation between distance and release needs evidence, not just a step name or diameter.
- Check surface, force source and mesh at each nodal-force stage. Arrange reaction extraction only if needed without reliable existing evidence. Never copy the previous stage's forces by default.
- For bench or ring excavation define block sets in construction order and record removal and support times. Use 3D for junctions or enlarged sections and assess stress redistribution with sequence.

## 7. Support types

| Support | Elements | Connection | Parameters |
|---|---|---|---|
| Shotcrete | Shell/solid, CDP or elastic | Tie/contact | Thickness, age-dependent E, compressive/tensile strengths and bond |
| Secondary lining | Shell/solid, CDP | Contact/interlayer | Thickness, reinforcement ratio and gap to initial support |
| Steel ribs | B31 beam | Embedded/contact | Section, spacing and joint coupling |
| Rock bolts | T3D2 truss or beam | Embedded | Diameter, length, pretension and grout interface |
| Segments | Shell/solid | Contact and bolts | Joints, staggering and grout |
| Seal | Shell/solid | Contact | Thickness, E and gap to secondary lining |

For rock bolt pretension consider `*Initial Conditions, type=STRESS` or `*Cload`. `*Pretension` is primarily for bolts. Verify rock bolt representation on a small model. For ribs and shotcrete use embedded or shared-node idealization without double-counting stiffness. Represent segment joints with contact and bolts. A 2D equivalent cannot reproduce staggering.

## 8. Contact and Tie

Use Tie for complete bonding and contact (hard contact with friction) for opening or sliding. Typically choose the stiffer or coarser surface as main and the lining exterior as secondary. Small sliding may converge faster; use finite sliding for substantial motion or opening. Check `*Clearance` and initial forces from interference. Inspect `.dat` `ADJUSTED NODES` for Tie adjustments and mesh mismatch. Coordinate pair activation with element removal or addition using `*Model Change, type=CONTACT PAIR, remove/add`. Do not remove only elements and ignore contact. For uncertain friction propose a range and obtain engineering confirmation before production use or separate sensitivity analysis.

## 9. Solver settings

- `*Geostatic, utol`: check residual displacement under loose tolerance.
- `*Static`: excavation and support. Consider `unsymm=YES` for friction/contact. Use automatic increments with a reasonable minimum.
- `*Soils`: pore pressure and consolidation. Review pressure change controls and separate sudden loads into their own step.
- `*Dynamic, application=QUASI-STATIC`: pressure cycles or frequent contact changes. Inspect ALLKE/ALLIE.
- `*Dynamic, Explicit`: rockburst, blast or complex contact. Inspect energy after mass scaling.
- `*Static, stabilize`: local instability only. `ALLSD` must not dominate. Document CDP viscosity and sensitivity to parameter and time scales. Do not conceal problems by increasing viscosity.

## 10. Output and monitoring

Choose available fields for active materials, elements and interfaces, e.g. `U, RF, S, LE`, plus relevant damage, pore pressure or contact variables. Track crown settlement, convergence, lining forces, bolt axial loads and surface settlement. Example sets: `CROWN`, `SPRINGLINE`, `INVERT`, `LINER_IN`, `LINER_OUT`, `EXC_SURF`. Example queries: `abq odb job.odb --set CROWN --series U` and `--probe x,y,z --series S,U`. Account for instrument installation lag. Do not compare 2D directly with near-face histories.

## 11. Select checks by task; do not add jobs automatically

- [ ] Equilibrium: displacement, vertical stress and boundaries under §2.2. Record assumptions.
- [ ] For closed 2D resultants follow §7 of the [release method](../../../knowledge/methods/stress_release.md). Check side, direction, nodes and units.
- [ ] Explain wall motion from loads, restraints and axes. Recheck side and sign for anomalies.
- [ ] Apply Kirsch only to an unsupported circular linear elastic opening with appropriate far-field stresses. Otherwise check actual support.
- [ ] Compare mesh-sensitive quantities at the same physical location using `underground-validation` and applicable criteria.
- [ ] Where release affects responses, report comparisons or propose a trial range, not fixed defaults.
- [ ] Distinguish designed voids, specified interference and accidental overlap. Check Tie adjustments, contact opening and pressure.
- [ ] Investigate unusual ALLKE/ALLSD/ALLAE.
- [ ] Compare monitoring or analytical deviations against agreed criteria. Record failures and actions.

## 12. Diagnosis

| Symptom | Possible cause | Check |
|---|---|---|
| Large initial displacement | Stress, gravity or boundary mismatch | Vertical axis, K0, density and gravity |
| Reversed wall displacement | Force signs | Applicable 2D resultant and two-block test |
| First-step failure | Misaligned replacement, removal or unloading | Remaining support versus cumulative release and actual endpoint loads |
| Zero lining pressure | Late activation or missing contact | `*Model Change, add` and contact pairs |
| Excessive lining pressure | Early activation or retained loads | λ and REL |
| Singular wall stress | Point loads, sharp corners or coarse mesh | Refinement, pressure, consistent forces or physically justified rounding |
| Mesh sensitivity | Concentrated forces | Compare resultants and displacements; consider consistent forces |
| Tie changes geometry | Wrong tied region or adjustment | Design gaps, tied nodes and adjustment amounts. Do not simply disable adjustment. |
| Penetration | Initial interference or reversed surfaces | `*Clearance` and surface roles |
| Unusual explicit energy | Scaling or contact | ALLKE/ALLIE and ALLAE/ALLIE |

## 13. Unverified aspects

Document uncalibrated release assumptions and effects. Obtain permission for extra runs. Verify substitution, unloading, lining activation and contact times separately, including stress and gap evolution. Check local mesh sensitivity near concentrated forces even when totals agree. Include symmetry and other loads in 3D rather than applying closed 2D gravity balance. This library has **not verified** `*Import, state=YES`, `*Restart, read`, bolt pretension, segment joints or creep/cyclic constitutive laws. Interrupted jobs and unverified transfers cannot establish complete cyclic response.

## 14. Next tasks

Follow the [skill index](../../../docs/skills.md) for modeling, contact, temperature, diagnosis or extraction. Use `underground-validation` to assess applicable evidence before delivery.
