# Verification and engineering decisions

`completed` answers whether the solve finished. `PASS` answers whether the checks actually performed passed. **Only the engineer can decide physical validation for a specified use and result version.** Neither of the first two determines the third.

## 1. Establish scope at project inception

Read [A9](../templates/modeling_requirements.md) or the existing brief. Record the engineer's original requirement and agreed mandatory checks in `work/<task>/verification_plan.json`. Use one plan for the baseline, all variants and all stages. Never override it in a variant subdirectory. Do not put example settings in a shared workspace.

| `physical_validation` | Meaning | Delivery wording |
|---|---|---|
| `required` | The engineer requires validation. | Provide evidence and limitations. Write “pending engineering decision” until an opinion exists. Then quote it exactly, citing scope and sign-off. |
| `not_required` | The engineer explicitly waived validation at inception. | State that this project does not require physical validation and cite the declaration. Do not ask for each job or claim a pass. |
| `undecided` or file absent | No clear requirement. | Report “undeclared”. Numerical checks may proceed. Do not infer a waiver. Consult the engineer before providing physical conclusions. |

The first two require a nonempty `engineer_statement` citing a real brief or confirmation. Software checks format, not identity. **Never infer a waiver from silence or provide the engineer's conclusion.** The declaration does not change input approval, mandatory checks, solving or exception handling. Keep the written opinion in the task copy. There is no agent-controlled physical pass switch. Independent evidence for an experience record does not validate this project.

Example structure only. Replace the declaration and criteria with actual project information:

```json
{
  "physical_validation": "not_required",
  "engineer_statement": "Example A9: the engineer explicitly waives physical validation for this project",
  "checks": {
    "operation*": {"state_transfer": "Every node in the target set has exactly one match"}
  }
}
```

`checks` is optional. The agent designs task checks, confirms consequential criteria with the engineer and registers them before solving. Keys match **actual job names**, case-sensitively, with `*` as wildcard. Combine matching rules; criteria of the same name cannot conflict. Check coverage of baseline, batch and retry names. Retry matching also considers the name without `__r` followed by digits. Registration rejects retries if truncation loses checks. With no matching rule and no prior specialist report, only general checks run. This does not establish specialist coverage.

## 2. Inspect solve status and general checks first

`abq run` normally verifies after successful completion. If using `--no-post`, separately run `abq verify <job>`. Verification compares solve ID in `.runinfo.json`, input and database fingerprints, diagnostic files, exit status and project declaration. It inspects ODB steps, frames, read errors and available numerical summaries. Record only identifiable versions. `history.ratios` divides the final numerator by maximum absolute `ALLIE` over the history read, not the maximum framewise ratio. Extract histories separately for cycles, peaks and locations. See [scope](commands.md).

Repeat `--result values.json` as needed. Paths are relative to the job directory. Use nonempty JSON objects with finite numeric leaves and no empty nested arrays or objects. Review nonzero counts beginning with `unresolved`. Format, timestamps and fingerprints do not establish extraction from this ODB. Do not submit textual check reports as numeric files.

Supported message blocks are extracted from `.sta`, `.dat`, `.msg`, `.log` and `.abqlog` and counted by source and parsed text. Warnings carry `source`, `text`, `count`, `category` and `check_id`. Classification guides diagnosis only. Blocks contain at most eight lines; consult original logs. A few recognized notices remain warnings. Other warnings require review, including unknown types.

## 3. Supply task-specific evidence

The agent writes, checks and separately runs a task-specific extraction script. Record model, instance, set, step/frame, position, variable, units, reference and deviation. The verifier **reads the report but does not run the script named in it**. Create `<job>.checks.json` in the job directory. Compute all three SHA-256 values programmatically from the actual files in lowercase hexadecimal:

```json
{
  "job": "operation__K1",
  "inp_sha256": "<SHA-256 of current main INP>",
  "odb_sha256": "<SHA-256 of current ODB>",
  "script": "check_transfer.py",
  "script_sha256": "<SHA-256 of actual check script>",
  "items": [
    {
      "name": "state_transfer",
      "criterion": "Every node in the target set has exactly one match",
      "status": "PASS",
      "evidence": "Example: WALL has 120 nodes; 120 unique matches, 0 duplicates, 0 missing. See mapping.csv for individual nodes."
    }
  ]
}
```

- `script` is relative to and inside the job directory. Use unique item names, `PASS`, `REVIEW` or `FAIL` and mandatory `evidence`. A required `criterion` must match the plan verbatim. Mapping coverage alone does not establish state values or transfer time; check these separately.
- For each warning inspect affected region, increment, variable and consequence. If the original criterion explains it, use its `warning:…` identifier as `name` in `items`. Give evidence and scope. Passing the item retains the warning. For important unexplained anomalies, insufficient evidence or proposed changed criteria, set `REVIEW`, stop dependent stages and consult the engineer. Never issue blanket dismissals.
- Before changing a criterion document the reason, original, scope and proposed version. Obtain confirmation and create a new version. Do not remove failures, rewrite logs or lower standards to pass. Fingerprints detect changes; they cannot establish algorithm correctness, execution or truthful explanations.

## 4. Verify, recheck or rerun

| Numerical and task verdict | `verify` exit | Action |
|---|---:|---|
| `PASS` / `PASS(有警告)` (with warnings) | 0 | Numerical workflow may proceed. Still inspect warnings, approvals, sources and applicability. |
| `REVIEW` | 2 | Check original records or supplement evidence. No baseline qualification or progression until resolved. Argument or configuration errors may also return 2; read the output. |
| `FAIL` | 1 | Locate the failed check. Verification failure does not imply solver failure or trigger a rerun. |

`FAIL` takes precedence over `REVIEW`, which takes precedence over warnings. Results are saved in `<job>.verify.json`, with versions under `.verify-history/<job>/`. Reverification retains registered numeric files, check names and criteria. Old passes without binding to the current solve cannot establish a new baseline. This does not imply historical failure.

**If only specialist evidence is missing after completion**, preserve solve files and finish the report. Run `abq verify operation__K1` in the job directory. For a batch follow with `abq-batch.cmd recheck study --tag K1 --stage operation` (example batch, variant and stage key). `recheck` associates an existing receipt for the same solve only. It does not solve, change approval or advance a stage. Inspect `status` and `report`, then resume the original workflow. Consider `retry` only for confirmed solve failure. Register the baseline again after separately updating its verification.

Batch summaries distinguish solver status, original `run_verdict`, linked `verdict`, `verification_issue`, `dependency_issue` and project `verification_policy`. Neither `status` nor the page rereads entire ODBs and logs on each refresh. Baseline registration, baseline checks during planning, batch preflight, advancement, targeted rechecks and reporting inspect relevant files. Large files increase I/O. The software does not automatically check every specialist variable, establish compatible transfer or sign for the engineer.
