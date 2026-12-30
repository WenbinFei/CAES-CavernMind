---
name: abaqus-postprocess
description: Extract ODB fields, sets and probe histories. Check instances, locations, steps, frames and units. Use abq odb or task-specific abq python scripts for result files and images.
---

# Read results, render and write files

Follow [setup](../../../docs/installation.md) to check working directory, input and ODB versions. With `abq python` declare every expected file with `--expect`. Stop on missing or stale output, nonzero exit or uncertain provenance. Never supply old values. Follow [verification](../../../docs/verification.md). Extraction is not a physical conclusion.

## Define scope before selecting a command or script

```
abq odb job.odb                                  last-frame extrema and locations, reaction and applied force totals, energy and frequencies
abq odb job.odb --instance ROCK-1               instance field summary; does not limit coordinate probes
abq odb job.odb --vars U,S,RF                    selected fields only
abq odb job.odb --step Load --frame 5            step/frame of field summary, not all histories
abq odb job.odb --sets                           list sets, sizes and assembly or instance ownership
abq odb job.odb --set FixEnd --vars RF,U         set sums for RF/CF, means and ranges otherwise; list small node sets individually
abq odb job.odb --set FixEnd --series RF         framewise totals (RF/CF) or means (U/S etc.) for curves and histories
abq odb job.odb --probe 0.25,0.005,0.005 --series S,U,V     history at nearest node or element
abq odb job.odb --full                           all tensor invariants and available field names in this frame
```

Repeat or combine `--set` and `--probe`. When specified only those selections are shown. History output displays leading and trailing rows and column extrema with times. Full data are in `job.summary.json`. Set names are case-insensitive. Create named sets at modeling time for load points, supports, averaging faces and monitoring points. Names are more reliable than coordinates.

**Before production extraction** check [scope](../../../docs/commands.md), instance, labels, step/frame and location. Probes search the entire assembly even with `--instance`. Opposite interface points can coincide. Prefer verified named sets or explicit instance and label selection in task scripts. Verify cycle intervals independently.

- **U:** maximum magnitude is the largest vector norm and its node. Component ranges are signed minima and maxima.
- **RF / CF / RM:** distinguish reactions, concentrated forces and reaction moments. Sum algebraically over the selected region. Include distributed loads, gravity, inertia and other actions in equilibrium. If both ends are restrained with zero net reaction, use `--set SUPPORT` separately. Global positive and negative sums represent transferred force only for consistent nodal signs. Quadratic restrained faces such as C3D20R and CPS8R can have both signs.
- **S:** distinguish integration points, extrapolated element nodal values and nodal averages. State location and processing and check mesh sensitivity. Extrapolation is not independent truth.
- **Direction:** tension positive. Principal extrema are not specified directional stresses. For axisymmetry check component conventions. For other 2D/3D caverns verify local orientation rather than assuming a global component is circumferential from axis alignment.
- **Frequency:** list modes in Hz for second-based units. For linear buckling multiply eigenvalue by reference load. Normalized eigenmode frame displacements are not physical histories.
- **Energy:** summaries screen only; see `abaqus-dynamics`. For displayed zeros inspect raw data, units, precision and availability. Neither missing values nor rounding imply physical zero.

## Result files

Use only current production ODBs or traceable exports. Follow specified keys and units, read files back and check fields, numeric types and provenance. Keep variants separate and preserve prior results. Theory, estimates and trials cannot substitute for production responses.

`job.summary.json` covers the current extraction only. Read existing keys such as `fields.RF.sum.RF2` after confirming source, scope and precision. Archive separate summaries and commands for repeated queries. Return to the ODB for missing fields, ambiguity or insufficient precision. Do not pad zeros.

## Detailed ODB access

In an independent task directory, this example reads `job.odb`, assumes the final `Load` frame and unique `TIP` and `FIXEND` sets at a single level. Adapt steps, frames, sets and components. `abq python post.py --expect result.json` applies only to that script and filename.

```python
from odbAccess import openOdb
import json

def find_set(asm, name, instance=None):
    # Restrict to a named instance when supplied. Never pick the first match.
    holders = ([asm.instances[instance]] if instance is not None else
               [asm] + [asm.instances[k] for k in asm.instances.keys()])
    matches = [h.nodeSets[k] for h in holders for k in h.nodeSets.keys()
               if k.upper() == name.upper()]
    if len(matches) != 1:
        raise ValueError('Expected one node set: %s; found %d' % (name, len(matches)))
    return matches[0]

odb = openOdb('job.odb', readOnly=True)
try:
    asm = odb.rootAssembly
    fields = odb.steps['Load'].frames[-1].fieldOutputs
    tip = fields['U'].getSubset(region=find_set(asm, 'TIP'))
    support = fields['RF'].getSubset(region=find_set(asm, 'FIXEND'))
    u2 = [float(v.data[1]) for v in tip.values]
    rf2 = [float(v.data[1]) for v in support.values]
    if not u2 or not rf2:
        raise ValueError('Missing displacement or reaction data')
    result = {'tip_u2_mean': sum(u2) / len(u2), 'reaction_y': sum(rf2)}
finally:
    odb.close()
with open('result.json', 'w') as f:
    json.dump(result, f, allow_nan=False)
```

