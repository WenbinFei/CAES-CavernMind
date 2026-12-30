# Materials and units: check the assigned region before the value

## 1. Parameter register

Record `region or interface → assigned section and material → stage → parameter, units and temperature range → source → engineering confirmation`. A defined material may be unused. Trace every active element back to its assignment, particularly staged support and identically named materials in different jobs.

| Source | Minimum record | If evidence is missing |
|---|---|---|
| Design or code | Version, clause, conditions, design versus characteristic value | Never import automatically from another project. |
| Laboratory or field test | Specimen, scale, loading path, temperature, humidity and fit range | State where extrapolation is unsupported. |
| Inverse analysis | Observations, objective function, constraints and independent check cases | Do not reuse calibration observations as independent validation. |
| Planning assumption | Basis, expected direction of effect and sensitivity interval | Obtain engineering confirmation before generation. |

## 2. Consistent units

In m–kg–s, force is N, stress Pa, density kg/m³ and unit weight N/m³. Unit weight is density times gravitational acceleration. With length and time unchanged, m–t–s gives kN, kPa and t/m³. Divide numerical modulus, density and force by 1000. Gravitational acceleration is unchanged. Convert both energy and mass for specific heat. Convert conductivity, film coefficient, heat flux and fracture energy as well.

Cross-check self-weight stress, elastic wave speed and thermal diffusivity k/(ρc). A plausible ratio does not validate each input. Temperature differences have identical numerical values in K and °C; absolute scales are not interchangeable. Report coordinate units, out-of-plane thickness and conversions for each output component.

## 3. Rock, weak zones and seepage

- Check E, ν, density, initial stress, stratum orientation and weak zones. For Mohr–Coulomb or similar laws distinguish cohesion, friction and dilation, peak and residual strength, total and effective stress parameters.
- Distinguish hydraulic conductivity and intrinsic permeability. Confirm fluid unit weight, viscosity, saturation and input convention before conversion. Record pore-pressure degrees of freedom, initial pressure, drains, impermeable boundaries and stage changes.
- Check the law, load direction and boundaries using a representative simple test. Integrate unit weight by stratum rather than imposing homogeneity on layered ground.

## 4. Lining and damage

For concrete damaged plasticity record compression hardening, tension softening and compression and tension damage separately. Do not interchange total, inelastic, cracking and equivalent plastic strain as table abscissas. Check stress signs, units, table origins, damage ranges and monotonicity of converted plastic strains. Check loading and unloading separately.

Strain, cracking displacement and fracture energy representations differ in characteristic length and energy interpretation. Explain conversion, calibration and mesh sensitivity before switching. Never swap tables merely to suppress an error. Report timescale and sensitivity of viscous regularization. For explicit analysis also check energy, mass scaling and loading rate. See [geotechnics](../../.dsh/skills/abaqus-geotech/SKILL.md).

## 5. Seals, contact and thermal properties

Identify steel, polymers and composites from design and test evidence, not material names. Check thickness, stiffness, yield or viscoelasticity, temperature dependence and expansion. Distinguish shared nodes, ties, frictional slip and separable interfaces. Record starting gaps, normal stiffness or constraint method, friction and thermal contact basis. Preserve designed voids during geometry correction.

For heat transfer check conductivity, transient heat capacity and density in each layer. On returning to mechanics check expansion, initial temperature and reference temperature. A mechanical tie does not establish correct thermal contact. See [temperature transfer](thermal_transfer.md) and [dependencies](multi_stage_dependencies.md).
