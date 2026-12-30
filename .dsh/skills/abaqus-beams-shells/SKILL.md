---
name: abaqus-beams-shells
description: Model beams, trusses, plates and shells. Check section orientation, connections, boundaries, loads, internal forces and moment outputs.
---

# Beams and shells

## Beam sections and restraints

```python
s = m.ConstrainedSketch(name='frame', sheetSize=20.0)
s.Line(point1=(0.0, 0.0), point2=(0.0, 3.0))                # Wire sketch: each line represents a member
s.Line(point1=(0.0, 3.0), point2=(4.0, 3.0))
fr = m.Part(name='Frame', dimensionality=THREE_D, type=DEFORMABLE_BODY)
fr.BaseWire(sketch=s)                                        # Sketch in the part x-y plane

m.RectangularProfile(name='Rect', a=0.2, b=0.4)              # a along section axis 1 and b along axis 2
m.BeamSection(name='BeamSec', integration=DURING_ANALYSIS, profile='Rect', material='Steel', poissonRatio=0.3)
region = fr.Set(name='AllBeams', edges=fr.edges)
fr.SectionAssignment(region=region, sectionName='BeamSec')
fr.assignBeamSectionOrientation(region=region, method=N1_COSINES, n1=(0.0, 0.0, -1.0))   # mandatory
fr.seedPart(size=0.25)
fr.setElementType(regions=(fr.edges,), elemTypes=(mesh.ElemType(elemCode=B31, elemLibrary=STANDARD),))
fr.generateMesh()

feet   = a.Set(name='Feet', vertices=fi.vertices.getByBoundingBox(yMax=TOL))    # Supports are vertex sets
girder = a.Set(name='Girder', edges=fi.edges.getByBoundingBox(yMin=3.0 - TOL))
m.EncastreBC(name='FixFeet', createStepName='Initial', region=feet)
m.LineLoad(name='Udl', createStepName='Load', region=girder, comp2=-20.0)       # force per unit length, global direction
m.fieldOutputRequests['F-Output-1'].setValues(variables=('S', 'U', 'RF', 'SF'))  # SF also returns SM
```

- `n1` approximates section axis 1 and must not be parallel to any beam axis. Axis 2 follows beam axis × n1. Rectangle dimension `a` lies along 1 and `b` along 2. For bending about 1, depth is `b`. For an x-y frame with `n1=(0,0,-1)`, in-plane bending depth is `b`. Reversing width and depth changes stiffness by a factor (h/b)².
- Other profiles: `CircularProfile(name, r)`, `PipeProfile(name, r, t)`, `IProfile(...)`, `BoxProfile(...)`. Query e.g. `abq api CircularProfile`.
- Choose `B31`, `B32` or `B33` for shear deformation, beam theory and targets. Check discretization near changing loads and steep force gradients. Fixed counts do not guarantee accuracy.
- A 3D beam node has six degrees of freedom. Fix all with `EncastreBC`. For a pin restrain translations with `DisplacementBC(u1=0.0, u2=0.0, u3=0.0)` and leave rotations free. Prevent free axial spin and out-of-plane rigid motion of straight 3D beams. Planar problems can constrain u3, ur1 and ur2 throughout.
- For `dimensionality=TWO_D_PLANAR` and `B21`/`B23` only u1, u2 and ur3 are active. No section orientation is needed.
- Use `LineLoad` for force per length, concentrated force on vertex sets and `Gravity` with density for weight.
- `RF` gives support reactions including `RM` reaction moments when applicable. `SF1` axial, `SF2`/`SF3` shear, `SM1` and `SM2` bending about local axes 1 and 2, `SM3` torsion. Inspect `abq odb job.odb --vars U,RF,RM,SF,SM`. Beam `S11` is axial section-point stress. Check extreme bending at outermost section points or with M·c/I.
- Trusses: `m.TrussSection(name='T', material='Steel', area=A)` and `T3D2`. Segment for connections, loads and objectives.

## Shell sections and thickness

```python
s = m.ConstrainedSketch(name='plate', sheetSize=20.0)
s.rectangle(point1=(0.0, 0.0), point2=(2.0, 1.0))
pl = m.Part(name='Plate', dimensionality=THREE_D, type=DEFORMABLE_BODY)
pl.BaseShell(sketch=s)                                        # midsurface with +z normal
m.HomogeneousShellSection(name='ShellSec', material='Steel', thickness=0.02, numIntPts=5)
pl.SectionAssignment(region=pl.Set(name='AllFaces', faces=pl.faces), sectionName='ShellSec')
pl.seedPart(size=0.1)
pl.setElementType(regions=(pl.faces,), elemTypes=(mesh.ElemType(elemCode=S4R, elemLibrary=STANDARD),))
pl.generateMesh()

edges = a.Set(name='PlateEdges', edges=pi.edges)
m.DisplacementBC(name='SimplySupported', createStepName='Initial', region=edges, u3=0.0)   # simple support: restrain deflection only
top = a.Surface(name='PlateTop', side1Faces=pi.faces)        # side1 = positive normal side (SPOS), side2 = negative normal side (SNEG)
m.Pressure(name='Q', createStepName='Load', region=top, magnitude=5.0)   # positive pressure acts into this side, opposite to the normal
```

- For simple support restrain edge deflection only (u3 here), leaving rotations free. Remove in-plane rigid motion minimally, e.g. u1 and u2 at one corner and u2 at another. Extra edge restraints artificially reduce deflection. For clamping restrain all six edge DOFs.
- Use `XsymmBC`/`YsymmBC` to include appropriate rotations.
- Geometry is the midsurface. Assign thickness in the section. `numIntPts=5` defines through-thickness integration. Consider 5–9 for material nonlinearity.
- `S` varies across section points. Bending peaks at outer surfaces. `abq odb` reports extrema across section points. Check σ = 6M/t².
- Small-deflection theory assumes displacement much less than thickness. Near thickness use `nlgeom=ON` for membrane stiffening. For classical linear thin-plate comparison keep `nlgeom=OFF`.
- Verify deflection, moments and local stress convergence separately. Check pressure direction against normals with `abq check` and preview.
- Address rotational incompatibility at shell–solid and beam–shell connections using suitable `ShellToSolidCoupling` or coupling constraints, not shared nodes alone.

## Checks

Balance loads, reactions and moments in one coordinate system. State extent, direction and symmetry when integrating uniform loads. Compare with beam or plate theory. For discrepancies beyond a few percent inspect section orientation, over- or underconstraint, element theory (B31 includes shear unlike Euler beams) and mesh count. This is a diagnostic prompt, not an acceptance threshold.
