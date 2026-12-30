# Local configuration

Copy `local.example.cmd` to `local.cmd`. Remove `rem` only for settings you need and replace sample paths. `py.cmd` calls this file in the current command process. Alternatively, use environment variables. An unconditional `set` in `local.cmd` overrides the same variable in the terminal, so prefer one method. Never store credentials in this file.

| Variable | Default or purpose |
|---|---|
| `ABQ_PYTHON` | Tries `python.exe` then `py.exe -3` on PATH. If set explicitly, use an executable path without arguments. |
| `ABAQUS_BAT` | Finds `abaqus.bat` on PATH. Set the target launcher explicitly to avoid another version. |
| `ABQ_SAMPLES_ZIP` | Authorized example archive for `abq fetch`. Without it you can query an existing local index but cannot extract files. |
| `ABQ_PREVIEW_PORT` | 8767 for preview and single-model approval |
| `ABQ_BATCH_PORT` | 8766 for batch approval |

## Engineer approval and resources

Keep `.abq/config.json` at the workspace root. The supplied file contains only `"gate": "human"`. Omitting `resources` is equivalent to the example below. **Only the engineer may maintain these limits**, considering equipment, licenses and project constraints. Stop new dispatches first, preserve unrelated settings and check with `abq.cmd gate status` afterward. This example is not a production approval record.

```json
{
  "gate": "human",
  "resources": {
    "max_cpus_per_job": 4,
    "max_parallel_jobs": 8
  }
}
```

- Either resource limit may be omitted. Explicit limits must be positive integers. Limits are not utilization targets. By default one chain runs at a time, with sequential stages in each chain. Concurrency requires explicit user permission. Separate batches or processes do not share a machine-wide quota. License and memory availability are not guaranteed.
- Commands, recipes and approval pages may only select settings within the limits. `--force-cpus` affects automatic core reduction for small models, not the authorized ceiling. Old plans remain readable after tightening limits. Adjust excess requests first. Already running processes are not terminated.
- `gate status` is read-only. Stop production dispatch for absent or unreadable settings, a mode other than `human`, a conflicting `ABQ_GATE` or invalid resources. Legacy `gate on/off` cannot rewrite the file. This check neither authenticates editors nor replaces the DSH plugin or per-input approval. Do not share generated approval, experience or dispatch records.
