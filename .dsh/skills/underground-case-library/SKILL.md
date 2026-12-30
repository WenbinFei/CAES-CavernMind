---
name: underground-case-library
description: Consult authorized local CAES profiles when past modeling evidence is needed. Separate transferable methods, current conditions and evidence gaps. New projects do not require a library.
---

# Retrieve and assess historical models

1. **Determine whether originals are necessary.** Start new tasks from the [knowledge map](../../../knowledge/knowledge_map.md), skills and cases. If specified geometry, mesh, material tables or states must be reused, identify source, version and required evidence first.
2. **Limit scope.** Check environment and permission. Follow the [library guide](../../../docs/model_library.md) with `abq library <keyword> --group <group-directory>`. Repeat groups as needed. Use `--all` only with whole-library permission. Do not search without authorization or expand via other directories, master tables or external services. Profile-only permission excludes opening source models. `abq cases` and `abq learn search` do not search profiles.
3. **Act on actual findings.** Report absent, unmatched or incomplete groups. If only methods are needed, use methods, simplified benchmarks and independent estimates without asking for an entire library. If specific originals are essential, pause the relevant steps and ask the engineer. Do not present a historical identifier, another group or a case as a consulted original.
4. **Trace evidence.** Select the one or two most relevant authorized matches. Read `reliability_note`, `transferable`, `do_not_copy` and `open_questions`. Consult jobs under `source_dir` only with separate permission for source files. Verify actual references, units, step order, completion and warnings. Distinguish declared transfer from achieved transfer. Without originals attribute claims to the profile or method note, not verification.
5. **Return to planning.** Report `source and evidence level | proposed method | differences | exclusions | decisions needed`. Use [B benchmarks](../../../cases/README.md) for simplified checks where useful. Past approvals, old results and reliability labels never substitute for current approval or engineering judgment.

## When evidence and labels differ

`profile_mode: summary_only` offers questions, not source files, parameters, meshes or states for reuse. Check every declared file for `with_sources` or omitted mode. Never downgrade incomplete groups to summaries yourself. Neither release status nor experience `trust` constitutes engineering validation. Follow [evidence limits](../../../knowledge/methods/validation_and_warnings.md) and state established facts and gaps by job.
