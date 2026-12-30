---
name: caes-cavern
description: Domain entry point for underground compressed air energy storage (CAES) caverns. Select methods, skills and checks based on cavern type, construction history, sealing, load paths, pressure and temperature histories.
---

# Choose a CAES modeling route from the engineering objective

Read the conditions summary first. Select only relevant steps. **Never default a new task to historical materials, stage counts, release fractions, temperature curves or cycle counts.**

## 1. Identify the system and key questions

- Distinguish salt caverns, lined hard-rock caverns and converted abandoned mines. Types outside the library need independent support. For irregular excavations identify profile sources, local thickness and conditions for 2D simplification. For local voids confirm location, size, axial extent, interface and mesh resolution.
- Check depth, in situ stress, strata and groundwater, initial state, excavation and lining sequence, layer materials, pressure and thermal boundaries, target responses and monitoring locations. Ask only about omissions that could change the plan.
- Separate facts, assumptions and pending engineering decisions. Consult the [knowledge map](../../../knowledge/knowledge_map.md). If needed use `underground-case-library` for authorized [historical models](../../../docs/model_library.md). Without a library, use engineering conditions, methods and independent examples. If specified geometry or states are missing, stop affected steps. Do not substitute an analogous model.

## 2. Trace load and heat paths

Internal pressure typically transfers through the seal and lining to the rock. At each interface describe opening, closure, slip or debonding. Distinguish physical gaps and defects from initial geometry errors. Tie and contact are different assumptions. Separate unintended interference before activation from normal contact pressure under load.

For heat transfer describe gas boundary conditions, heat exchange, seal, lining, rock and thermal contact layer by layer. For short mechanical loading alone, justify omitting thermal effects. Do not generate unrequested thermal jobs.

## 3. Select skills as needed

| Topic | Decisions and checks | Skill |
|---|---|---|
| In situ stress, excavation and installation | Establish equilibrium, release method and installation time. Define the reference state at support activation. | `underground-excavation`; `abaqus-geotech` for pore pressure |
| Geometry and mesh | Define contours, defects and layers. Select CAE or direct INP. Document local mesh and coordinate correspondence. | `abaqus-elements-mesh`, `abaqus-cae-scripting` or `abaqus-inp-direct` |
| Materials, damage and contact | Check constitutive curves, calibration ranges, thermal expansion, friction and gaps. Do not infer seal material from a name alone. | `abaqus-materials-units`, `abaqus-contact`; [parameter sources](../../../knowledge/methods/materials_and_units.md) |
| Temperature and mechanical state | Record temperature source, construction state source and target operation job separately. Check space and time mapping. | `thermal-field-transfer`; [dependencies](../../../knowledge/methods/multi_stage_dependencies.md) |
| Single or cyclic loading | Check whether amplitudes are multipliers or absolute values, reference pressure, time units and whether inertia matters. | `abaqus-dynamics` |
| Postprocessing and validation | Record target quantities and positions by layer, interface and variant. Separate validation from successful solution. | `abaqus-postprocess`, `underground-validation` |

## 4. Return the plan and check results

Return idealization, load paths, jobs, dependencies, outputs and checks to `abaqus-plan`. When generation needs actual deformation, wait for upstream completion and verification, check mapping and then generate. Use `abaqus-debug` for unexplained deviations. Reconfirm changed assumptions with the engineer. Global trigger and approval requirements still apply to batches and experience storage.

- After excavation check equilibrium, the definition of release fraction, activation state and interface geometry, not convergence alone.
- During operation compare pressure and temperature at the same physical time. For multiple cycles inspect peaks, troughs, residual deformation after unloading, damage evolution and energy histories. Never invent cycle metrics for a single load.
- Across models match physical location, direction, time and extraction method. Record local mesh differences. Use thin- or thick-wall approximations only for applicable magnitude checks.
- Short-term damage does not prove fatigue life. Contact pressure alone does not establish gas tightness. Salt creep, gas leakage, humidity and condensation, cyclic rock constitutive behavior, welds and joints, full-scale 3D response and two-way multiphysics coupling each need separate validation. See [evidence limitations](../../../knowledge/methods/validation_and_warnings.md).
