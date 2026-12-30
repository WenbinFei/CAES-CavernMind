# Skill index

In the [conversation exercise](quickstart.md), describe the objective and stopping point. You do not need to name skills. Examples of `批量处理` (batch processing) and `总结经验` (experience capture) are not instructions.

The following 19 skills form the core. [Manual multi-model allocation](optional_dispatch.md) is optional and never enabled automatically. These five categories are for reading, not a fixed sequence. DSH still loads `.dsh/skills/<skill>/SKILL.md`. Select the most relevant skills first, not the entire set.

For a new CAES model, extract conditions from the brief, select the domain approach with `caes-cavern`, then build a stage table with `abaqus-plan`. See the [knowledge map](../knowledge/knowledge_map.md) and [review guide](preview_guide.md).

## 01 · Requirements and planning

- [fea-model-intake](../.dsh/skills/fea-model-intake/SKILL.md): extract known conditions and ask only about critical gaps.
- [abaqus-plan](../.dsh/skills/abaqus-plan/SKILL.md): assumptions, stage dependencies and acceptance criteria.

## 02 · General finite element analysis

- [abaqus-cae-scripting](../.dsh/skills/abaqus-cae-scripting/SKILL.md): CAE scripting.
- [abaqus-inp-direct](../.dsh/skills/abaqus-inp-direct/SKILL.md): direct INP generation.
- [abaqus-elements-mesh](../.dsh/skills/abaqus-elements-mesh/SKILL.md): elements and meshing.
- [abaqus-materials-units](../.dsh/skills/abaqus-materials-units/SKILL.md): materials and units.
- [abaqus-contact](../.dsh/skills/abaqus-contact/SKILL.md): contact.
- [abaqus-beams-shells](../.dsh/skills/abaqus-beams-shells/SKILL.md): beams and shells.
- [abaqus-dynamics](../.dsh/skills/abaqus-dynamics/SKILL.md): dynamics.

## 03 · Underground engineering and CAES

- [abaqus-geotech](../.dsh/skills/abaqus-geotech/SKILL.md): geotechnical analysis.
- [underground-excavation](../.dsh/skills/underground-excavation/SKILL.md): excavation and support.
- [underground-case-library](../.dsh/skills/underground-case-library/SKILL.md): consult the [optional historical library](model_library.md) within authorization. Check transferability. Use methods and examples if unavailable.
- [caes-cavern](../.dsh/skills/caes-cavern/SKILL.md): domain entry for construction, interfaces, loading and heat transfer.
- [thermal-field-transfer](../.dsh/skills/thermal-field-transfer/SKILL.md): temperature field transfer.

## 04 · Simulation and verification

- [abaqus-batch](../.dsh/skills/abaqus-batch/SKILL.md): write a parametric generator and organize a batch only after explicit `批量处理` and baseline verification.
- [abaqus-debug](../.dsh/skills/abaqus-debug/SKILL.md): diagnosis.
- [abaqus-postprocess](../.dsh/skills/abaqus-postprocess/SKILL.md): extract results and check instances, locations, time windows and variable definitions.
- [underground-validation](../.dsh/skills/underground-validation/SKILL.md): engineering validation.

## 05 · Reusing experience

- [abaqus-experience](../.dsh/skills/abaqus-experience/SKILL.md): user-initiated review and item-by-item approval.
