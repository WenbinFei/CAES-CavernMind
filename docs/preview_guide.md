# Local preview and human approval

Inspect the input intended for submission. A successful preview does not mean the solve completed. Approval to solve does not constitute acceptance of engineering results.

## Single model

1. Follow [setup](installation.md) to check the workspace, human approval and DSH plugin. In a separate terminal launch `tools/preview/start_preview.cmd`. Use the local address printed there. `abq preview` only displays the entry point.
2. Keep one pending review page open. Select the INP and verify page title, task directory and variant. If opened on a particular file, clear `仅本目录` (this directory only) to view others. Close the previous preview before switching.
3. Click tree entries to highlight, Ctrl-click (Cmd on Mac) to multiselect and double-click or use `缩放到选中` (zoom to selection) to locate. Isolate, hide or restore parts. Visibility does not change the input. Toggle symbols to inspect restraint directions, loads and predefined fields.
4. Inspect geometry, units, parts, sets, materials, mesh types and size, interfaces, initial state, boundaries, loading order, steps and outputs. Check missing or unrendered items in the INP. The display does not replace input review.
5. The engineer approves or returns the file. For a return, identify the object, issue and requested change. Recheck and resubmit after edits. Confirm the identical file before `abq run`. Stop preview with Ctrl+C.

## Incomplete checks

Resolve explicit errors first. A checkbox cannot override them. If parsing succeeds but a check is incomplete, ask the agent to list missing checks, affected jobs and alternatives. After reviewing the evidence, the engineer records **what was missed, the basis for supplementary checks and which jobs the conclusion covers** in `总体意见` (overall comments). Return the file if evidence is insufficient. Assess ordinary warnings individually; they are not incomplete checks.

For example, if preview could not compute mesh quality, inspect an independent quality report for the same version and its element coverage. “Acknowledged” alone is insufficient. Software checks the presence of comments and correspondence of input fingerprint and gaps, not adequacy or physical validity. Reload, recheck and resubmit when a previous approval lacks current gaps or the main INP has changed. For batches inspect build records first and regenerate unattempted inputs if needed.

## Preview limits

- `abq check` and preview use the input parser. 2D continua receive area, aspect-ratio and angle checks; 3D continua have basic volume and aspect-ratio checks. See [mesh checks](../tools/preview/MESH_CHECKS.md) for beams, shells and membranes. No alerts does not mean mesh convergence.
- For `*Instance, library=JOB`, preview may reconstruct upstream geometry from adjacent `JOB.inp`. It does not read the physical state inside `.res`. For missing upstream inputs, restarts or partial instance parsing, check the original job, data check and actual results. Correct geometry does not establish stress or temperature transfer.
- Preview cannot establish absence of interference during operation, reliable damage prediction or quasi-static dynamic response. See [postprocessing limits](limitations.md).

## Batch approval

- `abq-batch approve <batch>` starts a local page and waits. Use a persistent task or separate terminal and give the engineer the actual address. Do not assume a detached process survives a tool call.
- Review all eligible variants or select one. Attempted inputs and those isolated after upstream failure are excluded. For retries verify new job name, reason and downstream references. Stale pages cannot approve new versions. Advance only when the entire wave has solved and passed checks. Input errors and invalid references block approval. One supplementary comment applies to the selection. List affected jobs by item or review variants separately if evidence differs. Check explicit dependency roles, uses, source versions, sharing rationale and fingerprints. Use only the batch review page. A source change invalidates dispatch approval even with identical INP text. Explain returns. Single and batch reviews share `.abq/review.json`; comments are in `.abq/review/` and batch records.
- Save concurrency, global cores, per-stage cores and precision here. Clear a core field to remove its override. `沿用计划` restores planned precision. `求解器默认` leaves precision unspecified. Saving settings does not approve a model. Refresh stale pages and check again before submission.
- Inspect `status` first. The page shows [engineer limits](../config/README.md) for cores and concurrency. Saved settings cannot raise them. Adjust older excessive requests. Small meshes may use fewer cores than shown.
- Approval binds the current INP SHA-256. Rebuild and review changed inputs. Reassess downstream rebuilds and reruns after upstream changes even if the downstream text is unchanged. `run` returns 3 without valid approval. `approve` returns 4 on rejection.
