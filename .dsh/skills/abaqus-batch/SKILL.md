---
name: abaqus-batch
description: Only after explicit 批量处理 and baseline verification, write parametric generators, organize variants and stages, obtain approval, run and report. Distinguish full-chain generation from result-dependent waves.
---

# Parametric modeling and batch simulation

Without an explicit `批量处理` (batch processing) request use the single-model workflow. Do not initiate batches. Confirm objectives and invariants: which dimensions, materials and boundaries may change, and which assumptions, monitoring points and outputs must remain comparable. Work only in task copies.

With permission and a qualified model the agent adapts scripts, prepares parameter tables and states invariants. Do not require the user to write a recipe first. See [B02 thickness](../../../cases/benchmarks/b02_lame_lined_cavern/parametric/README.md). Examples are not instructions. Historical results and static checks cannot qualify a baseline.

## 1. Qualify a baseline

Register the full chain in solution order with `abq-batch.cmd baseline <job...>`. Each job must be complete with valid human approval for its current INP, an ODB and current valid `PASS` or `PASS(有警告)` receipt. Explain warnings individually. Confirm input/result correspondence. `plan` rechecks baseline inputs, outputs and receipts. Recipe and batch directories use the same project declaration. Recheck and register again after a receipt changes. Software checks are not independent validation.

## 2. Adapt the generator

Write or adapt the verified modeling logic. Read JSON from environment variable `ABQ_PARAMS` and generate the specified `JOB` INP. Do not hard-code baseline job names, directories or parameters. This snippet illustrates field access only:

```python
import json, os
params = json.loads(os.environ['ABQ_PARAMS'])
job = params['JOB']
lining_t = float(params['LINING_T'])
```

- Parameter columns are peers of management fields `JOB`, `ABQ_TAG`, `ABQ_STAGE`, `ABQ_BATCH`, `ABQ_MODE`, `ABQ_BASE_DIR` and `ABQ_VARIANT_DIR`. Do not shadow them. Locate inputs relative to `ABQ_BASE_DIR` and write in the variant directory.
- `ABQ_UPSTREAM_JOB`, `ABQ_UPSTREAM_INP` and `ABQ_UPSTREAM_ODB` describe the **nearest preceding stage**. The first stage has empty upstream paths. A fallback name is not a result. Passing a path does not read values.
- Identify multiple deformation sources, construction state and temperature separately. Scripts read, map and check. Never substitute the nearest job for all sources. Review [limits](../../../docs/limitations.md). Stop when required inputs are missing.
- Reproduce baseline parameters, then test a changed variant. Check materials, geometry, contact, loads, output regions and references. Merely mentioning `ABQ_PARAMS` does not prove parameters take effect.

## 3. Plan

Place `batch_recipe.json` and scripts in the task directory. Example: two verified baseline jobs and two adapted scripts. Stage two needs actual stage-one results at generation.

```json
{
  "name": "lining_study",
  "mode": "wave",
  "jobs": 1,
  "cpus": 1,
  "on_fail": "continue",
  "stages": [
    {"key": "construction", "script": "gen_construction.py", "interpreter": "py", "baseline_job": "construction"},
    {"key": "installation", "script": "gen_installation.py", "interpreter": "py", "baseline_job": "installation", "needs_upstream": true}
  ]
}
```

Use UTF-8 `params.csv`, parameter names as headers and optional `tag`. Match generator units. Illustrative format:

```csv
tag,LINING_T
v01,0.30
v02,0.35
```

- `interpreter`: `py` selects system Python, `cae` a CAE script. Avoid reliance on the source script's `__file__`. Use unique stage jobs. Default template: `{baseline_job}__{tag}`.
- Run `abq-batch.cmd plan --recipe batch_recipe.json --params params.csv` or use `--grid 'K=0.8,0.9,1.0'`. Check variant count, stage names and scripts. Use the batch ID returned. Use `parameter-value` directories, avoiding `=` in paths.

## 4. Execute by dependency

| Downstream need | Mode | Approval and execution |
|---|---|---|
| Names at generation; upstream files only at solve time, without explicit same-variant sources | `pre` | `build <batch> --all`, review the chain, then run jobs sequentially within each variant |
| Actual values at generation | `wave`, with `needs_upstream: true` on affected stages | `build <batch>` → `approve <batch>` → `run <batch>`. Only after the whole wave completes and passes, use `next <batch>` if more stages remain, then repeat. |

Use root `abq-batch.cmd` for all subcommands. Check `status` first. In `wave` only the current stage is built, approved and run. `build` and `run` accept `--stage` as a check on the current name or one-based ordinal. Stop on mismatch. Never skip. `--all` is for `pre` builds only. Use unique names, not all-digit names in `wave`.

