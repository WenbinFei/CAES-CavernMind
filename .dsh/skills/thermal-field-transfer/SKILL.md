---
name: thermal-field-transfer
description: Transfer heat-transfer results into mechanical models across decks. Check sequential coupling, *Temperature file frame mapping, mesh compatibility, films, gap conduction, steady or transient heat flow, full coupling, CAES cycles and multijob dependencies.
---

# Temperature transfer and sequential thermomechanical coupling

Determine whether temperature matters. These are route and format examples, not instructions to add a thermal job. Material examples use m, kg, s and K. Convert consistently for other systems.

## 1. When to consider temperature

| Situation | Need | Approach |
|---|---|---|
| Excavation and support without temperature changes | No | `underground-excavation` |
| Charging and discharging temperatures could affect targets | Assess | Define thermal boundaries and test the one-way assumption |
| Fire, low temperature or thermal shock | Transient | Transient transfer and temperature-dependent materials |
| Stable long-term geothermal gradient | Steady | Steady transfer and initial ground temperature |
| Welding, large deformation or strongly coupled contact resistance | Possibly | Fully coupled C3D8T/CPE4T |

## 2. Thermal model

### 2.1 Elements

| Geometry | Thermal | Sequential mechanical | Fully coupled |
|---|---|---|---|
| 3D | DC3D8/DC3D10/DC3D20 | C3D8/C3D10 | C3D8T/C3D10T |
| 2D | DC2D4/DC2D8 | CPE4/CPE8 | CPE4T/CPE8T |
| Axisymmetric | DCAX4/DCAX8 | CAX4/CAX8 | CAX4T/CAX8T |
| Bar | DC1D2 | T3D2 | — |

Pure heat-transfer elements have thermal degrees of freedom only. Pure mechanical elements do not solve for temperature but can read `*Temperature` as a predefined field for thermal strain with material `*Expansion`.

### 2.2 Material

```
*Conductivity
2.0,
*Density
2400.,
*Specific Heat
900.,
```

Add `*Elastic`, `*Expansion` (α in 1/K) and applicable plasticity or damage on the mechanical side. Check `zero=` and initial temperature for the expansion reference. Supply a coefficient, not an expansion amount.

### 2.3 Step

```
*Step, name=HEAT, nlgeom=NO, inc=10000
*Heat Transfer, end=PERIOD, deltmx=10.
30., 3600., , ,
```

Use `*Heat Transfer` for transient analysis or `*Heat Transfer, steady state` for steady conditions. `deltmx` controls maximum temperature change per increment. Large values may miss nonlinear behavior. Match time units to material parameters; never mix s and h.

### 2.4 Boundaries

- Prescribed temperature: `*Boundary`, DOF 11. Initial temperature: `*Initial Conditions, type=TEMPERATURE`.
- Convection: `*Sfilm`; radiation: `*Radiate`; flux: `*Dflux`; body heat source: `*Dload, BF` (source notation; check target procedure and keyword support before use).
- Justify insulation. Missing heat-exchange parameters do not imply an adiabatic boundary.

### 2.5 Convection data order

```
*Sfilm, amplitude=T
INNER_SURFACE, F, 1., 12.
```

**Surface, F, ambient temperature, film coefficient.** This relative amplitude example uses base value 1 and illustrative coefficient 12. Confirm actual material, time, surface and coefficient independently.

## 3. Transfer plan

1. Choose one-way sequential, two-way iteration or full coupling. If deformation substantially affects thermal contact or heat exchange, document the one-way limitation and confirm with the engineer.
2. List thermal materials, surfaces, initial temperature, boundary histories and thermal contact resistance separately. Follow [boundary and mapping limits](../../../knowledge/methods/thermal_transfer.md). Do not copy historical durations or increment numbers or use uncalibrated parameters.
3. Record source and target jobs, assembly instances, spatial mapping, step/frame range, timeline, temperature units and reference temperature. Confirm upstream completion and actual ODB frames and variables. Equal durations do not imply equal frame values.
4. Check `*Temperature, file=` separately from construction-state import. Initial temperature, transient temperature and initial mechanical state are not interchangeable. Document actual references for multiple sources per [dependencies](../../../knowledge/methods/multi_stage_dependencies.md).
5. Compare source output with target input at matched instances, positions and physical times covering start, peaks, troughs and end. Suspend thermal stress interpretation for misalignment, extrapolation, missing frames or mismatched instances.

## 4. Checks

1. Steady 1D conduction: `q=kΔT/L`. Use series resistances for two-layer interface temperature.
2. Lumped capacity: `T(t)=T∞+(T0−T∞)exp(−hAt/(ρVc))`. Check `*Sfilm` coefficient and area.
3. Uniformly heated linear elastic bar with free sides and axial restraint: `σ=−EαΔT`.
4. Match temperatures by instance, position and physical time. Document interpolation, observable times, differences and criteria. The nearest saved frame is not a missing true peak.
5. Check heat flow balance and relevant mechanical energy histories separately. Distinguish quasi-static and real dynamics; see `abaqus-dynamics`.
6. Examine temperature peak and gradient sensitivity to increments and mesh.

Input declarations alone without actual transfer and sensitivity evidence cannot establish correct transfer.

## 5. Diagnosis

| Symptom | Possible cause | Check |
|---|---|---|
| Missing file | Wrong path/job or incomplete source | Absolute path and `.sta` completion |
| Unavailable step | `bstep/estep` out of range | List ODB steps and frames |
| Zero or initial values | `*Temperature` in Initial or inactive target | Check placement inside Step |
| Interface jump | Mesh mismatch or contact resistance | Check `*Gap Conductance` and whether refinement is needed |
| Excessive thermal stress | Units of α, reference temperature or E; excessive restraint | 1D solution |
| Unusual explicit energy | Softening, contact change or mass scaling | ALLKE/ALLIE and ALLAE/ALLIE |
| Zero downstream stress | Wrong construction source or extraction scope | Check [state dependencies](../../../knowledge/methods/multi_stage_dependencies.md) and target step/frame. Temperature transfer does not imply inherited stress. |

## 6. Related skills

`abaqus-materials-units` for expansion and units, `abaqus-elements-mesh` for thermal elements, `abaqus-contact` for thermal contact, `abaqus-dynamics` for explicit energy, `abaqus-postprocess` for temperatures, `caes-cavern` for the overall system and `underground-validation` for analytical checks.
