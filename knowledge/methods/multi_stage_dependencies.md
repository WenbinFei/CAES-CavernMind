# Dependencies and execution order across INPs

Multiple decks can represent independent variants, attempts or genuinely dependent stages. Determine relationships from what each downstream job actually reads, not file order, repeated instance names or job numbering. Stage counts vary by project.

## 1. Work backward from the target response

Operation may need both end-of-construction state and transient temperatures. If thermal geometry follows construction deformation, also record the construction-to-thermal displacement source. Do not add this dependency for an independent thermal model. Distinguish replaying construction from inheriting a computed state.

## 2. Identify what transfers

| Quantity | Typical route | Minimum checks |
|---|---|---|
| Temperature | `*Temperature, file=...` | Source field, instance, time range and nodal coverage. No construction stress. |
| Material or structural state | `*Import, state=YES` or equivalent | Instance, library, reference configuration, material compatibility, inherited variables and first-frame response |
| Continuation | `*Restart, read` | Available restart files, compatible settings, step and increment. Writing is not reading. |
| Deformed geometry | Script reads coordinates or displacements | Reference position, increment definition, node mapping, application count and residuals |
| Loads | Reactions or justified equivalent loads | Side, coordinates, components, signs and applicability |
| Parameters only | Task script | Version, units and engineering confirmation. No state transfer. |

Record source job version, input identifier, step/frame, region, variable and purpose. Confirm using actual downstream outputs. Updating geometry and importing material state are separate decisions.

### 2.1 Values needed before input generation

**Load conversion.** Check provenance, instance, coordinates, units, side, step/frame and degrees of freedom under the [release method](stress_release.md). An existing nodal table and a dedicated reaction job are distinct sources. Neither implies the other.

**Deformation-driven geometry.** The previous interface may define the next layer's installation geometry. This is reference geometry processed by a task generator, not a state option of `*Import`. The following are checks, not an automatic fitting algorithm:

1. Identify source and target instances and surfaces, reference configuration, coordinate system, units, step and frame. Distinguish displacement from already deformed coordinates to prevent double application. For several sources identify target regions and order of use separately.
2. Check node correspondence for matching meshes. Otherwise record interpolation or matching and residuals. Coincident coordinates on distinct parts do not imply shared nodes. Preserve intentional voids and real gaps. Never eliminate a studied defect to resolve numerical interference.
3. Compare gaps, local mesh quality and installation response before and after correction, then check loaded contact evolution. Completion, continuous displacement or energy summaries alone cannot rule out unintended initial stresses.

### 2.2 Scheduler versus physical dependencies

`upstream_of` finds the nearest predecessor. `run_generator` adds `ABQ_UPSTREAM_JOB`, `ABQ_UPSTREAM_INP` and `ABQ_UPSTREAM_ODB` to `ABQ_PARAMS`. This is not a complete source list. Read explicitly declared roles from `ABQ_SOURCES`. Use `wave` for same-variant sources. Neither `needs_upstream` nor `scan_refs` checks instances, fields, frames or physical compatibility. See the [batch skill](../../.dsh/skills/abaqus-batch/SKILL.md).

### 2.3 Explicit sources and compatibility

Declare each role and use in stage `sources`. Ordinary parameters travel through `ABQ_PARAMS`. Load tables, displacement or geometry checkpoints are read at **generation**. Mechanical state and temperature histories may be imported from different predecessors at **solve time**. One source may feed several stages and a stage may have several sources. Rebuilding around a deformed geometry and replaying construction is not restarting from an intermediate state.

- **Shared data:** confirm original job, version, applicable parameters and units. Check nodal table instances, labels, coordinates, restraints and surfaces. Reassess after mesh or boundary changes. Reusable initial loads do not imply reusable states or temperatures.
- **Same variant:** if the thermal mesh follows end-of-construction displacement, operation must use the construction version behind that thermal field. Declare construction → heat deformation, construction → operation state and heat → operation temperature separately. Software cannot infer the first from the last two. Omit it for genuinely independent heat models.
- **Review scope:** a thermal field change affects its declared descendants. Shared geometry changes can affect several variants. The tool lists recorded file and chain impacts. The engineer judges whether mapping errors, material response and boundaries require reruns.

## 3. Execution and naming

### 3.1 Illustrative sequential analysis, not a fixed stage count

1. **Geometry, materials and mesh (Job-A):** export the INP only, without excavation.
2. **Geostatic balance, excavation and support (Job-B):** use geometry from A, not results.
3. **Heat transfer (Job-C):** use geometry from B; the thermal field may be independent.
4. **Thermomechanical cycling (Job-D):** read stress state from B and temperature from C.

Specify how operation inherits state or replays construction. Jobs in one CAE file do not automatically share states.

### 3.2 Names

- Indicate sequence and physical role, e.g. `t01_geo`, `t01_exc`, `t01_heat`, `t01_cycle`. Distinguish calculation versions within a variant.
- B05 uses `*Temperature, file=b05b_heat`. Check job directory, file type, actual name and step/increment range. This path convention is not universal.
- Preserve executed and delivered versions. Use new job names or task copies for reruns. For batches follow [recheck and retry rules](../../docs/verification.md).

### 3.3 Execution checks

Apply the [global rules](../../AGENTS.md) and [workflow](../../docs/workflow.md). Check all referenced files, completion and actual reads. Never mix unconfirmed outputs across variants. Complete and verify numerical predecessors before proceeding. Every production input still requires human approval.

## 4. Review after changes

After construction geometry changes, inspect related thermal meshes, loads and contact before assessing compatibility of operating input and state. If only a temperature history changes, trace downstream users. Mark each dependency as rerun required, reusable with rationale or awaiting an engineering decision.

## 5. Common failures

| Symptom | Likely cause | Action |
|---|---|---|
| `FILE ... DOES NOT EXIST` | Incomplete source or mismatched reference | Check variant, receipt, directory, file type and references. Stop on missing files. |
| Zero temperatures | Wrong file, frame, mapping or missing predefined field | Check actual source, region and timing. See [temperature transfer](thermal_transfer.md). |
| Zero stresses | Missing construction state or wrong location/frame | Check state source, materials, instances and frames. Temperature does not carry construction stress. |
| Penetration or interference | Upstream deformation but original installation contour, conflicting configurations, mapping or initialization | Recheck geometry and contact at installation under §2.1. Separate intended voids and accidental interference. State import does not replace geometry checks. |
| Overwritten job | Name or directory collision | Suspend references, trace provenance, use independent versions and resubmit for approval. |
| Changed upstream parameters without downstream update | No dependency version record | Record each INP hash and time. |
| Insufficient memory | Concurrency or resource estimate | Suspend dispatch, check `abq status` and reduce concurrency within authorization or switch to serial. |

## 6. Limits

[Batch source checks](../../tools/batch/batch_sources.py) cover declared sources and versions. They do not interpret fields, assess transfer accuracy or prove restart compatibility. Check solver transitions, contact, staged activation and material histories separately on small models. Stop affected stages when critical sources are missing.
