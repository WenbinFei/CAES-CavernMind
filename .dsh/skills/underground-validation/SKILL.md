---
name: underground-validation
description: Check dimensions, equilibrium, stage transitions, analytical references, energy and discretization errors for underground analyses. Report applicability and missing evidence for the engineer to decide.
---

# Validation of underground engineering results

Check A9 first. The agent writes task-specific scripts and examines [numerical and specialist evidence](../../../docs/verification.md). Select applicable methods below, not a universal checklist. Report an explicit project-wide waiver as declared while still checking inputs, numerics and transfer. If required, only the engineer decides using independent evidence. Without an opinion report “pending engineering decision”. Software PASS never fills the physical verdict.

Distinguish missing target quantities from explainable output restrictions. Retain original logs and failures. Check affected variables, regions, steps, frames and implications individually. Suspend dependent stages and consult the engineer for important unexplained anomalies or changes of criteria.

Completion or one matching value is insufficient. **Check magnitude, trends, balance and convergence using methods independent of the model.** Mark unperformed checks unverified.

## 1. Levels of evidence

| Level | Check | Can reveal |
|---|---|---|
| 0 Dimensions | Wave speed, γH, E/σ, p·r/t | Factor-of-1000 errors, density or stress units |
| 1 Equilibrium | Reactions, ΣF, energy | Boundary, load or sign errors |
| 2 Analytical | Kirsch, Lamé, thermal stress, pressure vessels | Systematic material, geometry, boundary or mesh bias |
| 3 Convergence | Mesh, time step, release coefficient | Discretization and path effects |
| 4 Cross-check | Different software, element or dimension | Implementation errors |
| 5 Monitoring | Displacement, stress, pore pressure, temperature | Parameter, constitutive or load mismatch |
| 6 Blind prediction | Predict before measuring | Predictive capability |

Templates, summaries and historical cases are not current project evidence.

## 2. Kirsch solution for a circular elastic opening

For positive compressive remote hydrostatic magnitude σ0, radius a and sampling radius r:

- σr = σ0·(1 − a²/r²), σθ = σ0·(1 + a²/r²). At the wall σr=0 and σθ=2σ0.
- Inward displacement u_r = σ0·a²/(2G·r). Wall displacement u_a = σ0·a/(2G). G = E/[2(1+ν)].

Abaqus compression is negative: σ0=1 MPa gives wall hoop stress about −2 MPa. Assume homogeneous isotropic linear elasticity, a circular unsupported opening and equal far-field stresses. Assess finite boundaries. Do not apply directly to unequal stress, plasticity, joints or noncircular openings.

## 3. Lamé solution for a pressurized thick cylinder

Inner radius a, outer radius b, internal pressure p, external pressure zero:

- σr(r) = −p·a²/(b²−a²)·(b²/r² − 1)
- σθ(r) = p·a²/(b²−a²)·(b²/r² + 1)
- At a: σr(a)=−p, σθ(a)=p·(b²+a²)/(b²−a²)
- At b: σr(b)=0, σθ(b)=2p·a²/(b²−a²)

B02: a=2.0 m, b=2.2 m, p=4 MPa give σθ(a)=42.10 MPa, σr(a)=−4 MPa and σθ(b)=38.10 MPa. Assume axisymmetry, linear elasticity and zero axial strain or known axial conditions. The thin-wall estimate σθ=p·r/t gives 40 MPa, about 5% below 42.10 MPa.

## 4. Convergence–confinement in 2D

- Define λ explicitly as u/u∞ for displacement release or 1 minus the remaining support fraction for load release. They may be similar in elasticity and differ in plasticity.
- Elastic circular opening: u(λ)=λ·u_a. For a thin elastic lining without gaps, p_s≈(1−λ)·σ0 as an idealization.
- Thin ring support curve: p_s = K_s·u/a. Its intersection with the ground reaction curve defines equilibrium.
- In 2D, λ represents spatial face effects. Treat it as an assumption without 3D calibration or monitoring inversion.

Use the unsupported solution only under §2 conditions after complete unloading without other support. Once support is active check shared load, activation time and deformation path.

## 5. Thermal stress

Uniform heating of a linear isotropic elastic bar with free sides and complete axial restraint gives σ = −E·α·ΔT. For zero in-plane strains and zero through-thickness stress, σxx = σyy = −E·α·ΔT/(1−ν). This plane-stress case is not directly applicable to a plane-strain cavern. Free uniform thermal expansion in homogeneous material gives σ=0.

