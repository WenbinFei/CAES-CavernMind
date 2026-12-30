---
name: abaqus-plan
description: Plan a finite element model from collected conditions, define stages, data dependencies and acceptance criteria, and replan when key assumptions change.
---

# Modeling and stage plan

Combine the existing conditions summary and specialist advice into one plan. Generate no input during discussion only. Reopen clarification only for new gaps affecting the current decision. Keep simple plans short. For complex work get the engineer's confirmation before modeling. Do not request repeated confirmation of an unchanged plan. Plan confirmation never substitutes for approval of each INP.

## One-page plan

1. **Targets and references.** List quantities, locations, variants and agreed criteria. Provide inputs, equations and assumptions for independent estimates where possible. Identify absent references or tolerances without inventing a pass threshold. Follow A9 for physical validation.
2. **Idealization.** Specify dimension, symmetry, geometry simplifications, constitutive laws and units, part relationships, initial state, boundaries and load histories. Identify historical parameters that cannot be copied.
3. **Modeling route.** Justify CAE or direct INP. Specify elements, mesh, local refinement, named sets, critical interfaces and convergence checks.
4. **Stages.** Distinguish steps within a job, separate jobs and parameter variants. Use the table below, even if one row suffices. Do not copy stages just because a case has them.
5. **Verification and delivery.** Specify output requests, resources, checks, filenames and engineering decisions for each stage. Separate assumptions from confirmed facts.

For explicit declarations or agreed mandatory checks, register `verification_plan.json` in the common task directory under [verification rules](../../../docs/verification.md). Do not copy case declarations. Design and write stage-specific checks. Confirm variables, locations, times, units, denominators and criteria first. Distinguish diagnostics from blocking checks. Do not add sign-off when physical validation is explicitly waived. When required, list independent evidence for the engineer's final determination.

| Stage / job | Physical objective and steps | Each source | Needed before generation | Outputs and acceptance |
|---|---|---|---|---|
| Stage | Goal, step type, increments and nonlinearity | Job, file, instance, step/frame | Name only, load, coordinates, state or temperature | Outputs, units and checks |

## When to replan

- Suspend dependent stages for missing results, mismatched interfaces, invalid assumptions or unexplained deviations. Preserve records. Explain the cause, proposed change and downstream reruns.
- Recheck the INP after script fixes. Reconfirm changes in physical assumptions, route or key parameters. Do not change study conditions solely to achieve convergence.
- Keep plan confirmation separate from solve approval. Check the current INP and submit via [preview](../../../docs/preview_guide.md). See [dependencies](../../../knowledge/methods/multi_stage_dependencies.md) for interstage transfer.