Extract contact pressure separately. List available field names, then check full contact pair, instance and position. While the database is open, use the confirmed `frame` and replace the example key with the complete verified key. Stop if unmatched. Never select the first field blindly.

```python
cp = 'CPRESS   ASSEMBLY_BLOCKTOP/ASSEMBLY_PUNCH'
if cp not in frame.fieldOutputs.keys():
    raise KeyError(cp)
pts = []
for v in frame.fieldOutputs[cp].values:           # scalar field: v.data is a number
    if v.data > 0.0:
        xyz = v.instance.getNodeFromLabel(v.nodeLabel).coordinates
        pts.append((v.instance.name, int(v.nodeLabel), tuple(xyz), float(v.data)))
```

Check release-specific objects and interfaces:

| Problem | Symptom | Alternative |
|---|---|---|
| `step.frames[1:]`, `fo.values[:10]` | ODB sequence slicing unsupported | `for i in range(1, len(step.frames)): fr = step.frames[i]` or slice `list(step.frames)` |
| Raw `v.data[0]` in `json.dump` | Not JSON serializable | `float(v.data[0])` or `[float(x) for x in v.data]` |
| `fo.position`, `fo.location` | FieldOutput missing attribute | `fo.locations[0].position` or `v.position` |
| `fo.components` | Same | `fo.componentLabels` |
| `v.node`, `v.coordinates`, `v.location` | FieldValue missing attribute | `v.nodeLabel` and `v.instance.getNodeFromLabel(v.nodeLabel).coordinates` |
| `inst.nodes.label`, `inst.nodes.coordinates` | OdbMeshNodeArray missing attribute | `for n in inst.nodes: n.label, n.coordinates` |
| `frame.number`, `step.increments`, `odb.jobName` | Missing attribute | `frame.frameId`, `frame.frameValue` (step time), `frame.incrementNumber`, `frame.description`, `odb.name` |
| Missing or ambiguous set | Wrong name, level or instance | `abq odb job.odb --sets`, `find_set(asm, name, instance)` or `asm.nodeSets` for assembly sets |
| `inst.elemSets` | Missing attribute | `inst.elementSets` |

- For Python 2.7 use ordinary string keys, print statements or single-argument parenthesized print. For Chinese text declare `# -*- coding: utf-8 -*-` on line one.
- Use `abq api getSubset` with a local index or check target release documentation. Do not invent interfaces.
- For a path, sort nodes of a predefined set by coordinate before export.
- The [beam example](read_odb_example.py) uses `MIDBOTTOM`, `FIXEND` and the last frame of the last step. Check compatibility with the model and interpreter. Do not apply directly to multistage projects.

## Rendering

```
abq render job.odb --var S                        Mises contour on automatically scaled deformation
abq render job.odb --var U --comp U2 --view Front displacement component
abq render job.odb --var S --inv "Max. Principal" maximum principal stress
abq render job.odb --var U --step Modes --frame 2 second mode shape
abq render job.inp                                pre-solve mesh with boundaries, loads and constraint symbols
```

Inspect legend, units, frame, deformation scale and extrema locations. Disclose when visual inspection is unavailable. `--undeformed` suppresses deformation. `--scale` sets magnification.

## Common extraction errors

| Error | Correction |
|---|---|
| Ignoring or exclusively using `frames[0]` | Check inherited state and target frames at actual physical times. |
| Implicit step choice in multistep work | Specify `--step NAME`. |
| Global peak for a local response | Avoid accidental restraint-edge peaks. Verify instance, set, direction and physical location. |
| Comparing an integration point directly to theoretical surface stress | Document locations and discretization errors. Check extrapolation separately. |
| Multiplying all symmetry results | Restore only additive totals with correct directions and symmetry fractions. |
| Treating axisymmetric reactions as per radian | These are full-circle totals. Avoid a 2π error. |
| Too few explicit frames | Increase `numIntervals` or request history output to resolve peaks and arrivals. |
| Treating eigenmodes as physical displacements | Use static or dynamic frames for actual motion. |
