# B05 · Three-layer CAES cavern: pressure, steady conduction and sequential transfer

> Copy scripts and essential inputs to a new directory under `work/` following the [case guide](../../../docs/case_guide.md). `python` means root `py.cmd`; `abq` means `abq.cmd`. Execute one step at a time. Every INP needs human approval before solving. Generation and comparisons are supplied, not historical FE results.

## Model

- Quarter plane strain, inner radius 3.0 m. Steel seal 3.00–3.05 m (5 cm), concrete lining 3.05–3.25 m (20 cm), rock 3.25–30 m. Shared nodes give perfect bonding.
- Steel E=210 GPa, ν=0.3, α=0.000012; concrete E=30 GPa, ν=0.2, α=0.000010; rock E=10 GPa, ν=0.25, α=0.000012.
- B05a: internal pressure 4 MPa, no temperature load.
- B05b-heat: steady `*Sfilm` on inner steel surface, air 50 °C and h=50 W/(m²·K). Outer boundary and initial ground temperature 20 °C.
- B05b-mech: `TEMP` applies `*Temperature, file=b05b_heat` as a predefined field. `LOAD` adds 4 MPa internal pressure.

## Reproduction

Keep reference inputs `reference_b05a.json` and `reference_b05b_heat.json` at the case root for postprocessing. Rebuild the B05a reference in the task copy first. Copy the B05b thermal reference with the scripts. Rebuild relevant references after parameter changes. Generators use system Python 3, not a CAE `model.py`.

```
cd work/b05_caes_lined_cavern

# B05a pressure
python reference_b05a.py
python gen_b05a.py
abq check b05a_caes_pressure.inp
abq run b05a_caes_pressure          # engineer approval required
abq python post_b05a.py b05a_caes_pressure.odb b05a_results.json --expect b05a_results.json
abq verify b05a_caes_pressure --result b05a_results.json

# B05b steady heat transfer
python gen_b05b_heat.py
abq check b05b_heat.inp
abq run b05b_heat                   # engineer approval required
abq python post_b05b_heat.py b05b_heat.odb b05b_heat_results.json --expect b05b_heat_results.json
abq verify b05b_heat --result b05b_heat_results.json

# B05b sequential coupling
python gen_b05b_mech.py
abq check b05b_mech.inp
abq run b05b_mech                   # engineer approval required
abq python post_b05b_mech.py b05b_mech.odb --expect b05b_mech_results.json
abq verify b05b_mech --result b05b_mech_results.json
```

**Two dependencies.** The mechanical `TEMP` step references step 1, increment 1 of `b05b_heat`. Verify that this is the desired current steady state. Separately, `post_b05b_mech.py` reads current adjacent `b05b_heat.odb` and `b05a_caes_pressure.odb` for comparison. B05a does not initialize the mechanical job. Suspend affected steps if any source remains uncertain.

**Script coverage.** `max_NT_difference_K` compares only nodes 1, 131, 391 and 2341 in final `HEAT` and `LOAD` frames. It is not a maximum over the mesh, all times or `TEMP`. Correct the comparison first if the final source frame differs from the referenced increment. `rock_mid` is only a key: element 385 belongs to the first ring of rock, not necessarily its middle. Extract further data for pointwise, full-domain or activation-time checks.

## Checks

Verify B05a pressure and B05b heat transfer separately before checking temperature import and incremental loading. Do not inspect combined final stress alone.

No independent analytical thermal stress validation, transient cycling, interface contact, damage, buckling or gas-tightness validation is included. Reference tables are inputs, not solver receipts. See [verification method](validation.md).
