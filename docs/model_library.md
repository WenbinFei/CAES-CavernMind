# Optional historical CAES model library

**New projects do not require old models.** The agent can plan from engineering conditions, [methods](../knowledge/knowledge_map.md), skills and [independent cases](../cases/README.md). The library supplies additional evidence when tracing previous practice. It does not automatically train models, rewrite skills, replace task parameters or supply an approved baseline.

## Six summaries in this edition

| Group | Method question only |
|---|---|
| `layered_ground` | How do strata, material assignment and initial stresses correspond? |
| `thermal_cycle` | How should construction state and temperature histories be traced separately? |
| `rough_interface` | Are contours, initial gaps and deformation references consistent? |
| `weak_band` | How should out-of-plane assumptions for a weak band and neighboring regions be checked? |
| `pore_pressure` | How should drainage, pore-pressure degrees of freedom and flow be checked? |
| `lining_specimen` | At what scale is a local assembly representative? |

No original job names, paths, parameter tables, meshes, logs, results, original files or derived tables are included. The six summaries are for local review only, pending confirmation of provenance, attribution and disclosure scope. Example: “Read only the `thermal_cycle` summary locally. Identify the two data sources to check before operation. Do not model yet.” If absent or unauthorized, consult methods instead.

## Requests in DSH

| Task | Example | Expected response |
|---|---|---|
| Start from scratch | “No previous model. Discuss how a 3D lining void, construction state and operating temperature field connect. No modeling yet.” | Do not search the library. Check the brief. Separate state and temperature sources, gaps and checks. |
| Consult one group | “Read only the local `my_cavern` profile. Can its excavation sequence transfer? Do not open original files.” | Read only that profile and check existence of listed files. Distinguish claims from unverified items. Do not expand to other groups, master tables or external services. |
| Reuse required | “Use the specified model's actual mesh and end-of-construction state.” | Pause if originals, job state, mapping evidence or permission are missing. Ask the engineer. Never invent a mesh, stress or temperature from a summary or analogy. |

Search only available authorized groups. An absent, empty, partial or unmatched library does not block work **independent of that group**. The engineer still confirms assumptions and approves the current INP. Follow the [project declaration](verification.md) for validation.

## Profile modes

- `profile_mode: summary_only`: common fields only. Omit `source_dir`, `source_file`, `source_files`, `derived_inp` and the `source_model/` directory. Queries indicate that no originals are included.
- `profile_mode: with_sources` or omitted mode: complete group. Provide file fields and verify declared paths and nonempty files. Missing files cause the group to be skipped, never silently downgraded. Neither mode grants publication rights.

## Connect your own complete model group

1. Confirm what can be handled here. External model services, local consultation, publication and redistribution require distinct permissions. With engineer consent place authorized copies in a fresh group without changing originals. One group represents one engineering model with potentially multiple jobs. No links, cross-group paths or absolute paths.
2. Copy the [profile example](../templates/model_profile.example.json) to `model_profile.json` (UTF-8) in that group. Replace the example with evidence. It illustrates format only and includes no runnable source model. Keep directory names and `id` values unique. Numeric numbering is unnecessary.
3. Review profiles, units and job relationships read-only. Check inputs and limitations. New skills and formal admission require separate review. Directory placement creates neither a validation case nor active experience.

```text
knowledge/caes_model_library/          entire directory optional
└── example_ring/                      example group name
    ├── model_profile.json
    └── source_model/
        └── ring.inp                   supplied by user
```

| Field | Convention |
|---|---|
| `id`, `title`, `units` | Nonempty text. Describe the problem and verify units from originals. If unknown, say so and suspend parameter transfer. Optional `category` aids lookup. |
| `source_dir` | `knowledge/caes_model_library/<group>/source_model`, project-relative, forward slashes. |
| `source_file` or `source_files` | Choose a filename or a nonempty array such as `["construction.inp", "heat.inp", "operation.inp"]`. Direct files in this group's `source_model/` only. State what each job reads. Order does not imply dependency. |
| `derived_inp` | Optional project-relative path to an export in this group's `source_model/`. A CAE export is not an independent model. Review disclosure rights separately. |
| `reliability_note`, `release_status` | Nonempty text. Document evidence and uncertainty by job. Use `pending_author_review` until disclosure review finishes. Optional `reliability` and file existence confer neither permission nor acceptance. |
| `transferable`, `do_not_copy`, `open_questions` | Text arrays for reusable practices, conditions not to copy and open issues. Use `[]` if none known. Do not presume verification. State questions directly without relying on missing master tables. |

Optional `geometry`, `mesh`, `materials` and `steps` may add context. [Distinguish evidence](knowledge.md) from profile claims, input facts, solver completion and physical support. Use `summary_only` for summaries, not a complete retrievable group.

## Read-only retrieval

Usually the engineer need only state authorized scope. Run from the root in PowerShell and substitute actual group names. The example keywords `内压`, `温度` and `传热` mean internal pressure, temperature and heat transfer.

```powershell
.\abq.cmd library                         # usage only, no profile reads
.\abq.cmd library 内压 --group example_ring
# Repeat --group as needed. Only with full library authorization:
# .\abq.cmd library 温度 传热 --all
```

The [retriever](../tools/abq/abq_library.py) reads group profiles and checks declared paths, existence and nonempty files without reading source contents or executing scripts. No keyword lists all usable groups within scope. Multiple keywords match any ID, title, category or transferable practice. Output is limited to ID, title, release status, mode and profile location. Unusable groups are reported separately without substitution. **Read match counts and skipped-group reasons.** Normal exit guarantees neither matches, correct files nor sufficient reproduction conditions.

Scope flags limit the query, not identity or file access. Never query without permission or expand to `--all` after a failed single-group search. `abq cases` searches cases and `abq learn search` active experience, not profiles.

## Author materials and disclosure

[Knowledge construction](knowledge_construction.md) and delivered content are separate. If present and authorized, whole-library `README.md` and `evidence_gaps.md` may supplement job and issue checks. Partial libraries need neither and should not include unauthorized group descriptions. Leave unexplained legacy issue numbers unverified.

Removing a model directory does not clear publication. Review methods, skill examples, derivatives and snapshots separately using the [release checklist](limitations.md). `.gitignore` does not filter manually created archives.
