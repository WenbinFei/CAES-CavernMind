# Command reference

For reproduction and extension. Engineers may use the [conversation guide](quickstart.md) instead. Before changing directories in PowerShell save `$root = (Get-Location).Path` at the project root. Then use `& "$root\abq.cmd"`, `& "$root\abq-batch.cmd"` or `& "$root\py.cmd"`. System Python and `abq python` are different. See [single model](case_guide.md) and [batch example](../cases/benchmarks/b02_lame_lined_cavern/parametric/README.md).

`abq` denotes the root `abq.cmd`. Use `.\abq.cmd` at the root and the full path in subdirectories. For all arguments see `.\abq.cmd -h` and `.\abq-batch.cmd -h`.

| Task | Example | Output or condition |
|---|---|---|
| Environment | `abq gate status`, `abq preview` | Workspace approval status and preview address. The latter does not start the service. |
| Cases | `abq cases B02`, `abq cases --show b02_lame_lined_cavern` | Index lookup. A hit grants no use or sharing rights. Check [scope](limitations.md) first. |
| Documentation | `abq api StaticStep`, `abq examples --elem CPE4` | Requires [local indexes](installation.md). Does not establish connection to the target version. |
| Units and examples | `abq units`, `abq fetch <example> --to refs` | Compare units or extract to a task copy after checking provenance and licensing. |
| Input | `abq check model.inp --brief` | Static parsing and mesh summary. No solve. |
| Modeling and submission | `abq script model.py`, `abq datacheck job`, `abq run job` | Require appropriate Abaqus environment. Human approval before solving. |
| Results | `abq status job`, `abq odb job.odb --instance ROCK-1 --sets` | Job status and instance sets. Check instance, frame and probe scope against the actual ODB. |
| Custom postprocessing | `abq python post.py --expect results.json`, `abq verify job --result results.json` | Repeat `--expect` for outputs relative to the script. Checks nonempty updated files, not values or provenance. |
| Result preview | `abq render job.odb --var U --inv Magnitude` | PNG, not editable vector graphics or pre-solve review. |
| Parameter sweep | `abq-batch.cmd plan --recipe batch_recipe.json --grid 'SEED=0.02,0.01'` | Obtain batch permission and register a verified baseline first. Legacy `abq sweep` returns 2 with migration guidance only. No modeling, solve or approval transfer. |
| Recheck completed job | `abq verify job` → `abq-batch.cmd recheck study --tag K1 --stage operation` | Second command is batch-only and uses a stage key. No physical sign-off. See [verification](verification.md). |
| Batch | `abq-batch baseline` → `plan` → `build` → `approve` → `run` → `report` | `pre` uses full chains. `wave` handles only the current stage. Use `next` after the entire wave completes and passes. `build` and `run` can confirm `--stage excavation` or `--stage 1` if excavation is first, not skip stages. See [batch skill](../.dsh/skills/abaqus-batch/SKILL.md). |
| Resources and precision | `abq-batch status study`, `abq-batch run study --jobs 2 --cpus 4 --double` | This example requires authorized concurrency and only explicit dynamics jobs pending. `--precision default` leaves precision unspecified. `--single` requests single precision. Configure mixed static, thermal and explicit jobs by stage. |
| Multiple sources | `abq-batch status study`, `abq-batch report study` | Compare [recipe](../.dsh/skills/abaqus-batch/SKILL.md) with pending checks and `report.json` source records. No automatic submission, deletion or rerun. |
| Resume or stop | `abq-batch status study`, `abq-batch run study [--tag K1]`, `abq-batch abort study` | Resume eligible unattempted jobs only. Stopping dispatch leaves active jobs running. Unresolved selected items return 1; preflight failure returns 3. |
| Retry | `abq-batch retry study --tag K1 --reason "Explain failure and correction"` | Register a new version for confirmed failure only. Then `build study --tag K1` → `approve study` → `run study --tag K1` → `report study`. Never edit historical status manually. |
| Historical profiles | `abq library 内压 --group example_ring` | `内压` means internal pressure. Substitute authorized [group names](model_library.md). Repeat `--group` as needed. Use `--all` only with full permission. A hit is neither authorization nor validation. |
| Experience | `abq learn search restart` | Active library only. No hits says nothing about historical snapshots. |