Check each `*Instance, library=` and `*Temperature, file=` against the correct earlier job in the same variant. Do not substitute baseline or other variants. Verify restarts separately.

### 4.1 Optional multiple sources by use

Order does not determine provenance. Confirm sharing conditions, variant-specific data, rationale and limits with the engineer. Prefer explicit sources in a **new batch** for upstream reads or multiple imports. Adapt baseline names, file sets and mapping rules. Interface example:

```json
{
  "name": "coupled_study",
  "mode": "wave",
  "shared_sources": {
    "wall": {"files": ["inputs/wall.csv"], "basis": "Wall node mappings, boundaries and release plans checked for equivalence across variants"}
  },
  "stages": [
    {"key": "construction", "script": "build.py", "baseline_job": "base_build",
     "sources": {"wall_load": {"shared": "wall", "use": ["generate"]}}},
    {"key": "heat", "script": "heat.py", "baseline_job": "base_heat",
     "sources": {"deformation": {"stage": "construction", "files": [".odb"], "use": ["generate"]}}},
    {"key": "operation", "script": "operate.py", "baseline_job": "base_op",
     "sources": {
       "mechanical_state": {"stage": "construction", "files": [".odb", ".res"], "use": ["library"]},
       "temperature": {"stage": "heat", "files": [".odb"], "use": ["file"]}
     }}
  ]
}
```

- Keys of `sources` are agreed role names. `stage` points to a verified earlier stage in this variant, even a nonadjacent one. Only `wave` supports this; the tool sets `needs_upstream`. `files` lists suffixes after actual job names, including checkpoints such as `.wall.json`. List every required state file, mapping input and numerical source. Produce and check checkpoints independently before downstream `build`. Never let a downstream generator rewrite upstream files.
- `shared` refers only to registered generation data. `shared_sources` lists `files` relative to the recipe directory and inside the workspace. Document engineer-confirmed compatibility in `basis`. `plan` binds fingerprints. These sources work in `pre` too. Do not label one variant's construction state or temperature field shared to evade checks.
- `use` is a nonempty list. `generate` denotes a generation read. `library` requires a matching `library=` on `*Instance` or `*Import` in the main deck. `file` requires `file=` on `*Temperature`. A source may serve both generation and import. All scanned references for a declared stage must match declarations; repeated references are allowed. Stages omitting `sources` follow legacy rules **without explicit source verification**.

Read from `ABQ_PARAMS` rather than assembling names. For example in the operation generator:

```python
sources = params['ABQ_SOURCES']
state_job = sources['mechanical_state']['job']  # write  library=
heat_job = sources['temperature']['job']        # write  file=
heat_paths = list(sources['temperature']['files'])  # absolute paths; mapped values are SHA-256 digests
```

`ABQ_SOURCES` is inside `ABQ_PARAMS`, not a separate environment variable. `ABQ_UPSTREAM_*` represents only the nearest predecessor. Never override retry versions from an initial plan. Test old scripts in copies. Check frames, instances, positions, units and mapping per [dependencies](../../../knowledge/methods/multi_stage_dependencies.md). A9 governs scope. Only the engineer decides physical validation.

### 4.2 Source changes

`status` and `report` identify affected recorded builds. In `report.json`, `sources` contains build-time sources, `dependency_issue` current concerns, and `passed` the solver and linked verification conditions. Also inspect `verification_issue` and dependency issues. **A historical PASS does not justify reuse today.**

1. Investigate any missing or rewritten file. For revised shared data create a new batch and directory. Preserve completed jobs.
2. After checking changed same-variant sources, only unattempted jobs can use `build <batch> --tag <variant> --force` and fresh review. Rewrite the INP even if identical. Rebuilding the final stage cannot substitute for reviewing an invalidated upstream build.
3. Preserve incompatible completed results. The engineer determines the extent of a new batch. No automatic rerun or stage rollback. Reserve `retry` for confirmed failures.

## 5. Approval, resources and exceptions

Run `approve` in a separate terminal or persistent task to await the engineer. See [approval](../../../docs/preview_guide.md). `abq run` checks current approval, not the decision itself. `--fake` is for testing only.

- Concurrency requires explicit permission. Default one chain. [Workspace ceilings](../../../config/README.md) default to eight concurrent chains per batch and four cores per job. The agent cannot change authorization. Check CLI, review page and plan. Wait for sufficient memory. Mesh, time-step and parameter studies share this entry point, not baseline approval.
- `--on-fail continue` permits other variants. `--on-fail stop` stops dispatch after a new run failure. `abort <batch>` requests no new dispatches; active jobs continue. Inspect `status` and `report` before resuming or retrying.

`jobs` limits concurrent chains, not cores. `cpus` requests cores per job. `precision` is `default` (unspecified, not single), `single` or `double`. It affects solver options, not ODB precision.

