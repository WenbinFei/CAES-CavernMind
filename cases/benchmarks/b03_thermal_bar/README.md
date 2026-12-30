# B03 · Thermal stress under three restraint conditions

> Copy scripts and essential inputs to a new directory under `work/` following the [case guide](../../../docs/case_guide.md). `python` means root `py.cmd`; `abq` means `abq.cmd`. Execute one step at a time. Every INP needs human approval before solving. Generation and comparisons are supplied, not historical FE results.

## Model

Steel: E=200 GPa, ν=0.3, α=0.000012 /K. Apply a uniform 50 K rise directly. No heat-transfer ODB is needed. This does not test mapping between jobs.

| Case | Model | Restraints | Analytical values |
|---|---|---|---|
| 1D/3D bar | C3D8, 1.0 m × 0.1 m × 0.1 m, 10 elements | U1=0 at both x ends; symmetry at y=0 and z=0 | σxx=−120 MPa; U2/U3=0.078 mm; RF=±1.2 MN |
| 2D, only x restrained in-plane | CPE4, 1.0 m × 0.1 m, 10×2 | U1=0 at both x ends, symmetry at y=0, free y expansion | σxx=σzz=−171.43 MPa; U2=0.11143 mm; RF=±17.14 MN |
| 2D, triaxial restraint | CPE4, 1.0 m × 0.1 m, 10×2 | U1=U2=0 at every node | σxx=σyy=σzz=−300 MPa; Mises=0; U=0; x/y reactions ±30/±300 MN |

−171.43 MPa corresponds to plane strain with x restraint and free y expansion, not four fixed edges. −300 MPa corresponds to all nodes restrained. Restraining only four edges while leaving interior nodes free is a different boundary-value problem, not the uniform case tested here.

## Reproduction

No CAE `model.py` is supplied. The three `gen_b03*.py` files are system Python 3 INP generators.

```
cd work/b03_thermal_bar

# 1D/3D bar
python gen_b03.py
abq check b03_bar.inp
abq run b03_bar                  # engineer approval required
abq python post_b03.py b03_bar.odb b03_results.json --expect b03_results.json
abq verify b03_bar --result b03_results.json

# 2D restrained only in x in-plane
python gen_b03_2d.py
abq check b03_2d.inp
abq run b03_2d                   # engineer approval required
abq python post_b03_2d.py b03_2d.odb b03_2d_results.json --expect b03_2d_results.json
abq verify b03_2d --result b03_2d_results.json

# 2D fully restrained in all directions
python gen_b03_2d_fixed.py
abq check b03_2d_fixed.inp
abq run b03_2d_fixed             # engineer approval required
abq python post_b03_2d_fixed.py b03_2d_fixed.odb b03_2d_fixed_results.json --expect b03_2d_fixed_results.json
abq verify b03_2d_fixed --result b03_2d_fixed_results.json
```

## Checks

Distinguish uniaxial restraint, added plane-strain restraint and restraint in all directions. Check free displacements and reactions separately.

Boundary-only and all-node restraints differ. Uniform heating does not validate transient temperature transfer. See [verification method](validation.md).
