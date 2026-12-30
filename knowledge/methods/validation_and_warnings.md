# Solve status, warnings and engineering validation

Keep evidence by job, stage and version. A profile suggests a method. An input declaration, execution record, field comparison and engineering decision answer different questions.

## 1. What the evidence supports

| Evidence | Report | Do not infer |
|---|---|---|
| CAE export, INP and static checks | Input and structural checks performed | Successful solve |
| Exit status, logs and actual steps/frames | Completion or stopping point and consistency of evidence | Full completion from ODB existence alone |
| Current output and independent comparison | Specific quantities, positions, cases and errors | Acceptance of other stages or the project |
| Explicit engineering opinion | Exact wording and applicable scope | Acceptance from a waiver, pending decision or software PASS |

## 2. Address warnings in order

Retain original warnings and stages. Identify affected sets, instances, regions and times. Assess impact on study metrics. Record assumptions, checks and residual risks. Suspend affected delivery for unresolved issues that could change conclusions.

| Signal | Investigate first | Additional evidence |
|---|---|---|
| Thermal interruption or unchanged temperature | Completed interval, output frequency, boundaries and temperature source | Source and target temperatures and times, distinguishing covered and missing periods |
| Stress jump after import | Instance, material state, reference configuration and loading origin | Compare stress and displacement references at the same location in final upstream and first downstream frames |
| Penetration, adjustment or unexpected initial pressure | Normals, installation time, offset, correction and intended voids | Gaps before and after adjustment, contact state, local mesh and activation reactions |
| Stress jump across regions | Adjacent out-of-plane assumptions, materials, mesh and nodal averaging | Compare unaveraged components along the interface. Propose revisions and reruns if needed. Confirm assumptions and obtain permission and fresh approval first. |
| Zero flow or unusual pore pressure | Drainage, permeability dimensions, pore-pressure degrees of freedom and duration | Flux balance, pressure profile and timescale, not one warning alone |
| Unusual explicit response | Loading rate, mass scaling, contact and damage | Kinetic, internal and artificial energy by interval. Do not show percentages alone near a zero denominator. |

## 3. Report to the engineer

List variant and version, target, source, units and location, reference, deviation, warnings and effects, and decisions needed. Assess mesh, time step, boundary location and material sensitivity. Agreement among values with a common source is not independent evidence.

Record the initial A9 declaration under [verification rules](../../docs/verification.md). The engineer may waive physical validation for the entire project. Silence does not waive it. A waiver is not a pass. Only the engineer decides when validation is required. Human approval of every production INP, numerical and task checks remain mandatory.