Recipe fragment: one core for heat transfer and four cores with double precision for explicit operation. Set actual scripts, baseline and dependencies for the task.

```json
[
  {"key": "heat", "script": "gen_heat.py", "baseline_job": "heat", "cpus": 1, "precision": "default"},
  {"key": "operation", "script": "gen_operation.py", "baseline_job": "operation", "cpus": 4, "precision": "double", "needs_upstream": true}
]
```

- Cores: current `run --cpus` → review stage → review global → plan stage → plan global → 1. Small models may drop to one. An explicit one is never raised automatically.
- Precision: current `run --precision` → review stage → plan stage → plan global → `default`. Temporary `--single` and `--double` affect every pending stage. Configure mixed chains by stage. Never use explicit options on static or thermal stages. If explicit dynamics cannot be identified in the main deck the tool stops for review.
- Concurrency: current `run --jobs` → review page → plan → 1. Check user authorization and resources. Do not add parallel dispatch scripts. Temporary overrides neither change the page nor waive input review.
- `status` distinguishes next defaults and last dispatch. In `report.json`, `rows[].resource_request` shows requests and sources. `rows[].execution` is from a matching job and input fingerprint, including `solver_args` and core reduction reason. `last_run.peak_wrappers` counts peak concurrent wrappers for this queue's latest run, not CPU utilization. Never infer actual arguments from simulations or unmatched receipts.

## 6. Resume versus retry

**Resume:** use `run <batch>` or `run <batch> --tag K1`. Dispatch only preflight-qualified, unattempted inputs. `pre` can resume after a passed prefix. `wave` cannot skip the current stage. Unresolved selected jobs preclude success even if none are dispatchable. Never manually relabel failures `skipped`.

| State or evidence | Action |
|---|---|
| `completed` with `PASS` or `PASS(有警告)` | Never resubmit. Inspect warnings and actual transfers. For `REVIEW`, `FAIL` or missing checks preserve completion without automatic advancement. |
| `dispatch_blocked`, `unconfirmed`, `running`, legacy `skipped` or uncertain `failed` | Verify process, locks, logs, original fingerprint and external receipts. A vanished lock does not establish completion. No automatic lock removal, adoption of outside results, ledger edits or same-name submission. If a new solve is essential despite uncertain outcome, have the engineer confirm termination, then use a separate directory, new batch, new names and fresh review. |
| `build_failed`, rejected unattempted deck or changed fingerprint | Fix the generator, rebuild by variant, check and resubmit. `--force` cannot overwrite attempted jobs. |
| Confirmed `failed` | Identify the cause first and follow the retry procedure. A nonzero wrapper exit alone is insufficient. |

**Retry example:** batch `study`, variant `K1`. Invoke project launchers from the task directory. Confirm each step separately:

```text
abq-batch retry study --tag K1 --reason "Contact definition error identified; rerun after correcting the generator"
abq-batch build study --tag K1
abq-batch approve study
abq-batch run study --tag K1
abq-batch report study
```

`retry` registers only. It preserves parameters and the original plan and does not edit scripts. Names gain `__r2`, `__r3`, etc. `JOB`, `ABQ_REVISION` and upstream references in `ABQ_PARAMS` update. Generate independent files using the supplied `JOB`. Preserve old decks and results. In `pre` rename, rebuild and review unrun descendants in the same chain. In `wave` require every job in this stage to pass before `next`. Changed physical parameters require a different variant.

For missing verification evidence alone do not `retry`. Complete `<job>.checks.json` under [verification](../../../docs/verification.md), run `abq verify <job>`, then `abq-batch.cmd recheck <batch> --tag <full-tag> --stage <stage-key>` to associate the same solve. Inspect `status` and `report` before continuing in the original mode. A9 is project-wide, not per-wave authorization. Software cannot decide physical validation.

Review variant, correction reason, fingerprint and dependencies. Retries do not inherit approvals. Inspect stale `run.lock` manually; batch operations are mutually exclusive. When required and authorized, use `datacheck` in a separate preflight directory with identical input and required dependencies. Confirm fingerprints. Existing `.odb`, `.dat` and log files may belong to previous jobs. They are isolated conservatively, not deleted automatically.

## 7. Output

Run `abq-batch.cmd report <batch>`. `.abq/batch/<batch>/plan.json` is the initial plan. `state.json` stores current `jobs` and prior failures in `history`. `report.json` separates `rows` and `history`; `report.md` is for human reading. Verify baseline, parameters, input, logs, output provenance and units per variant. Completion, software verification, engineering validation and adoption are separate decisions. Reports do not automatically select the best result. Never deliver simulated outputs. Batch records are not included in formal supplementary material by default.
