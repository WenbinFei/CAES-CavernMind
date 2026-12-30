# B04 · Excavation unloading and lining activation

> Copy scripts and essential inputs to a new directory under `work/` following the [case guide](../../../docs/case_guide.md). `python` means root `py.cmd`; `abq` means `abq.cmd`. Execute one step at a time. Every INP needs human approval before solving. Generation and comparisons are supplied, not historical FE results.

## Model

- Quarter plane-strain model. Rock spans 3.2–30 m; lining spans 3.0–3.2 m (t=0.2 m).
- Shared nodes at r=3.2 m. Rock E=10 GPa, ν=0.25. Lining E=30 GPa, ν=0.2.
- Initial stress 1 MPa in rock only. Analytically consistent nodal forces support the wall. `REL` releases them in stages.
- Physical thickness stays 0.20 m. With one element through thickness compare activation at cumulative releases of 50%, 65% and 80%. With release fixed at 65%, compare 1, 2 and 4 elements through thickness. The shared 65%/one-layer baseline gives five jobs in total.

## Reproduction

System Python 3 generators, not a CAE `model.py`.

```
cd work/b04_release_sequence

python gen_b04.py                      # one layer, 65% baseline
abq check b04_release.inp
abq run b04_release                    # engineer approval required
abq python post_b04_path.py b04_release.odb REL-65 b04_rel65_results.json --expect b04_rel65_results.json
abq verify b04_release --result b04_rel65_results.json

python gen_b04_param.py 1 50 b04_rel50
abq check b04_rel50.inp
abq run b04_rel50                       # engineer approval required
abq python post_b04_path.py b04_rel50.odb REL-50 b04_rel50_results.json --expect b04_rel50_results.json
abq verify b04_rel50 --result b04_rel50_results.json

python gen_b04_param.py 1 80 b04_rel80
abq check b04_rel80.inp
abq run b04_rel80                       # engineer approval required
abq python post_b04_path.py b04_rel80.odb REL-80 b04_rel80_results.json --expect b04_rel80_results.json
abq verify b04_rel80 --result b04_rel80_results.json

python gen_b04_param.py 2 65 b04_lining2
abq check b04_lining2.inp
abq run b04_lining2                     # engineer approval required
abq python post_b04_thickness.py b04_lining2.odb 2 b04_lining2_results.json --expect b04_lining2_results.json
abq verify b04_lining2 --result b04_lining2_results.json

python gen_b04_param.py 4 65 b04_lining4
abq check b04_lining4.inp
abq run b04_lining4                     # engineer approval required
abq python post_b04_thickness.py b04_lining4.odb 4 b04_lining4_results.json --expect b04_lining4_results.json
abq verify b04_lining4 --result b04_lining4_results.json
```

## Checks

Distinguish cumulative release from remaining support. Record loads, lining activation and output frames at every stage.

`post_b04_path.py` reads final frames of the selected release step and `REL-100`. `post_b04_thickness.py` reads the final `REL-100` frame. Extract additional frames for direct comparisons around `ADD-LINER`. Do not infer activation values from final results.

This is a shared-node linear elastic model. Timing sensitivity cannot validate separation, slip, fitting or damage evolution. A single mesh comparison is not proof of convergence. See [verification method](validation.md).
