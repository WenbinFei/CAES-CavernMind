---
name: abaqus-inp-direct
description: Generate INP directly with system Python. Check nodes, connectivity, sets, surfaces and outputs when precise mesh control is required or CAE is unsuitable.
---

# Direct INP generation

## Select a route

| Aspect | CAE script (`abq script`) | Direct Python text generation |
|---|---|---|
| Suitable for | Irregular geometry, automatic meshes and assemblies | Rectangles, rings, spherical caps, layers, structured or graded meshes, very small models |
| Advantage | CAE handles geometry and meshing | Fast, precise node placement independent of CAE geometry tolerances and meshing algorithms |
| Risk | Failed features and limited mesh control | You must verify connectivity, face numbering and set coverage |

Diagnose repeated sketch, partition or mesh failures before comparing routes. Confirm changes to an agreed route with the engineer.

## Template

The [plane-strain soil column](gen_inp_template.py) organizes parameters, coordinates, nodes, elements, sets, surfaces, materials, boundaries and steps. Run in a task copy with root `py.cmd`, then `abq check` on the actual file. Example parameters and conclusions are not evidence for the current task. See [B02](../../../docs/case_guide.md).

## Required checks

- Write x,y for planar and axisymmetric nodes. For axisymmetry x is radius r ≥ 0 and y axial. Use adequate precision such as `%.9g`.
- `graded(n, total, ratio)` creates geometrically spaced coordinates. Refine at contact, holes and fixed ends, coarsening away with adjacent size ratios roughly no greater than 1.5.
- CPE4, CPS4, CAX4 and reduced counterparts: counterclockwise lower left, lower right, upper right, upper left. Clockwise ordering gives negative area. C3D8: four bottom nodes counterclockwise viewed from above, then matching top nodes.
- Quadrilateral pressure/contact faces: S1=1–2, S2=2–3, S3=3–4, S4=4–1, respectively bottom, right, top, left for this ordering. Hexahedra: S1 bottom 1–2–3–4, S2 top 5–6–7–8, S3=1–2–6–5, S4=2–3–7–6, S5=3–4–8–7, S6=4–1–5–8.
- `*Nset, nset=NAME, generate` takes start, end, increment. For irregular sets list at most 16 labels per line. Check set counts with `abq check`.
- Write thickness on the `*Solid Section` data line for planar solids, often 1.0 for plane stress or strain. Axisymmetry needs no thickness.
- Keywords are case-insensitive. Separate data by commas. `**` starts a comment.

## Keyword example

```
*Element, type=CPE4, elset=BLOCK
1, 1, 2, 23, 22
*Nset, nset=BOTTOM, generate
1, 21, 1
*Elset, elset=TOPROW, generate
181, 200, 1
*Surface, type=ELEMENT, name=BLOCKTOP
TOPROW, S3
*Solid Section, elset=BLOCK, material=MAT
1.0,
*Material, name=MAT
*Elastic
1000000., 0.3
*Density
1.8,
*Boundary
BOTTOM, 2, 2
CORNER, 1, 1
*Step, name=Load, nlgeom=NO, inc=100
*Static
0.25, 1., 1e-06, 0.25
*Dsload
BLOCKTOP, P, 100.
*Cload
TIPNODES, 2, -10.
*Boundary
REF, 2, 2, -0.0001
*Output, field
*Node Output
U, RF
*Element Output
S, E
*Contact Output
CSTRESS, CDISP
*Output, history, variable=PRESELECT
*End Step
```

- `*Boundary`: node or set, first DOF, last DOF, optional prescribed value. Before `*Step` it is an initial restraint. Inside a step nonzero values may be applied.
- `*Dsload` with `P` applies positive pressure into the surface. `*Cload` applies the stated force to **each** node of a set.
- `*Static`: initial increment, duration, minimum and maximum increments.
- For modes replace `*Static` with `*Frequency`, specify mode count and include `*Density`. Gravity example under `*Dload`: `ELSET, GRAV, 9.8, 0., -1., 0.`.

### Rigid elements, reference node and contact pair

```
** Rigid line: R2D2 (planar) or RAX2 (axisymmetric); add a reference node for motion and resultant reaction
*Element, type=R2D2, elset=PLATEN
9001, 9002, 9001
*Nset, nset=REF
9000
*Rigid Body, ref node=REF, elset=PLATEN
*Surface, type=ELEMENT, name=PLATENSURF
PLATEN, SPOS
*Surface Interaction, name=SMOOTH
1.0,
*Surface Behavior, pressure-overclosure=HARD
*Contact Pair, interaction=SMOOTH, type=SURFACE TO SURFACE
BLOCKTOP, PLATENSURF
*Boundary
REF, 1, 1
REF, 6, 6
```

- `*Contact Pair` lists secondary, main. Rigid surfaces must be main. For friction add `*Friction` and the coefficient under `*Surface Interaction`.
- Connectivity and surface definition determine the active rigid-line side. Check normals and contact extent. For zero pressure check loading, gap, constraints, frame and output before changing node order.
- Account for reference node translations 1, 2 and rotation 6. Load by reference displacement or force and read resultant reactions there.
- Assess penetration, mesh and reactions for the selected algorithm. Do not apply a universal percentage to explain deviations or determine acceptance.

## After export

Use `abq check` on the current deck. Stop for static-only requests. Obtain engineer approval for the current input before solving. For new assemblies define distinct instances and sets under global rules. Confirm actual INP and ODB names rather than assuming them.
