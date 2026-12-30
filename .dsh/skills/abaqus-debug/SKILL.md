---
name: abaqus-debug
description: Investigate job failures, nonconvergence and unexpected results from evidence. Propose corrections and checks without automatic resubmission.
---

# Diagnosis

**Collect evidence before editing.** Preserve inputs, warnings, logs and completed results. Distinguish process, solver and verification states. Test one hypothesis at a time. Do not seek a pass by repeated submission or relaxed criteria.

## Read the evidence

Compare `abq status job` with the actual process and current logs. Locate errors, warnings and residuals. Do not resubmit uncertain jobs. Supplement missing evidence for completed jobs first. For batches distinguish recheck, resume and retry under `abaqus-batch`.

## By symptom

### Data check fails before solution

- Inspect names and findings with `abq check job.inp` for missing sets, surfaces, materials, amplitudes and instances. Check part sets referenced as assembly sets and empty `getByBoundingBox` selections.
- Check density for dynamics, modes and gravity, and `*Plastic` starting at zero plastic strain where applicable. Look for unassigned sections and missing section materials.
- Check output availability by material, element and step. Temporary output reduction must not remove mandatory production checks.

### ZERO PIVOT / NUMERICAL SINGULARITY

Locate the reported node, degree of freedom, constraint conflicts and connectivity. Check:

1. Free rigid motion from wrong sets or instances, missing Tie or contact.
2. Initial gaps allowing motion before contact. Determine design intent before changing control or adding seating steps.
3. Free beam or shell rotations, including axial or out-of-plane motion.
4. Missing planar translation or rotation constraints.

If unresolved, propose an independent low-order modal diagnosis. Run only when applicable and approved. Compare modes with expected motion.

### NEGATIVE EIGENVALUE

If accompanied by zero pivots start above. Check instability, softening, contact opening and constraints. Explain proposed solution-route changes and obtain engineer confirmation. Even if converged, assess warning location, duration and impact.

### Repeated cutbacks, TOO MANY ATTEMPTS or increment below minimum

1. Check load, displacement, modulus and density scales with `abq check` and `abq units`.
2. Locate residuals at contact, loading, restraint or softening zones. Compare deformation and state output before changing loads.
3. Check whether large rotations or strains require `nlgeom=ON`, or buckling appears after enabling it.
4. Check excessive `initialInc` (illustrative nonlinear start 0.01–0.1) and insufficient `maxNumInc`.
5. Inspect nonmonotonic `*Plastic` tables and continued loading after a flat final slope. Perfect plasticity may reach a physical capacity limit.

Propose simplifying one of contact, constitutive response or geometric nonlinearity at a time in separate copies. Explain changed assumptions and request diagnostic permission first. Simplified convergence is a clue, not a production result.

### Element distortion or negative volume

At startup inspect connectivity order, geometry and initial quality. Mid-run check deformation, loads and units. For true large deformation consider refinement, better initial shapes and, in explicit analysis, adaptive meshing.

### Explicit analysis

For small stable increments check tiny or flat elements, stiffness damping β>0 and high stiffness with low density or unit errors. For excessive `deformation speed to wave speed` check loading rate and units. See energy checks in `abaqus-dynamics`.

### Memory or licensing

Check process, resource use, licenses and logs. Stop for unresolved causes, a running original job or uncertain termination. After recovery confirm rerun necessity and permission. Never automatically retry after a fixed delay.

## Completed but far from the estimate

Use numeric evidence in this order:

1. Match estimate assumptions: slenderness, small deformation, plane stress or strain and boundaries.
2. Check consistent units across `abq check` material values, √(E/ρ), dimensions and loads.
3. Compare support reactions, loads, weight and required inertia for the same body and direction. Check sets, surfaces, duplicates, signs and units.
4. Overconstraint stiffens; underconstraint allows soft or rigid modes. Inspect `abq render job.inp` or preview.
5. Check locking, hourglassing (`abq verify` ALLAE/ALLIE) and coarse stress concentrations. With permission compare one refinement or changed element. See `abaqus-elements-mesh`.
6. Check step, frame, position and integration point versus node. See `abaqus-postprocess`.
7. For factors of 2, 4, 2π or 1000 check symmetry fractions, full axisymmetric resultants and units.

Recheck corrected inputs. Confirm changed assumptions before editing and submit the current version for fresh approval before reruns. Report residual differences and evidence. Never tune results to a reference.

## Approved experience

Search `abq learn search <error-keyword>` for reviewed analogies. Compare elements, materials, contact, steps, software version and boundaries. Routine handling records local observations only. Do not initiate reviews or invoke `pending` to solicit approval. Only explicit `总结经验` activates `abaqus-experience` to review available conversation and local evidence and propose candidates. Unapproved candidates are clues only. Never invoke `abq learn approve` without explicit user approval.
