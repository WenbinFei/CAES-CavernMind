---
name: abaqus-contact
description: For contact, ties and rigid surfaces, distinguish designed gaps from unintended interference. Check connections, loading and actual interface response.
---

# Contact and Tie

## Select the connection

- Consider Tie only for sustained bonding without opening or sliding. Delimit tied regions, excluding real voids and free surfaces.
- Use surface-to-surface contact pairs for separation, slip or pressure evaluation.
- For many bodies with uncertain interactions consider general contact (`m.ContactStd(...)` or explicit `m.ContactExp(...)`).
- Specify interactions between adjacent independent parts. Inspect named surfaces and actual constraints, not merely absence of static warnings.

## Deformable pair example

```python
# Main = stiffer, coarser or larger side. Secondary = softer and finer; never coarser than main.
master = a.Surface(name='PunchBottom', side1Edges=ip.edges.getByBoundingBox(yMax=0.10 + TOL))  # Use side1Faces in 3D
slave  = a.Surface(name='BaseTop',     side1Edges=ib.edges.getByBoundingBox(yMin=0.10 - TOL))

prop = m.ContactProperty('Friction')
prop.NormalBehavior(pressureOverclosure=HARD, allowSeparation=ON)
prop.TangentialBehavior(formulation=PENALTY, table=((0.3,),), fraction=0.005, maximumElasticSlip=FRACTION)  # Omit for frictionless contact
m.SurfaceToSurfaceContactStd(name='PunchOnBase', createStepName='Initial', master=master, slave=slave,
                             sliding=FINITE, interactionProperty='Friction', adjustMethod=NONE)

# Example only: establish contact with a small displacement in step 1, then load in step 2
m.StaticStep(name='Touch', previous='Initial', nlgeom=ON, initialInc=0.1, maxInc=0.25, minInc=1e-6, maxNumInc=200)
m.StaticStep(name='Press', previous='Touch', initialInc=0.1, maxInc=0.25, minInc=1e-6, maxNumInc=200)
m.fieldOutputRequests['F-Output-1'].setValues(variables=('S', 'E', 'U', 'RF', 'CSTRESS', 'CDISP'))
m.DisplacementBC(name='PushPunch', createStepName='Touch', region=ptop, u1=0.0, u2=-1.0e-5)
m.boundaryConditions['PushPunch'].setValuesInStep(stepName='Press', u2=-5.0e-4)
```

## Analytical rigid surface and reference point

```python
s = m.ConstrainedSketch(name='arc', sheetSize=1.0)
# Each analytical rigid arc must be below 180 degrees. Split a semicircle into two quarter arcs.
s.ArcByCenterEnds(center=(0.0, 0.05), point1=(-0.05, 0.05), point2=(0.0, 0.0), direction=COUNTERCLOCKWISE)
s.ArcByCenterEnds(center=(0.0, 0.05), point1=(0.0, 0.0), point2=(0.05, 0.05), direction=COUNTERCLOCKWISE)
rig = m.Part(name='Indenter', dimensionality=TWO_D_PLANAR, type=ANALYTIC_RIGID_SURFACE)   # Use AXISYMMETRIC for axisymmetry
rig.AnalyticRigidSurf2DPlanar(sketch=s)
rp = rig.ReferencePoint(point=(0.0, 0.05, 0.0))            # Rigid motion and resultant reactions are at the reference point
ir = a.Instance(name='Indenter-1', part=rig, dependent=ON)
rpset = a.Set(name='RP', referencePoints=(ir.referencePoints[rp.id],))
master = a.Surface(name='IndenterSurf', side2Edges=ir.edges)   # Face the secondary surface. The wrong side prevents contact.
m.DisplacementBC(name='Push', createStepName='Press', region=rpset, u1=0.0, u2=-0.002, ur3=0.0)  # Specify or constrain reference point degrees of freedom
```

- Analytical rigid surfaces are main only and need no mesh or material.
- Sketch direction controls `side1Edges` versus `side2Edges`. For zero reactions and CPRESS with `FACING IN THE WRONG DIRECTION`, verify normals, correct the side and obtain new approval before rerunning. Check shell and beam orientation similarly (`side1Faces`/`side2Faces`).
- Sketch a straight line for a rigid plane. In 3D consider discrete rigid bodies or `AnalyticRigidSurfExtrude`/`AnalyticRigidSurfRevolve`. Check arguments with `abq api`.
- For an axisymmetric analytical surface set `dimensionality=AXISYMMETRIC, type=ANALYTIC_RIGID_SURFACE` and call `AnalyticRigidSurf2DPlanar(sketch=s)`. Check four conditions if creation fails:
  1. Draw `s.ConstructionLine(point1=(0.0, -1.0), point2=(0.0, 1.0))` as axis first.
  2. Use an open line or arc chain, not a closed rectangle.
  3. Keep the contour at r ≥ 0. It may start on but not cross the axis.
  4. Keep each arc below 180°.

For an axisymmetric rigid plane use `s.Line(point1=(0.0, 0.0), point2=(R_plane, 0.0))` and `rig.ReferencePoint(point=(0.0, 0.0, 0.0))`.

## Establish and diagnose contact

1. Distinguish physical clearance, voids, specified interference and unintended overlap at installation. Check reference geometry, constraints and preactivation state. Do not close gaps by default.
2. Preserve specified force, displacement and path. A changed control or added seating step can affect history. Explain and obtain engineer confirmation first.
3. Select increments from duration, contact changes and convergence records. No fixed default.
4. Refine for curvature and patch size. Check surface discretization, normals and both meshes. See `abaqus-elements-mesh`.
5. For considerable sliding or rotation consider `nlgeom=ON`, `sliding=FINITE`. For small motion and deformation consider `sliding=SMALL`.
6. For continued failure inspect residuals, contact extent and penetration. Justify any stabilization and check dissipation histories and target sensitivity, not only `abq verify` summaries.

## Interpret results

- Screen with `abq odb job.odb --vars U,RF,CPRESS,S`. Check actual field keys, pair and positions. Never assume the first field is the desired pair.
- Balance the selected body in the specified direction. Sum reactions separately by support or reference point and include other loads and necessary inertia. Use `abq odb job.odb --set SET_NAME --vars RF`.
- Axisymmetric reactions are full-circle totals. Plane stress/strain reactions correspond to section `thickness` in `HomogeneousSolidSection`.
- Estimate half-width from nodes only for a single symmetric patch and report resolution. Assess voids, local opening and multiple patches regionally rather than inferring continuous contact from the farthest node.
- Where applicable compare integrated pressure and transferred force, specifying direction, extent and friction. Confirm geometry, materials and boundaries before Hertz comparisons.
- For zero pressure, first check whether closure is expected and confirm variable availability, step/frame and pair.

## Tie

```python
m.Tie(name='PadTie', master=a.surfaces['BeamTop'], slave=a.surfaces['PadBottom'])   # Choose the finer side as secondary
```

Check intended region, actual tied nodes, adjustments and warnings. Never enlarge tolerance to span a gap merely to remove warnings or tie across intended voids. Confirm changes in extent. Avoid a displacement constraint on the same secondary node already governed by Tie.
