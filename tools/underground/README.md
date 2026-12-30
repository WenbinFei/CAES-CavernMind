# Underground engineering data tools

Use only when the plan needs nodal reactions. If reliable loads exist, review their provenance and applicability instead of inventing a reaction job. These three tools neither submit solves nor decide force direction, prescribe release stages, fit interfaces or map across meshes.

## 1. ODB to nodal loads

Copy `odb_rf_export.py` and `rf_to_cload.py` into the task copy. Confirm the source ODB belongs to the current solve. Below `abq` and `py.cmd` refer to root launchers. The former uses Abaqus Python to read the ODB; the latter uses system Python to convert a long table. Substitute actual job, step, set, degrees of freedom and amplitude. Choose new names for both outputs; stop on existing files.

```powershell
abq python odb_rf_export.py hold.odb HOLD -1 rf.csv ROCK-1:EXC '1,2' --expect rf.csv
```

Check the selected region and resultant. Convert only after confirming use:

```powershell
py.cmd rf_to_cload.py rf.csv --out cload.txt --amplitude REL
```

The result is a `*Cload` block, not a full INP. Signs are preserved by default. `--scale` accepts finite positive numbers only. Use `--flip` only after independently confirming side and direction. `--precision` specifies 1–17 significant digits, default 10. From written values check directional resultants, dimensions, boundaries and replacement of support. Check application time and amplitude before checking and submitting the new INP for approval.

### Data conventions

- `STEP FRAME` specifies step name and zero-based frame index. `-1` selects the final frame and records the actual index. `INSTANCE:SET` identifies an instance set; `ASSEMBLY:SET` an assembly set. Bare names must match uniquely. Request translational degrees explicitly, e.g. `'1,2'` or `'1,2,3'`. No restraint inference or third-component padding.
- Header: `node,dof,rf,x,y,z,odb,step,frame,region,dofs,node_count`. Each row is one component of one `instance.nodeLabel`. Coordinates `x,y,z` are original instance coordinates, not deformed fitting coordinates. Leave `z` empty for 2D sources. The ODB column is a filename, not a fingerprint. Declare both ODB and table provenance for batch stages.
- Stop for missing or ambiguous sets, uncertain node identity, missing components, incomplete coverage, duplicate rows, nonfinite values or unreadable coordinates. Conversion checks consistent sources, node counts and degree coverage by unique instance node. This does not establish correct set, coordinates or physical time.
- Legacy `node,dof,rf` long tables remain convertible. For bare labels use e.g. `--node-prefix ROCK-1.`. Independently check provenance, coverage and coordinates if metadata are absent. Prefer re-extraction from the ODB over legacy wide tables or commands without explicit regions. No duplicate node/degree pairs.
- [Synthetic tests](../../tests/abq/test_rf.py) do not read real ODBs. First check single/double fields, set structure, nodal values, coordinates and resultants on a small known model in the target Abaqus release. B01 contains separate case-specific tools with similar names. Historical comparisons do not establish real-solver testing of this interface.

## 2. `amplitude_release.py`

Convert step boundary times and cumulative release percentages into `*Amplitude`.

```powershell
python amplitude_release.py --name REL --times 0,1,2,3,4,5 --release 0,0,0,40,40,100 --apply-at 2
```

Synthetic example output:

```text
*Amplitude, name=REL, time=TOTAL TIME
0, 0, 1, 0, 2, 1, 3, 0.6, 4, 0.6, 5, 0
```

- `release` is cumulative percent released. Samples earlier than `--apply-at` are zero. From that point the remaining fraction is `1 - release/100`. Without that option all samples use remaining fractions.
- Values interpolate between samples. Here replacement ramps from t=1 to 2 rather than jumping at t=2. Check the load definition step against total time.
- Times must increase strictly. Cumulative release is nondecreasing within 0–100. The example does not prescribe installation timing.

## 3. Review and delivery

Follow the [stress release method](../../knowledge/methods/stress_release.md). Preserve selections, step/frame, source table, conversion scripts and versions, units, node coverage and resultants before and after conversion. After remeshing check mapping and maximum error separately rather than reusing labels. At each step inspect retained, removed and new loads to prevent duplication. Leave unconfirmed physical conclusions to the engineer.