Reaction extraction, load conversion and amplitude handling use separate [underground tools](../tools/underground/README.md). `abq_mesh.py` is a calculation module, not an `abq mesh` subcommand.

## Solve commands and records

Run `abq check` first. Inspect summaries, errors, warnings and mesh coverage. Stop here for static-only tasks. A data check starts Abaqus and needs separate authorization. In batches use an independent directory and the identical input version to avoid overwrites.

| Static finding | Action |
|---|---|
| Explicit error, e.g. missing required input | Stop both data check and solve. Correct and recheck. Send reproducible suspected false positives to the engineer. Comments cannot override errors. |
| Entire input cannot be parsed | Suspend both entry points. Check dependencies, resources and parser coverage. Ask the engineer how to obtain additional evidence. Parser failure alone does not establish a bad model. |
| Parsed but an incomplete check is flagged for review | List gaps. An authorized data check can add evidence. Before solving the engineer must document the basis on the [approval page](preview_guide.md) and approve this input. |
| Ordinary warnings or no alerts | Explain warnings and impact. No supplementary note required. The engineer still approves the production solve. |

Exit code 0 from `check` does not establish full coverage. `datacheck` and `run` no longer accept legacy `--force` to bypass errors. Batch `build --force` for rebuilding unattempted inputs and `--force-cpus` remain distinct. Approval comments do not accept solver results.

**Waiting is not resubmission.** With insufficient available memory before launch the tool waits up to about 90 seconds, then declines to launch if still short. Each `datacheck` or `run` invocation launches the solver at most once. After memory or license errors retain the first logs, check terminal state and resource recovery, and let the engineer decide about reruns. Use the batch recovery rules above.

`abq script` requires a newly created or updated nonempty INP. `abq python` treats nonzero exits, timeouts and recognized script errors as failures. Print-only scripts may omit `--expect`; outputs are not inferred. `datacheck` requires an explicit completion line for that job, normal exit and no conflicting indicators, not a `COMPLETED` substring. Inspect raw logs for unfamiliar formats. Production `run` does not register an unchanged ODB with the same name as a new result. Metadata changes alone do not establish correct contents.

`abq run job --cpus 1` explicitly requests one core. Only omission of `--cpus` selects a model-based default. Single and batch `--double` and `--single` generate `double=both` and `double=off` respectively. This differs from output file precision. Old plans without `precision` omit the option.

Both routes obey [engineer limits](../config/README.md): by default up to four cores per job and eight concurrent chains per batch. Default execution is serial. See the [batch skill](../.dsh/skills/abaqus-batch/SKILL.md) for approval, plan and CLI precedence. Check `execution` in `<job>.runinfo.json` and the batch report for arguments. These records prove neither solve success nor actual hardware use.

## ODB extraction scope

An accepted option does not filter every output identically. See the [extractor](../tools/abq/odb_extract.py) and [verification entry](../tools/abq/abq.py).

| Request | Current behavior | Production checks |
|---|---|---|
| Instance field summary | `--instance` attempts a current-frame subset. An underlying filter failure may leave the unfiltered field. Set lists filter by owning instance and exclude assembly sets. | Verify instances, node or element labels, location and counts. Check assembly sets separately. |
| Step and frame | `--step` and `--frame` control single-frame field and set summaries, not all histories, probes or set series. | Record actual step, frame and physical time. Define a cycle on the timeline separately. |
| Coordinate probe | `--probe` finds nearest nodes or elements across the assembly regardless of `--instance`. | At coincident interfaces use sets or labels within the intended instance and check the hit and distance. |
| Set history | `--set … --series RF` aggregates a set rather than listing nodal loads. | Use a checked custom script for individual nodes. See [export format](../tools/underground/README.md). |
| Energy | `history_summary` aggregates assembly histories. For available `ALLAE`, `ALLSD`, `ALLVD`, `ALLKE` and `ALLCD`, each ratio is the **final value** divided by **maximum absolute** `ALLIE` over all histories read. A zero denominator omits the ratio. | This is not the maximum of simultaneous ratios. For peaks, cycles or frames, extract raw histories and check sampling, alignment and denominator. |

`abq verify` checks common issues and gives conditional guidance. It does not prove full energy balance, mesh convergence, interference-free interfaces or correct state inheritance. Read every warning in `PASS(有警告)`. Stop using a result if correspondence to its input is uncertain.
