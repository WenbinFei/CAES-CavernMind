# Mesh checks in preview and `abq check`

Preview and static preflight for `abq check` and `abq run` include these checks by default:

1. **Size and types:** node count, element count and counts by element type.
2. **Quality:** a normal mesh shows a short status with element count and type. An abnormal mesh identifies issues, e.g. one element with aspect ratio above 5.0, maximum 1000.00, element 1 at x=0.5, y=0.0005. Raw ratios and angles are normally hidden unless needed to locate issues.
   - 2D continua (CPE/CPS/CAX): negative or zero area, aspect ratio and minimum interior angle.
   - 3D continua (C3D): negative or zero volume and basic aspect ratio.
   - Beams, shells and membranes: type and count only, no continuum metrics.
3. **Thresholds:** negative area or volume is an error. Zero area or volume, aspect ratio > 5 and minimum interior angle < 15° produce warnings.
4. **Import/restart:** for `*Instance, library=JOB`, preview looks for adjacent `JOB.inp` to show upstream mesh and instances. Contact, loads and steps come from the current file. The display identifies the upstream mesh. It does not read `.res`. If `JOB.inp` is unavailable the imported mesh is not shown. For authorized work combine `abq datacheck`, upstream static preview and post-solve `abq render` / `abq odb`.
5. **Explicit jobs:** check stable time increment, mass scaling, `ALLKE/ALLIE`, `ALLAE/ALLIE` and `ETOTAL`. Meshes defined in the INP can be previewed. For imports see item 4.

## Implementation

| File | Purpose |
|---|---|
| `tools/preview/mesh_quality.py` | Mesh type and quality calculations |
| `tools/preview/inp_model.py` | `stats.meshQuality` and `checks()` |
| `tools/preview/static/index.html` | Mesh quality property and inspection page |
| `tools/abq/abq.py` | `abq check` summary |

## Restarting preview

Restart the service after editing the Python module `inp_model.py`:

```
tools\preview\start_preview.cmd
```

Default local port: 8767. For conflicts set `ABQ_PREVIEW_PORT` in `config/local.cmd` and restart this project's preview.

## Limits

- No mesh or quality calculation directly from `.res`. Use the upstream static model, a `*_preview.inp` counterpart or post-solve `abq render`.
- No 3D corner Jacobian or minimum-angle checks beyond the basic volume and aspect-ratio checks.
- Large models are limited to the first 200,000 elements (`mesh_quality.CAP`); results are marked sampled.