With E=200 GPa, α=1.2×10⁻⁵/K and ΔT=50 K, axial restraint gives −120 MPa. Biaxial in-plane restraint with free thickness and ν=0.3 gives −171.43 MPa. Check `*Expansion`, reference temperature and restraints. Explain scope and obtain permission for separate simplified cases.

## 6. Pressure vessels

Thin cylinder: σθ=p·r/t, closed-end σz=p·r/(2t). Thick wall: Lamé. Sphere: σθ=p·r/(2t). Use for scale only. Welds, openings and joints change local stress.

## 7. Equilibrium and energy

- **Closed 2D cavity:** `ΣFy ≈ −γ·A` for unit thickness, downward negative. A is excavation area, γ unit weight. With self-weight as the only relevant resultant, A=20 m², thickness 1 m and γ=25 kN/m³ give −500 kN. Reverse signs for the other side. Account separately for symmetry, strata and external loads. See [applicability](../../../knowledge/methods/stress_release.md). Balanced totals do not validate local stress.
- **3D:** symmetry reactions in half or quarter models mean the resultant need not equal weight. Check boundary reactions against external forces, contact and pressure resultants and energy. Never reject from `ΣF` alone.
- **Energy:** compare external work, kinetic and internal energy and dissipation histories. Distinguish cumulative quantities from state variables. With damage, friction or damping an increasing cumulative term alone need not indicate a problem. For explicit quasi-static screening only, kinetic/internal energy of 5–10% and artificial/internal energy of 5% are reminders, not universal thresholds. Specify interval, ratio, denominator and mass scaling. Do not apply to real dynamics. [Command summaries](../../../docs/commands.md) are not framewise ratios or cycle peaks. Inspect each cycle separately.

## 8. Mesh, time and path sensitivity

Compare mesh sizes, differences and justified criteria at matched location, direction and load. One singular peak does not establish convergence. Match physical time and distinguish solver increments from output intervals. Define release and its domain, flag uncalibrated assumptions and never infer a trend from one value. Distinguish contact discretization from friction uncertainty. State invariants in comparisons. Explain excavation and installation path effects. Record missing evidence without automatically changing parameters or rerunning.

## 9. Monitoring

| Instrument | Output | Check |
|---|---|---|
| Convergence meter or total station | U, closure | Installation lag; no direct 2D near-face comparison |
| Multipoint extensometer | U along borehole | Direction and zero |
| Pressure cell | CPRESS or lining pressure | Contact pressure versus total stress |
| Reinforcement or strain gauge | Lining S/LE | Thermal compensation and installation time |
| Piezometer | POR | Excess versus total pressure |
| Temperature sensor | NT/TEMP | Absolute versus difference |

Compare magnitude and trend before exact values. Begin away from boundaries and construction disturbances. Do not tune a small value merely to match a larger one.

## 10. Misleading comparisons

One matching value may reflect chance or fitting. Plane strain is not a 3D face. Hydrostatic pressure ignoring K0 changes the stress distribution. Elastic predictions cannot establish plastic-zone response. Averages can conceal peaks. Wrong frames, locations or integration-point versus nodal data create artificial discrepancies. Without mesh checks the discretization error remains unknown. Completion is not correctness. Historical use is not an official recommendation.

## 11. Reporting template

```
## Validation
- Theory: <formula, parameters, result>
- Model: <location, frame, set, element/node>
- Difference: <absolute; relative when denominator is appropriate; agreed criterion and source, otherwise differences only>
- Mesh convergence: <key quantities on coarse and fine meshes>
- Time increment and release sensitivity: <results>
- Equilibrium and energy: <ΣF, ALLKE/ALLIE, ALLAE/ALLIE>
- Monitoring: <location, time, difference and explanation>
- Unverified: <list explicitly>
```

## 12. Criteria

Follow the brief or engineer-confirmed criteria. Record scope, reference, location, time and error definition. Screening prioritizes checks and never signs off a conclusion. Without a basis avoid universal percentages. Near zero report dimensional absolute differences. Preserve original comparisons and reasons for any proposed change and refer the decision to the engineer.

## 13. Related skills

`underground-excavation`, `caes-cavern`, `thermal-field-transfer`, `abaqus-postprocess`, `abaqus-elements-mesh`, `abaqus-debug`, `abaqus-geotech`.
