# Configure only what the task needs

| Task | Required | Not needed at this stage |
|---|---|---|
| Read the framework or inspect cases | Markdown viewer or text editor | DSH, model service, solver |
| Generate B02 and run static checks | Windows and system Python 3 | NumPy, DSH, Abaqus, solve approval |
| Use natural language for the same exercise | The preceding environment plus DeepSeek Harness (DSH) and an authorized foundation model | Real solve or approval action |
| Build, solve and extract ODB results | All steps below, including the appropriate Abaqus version, license and human approval | Running the full developer regression suite first |

## 1. Check system Python

Open PowerShell at the root containing `AGENTS.md`, `py.cmd` and `abq.cmd`. Software regression used **Python 3.12.16**; this is not a compatibility claim for other versions. `py.cmd` selects system Python via [local configuration](../config/README.md) or `ABQ_PYTHON`. Do not select Abaqus Python here. An unconditional assignment in `config/local.cmd` overrides the terminal variable. Check the interpreter path actually printed. B02 generation and `abq check` need no third-party Python packages. The standalone `abq_mesh.py` module, its tests and some reference solutions require NumPy. Install [requirements.txt](../requirements.txt) only as needed. Do not replace Abaqus libraries with system packages.

```powershell
# If needed, point to an existing interpreter, for example:
# $env:ABQ_PYTHON = 'C:\path\to\python.exe'
& {
    $ErrorActionPreference = 'Stop'
    foreach ($item in 'AGENTS.md', '.abq\config.json', '.dsh\skills', 'py.cmd', 'abq.cmd') {
        if (-not (Test-Path -LiteralPath $item)) { throw "Missing $item. Check the project root and hidden directories." }
    }
    .\py.cmd -c "import sys; print(sys.executable); print(sys.version); sys.exit(0 if sys.version_info.major == 3 else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'Check the system Python path and version.' }
    .\abq.cmd gate status
    if ($LASTEXITCODE -ne 0) { throw 'Ask the engineer to check the workspace and approval configuration.' }
    .\abq.cmd cases --show b02_lame_lined_cavern
    if ($LASTEXITCODE -ne 0) { throw 'B02 unavailable. Check the project files.' }
}
# Only for tasks requiring NumPy, after checking the installation environment:
# .\py.cmd -m pip install -r requirements.txt
```

Expect the interpreter path and version, current workspace and human review enabled in `gate status`, and the B02 record. If `python.exe` opens the Store, prints nothing or points to the wrong environment, set `ABQ_PYTHON` explicitly and repeat from the version check. Empty `work/` and `tools/abq/data/` directories may be absent. The exercise and index builders create them as needed. Do not import old run records. **Gate status checks workspace configuration, not plugin loading.** Script-only users can proceed to the [no-solve exercise](case_guide.md). Node.js runs standalone plugin tests. Developers should run the [full suite](../tests/README.md) in a copy.

## 2. Open the DSH project

Open the project root, not `cases/` or `work/`. Check that DSH can read `AGENTS.md` and `.dsh/skills/<skill>/SKILL.md`. Confirm permission for all visible material. Never send unauthorized models, profiles, conversations or experience records to external services. Once B02 is authorized for this conversation, try a read-only request:

> Identify the current project root, relative path to the B02 generator and designated solve approver. Read only project rules and B02. Do not consult the historical library, write files or run modeling or solve scripts.

Expect `cases/benchmarks/b02_lame_lined_cavern/gen_b02_ring.py` and the engineer. If the path differs, check the workspace. A correct answer shows that files can be found, not that the plugin loaded or skills trigger automatically. Continue to the [quick start](quickstart.md).

## 3. Before a real solve

1. **Version and licensing.** Install and license the target Abaqus release. Point `ABAQUS_BAT` to its launcher. System Python runs tools and direct INP generators. `abq script` uses Abaqus/CAE; `abq python` uses the bundled interpreter for ODB access. Do not import `caeModules` or `odbAccess` in system Python. There are no prebuilt indexes. Some older examples target Python 2.7. Check syntax, encoding, set interfaces and ODB compatibility for the target release. These notes do not establish end-to-end testing on any particular release.
2. **Plugin.** Check that DSH desktop configuration links `@local/abq-gate` to this project. Do not reinstall a working link. If installation is necessary, first back up the desktop settings and original link independently. Prefer an isolated environment if another project depends on that link. The engineer reviews and runs `.\dsh-plugin\install.cmd`, specifying `DSH_CLI` if needed. This changes desktop configuration; rerunning overwrites `package.json.before-abq-gate`. Restart DSH and check actual loading, target directory and `gate status`.
3. **Rollback.** Stop before solving if installation fails. Identify additions using the [installer](../dsh-plugin/install.cmd). Restore a previous link and related settings from your backup without overwriting unrelated changes. Restart and check again.
4. **Preview and approval.** In a separate terminal start `.\tools\preview\start_preview.cmd` and use the local address printed there. `abq preview` does not start the service. Follow the [preview guide](preview_guide.md). Stop with Ctrl+C. For port conflicts change configuration rather than terminating other tasks. Stop before solving if plugin or preview status is uncertain.

Use an isolated small case under `work/` to check paths, versions, precision, licensing and output. If spaces or Chinese characters cause path problems, use an authorized short-path copy and recheck the plugin target. Record actual DSH, Abaqus, both Python and foundation model versions. Mark unknowns rather than guessing.

## Optional local indexes

Run from the project root using only authorized installations or example archives. The two indexes are independent and neither is required for static B02. Building them requires the corresponding local environment and is not part of offline software tests.

| Need | Preparation | Build | Query |
|---|---|---|---|
| API signatures | Check `ABAQUS_BAT` and licensing | `.\abq.cmd build-api` | `.\abq.cmd api StaticStep` |
| Examples | Point `ABQ_SAMPLES_ZIP` to a licensed local `samples.zip` | `.\py.cmd tools\abq\build_samples_index.py` | `.\abq.cmd examples --elem CPE4` |

Queries explain how to build a missing index. Extraction also requires the original local archive. Rebuild after changing software versions. Exclude generated indexes from distributions.
