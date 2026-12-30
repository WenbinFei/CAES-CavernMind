# From historical finite element models to domain skills

## Building knowledge is separate from using it

Six groups of CAES models previously developed by the authors informed engineering methods. According to the authors' account, CAE models, INPs, Python scripts and ODBs were made available during development. A language model analyzed material and produced the initial skill summaries largely autonomously. This describes knowledge preparation, not a pipeline run before each task or training or fine-tuning on six model groups.

**Runtime does not require the originals.** Methods and skills stand alone. The [library](model_library.md) contains six anonymized method profiles without project files. Source checks in steps 1 and 2 below require separately authorized complete groups. Summaries alone are insufficient. Access depends on both installed material and permission.

**Evidence limits.** Original extraction conversations, full prompts, file access histories, original ODBs and individual expert sign-offs are not supplied. Do not infer that every ODB was parsed, every rule independently validated or all 19 skills derived from these models. The following review procedure explains the current material rather than reconstructing historical exchanges.

## Review a method

| Step | Question | Evidence |
|---|---|---|
| 1. Locate | Which model group and job? Original or derived input? | `source_dir`, `source_file` / `source_files`, `derived_inp`. An INP exported from a CAE model is not another model. |
| 2. Record facts | What does the input define and what is actually referenced? | Profile `geometry`, `mesh`, `materials`, `steps` and authorized source decks. Defined materials need not all be used. |
| 3. Determine scope | What transfers and what must be established again? | `transferable`, `do_not_copy`, `open_questions` and authorized job records. Retain counterexamples, failures and uncertainty. |
| 4. Organize | Where is the principle maintained and how is it used? | The [knowledge map](../knowledge/knowledge_map.md) connects methods, skills and cases. Methods specify applicability. Skills guide selection, action and checks. |
| 5. Reassess | Are geometry, loads, units and target responses compatible? | Record the rationale and parameters to revise. Select a benchmark, independent estimate or sensitivity analysis. Otherwise change methods or ask for confirmation. |

## Example: two thermomechanical dependencies

Operation may import mechanical state from construction and temperatures from heat transfer. Identify the two sources independently. Check instances, spatial correspondence and timelines. Do not copy job names, temperature curves or unconfirmed material identities.

See [multistage dependencies](../knowledge/methods/multi_stage_dependencies.md) and [temperature transfer](../knowledge/methods/thermal_transfer.md). `caes-cavern` directs the agent to `thermal-field-transfer` when appropriate. A declaration in the input does not establish successful import or engineering validity. For independent comparisons review [B05 scope](../cases/benchmarks/b05_caes_lined_cavern/README.md).

## Preserve new evidence

For each entry record `source model and file → direct observation → transferable practice → conditions and exceptions → method and skill → checks and gaps`. Cite exact conversation or script locations where available. Mark missing evidence as unverified rather than reconstructing it as historical fact. Initial domain skills differ from individual experience records approved by the engineer after execution.

Preserve contemporary instructions, knowledge versions, model configuration, brief and interventions for comparative experiments. Later documentation, experience and fixes cannot establish earlier capabilities. Check original and derived materials against the [release checklist](limitations.md) before disclosure.
