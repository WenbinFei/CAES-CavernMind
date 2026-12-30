# B01 · Circular tunnel: Kirsch solution and nodal reaction release

> Copy scripts and essential inputs to a new directory under `work/` following the [case guide](../../../docs/case_guide.md). `python` means root `py.cmd`; `abq` means `abq.cmd`. Execute one step at a time. Every INP needs human approval before solving. Generation and comparisons are supplied, not historical FE results.

## Model

- Plane-strain quarter annulus with tunnel radius 3 m and outer radius 300 m (100a).
- Initial stresses σ11=σ22=−1 MPa and plane-strain σ33=−0.5 MPa.
- E=10 GPa, ν=0.25 and ρ=2500 kg/m³.
- Check the chain from reactions at a restrained wall through release of nodal forces from 1 to 0 to the Kirsch solution.

## Direct INP generation

There is no CAE `model.py`. Run `gen_b01.py` using system Python 3, not CAE `abq script`.

```
cd work/b01_kirsch_tunnel
python gen_b01.py
abq check b01_hold.inp
abq run b01_hold                 # engineer approval required
abq verify b01_hold              # check the receipt; stop unless it passes
abq python extract_b01_rf.py b01_hold.odb HOLD b01_hold_rf.csv --expect b01_hold_rf.csv
python rf_to_cload.py b01_hold_rf.csv --out b01_cload_block.txt --amplitude REL
python make_release.py
abq check b01_release.inp
abq run b01_release              # engineer approval required
abq python post_b01.py b01_release.odb RELEASE
abq verify b01_release
```

`post_b01.py` only prints fine-grid responses. It does not create `b01_results.json`. Inspect current logs and ODB. If a numeric table is needed, write and review a separate extractor.

`gen_b01.py` also creates `b01_release_template.inp.tmpl`. Stop at this template without current verified HOLD reactions. Never invent a force table. Check RF coverage, direction, components and units. Then `make_release.py` inserts `b01_cload_block.txt` into the template to create a separate `b01_release.inp`. This job replays HOLD before RELEASE. It is not a restart from the HOLD ODB.

Coarse comparison, with separate authorization:

```
python gen_b01_coarse.py
abq check b01_coarse.inp
abq run b01_coarse               # engineer approval required
abq python post_b01_coarse.py b01_coarse.odb
abq python make_results_coarse.py --expect b01_coarse_results.json
abq verify b01_coarse --result b01_coarse_results.json
```

## Checks

Check HOLD reaction instances, signs, degrees of freedom and coverage. Check boundaries and net loads before and after RELEASE to prevent double-counting restraints and support forces.

The fine mesh uses HOLD reactions; the coarse mesh uses analytically consistent nodal forces. Both discretization and load construction change. Do not attribute the entire difference to mesh size. See [verification method](validation.md).
