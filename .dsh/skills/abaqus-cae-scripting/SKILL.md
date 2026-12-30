---
name: abaqus-cae-scripting
description: Use the Abaqus/CAE route or maintain an existing CAE script. Organize parts, mesh, sets, steps and export. For direct inputs select abaqus-inp-direct.
---

# Abaqus/CAE modeling scripts

## Starting point

For new static 3D solids adapt the [template](template_solid_static.py) in a task copy. For existing models review the original script, names and dependencies before changing anything. No mandatory rebuild.

Parameters → parts (sketch and features) → materials, sections and assignments → partitions → mesh (seeds, controls, element types, generate) → assembly, sets and surfaces → steps and output → boundaries and loads → `writeInput()`.

`abq script model.py` reports error locations and automatically checks newly exported inputs.

## Rules

- Check the [target Abaqus interpreter](../../../docs/installation.md), not system Python. For legacy Python 2.7 compatibility avoid f-strings. Integer division truncates. Write `L / 2.0` or `L = 2.0`.
- For these CAE templates import `from abaqus import *`, `from abaqusConstants import *`, then `from caeModules import *` for `mesh`, `regionToolset` and step, load and contact methods. Not for system Python or ODB postprocessors.
- Abaqus overrides `sum` after the wildcard import. `sum(x for x in ...)` may raise `TypeError: arg1 … 'generator'`. Use `sum([x for x in ...])` or `math.fsum(...)`. This does not affect `abq python` ODB scripts.
- Use `Mdb()` only for an explicitly new database when the current one need not be retained. Never replace an existing model with an empty database.
- Parameterize dimensions, materials and loads at the top. Use e.g. `PARAMS.get('SEED', default)` for mesh and job settings. Use the [batch skill](../abaqus-batch/SKILL.md) for mesh studies only with explicit permission and a verified baseline.
- Export only: `mdb.Job(name=JOB, model='Model-1').writeInput(consistencyChecking=OFF)`. Never `submit()`. Leave solving to approved `abq run`.
- Query `abq api StaticStep` with a local index or check target release documentation. Confirm version-specific arguments such as `master=` and `slave=`.

## Prefer bounding boxes to findAt

```python
TOL = 1e-6
fix  = a.Set(name='FixEnd', faces=inst.faces.getByBoundingBox(zMax=TOL))            # z=0 face on the plane
top  = a.Surface(name='Top', side1Faces=inst.faces.getByBoundingBox(yMin=H - TOL))  # use side1Faces for the exterior of a solid
line = a.Set(name='Mid', edges=inst.edges.getByBoundingBox(zMin=L/2 - TOL, zMax=L/2 + TOL, yMax=TOL))
pts  = a.Set(name='Corner', vertices=inst.vertices.getByBoundingBox(xMax=TOL, yMax=TOL, zMax=TOL))
```

- `getByBoundingBox` returns only fully enclosed entities. Unspecified axes are unrestricted. Empty selections may fail silently, leaving inactive loads or restraints. Check set node counts via `abq check`.
- Combine `edges.getByBoundingBox(...) + edges.getByBoundingBox(...)`. Use `findAt(((x, y, z),))` only where boxes are awkward. Choose accurate interior points, not boundaries.
- `p.faces` yields part sets, referenced as `instance.set` in the assembly. Select `inst.faces` to define assembly sets for loads, constraints and contact.
- Reacquire `p.cells` and `p.faces` after partitioning or remeshing. Partition first to create interior faces, edges or points needed for loading or sampling.

## 2D and axisymmetric models

```python
p = m.Part(name='Plate', dimensionality=TWO_D_PLANAR, type=DEFORMABLE_BODY)   # plane stress or strain follows element type
p.BaseShell(sketch=s)                                                          # use BaseShell for a 2D solid
m.HomogeneousSolidSection(name='Sec', material='Steel', thickness=0.01)        # thickness = out-of-plane thickness
p.SectionAssignment(region=p.Set(name='All', faces=p.faces), sectionName='Sec')
edge_surf = a.Surface(name='Right', side1Edges=inst.edges.getByBoundingBox(xMin=W - TOL))  # 2D surfaces consist of edges
```

`BaseShell` requires a closed sketch. For an axisymmetric sphere close the semicircle with an axial line using `s.ArcByCenterEnds(...)` and `s.Line(point1=(0.0, 0.0), point2=(0.0, 2*R))`.

For `dimensionality=AXISYMMETRIC`, x is r ≥ 0 and y axial. Begin with `s.ConstructionLine(point1=(0.0, -1.0), point2=(0.0, 1.0))`. Concentrated forces and reactions are full-circle totals. Restrain U1 on the axis. Partition interior boundaries with `p.PartitionFaceBySketch(faces=p.faces, sketch=sk)` using cutting lines only.

