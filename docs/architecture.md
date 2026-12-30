# Architecture and responsibilities

One agent running in DSH drives the default workflow. A foundation model provides language understanding and reasoning. The 19 core skills are task instructions read as needed. Changing the model does not create additional agents or change the physical role of the Python tools.

## Three functional modules

| Module | Inputs → outputs | Responsibility and implementation |
|---|---|---|
| M1 · Domain knowledge and skills | Methods, reviews and optional historical models → profiles, rules, reference cases and limits | See [knowledge construction](knowledge_construction.md). At runtime the agent reads [skills](skills.md) and the [knowledge map](../knowledge/knowledge_map.md). `cmd_cases` retrieves cases. `cmd_library` searches [historical profiles](model_library.md) only within the specified scope. |
| M2 · Decision-making and task planning | Brief, known conditions, M1 evidence and execution feedback → modeling plan, job dependencies, scripts and revisions | The engineer confirms assumptions. The agent plans under the [global instructions](../AGENTS.md), `fea-model-intake` and `abaqus-plan`. No Python controller hard-codes the full sequence for every task. |
| M3 · Finite element modeling and simulation | Scripts, parameters, INPs, approvals and upstream results → job status, ODBs, summaries and verification records | The [command interface](../tools/abq/abq.py) runs scripts, checks, submits and extracts. [Underground tools](../tools/underground/README.md) convert specified data formats. [Batch tools](../tools/batch/abq_batch.py) organize variants. Abaqus solves the physical problem. |

**Control and data travel differently.** The engineer gives M2 a goal. M2 selects evidence from M1 and invokes M3. M3 returns diagnostics to inform M2. Scripts or the solver transfer reactions, displacements and temperatures directly. Model-generated text must never substitute for numerical fields. Approval, evidence checks and knowledge reuse apply throughout.

## Two cross-cutting mechanisms

### C1 · Collaboration and engineering oversight

Routine oversight includes confirming the brief, reviewing assumptions, approving each current INP and judging engineering conclusions. Additional interventions include direction, methods, implementation details or direct edits when the agent cannot resolve a problem. Record these separately when assessing autonomy. Routine approval is not corrective intervention. At inception the engineer may waive physical validation project-wide. If required, only the engineer can decide the outcome.

In the [preview service](../tools/preview/preview_server.py), `get_model` parses inputs and `save_review` saves comments. `review_entry` and `gate_check` check the current input under human approval. The [DSH plugin](../dsh-plugin/abq-gate/index.js) requires separate installation. Command-line configuration checks cannot prove it loaded. See [approval](preview_guide.md).

### C2 · Feedback, verification and experience reuse

| Information | Destination | Interpretation |
|---|---|---|
| Script errors, solver logs and rejection comments | Current model or plan | The agent proposes corrections. The engineer confirms changed key assumptions. Repeating a fixed action is not replanning. |
| Numerical screening, warnings and task-specific evidence | [Verification records](verification.md) and dependent stages | M2 designs checks; M3 checks records and versions. The agent explains warnings and refers unexplained significant anomalies and changes in criteria to the engineer. Software cannot sign off physical conclusions. |
| Quantities from a completed stage | Later models or engineering assessment | Transferring values by an established rule is numerical data transfer. It becomes decision feedback only when it changes the plan or choice of action. |
| Problems and remedies | Active experience after separate review | In the [experience tool](../tools/abq/abq_experience.py), `capture` stores observations, `approve` records reviews, `find` retrieves and `approved_hints` filters hints. No model weights change. |

## Two levels of application

1. **New model:** specify the route and stage acceptance criteria before generation, review, solution and verification. See the [workflow](workflow.md).
2. **Parametric study:** starting from a verified baseline, the agent writes a task-specific generator. The scheduler passes parameters and manages approvals and queues. Attribute engineering choices in the script separately from generic scheduling functions.

Comparing foundation models and running a batch driven by one model are different experiments. Batch variants are not independent agent decisions. Solver completion rate is not physical accuracy.

## Design trade-offs

| Decision | Reason | Limitation |
|---|---|---|
| Flat skill directory indexed in five groups | Stable discovery paths without assuming recursive DSH discovery | Selection depends on descriptions and context. Different models may act differently. |
| Both modeling routes deliver INP | Common checks, preview and approval | Reviewing a deck cannot establish the validity of external inputs or physical assumptions. |
| One batch entry point | Mesh, time-step and parameter studies share individual approval, verification, rechecks and version records. [Workspace policy](../tools/abq/abq_policy.py) sets limits across single jobs and batches. | Legacy `sweep` only explains migration. The researcher or agent supplies recipes and parameters. No automatic command conversion. |
| Staged scheduling with optional multiple sources | M2 specifies data roles, sources and uses. M3 [binds files and versions](../tools/batch/batch_sources.py) and checks again at approval. | Additional reads cost time. Tools do not infer dependencies, fit interfaces or determine sharing conditions. Task scripts perform mapping. |
| Separate active experience and archives | Avoid introducing later knowledge into other tasks by default | Historical reviews still need contemporaneous instructions, knowledge versions and conversations. |
| Optional historical library, independent methods, skills and cases | Search by group, start from scratch or use other teams' groups. The authors' library is not a validation set. | Missing originals and states cannot be recovered. Derived materials require their own review. |

Preview and approval are local only. Remote tunnels, historical run ledgers, standalone evaluators and tools for other solvers are excluded. The edited framework changes instructions, tools and data interfaces, not Abaqus solution algorithms. Earlier forwarding of an ODB instance argument did not imply complete filtering. See [limits](limitations.md).

[Manual multi-model allocation](optional_dispatch.md) is a separate option. It changes who provides some drafts or advice, not who calls tools, approves inputs or decides physical validation. It is not performance evidence from the original experiments.
