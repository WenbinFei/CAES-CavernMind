# B02 parameter study: how does wall thickness affect inner displacement at constant pressure?

This teaching example extends the single-layer linear elastic B02 ring. It is not another benchmark or the study's production generator. Start with the [single-model exercise](../../../../docs/quickstart.md). **The exercise INP alone cannot qualify a batch.**

## Ask the agent

Only after a real solve, valid input approval, current passing verification and explanation of warnings, request:

> `批量处理` (batch processing): start from the verified fine B02 model. Keep inner radius 2 m and pressure 4 MPa. Use radial thicknesses 0.20, 0.25 and 0.30 m. Prepare generation and extraction scripts, reproduce the baseline with the first set and explain changes and invariants for the other two. Give me three decks and a review list first. Do not submit solves.

Check correspondence of the original model and script before reuse or adaptation. Preserve material, out-of-plane thickness, symmetry, free outer wall, static `LOAD`, CPE4 and 64×10 divisions. **Constant layer count means radial element size changes.** This does not establish convergence at every thickness.

| Tag | `LINING_T` (m) | Outer radius (m) | Initial job |
|---|---:|---:|---|
| P01 | 0.20 | 2.20 | `b02_lame_ring__P01` |
| P02 | 0.25 | 2.25 | `b02_lame_ring__P02` |
| P03 | 0.30 | 2.30 | `b02_lame_ring__P03` |

P01 input content should match the fine baseline but has a separate name, approval and ODB. Never copy baseline results or approval. The variants are independent, with one `ring` stage in `pre`, one core and serial execution.

## Without a solver

Developers can run `.\py.cmd tests\batch\test_b02.py` in an isolated copy. The [test](../../../../tests/batch/test_b02.py) uses synthetic receipts and mock fields in a temporary workspace. It tests missing baseline rejection, planning, three INPs, invalid variants and extraction safeguards. It retains no variants and establishes neither an engineering baseline nor real ODB validation. Ordinary users need not run it.

## Script route: generate, then stop for inspection

Start in PowerShell at the root. Assume a real baseline in `work/b02_lame_lined_cavern/` and a matching `gen_b02_ring.py`. For [A9 or specialist requirements](../../../../docs/verification.md), keep one `verification_plan.json` in that task directory covering both baseline and batch. Execute one command at a time and stop on any nonzero exit.

```powershell
$root = (Get-Location).Path
$task = Join-Path $root 'work\b02_lame_lined_cavern'
$study = Join-Path $task 'parametric'
$batch = Join-Path $root 'abq-batch.cmd'
$abq = Join-Path $root 'abq.cmd'
if (Test-Path -LiteralPath $study) { throw 'Study directory exists. Inspect it; do not overwrite.' }
Set-Location -LiteralPath $task -ErrorAction Stop
& $batch baseline b02_lame_ring
if ($LASTEXITCODE) { throw 'Baseline not qualified.' }
Copy-Item -LiteralPath "$root\cases\benchmarks\b02_lame_lined_cavern\parametric" -Destination $study -Recurse -ErrorAction Stop
Set-Location -LiteralPath $study -ErrorAction Stop
& $batch plan --recipe batch_recipe.json --params params.csv
if ($LASTEXITCODE) { throw 'Plan not created.' }
& $batch build b02_thickness --all
if ($LASTEXITCODE) { throw 'Build failed. Inspect the output.' }
& $batch status b02_thickness
```

The [parameter table](params.csv) uses meters. The [recipe](batch_recipe.json) specifies generation only. The [generator](generate.py) reads `ABQ_PARAMS`, calls the parent baseline generator in a separate process and writes INP and `_meta.json` under the actual `JOB` name in each variant directory. It supports only this layout and naming convention. Do not overwrite an existing input. Create a new version. For a used batch name choose a fresh `--id` and update subsequent commands consistently.

Read root-relative `variants[].dir` in `.abq/batch/b02_thickness/plan.json`. Never guess paths from tags. Run `abq check <file>.inp --brief` for each deck. Verify radii, pressure surface, material, loading, outputs and job name. Compare P01 with the baseline INP using `Get-FileHash`. Stop on unexplained differences. **This completes the request above.**

## Obtain separate permission for review and solving

The engineer may ask: “Submit the three inputs for my review. Run only approved versions, serially. Report both endpoint radial displacements and deviations from theory by variant.”

1. In `$study` use `& $batch approve b02_thickness` and wait for [human review](../../../../docs/preview_guide.md). Stop on rejection, partial approval or changed input.
2. After checking plugin, project permission and approvals, separately execute `& $batch run b02_thickness --jobs 1 --cpus 1`. Inspect `& $batch status b02_thickness`. Do not accept `REVIEW`, `FAIL` or uncertain provenance. Supplement evidence only for the same solve.
3. `run` does not execute the [extractor](postprocess.py) automatically. The example assumes completed initial P01. Check actual job, version, logs, INP and ODB. The example reads the original plan; for retries use the actual version in `state.json`.

```powershell
$plan = Get-Content -LiteralPath "$root\.abq\batch\b02_thickness\plan.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$v = $plan.variants | Where-Object { $_.tag -eq 'P01' }
$job = $v.jobs.ring.job
$dir = Join-Path $root $v.dir
Push-Location -LiteralPath $dir -ErrorAction Stop
try {
    if (Test-Path -LiteralPath '.\postprocess.py') { throw 'Extractor exists. Check its version first.' }
    Copy-Item -LiteralPath "$study\postprocess.py" -Destination . -ErrorAction Stop
    & $abq python postprocess.py $job --expect "${job}_response.json"
    if ($LASTEXITCODE) { throw 'Extraction failed. Do not use old values.' }
    & $abq verify $job --result "${job}_response.json"
    if ($LASTEXITCODE) { throw 'Check the current verification record. Do not proceed.' }
} finally { Pop-Location }
& $batch recheck b02_thickness --tag $v.tag --stage ring
```

Confirm `recheck` succeeded. Change the filter to P02 and P03 in turn. Inspect `& $batch report b02_thickness` for execution and verification records. The report is not a response table.

**Interpretation.** After matching the current INP, ODB and run record, the extractor reads U1 at inner node 1 and U2 at node 65 of the sole instance in the final `LOAD` frame, returning `inner_x_mm` and `inner_y_mm`. For each pair of radii a, b, convert the plane-strain prediction `u(a) = (1+ν)pa[b²+(1−2ν)a²] / [E(b²−a²)]` to `lame_mm`. Each deviation is `(computed − analytical)/analytical × 100%`. The procedure assumes this numbering, material and load convention. Revise extraction and analytical comparisons after changing the mesh, material or geometry logic.

Tabulate tag, thickness, actual job version, both displacements, analytical reference, deviations and verification status. Preserve scripts, metadata, receipts and original results. `--result` checks numeric files. It does not assess acceptable deviation or replace agreed specialist reports or engineering judgment.
