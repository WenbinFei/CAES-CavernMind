---
name: abaqus-dynamics
description: Check procedures, timescales, mass scaling, output frequency and energy histories in modal, buckling, implicit and explicit analyses.
---

# Dynamics and eigenvalue analysis

Check mass sources, density, units and added mass for inertia. Estimate the scale with √(E/ρ). Interpret frequencies in reciprocal time units, Hz when using seconds.

## Modes

```python
m.FrequencyStep(name='Modes', previous='Initial', numEigen=6)     # request desired modes, optionally one or two extra
m.EncastreBC(name='Fix', createStepName='Initial', region=base)   # define BCs in Initial
```

- Read frequencies via `abq odb job.odb`. Check step and mode/frame correspondence before `abq render job.odb --var U --step Modes --frame 1` or similar.
- Interpret near-zero modes against restraints, intended free motion and shapes. Symmetric sections may yield repeated bending pairs. Report the first n in solver order, identifying bending directions, torsion or axial motion.
- Check supports, section, shear and rotary inertia before beam comparisons. Do not presume a tolerance.
- Consider `C3D8I`, `C3D20R`, `S4R`, `B31`. Too few `C3D8R` layers can give spurious low modes. Use at least six linear elements per half-wave.

## Linear buckling

```python
m.BuckleStep(name='Buckle', previous='Initial', numEigen=3, vectors=10, maxIterations=300)
m.ConcentratedForce(name='Pref', createStepName='Buckle', region=top, cf2=-1.0)   # reference load
```

Critical load = eigenvalue × reference load; a unit reference gives the critical load directly in this example. For forward loading select the smallest positive eigenvalue. Negative values indicate reversed loading. Supports control effective length. Release pinned rotations. Use at least ten beam elements along a column.

## Implicit dynamics

```python
m.ImplicitDynamicsStep(name='Dyn', previous='Initial', timePeriod=1.0, initialInc=0.001, maxInc=0.01, maxNumInc=100000)
```

Select increments for highest relevant frequency, load variation and phase accuracy. Check solver increments and output intervals separately.

## Abaqus/Explicit

```python
p.setElementType(regions=(p.cells,), elemTypes=(mesh.ElemType(elemCode=C3D8R, elemLibrary=EXPLICIT,
                                                              hourglassControl=ENHANCED),))
T = 0.01
m.ExplicitDynamicsStep(name='Push', previous='Initial', timePeriod=T, nlgeom=ON)
m.SmoothStepAmplitude(name='Ramp', timeSpan=STEP, data=((0.0, 0.0), (T, 1.0)))         # smooth amplitude for gradual or quasi-static loading
m.fieldOutputRequests['F-Output-1'].setValues(variables=('S', 'U', 'V', 'PEEQ', 'RF'), numIntervals=20)
m.historyOutputRequests['H-Output-1'].setValues(variables=('ALLIE', 'ALLKE', 'ALLAE', 'ALLWK', 'ALLPD', 'ETOTAL'),
                                                 numIntervals=100)
m.DisplacementBC(name='Push', createStepName='Push', region=top, u3=-0.01, amplitude='Ramp')
m.VelocityBC(name='Hit', createStepName='Push', region=face, v1=1.0)                    # without amplitude: full value at onset (sudden)
mdb.Job(name=JOB, model='Model-1', explicitPrecision=DOUBLE_PLUS_PACK).writeInput(consistencyChecking=OFF)
```

- Estimate stable Δt ≈ smallest element dimension / dilatational speed, c = √((λ+2μ)/ρ), reducing to √(E/ρ) for ν=0. Estimate duration / Δt before starting. Reconsider mesh or duration above several million increments. A tiny element can control the entire job.
- For waves and impacts preserve real timing. Check speed, shortest wavelength, mesh and arrival. Sample for the event, not total frame count. Apply prescribed histories. Consider smoothing for quasi-static work but never turn real impact into slow loading.
- Before shortening duration or using mass scaling confirm applicability. Record target and actual increments and added mass. Check energy histories and matched sensitivity cases. A low ratio alone does not establish unchanged response.
- Justify damping and check stability effects. Never change damping for speed alone. Choose precision for error requirements and scale. Verify actual arguments. `abq run job --double` requires an applicable explicit job and approval.
- Set `numIntervals` or monitoring histories for the event and record available times. `abq odb job.odb --probe x,y,z --series S,U,V` searches the whole assembly. Confirm hits near interfaces per `abaqus-postprocess`.

## Energy: distinguish real dynamics and quasi-static objectives

`abq verify` screens available summaries, not every increment or cycle. See [definitions](../../../docs/commands.md). First inspect histories and sampling, then each step and cycle. Do not rely on ratios alone near zero internal energy.

| Quantities | Interpretation |
|---|---|
| ALLAE, ALLIE | Evaluate artificial versus internal energy with mesh and formulation. |
| ALLKE, ALLIE | Assess inertia for quasi-static work only. Do not impose the same threshold on real dynamics. |
| ETOTAL, external work and components | Explain drift from boundary work, loading and dissipation. Final values do not prove full balance. |
| ALLVD, ALLSD | Distinguish physical damping, material dissipation and stabilization. Compare sensitivity as needed. |

See `underground-validation`. Report denominator, interval, sampling and peak definition.
