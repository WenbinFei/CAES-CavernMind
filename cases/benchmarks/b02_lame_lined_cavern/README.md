# B02 · Lamé solution for a thick cylinder (2D quarter ring)

> Copy scripts and essential inputs to a new directory under `work/` following the [case guide](../../../docs/case_guide.md). `python` means root `py.cmd`; `abq` means `abq.cmd`. Execute one step at a time. Every INP needs human approval before solving. Generation and comparisons are supplied, not historical FE results.

## Model

- Radii 2.0 and 2.2 m, 90° sector. Plane strain CPE4, radial thickness 0.20 m and out-of-plane thickness 1 m.
- Inner pressure 4 MPa, free outer arc, symmetry at x=0 and y=0.
- Fine: NTH=64, NR=10; 715 nodes and 640 elements.
- Coarse: NTH=32, NR=5; 198 nodes and 160 elements. The first layer remains 0.02 m.
- CPE4 S33 is axial stress. This is not an axisymmetric CAX model.

## Reproduction

Start with the [conversation exercise](../../../docs/quickstart.md). Do not paste this entire sequence into a terminal. The coarse script reads the current `b02_results.json`. Stop for failed fine postprocessing, stale output or failed verification. Never substitute historical files. See the [parameter study](parametric/README.md).

There is no CAE `model.py` here. `gen_b02_ring*.py` generates INP using system Python 3.

```
cd work/b02_lame_lined_cavern
python gen_b02_ring.py
abq check b02_lame_ring.inp
abq run b02_lame_ring              # engineer approval required
abq python post_b02.py b02_lame_ring.odb b02_results.json --expect b02_results.json
abq verify b02_lame_ring --result b02_results.json

python gen_b02_ring_coarse.py
abq check b02_lame_ring_coarse.inp
abq run b02_lame_ring_coarse       # engineer approval required
abq python make_results_b02_coarse.py --expect b02_coarse_results.json
abq verify b02_lame_ring_coarse --result b02_coarse_results.json
```

## Checks

Normal displacement on symmetry edges should vanish. Confirm plane strain, unit thickness, pressure direction, coordinates and wall locations.

`post_b02.py` assumes one original fine-mesh instance and reads U1 at node 1 and U2 at node 65 in the last `LOAD` frame. If the mesh or instances change, do not reuse labels or select the first instance blindly. Stop on ambiguous sets. Stress records are retained by element identifier and compared using mean nodal radius, not at each integration point. Confirm that the fine results belong to this qualified job before mesh comparison. See [verification method](validation.md).
