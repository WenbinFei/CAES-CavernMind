# Knowledge sources and routing

Find methods, skills and [cases](../cases/README.md) by engineering question. This is a planning guide, not an experimental invocation log. [Optional profiles](../docs/model_library.md) are summaries for authorized consultation, not source files. Without a library start with methods and cases. Get actual inputs or results separately when original data are essential.

| Question | Optional profile | Method and action | Scope and checks |
|---|---|---|---|
| Strata, layers and seals | layered_ground, lining_specimen | [Materials and units](methods/materials_and_units.md) · [CAES entry](../.dsh/skills/caes-cavern/SKILL.md) | Check assignments and regions. Do not extrapolate a local specimen to the entire cavern. |
| In situ stress, excavation and staged unloading | layered_ground, rough_interface | [Release](methods/stress_release.md) · [Excavation and support](../.dsh/skills/underground-excavation/SKILL.md) | Choose the unloading method first. Trace nodal tables only for nodal force methods. [B01](../cases/benchmarks/b01_kirsch_tunnel/README.md) checks a particular HOLD route. [B04](../cases/benchmarks/b04_release_sequence/README.md) compares timing, not contact fitting. |
| Irregular interfaces, connections and local structures | rough_interface, weak_band | [Evidence](../docs/knowledge.md) · [Contact](../.dsh/skills/abaqus-contact/SKILL.md) | Check actual geometry, ties versus sliding contact. A contour does not reveal its generation algorithm. |
| Pore pressure, drainage and zones | pore_pressure | [Parameters](methods/materials_and_units.md) · [Geotechnics](../.dsh/skills/abaqus-geotech/SKILL.md) | Verify degrees of freedom, permeability units and drainage. A directory name does not prove coupled flow and deformation. |
| Independent temperature and construction-state transfer | thermal_cycle | [Temperature](methods/thermal_transfer.md) · [Dependencies](methods/multi_stage_dependencies.md) · [Thermal skill](../.dsh/skills/thermal-field-transfer/SKILL.md) | [B03](../cases/benchmarks/b03_thermal_bar/README.md) benchmarks thermal stress. [B05](../cases/benchmarks/b05_caes_lined_cavern/README.md) does not transfer construction state. |
| Plausibility and judgment | Select by question | [Status and warnings](methods/validation_and_warnings.md) · [Engineering validation](../.dsh/skills/underground-validation/SKILL.md) | Simplifications such as [B02](../cases/benchmarks/b02_lame_lined_cavern/README.md) have their own assumptions. They cannot validate a complex project as a whole. |

## What each query retrieves

- Use the [library skill](../.dsh/skills/underground-case-library/SKILL.md) and `abq library <keyword> --group <group-directory>` for authorized profiles. [Five skill categories](../docs/skills.md) include CAE, direct INP, beams and shells without forcing historical associations.
- `abq cases <keyword>` searches tags and descriptions in the C/B index, not profiles or experience.
- `abq learn search <keyword>` searches [active experience](experiences/README.md). Snapshots require explicit review instructions and are not loaded automatically. Distinguish historical reliability from experience `trust`.
- Record geometry updates and multiple sources under the [stage protocol](methods/multi_stage_dependencies.md). Establish actual displacement extraction, mapping to the next layer and agent contributions from task generators, input differences and execution records.

See [knowledge construction](../docs/knowledge_construction.md) and [evidence levels](../docs/knowledge.md).
