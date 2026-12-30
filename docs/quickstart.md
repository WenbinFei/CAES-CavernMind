# From an engineering request to an input awaiting review

Start with B02, a quarter model of a thick-walled cylinder. Inspect pressure, boundaries and mesh. **Stop after checking the input. Do not start the solver.** Open the DSH workspace as described in [setup](installation.md) and send the following prompts separately. For scripts alone use the [equivalent exercise](case_guide.md).

## 1. Discuss the plan

> Reproduce the fine B02 plane-strain cylinder using the original geometry, material and SI units. Apply 4 MPa internally and leave the outer wall free. I need inner-wall radial displacement. Explain symmetry conditions, elements and sampling locations. Identify gaps that matter and wait for my confirmation before generating inputs.

Compare the response with the [case](../cases/benchmarks/b02_lame_lined_cavern/README.md). It should distinguish:

- **Given data:** radii 2.00 and 2.20 m. The radial wall thickness is 0.20 m, not the 1 m out-of-plane thickness. Linear elastic steel: Young's modulus 210 GPa, Poisson's ratio 0.30. Files use m, N and Pa, so pressure is 4,000,000 Pa.
- **Model and sampling:** constrain U1 at x=0 and U2 at y=0. Pressurize the inner arc and leave the outer arc free. Read U1 at the inner endpoint on the x-axis and U2 at the endpoint on the y-axis. Compare analytical and finite element displacements at corresponding locations.
- **Engineering decisions:** suitability of the example, deviation criteria and physical validation requirements. If the brief says only “4 MPa cavern pressure” without specifying B02, clarify geometry, materials, interfaces and loading. Do not replace rock and a multilayer lining with a steel ring by assumption.

Use [A9](../templates/modeling_requirements.md) at project inception. An explicit project-wide waiver needs no repeat questions. Silence leaves the requirement undeclared. This exercise does not choose for you. Only the engineer makes the final determination if validation is required.

## 2. Generate and check the input only

> Using the confirmed plan, create a new independent copy under work. Generate the fine INP using the case's system Python script. Perform static checks only. Report paths, node and element counts, loaded surface, restraints, output requests and issues. No data check, approval, solve or batch processing.

The agent copies the required scripts, runs generation and static checks and reports the actual directory. Inspect it:

| Item | Expected interpretation |
|---|---|
| `b02_lame_ring.inp` | 715 nodes, 640 CPE4 elements, 64 circumferential divisions and 10 radial layers. Inspect `INNER`, `SYM_X`, `SYM_Y`, `LOAD` and outputs `U`, `RF`, `S`. |
| `b02_lame_ring_meta.json` | Generation parameters and analytical estimates. About 0.380 mm is the **Lamé analytical displacement**, not an Abaqus result. |
| Check summary | Explain issues, correct and recheck. Stop on an existing directory, contradictory conditions or unclear provenance. Do not overwrite. |

**End of exercise.** There should be no new ODB, solve receipt or `b02_results.json`. No historical B02 results are supplied. Do not fill gaps with tables from other jobs.

## 3. Request a real run separately

> Prepare this B02 input for my review. Report checks and proposed comparisons first. Wait for my approval in the preview. After the solve, report completion, numerical checks, deviations of both endpoint displacements from theory, warnings and open issues separately.

1. Check the solver, license, DSH plugin and [local preview](preview_guide.md) in an authorized environment. The engineer reviews this INP and gives reasons for rejection. Resubmit after edits. Chat confirmation of a plan is not approval to solve.
2. After approval the agent submits via the tools. Inspect the current `.odb`, `.runinfo.json`, postprocessed `b02_results.json` and `.verify.json`. `PASS` covers only checks actually performed. Explain each warning. Stop dependent jobs on `REVIEW`, `FAIL`, incomplete work or mismatched provenance. Follow [verification rules](verification.md) to obtain evidence or an engineering decision.
3. Compare both displacements in the last `LOAD` frame separately with the inner-wall prediction. The original stress table approximates radius by element centroid. It is neither an exact wall check nor a pointwise integration-point comparison. For strict comparisons extract actual positions and corresponding stresses.

## 4. Replace the exercise with a cavern brief

> I have a lined cavern brief and want deformation under operating pressure. Discuss the approach only. Do not read the historical library or generate files. Which known conditions support your choices? What could change the plan?

Look for three decisions without naming skills:

1. **Geometry.** Do target locations or defects vary axially? If evidence for a 2D simplification is lacking, list gaps rather than reusing the B02 ring.
2. **Construction and operation.** Identify the geometry and mechanical state at support activation. Distinguish intended voids from unintended interference. Do not prescribe a release fraction, number of reaction jobs or correction count.
3. **Fields.** Trace mechanical and thermal states separately, including transfer times and comparison quantities. Let the task and boundaries determine whether thermal analysis is needed.

The deliverable is known inputs and sources, decisions to confirm, stages and dependencies, and verification evidence, not an INP. Review against the [domain skill](../.dsh/skills/caes-cavern/SKILL.md) and [workflow](workflow.md). The engineer confirms key assumptions.

## 5. Choose the next conversation

- **No old model or partial records:** plan from the brief. Before reuse, identify authorized groups and whether source files may be read. See the [optional library](model_library.md).
- **Verified baseline and parameter study:** explicitly request `批量处理` (batch processing). Ask the agent to adapt the script, prepare a parameter table and identify invariants. See [three wall thicknesses](../cases/benchmarks/b02_lame_lined_cavern/parametric/README.md). Establish a qualified single model first.
- **Multilayer example:** ask “Using [B05](../cases/benchmarks/b05_caes_lined_cavern/README.md), distinguish pressure distribution, steady temperatures, field transfer and quantities without independent validation. Do not model yet.” This does not validate transient damage, contact or gas tightness.
- **Multiple dependencies:** ask “If operation needs construction state and temperature, which inputs are read at generation and which at solve time?” Discuss [stage dependencies](../knowledge/methods/multi_stage_dependencies.md) first. Do not transmit real project data without permission.
