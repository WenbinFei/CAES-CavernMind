# Evidence limits and release checklist

**This is an unpublished content copy. Confirm disclosure rights, authorship, version and citation before distribution.**

1. **Scope.** Original historical projects, the complete thermomechanical demonstration and its derivatives are excluded. The six [profiles](model_library.md) are method summaries only. Provenance and attribution remain to be checked; disclosure has not been approved. Base models for two application studies are separate and not counted here. Do not send unauthorized materials to external models or services.
2. **Cases and knowledge.** No historical solutions accompany the five benchmarks. B05 reference inputs are not computed results. Author experience snapshots, production projects, ODBs and sessions are excluded. Examples, software tests and solver completion do not establish engineering acceptance.
3. **Experiments.** Distinguish the core from [optional allocation](optional_dispatch.md). Do not infer past configuration, performance or costs from revised instructions, extensions or today's experience library. Test skill discovery, plugin, preview and real solver integration in the target environment separately.
4. **Attribution.** Confirm upstream provenance, contributors, version and license interpretation. Preview scripts were compared with three.js r160. Check attribution, license texts and target compatibility before release. Users generate both Abaqus indexes locally. See [notices](../THIRD_PARTY_NOTICES.md).
5. **Packaging.** Build a clean copy from an approved manifest. Retain human review settings only. Exclude machine settings, activity records, temporary outputs and generated indexes. Never distribute a zipped working directory.

## Interface limitations

These are limits, not claims of completed fixes. Check real inputs, outputs and selections in an authorized test copy before formal reproduction.

| Interface | Limits to check |
|---|---|
| Static checks and supplementary review | [Execution checks](commands.md) cover recognized errors and omissions only. A main INP fingerprint does not cover every dependency. Keep sources and inputs read-only across review. Check included files, upstream results and actual field transfer separately. Recorded comments need not be adequate. |
| Nodal reactions | The [reaction interface](../tools/underground/README.md) exports a long table using explicit sets and degrees of freedom. Only synthetic regression is available. Check actual ODB access, instances, coordinates, restraint directions, side of application and units on the target system. Zero entries in legacy wide tables do not identify active degrees of freedom. |
| ODB and verification | An instance selector does not restrict coordinate probes. Step/frame selection does not crop every history. Energy summaries do not give every cycle peak. See [extraction scope](commands.md). |
| Case scripts | See [case guide](case_guide.md) for job names and scope. Fixed instances, labels and integration-point sampling are not generic algorithms. C01 does not directly return free-end U2. |
| [Verification records](verification.md) | SHA-256 comparisons cannot authenticate the engineer, prove that specialist scripts ran or establish valid criteria. Software `PASS` is not physical validation. Historical records lacking solve or file binding cannot directly qualify a new baseline. |
| Batch dependencies | [Source checks](../tools/batch/batch_sources.py) cover declared files and stages only. Same-variant sources require `wave`. Shared files are for generation only. Undeclared stages retain the nearest-predecessor interface and limited job-name checks. The tool does not infer script I/O, arbitrary `*Include`, restart commands or all keyword variants. Use explicit job names in the main INP. Interface fitting and physical compatibility are not automatic. |
| Files and versions | Shared files are bound at planning; same-variant files at downstream generation. Check provenance and postprocessing before initial binding separately. SHA-256 reads at check points add I/O for large ODBs. Select necessary traceable checkpoints and bind originals. Checks are not locks. Keep sources read-only through generation, review and solution. `status` / `report` flag impacts on recorded builds only and do not replace engineering review. |
| Staged execution | `wave` handles the current stage only. Do not jump with `--stage` or build the chain with `--all`. Rename purely numeric or colliding normalized stage names in old recipes and recheck references in a new batch. Reconfirm affected generated, completed and approved jobs after upstream or script changes. |
| Research evidence | Only corresponding sessions, scripts, inputs and results can establish who generated a parametric script, which fields each stage read and whether humans corrected it. An available interface does not establish experimental use. |

## Edited and experimental environments

The edited edition harmonizes entry points, skills and documentation, revises execution, scheduling and verification tools and retains the cases. Optional historical models remain with the authors. Prompt changes can alter skill selection and decisions. Identify the Chinese source, English translation and original experimental environment separately. These limitations do not establish errors in production calculations, which may have used independent scripts.
