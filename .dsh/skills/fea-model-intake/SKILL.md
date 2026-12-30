---
name: fea-model-intake
description: For a new finite element model, extract conditions from the brief and conversation, identify critical gaps by analysis type and summarize requirements. Do not model or solve.
---

# Collect modeling requirements

Use the [requirements form](../../../templates/modeling_requirements.md) to locate known fields. List additional constraints with sources. For local edits revisit affected conditions only. If asked for a form alone, supply the relevant sections without execution.

Extract A9 at project inception. The engineer can waive physical validation once for the entire project. Record the original wording and source. Do not repeat by variant. Leave undeclared requirements pending, never automatically waived. Pass the scope to planning. This declaration cannot waive human approval before solving.

1. Extract conditions from the conversation, user-completed task copy and authorized material. Retain field IDs, original units and sources. Refer conflicts to the user; do not substitute historical parameters.
2. Check basic and relevant specialist sections. Distinguish supplied, delegated to agent, proposed default, pending and not applicable. Never silently default ambiguous parameters, boundaries, construction sequences or coupling.
3. List only gaps affecting this analysis. Ask together by ID and explain which decision each affects. Update the summary when answers arrive. Do not repeat known questions or reproduce the full form each turn.
4. Once adequate, pass on objectives, confirmed parameters, units, choices, unresolved limitations and deliverables. For CAES use `caes-cavern` to select the approach before `abaqus-plan`. Do not repeat intake. This skill does not run commands or generate models.

**Summary:** `ID | condition and value (unit) | source or rationale | status`. If persistence is requested, use a task-local copy, never the common template.
