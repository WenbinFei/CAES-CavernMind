# Software regression tests

Run each command in PowerShell at the root of an independent test copy. Layout checks inspect all installed profiles and declared paths. Include only groups authorized for testing, or omit the library entirely. Ordinary users can start with [quick start](../docs/quickstart.md). The tests do not require a real Abaqus solve, an external LLM or approval of existing projects.

```powershell
.\py.cmd tests\abq\test_layout.py
.\py.cmd tests\abq\test_library.py
.\py.cmd tests\abq\test_mesh.py
.\py.cmd tests\abq\test_verify.py
.\py.cmd tests\abq\test_execution.py
.\py.cmd tests\abq\test_rf.py
.\py.cmd tests\experience\test_experience.py
.\py.cmd tests\preview\test_local.py
.\py.cmd tests\batch\test_batch.py
.\py.cmd tests\batch\test_sources.py
.\py.cmd tests\batch\test_b02.py
node dsh-plugin\abq-gate\test_guard.mjs
```

[Library tests](abq/test_library.py) use temporary examples for absent and empty libraries, scoped queries, missing files, invalid profiles, out-of-scope paths and case isolation. Retrieval reports skipped groups. Complete groups with missing files must fail validation. Explicit `summary_only` allows missing originals but forbids declaring source fields. Partial libraries do not need master tables describing other groups.

The layout expects 19 specific core skills and checks companion files when the optional extension is installed. There are seven general cases and five benchmarks. B01–B05 exclude historical solutions and archives.

The commands cover case and skill indexes, profile paths, experience isolation and ODB argument forwarding; optional library retrieval; mesh metrics; numerical checks and project declarations; execution and workspace resources; reactions; experience generation and review; temporary B02 preview and approval invalidation; simulated batch chains and waves; multiple sources; B02; and plugin command classification. Batch tests cover stage names and indices, approval scope, invalid stages, interruption and resumption of 80 items, job locks, external completion, stale review pages, retries and stopping dispatch. Preview and batch tests use temporary local ports. Keep temporary storage writable.

[Execution tests](abq/test_execution.py) intercept launchers. They check warnings for mesh-check failures, no launch on low memory, no automatic resubmission after memory or license errors, nonzero exits, conflicting messages, missing or stale outputs, invalid configuration and legacy sweeps. Synthetic preflight, preview and batch inputs distinguish parse failure, errors, incomplete checks, ordinary warnings and stale approval. A mixed chain first rejects dynamic input missing density, then checks scheduling with corrected test data. [Reaction tests](abq/test_rf.py) use mock records for long format, ordering, component selection, set and node coverage, bad inputs and transferred totals. These are not real solves or physical validation.

Resource tests intercept arguments at the single-job solver boundary of a temporary mixed chain. They check one core, automatic reduction, default and single/double precision, overlapping intervals of four simulated processes and mismatched receipts. They do not establish release compatibility, license use, hardware utilization or numerical precision.

[Verification tests](abq/test_verify.py) simulate ODB summaries and run records for undeclared, required and waived validation, missing evidence, conflicting termination, warnings, changed criteria and receipt versions. Batch fixtures test linking to the same solve, rejection of unrelated solves and report wording. Synthetic declarations are not engineering opinions.

The [B02 exercise](batch/test_b02.py) uses temporary synthetic records for baseline prerequisites, three variants, P01 substitution, historical isolation, invalid parameters and mock displacement extraction. It creates no production approval or real ODB or physical evidence.

Multisource tests cover synthetic shared and same-variant data, uses, nonadjacent retries, approval invalidation and propagation. They establish software behavior only, not numerical transfer precision.

Expect exit code 0. Mesh tests intentionally include invalid meshes. See [cases](../cases/README.md) for mechanical comparisons.