## Small features

Check minimum size, coordinate precision, partitions and actual mesh. Before changing units coordinate conversions with existing and downstream inputs. Convert the entire model under `abaqus-materials-units` and verify dimensions, loads and result units. For regular geometry consider direct INP.

## Mesh

```python
p.seedPart(size=0.01)                                              # global size
p.seedEdgeBySize(edges=fine_edges, size=0.0025, constraint=FINER)  # local refinement
p.seedEdgeByNumber(edges=some_edges, number=10, constraint=FINER)  # specified divisions
p.seedEdgeByBias(biasMethod=SINGLE, end1Edges=radial, ratio=4.0, number=20, constraint=FINER)  # bias toward one end
p.setMeshControls(regions=p.cells, elemShape=HEX, technique=STRUCTURED)   # 2D: regions=p.faces, elemShape=QUAD
p.setElementType(regions=(p.cells,), elemTypes=(mesh.ElemType(elemCode=C3D8I, elemLibrary=STANDARD),))
p.generateMesh()
```

- Edge direction sets bias. Inspect the refined end with `abq check` or preview. Switch `end1Edges` to `end2Edges` when necessary.
- If structured or swept meshing fails, partition into simple blocks or consider `elemShape=TET, technique=FREE` (2D `QUAD_DOMINATED, FREE`).
- Mixed shapes: `elemTypes=(mesh.ElemType(elemCode=CPE4R, ...), mesh.ElemType(elemCode=CPE3, ...))`.
- With `dependent=ON` mesh the part. See `abaqus-elements-mesh` for type and density.

## Steps, outputs, boundaries and loads

```python
m.StaticStep(name='Load', previous='Initial', nlgeom=OFF, initialInc=0.1, maxInc=1.0, minInc=1e-6, maxNumInc=200)
m.fieldOutputRequests['F-Output-1'].setValues(variables=('S', 'E', 'U', 'RF', 'CF'))
m.EncastreBC(name='Fix', createStepName='Initial', region=fix)
m.DisplacementBC(name='Push', createStepName='Load', region=top_set, u2=-0.001)   # unspecified DOFs remain free
m.boundaryConditions['Push'].setValuesInStep(stepName='Load2', u2=-0.005)          # change the value in a later step
m.Pressure(name='P', createStepName='Load', region=top, magnitude=50.0)           # positive pressure acts into the surface
m.ConcentratedForce(name='F', createStepName='Load', region=pts, cf2=-10.0)       # applied to every node in the set
m.SurfaceTraction(name='T', createStepName='Load', region=top, magnitude=20.0,
                  directionVector=((0.0, 0.0, 0.0), (0.0, -1.0, 0.0)), traction=GENERAL)  # traction in a specified direction
m.Gravity(name='G', createStepName='Load', comp2=-9.8)                            # material density required
```

- `ConcentratedForce` on n nodes applies n times the given force. For uniform total force over a face use `SurfaceTraction` or `Pressure` with force divided by area.
- Use `EncastreBC` for fixed ends, `DisplacementBC(u3=0.0)` for a normal restraint along 3 or `XsymmBC/YsymmBC/ZsymmBC` for symmetry. Remove rigid motion without extra constraints.
- Reference point: `rp = a.ReferencePoint(point=(x, y, z))`, `a.Set(name='RP', referencePoints=(a.referencePoints[rp.id],))`.

## Diagnose errors

| Error | Check |
|---|---|
| Missing `Tie`, `StaticStep` or `Pressure` on Model | `from caeModules import *` |
| Keyword error or too many arguments | Query signature with `abq api <method>` |
| `NameError` | Check spelling and `from abaqusConstants import *` |
| `KeyError` | Actual set, material and step names |
| `findAt` misses | Interior coordinates or bounding boxes |
| Sketch, extrusion or partition failure | Open or self-intersecting sketch, incomplete cut or small features below precision |
| Analytical rigid surface fails | See four `abaqus-contact` rules: construction axis, open contour, no crossing and arcs below 180° |
| Meshing fails | Partition or free mesh |
| Invalid output variables | Check step and element availability, isolate with S, U and RF if applicable |
| Generator `TypeError` | List or `math.fsum` instead of `sum` on a generator |
| `NoneType` attribute | Inspect previous return. Separate x, y, z arguments or an unmatched `findAt` may return None. Use `findAt((x, y, z))` for one or `findAt(((x1, y1, z1),), ((x2, y2, z2),))` for several. |
| `IndexError` | Empty selection, sketch or partition. Bounding boxes may return empty sequences silently. |

See `abaqus-contact`, `abaqus-beams-shells`, `abaqus-dynamics`, `abaqus-materials-units`, `abaqus-postprocess` and `abaqus-debug` as needed.
