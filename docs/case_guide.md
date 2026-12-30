# Case copies and command-line reproduction

Most users can start with the [DSH conversation](quickstart.md). These equivalent scripting steps let you inspect the agent's work or generate an input without DSH.

| Goal | Entry | Where to stop or check |
|---|---|---|
| Learn without starting Abaqus | B02 generator below | INP, metadata and static summary only. No approval or solve. |
| Study general CAE modeling | Export C01–C07 `model.py` via `abq script model.py` | Requires CAE, not system Python. Check each export. |
| Reproduce a benchmark | Individual B01–B05 guides and `validation.md` | Only authorized variants. Obtain approval before each solve. Stop downstream work on unresolved dependencies. |
| Read about linked jobs | [B05](../cases/benchmarks/b05_caes_lined_cavern/README.md) and [stage dependencies](../knowledge/methods/multi_stage_dependencies.md) | Check the steady thermal source, pressure comparison and mechanical target. Construction-state import is not demonstrated. |

## Exercise without a solve

After [setup](installation.md), run in PowerShell from the root. Copy the fine B02 generator and postprocessor to a fresh directory. Run only generation and static checks. On an existing destination stop and choose another name; do not overwrite it.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $root = (Get-Location).Path
    $case = 'b02_lame_lined_cavern'
    $src = Join-Path $root "cases\benchmarks\$case"
    $dst = Join-Path $root "work\$case"
    if (Test-Path -LiteralPath $dst) { throw 'Destination exists. Choose a new directory.' }
    $files = 'gen_b02_ring.py','post_b02.py'
    foreach ($file in $files) {
        if (-not (Test-Path -LiteralPath (Join-Path $src $file) -PathType Leaf)) { throw "Missing $file. Check the project root and case files." }
    }
    New-Item -ItemType Directory -Path $dst | Out-Null
    foreach ($file in $files) {
        Copy-Item -LiteralPath (Join-Path $src $file) -Destination $dst
    }
    Push-Location -LiteralPath $dst
    try {
        & "$root\py.cmd" gen_b02_ring.py
        if ($LASTEXITCODE) { throw 'Input generation failed.' }
        & "$root\abq.cmd" check b02_lame_ring.inp --brief
        if ($LASTEXITCODE) { throw 'Static check failed. Inspect the output.' }
        Write-Output "Working directory: $dst"
    } finally { Pop-Location }
}
```

To repeat, change only `"work\$case"` in the `$dst` definition to another name such as `"work\b02_trial_02"`. Keep `$case` and previous inputs intact.

Inspect `b02_lame_ring.inp` (715 nodes, 640 CPE4 elements) and `b02_lame_ring_meta.json`. The stresses and displacements in the latter are analytical. No `datacheck`, approval or solve takes place. This is not a batch baseline. Look for `网格: 正常` (mesh OK), `0 错误, 0 警告` (no errors or warnings) and `尚未审查` (unreviewed). Even with exit code zero verify that mesh checks ran. If you see `未检查` (not checked) or `网格质量检查未完成` (mesh checks incomplete), inspect the error and `tools/preview/mesh_quality.py`. A stopped preview panel does not affect this exercise. **Stop here.**

## General case exports

Copy each `model.py` to a separate `work/<task>/` subdirectory. These are job names declared by generators, not evidence of a CAE run.

| Case | Job and INP stem | Check |
|---|---|---|
| C01 | `beam_demo` | Vertical y, span z. `mid_deflection` in `post.py` is mean U2 at the bottom edge at midspan, not tip deflection. Maximum displacement magnitude cannot replace signed end displacement. |
| C02 | `snip_contact` | Check punch and base reactions, contact region and loading step separately. |
| C03 | `snip_rigid` | Rigid surface orientation, reference point reaction and contact output location. |
| C04 | `snip_axisym` | Axisymmetric components and actual integration-point positions. |
| C05 | `snip_beam_shell` | Two independent structures in one job. Check boundaries and internal forces separately. |
| C06 | `snip_orient` | Section orientation, end displacement and support moments. |
| C07 | `snip_freq`, `snip_explicit` | Separate modal and explicit decks. Check, approve and verify individually. |

Only after confirming approval, completion and provenance for the current C01 job, run `abq python post.py beam_demo --expect result.json` then `abq verify beam_demo --result result.json` in that task directory. The script assumes `MIDBOTTOM`, `FIXEND` and the original step order. For tip displacement extract U2 at the specified node or set at z=L. C02–C07 have no common extractor. Do not reuse C01 set or result names blindly.

## File roles before reproduction

| File | Handling |
|---|---|
| `verified` in `case.json` and existing general example values | No historical results accompany B01–B05. Other historical entries are read-only context. Never copy them into output positions, pass them to `--result` or use them as a new baseline. |
| B01 extraction and load conversion | Require current reactions. `post_b01.py` prints only, without fine-grid JSON. The mesh comparison reads two ODBs separately. |
| B02 `gen_b02_ring_coarse.py`, `make_results_b02_coarse.py` | Copy into the current fine-grid directory only for coarse reproduction. The latter reads both current fine-grid `b02_results.json` and coarse ODB. Stop if fine verification is missing or postprocessing fails. |
| B03 and B04 generation and postprocessing | Select the corresponding scripts and arguments. Match job names, restraints or release conditions and result names. |
| B05 `reference_b05a.json`, `reference_b05b_heat.json` | Keep these comparison inputs with the scripts. Recreate the first with `reference_b05a.py` if needed. Mechanical postprocessing also reads current pressure and heat-transfer ODBs. |

**Before using postprocessors:** some assume one instance, fixed labels, step names or field ordering. Some retain a single value for several integration points of the same element. Check target Python interfaces, actual instances, sets and output locations. Stop for mismatches, ambiguity or missing data. Adapt and review extraction logic. `--expect` checks production of files, not sampling locations. `verify` does not replace specialist checks. Do not use these examples unchanged on multi-instance projects.

## If a real solve is required

Read the [B02 sequence](../cases/benchmarks/b02_lame_lined_cavern/README.md) and [limitations](../cases/benchmarks/b02_lame_lined_cavern/validation.md). In subdirectories replace shorthand `python` with `& "$root\py.cmd"` and `abq` with `& "$root\abq.cmd"`. Obtain [human approval](preview_guide.md) for the current input first. Keep postprocessors in the job directory. Outputs are relative to the script directory.

Run the example in `$dst` **only** after this fine job has approval, has completed and owns the current ODB. On anomalies preserve the evidence and follow [verification](verification.md). Static checks, file existence and historical tables do not establish current acceptance.

```powershell
Push-Location -LiteralPath $dst -ErrorAction Stop
try {
    & "$root\abq.cmd" python post_b02.py b02_lame_ring.odb b02_results.json --expect b02_results.json
    if ($LASTEXITCODE) { throw 'Postprocessing failed. Stop comparison.' }
    & "$root\abq.cmd" verify b02_lame_ring --result b02_results.json
    if ($LASTEXITCODE) { throw 'Verification did not pass. Inspect the record.' }
} finally { Pop-Location }
```

Record working directory, job name and input/result versions. Proceed to the [three-thickness study](../cases/benchmarks/b02_lame_lined_cavern/parametric/README.md) only with a qualified baseline and explicit `批量处理` request.
