# Temperature transfer in sequential thermomechanical analysis

## 1. Define physical boundaries first

Determine whether thermal effects matter, whether the process is steady or transient and whether deformation feedback is necessary. Gas, wall and internal lining temperatures differ. Prescribing wall temperature is not equivalent to convection driven by gas temperature. Confirm idealization and limits with the engineer.

## 2. Check thermal and mechanical models independently

| Object | Inputs and evidence | Common pitfall |
|---|---|---|
| Thermal model | Geometry, layers, conductivity, transient heat capacity and density, initial temperature and resistance | Common geometry does not guarantee interface flux continuity. |
| Thermal boundaries | `*Boundary` on thermal DOFs, `*Sfilm`, flux and insulated regions | Air and surface temperatures need not match. |
| Temperature output | Source step, increment, frame time and target-region nodal temperature | Sparse output can miss peaks and phase. |
| Mechanical model | `*Temperature, file=...`, expansion coefficient, reference temperature, initial and construction states | Predefined temperature does not transfer construction stresses. |

Check surface, F, ambient temperature and film coefficient on `*Sfilm` data lines. For amplitudes document relative or absolute interpretation and time reference. See [thermal skill](../../.dsh/skills/thermal-field-transfer/SKILL.md).

## 3. Mapping

### 3.1 Time correspondence

For each target time list source step name and ordinal, increment number, frame index, step time, total time and interpolation. For cycles check at least start, extrema, turning points and end. Do not concatenate local times directly when step time resets.

### 3.2 Read scope

1. Confirm source version, completed range, available output and readable files. Locate temperature minima and maxima.
2. Verify correspondence of instances and nodes. For different meshes specify mapping settings, coverage and error. Never presume automatic matching.
3. Check the read interval against actual step order, increments, output frames and times. Increment numbers are not frame array indices.
4. Check scales and conversions for source, target, initial and reference temperatures. Treat differences separately from absolute temperatures.
5. In sequential coupling, mechanical elements can receive predefined temperatures without solving thermal degrees of freedom. Check `*Expansion`, initial and reference temperatures for thermal strain.

### 3.3 Initial conditions

Initial temperature establishes the starting state. Predefined temperatures within steps describe subsequent changes. Check earliest available source time, target initial temperature, jumps at step start and continuity between steps. `*Temperature, file=` alone proves neither interpolation nor full transfer. Suspend affected conclusions for missing frames, repeated references or inconsistent time ranges.

### 3.4 Common failures

| Symptom | Possible cause | Response |
|---|---|---|
| `THE FILE SPECIFIED ... DOES NOT EXIST` | Wrong path, job or incomplete ODB | Check absolute path and that the database opens |
| `STEP NUMBER ... IS NOT AVAILABLE` | `bstep/estep` exceeds available steps | List steps and frame counts with `abq odb` or `odbAccess` |
| Zero or initial temperature | Inactive predefined field or `*Temperature` in Initial rather than Step | Check keyword placement |
| Interface temperature jump | Real resistance, different boundaries or mapping | Check both sides, flux, resistance and mapping before changing mesh or interface |
| Thermal stress unexpectedly high or low | α, reference temperature, E units or excessive restraint | Compare with a 1D solution |
| Unusual explicit energy | Softening, contact changes or mass scaling | Inspect ALLKE/ALLIE and ALLAE/ALLIE |

## 4. Coupling choice

| Route | Implementation | Applicability | Cost |
|---|---|---|---|
| One-way sequential | Heat transfer followed by `*Temperature, file=` in mechanics | Deformation has negligible thermal effect; thermal stress is the focus | Two solves, no feedback |
| Two-way sequential | Alternate thermal and mechanical iterations | Resistance or gaps vary with deformation | Complex and potentially difficult to converge |
| Fully coupled | `*Coupled Temperature-Displacement`, C3D8T/CPE4T | Strong coupling, rapid transients or thermomechanical contact | Large matrices and longer solves |

Assess thermal impact on mechanics and the reverse influence of deformation, contact and gaps. Justify neglecting feedback before selecting one-way transfer. Confirm feedback routes separately. These are analysis options, not automatic iteration by the framework.

## 5. Independent construction and thermal sources

If the heat-transfer mesh follows construction geometry, trace displacement sources and mapping residuals. Otherwise justify neglecting geometry changes. When operation reads both temperature and construction state, compare each independently. See [multistage dependencies](multi_stage_dependencies.md).

## 6. Quantitative checks

- **1D steady wall:** `q = k·ΔT/L` gives a heat-flux scale. Obtain permission before a separate small model or refinement run.
- **Lumped capacity:** `T(t) = T∞ + (T0−T∞)·exp(−hA·t/(ρVc))` for suitable small specimens or thin layers. Check `*Sfilm` coefficient and area.
- **Axially restrained bar:** uniform heating, linear elasticity, free sides and complete axial restraint give `σ = −E·α·ΔT`. Check expansion, temperature change and restraint, not lining stresses directly.
- **Rock and lining:** estimate radial steady conduction with cylindrical layer resistances ln(r_outer/r_inner)/(2πkL) and convective resistance 1/(hA) in series. For transients check increments, mesh and cycle drift. List matched source and target temperatures, absolute differences and unmapped counts. Compare both sides of resistive interfaces separately.

[B03](../../cases/benchmarks/b03_thermal_bar/README.md) distinguishes thermal restraint conditions. [B05](../../cases/benchmarks/b05_caes_lined_cavern/README.md) exercises pressure, steady transfer and sequential mapping. Neither replaces project validation.
