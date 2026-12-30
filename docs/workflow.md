# From engineering requirements to auditable results

Start with the [conversation exercise](quickstart.md). The user specifies the goal and stopping point. The agent organizes scripts and tools. The engineer confirms assumptions and authorizes work. No case defines a universal sequence. Copy only necessary inputs; never use `reference_results/` as upstream data. For an end-to-end parameter study see [B02 wall thickness](../cases/benchmarks/b02_lame_lined_cavern/parametric/README.md).

## 1. Establish a baseline

Record [A9](../templates/modeling_requirements.md) once per project. The agent lists required task-specific checks and applicable jobs in the [verification plan](verification.md). Record physical validation requirements separately from numerical checks. Do not repeat a project-wide waiver at each stage. Only the engineer decides when validation is required; absence of a declaration is neither a pass nor a waiver.

| Step | Agent and tools | Evidence for the engineer |
|---|---|---|
| Gather inputs | Extract facts from the brief. Use the [requirements form](../templates/modeling_requirements.md) to ask only about consequential gaps. | Target quantities, locations, units, parameter sources, load cases and assumptions. |
| Estimate and plan | Select domain skills. Look up cases only for relevant analogies. Identify independent references, limits and orders of magnitude, or flag gaps. | Reasons for idealization, mesh, materials and analysis route; outstanding decisions. |
| Build | Separate job scripts and dependencies under `work/<task>/`. Use `abq script` for CAE or `abq check` for directly generated inputs. | Current INP, named sets, interfaces, steps, output requests and upstream sources. |
| Inspect and review | Investigate issues, perform a data check if needed and authorized, and submit to [local preview](preview_guide.md). | Approve the current input only. Resubmit after rejection or edits. |
| Solve and diagnose | `abq run` checks approval, invokes Abaqus and diagnoses. Preserve reproduction conditions and logs on failure; revisit the relevant step. | Cause, proposed correction, affected jobs and additional human guidance. |
| Verify | Extract with `abq odb` or a task script. Check jobs and result files with `abq verify`. | Units, instance, set, step/frame, physical location, variable, extraction method, balance, energy, references and convergence. |
| Deliver | List production models and results, checked scope and open issues. | Separate solve completion, numerical verification and independent engineering validation. Review experience only upon request. |

**Respect the stopping point.** Discussion only: conditions and plan. Input only: scripts, INP and dependencies. Static checks only: add `abq check` output. Do not automatically proceed to data checks, approval, solving or parameter studies. Confirm environment, authorization and the current deck separately under the [global rules](../AGENTS.md).

## 2. Establish dependencies

Work backward from the response of interest. A **step** advances a job. A **stage** may be a separate job. A **variant** is one parameter combination. Neither INP counts nor file ordering prove completion or physical dependency.

- If a single model references only filenames, drafts that do not require numerical values may be prepared without interfering with review. Verify versions and findings before production runs. Explicit same-variant batch sources require `wave` even if read only at solve time.
- If generation reads numerical data, wait for upstream completion and verification. For example, a previous deformation may determine the next layer's reference coordinates.
- When operation imports construction state and temperature from different jobs, check each source independently. [B05](../cases/benchmarks/b05_caes_lined_cavern/README.md) demonstrates steady temperature transfer and an independent pressure comparison, not construction-state import or interface fitting.

Record each dependency as `variant / target job / source job and file / instance and region / step and frame / variable and units / mapping or conversion / check`. Revisit affected downstream data and approvals after input, timeline or mesh changes. See [dependencies](../knowledge/methods/multi_stage_dependencies.md).

## 3. Extend a baseline into a study

Proceed only on the explicit instruction `批量处理` (batch processing) after a successful, verified baseline.

1. The engineer specifies parameters, ranges and invariants. The agent writes a generator reading `ABQ_PARAMS` and producing independent inputs. Substitute baseline values back into it. Compare key definitions, upstream references and target responses. Inspect input differences for a nonbaseline set. Trial solves need separate permission and approval.
2. Use `baseline` to qualify the baseline and `plan` to organize scripts, jobs, tables and variants. The generator translates parameters into model changes. For multiple sources declare generation-time and solve-time reads in recipe `sources` and verify that common data can be shared. The scheduler does not infer geometry.
3. In `pre`, `build --all`, review the full chain and execute by variant. In `wave`, `build` only the current stage without `--all`. Complete `approve` and `run`. After the entire wave passes verification, use `next` unless at the final stage, then repeat. Declare `needs_upstream: true` when upstream results are required.
4. On interruption inspect `status`. `run` resumes only unattempted jobs. Resolve conflicts or ambiguous outcomes manually. Only for confirmed solve failure use `retry` to register a new job, rebuild and obtain new approval before running. For a completed solve with insufficient evidence, supplement the report, `verify` again and `recheck` instead of resubmitting.
5. Use `report` to check completion, correspondence to current inputs, gaps and retries for every variant. A failed case is not a zero response. See the [batch skill](../.dsh/skills/abaqus-batch/SKILL.md).

## 4. Distinguish three feedback paths

- **Input or solver failure:** retain the error and rationale for correction. Recheck before resubmission. Record extra engineering guidance if needed.
- **Solve completed but engineering checks failed:** revisit assumptions, modeling or dependencies. Do not lower acceptance criteria to remove anomalies.
- **Reusable experience:** keep corrections local. Only after an explicit `总结经验` request extract candidates and review each individually. Check applicability before reuse. Exclude later experience from other models' initial environments in comparative experiments.
