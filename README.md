# CAES-CavernMind

**An agent framework for finite element analysis of deep underground compressed air energy storage caverns**    
Contributors: Mr. Aohui Zhou, Prof. Wenbin Fei (wenbinfei@outlook.com; wenbinfei@hnu.edu.cn)    

**Introduction video**    
Click the figures below to watch        
[![Method Video](.//introduction/Part1-Method.png)](./introduction/Part1-Method.mp4)    
[![Results Video](.//introduction/Part2-Results.png)](./introduction/Part2-Results.mp4)


An engineer supplies a brief and the available evidence. A single agent in DeepSeek Harness (DSH) proposes a model, writes scripts and calls local tools. The engineer confirms key assumptions and approves each production input deck (INP) before Abaqus solves it. Deliverables may include scripts, input decks, output databases (ODBs), diagnostics and verification records.

After excavation, which geometry should the lining fit? Which stresses, displacements or temperatures should carry over into operation? [Domain knowledge and skills](knowledge/knowledge_map.md) help the agent identify these decisions. The [modeling plan](docs/workflow.md) specifies the files, sources and checks for each stage rather than imposing the same job sequence on every project.

> **Unpublished.** The authors have not yet cleared the six method profiles for disclosure. The base models for two application studies are intended for separate release and are not prerequisites. See [scope and limitations](docs/limitations.md).

## Choose a first task

| Goal | Start here | Stop here |
|---|---|---|
| Try the scripts without a model service | Set up [system Python](docs/installation.md) on Windows and follow the [PowerShell exercise](docs/case_guide.md) to generate the B02 thick-walled cylinder. | 715 nodes, 640 CPE4 elements, still unreviewed (`尚未审查`). No DSH or Abaqus required. |
| Ask the agent to do the exercise | Configure DSH and an authorized foundation model. Use [two separate prompts](docs/quickstart.md) to discuss the plan and then generate the input. | Inspect the INP and check summary. About 0.380 mm is an analytical displacement, not a solver result. |
| Discuss your cavern | Supply an authorized brief and adapt the prompt below. | Review known inputs, gaps, modeling choices and dependencies without generating files. |

> I need to analyze a deep underground CAES cavern. Extract the known conditions and their sources from the brief. Ask only about gaps that could change the plan. Explain how to model excavation, lining installation and operating pressure. Decide whether a temperature field is needed. Identify what must pass between stages and how to check it. Discuss only; do not build or solve.

Before any real run, check the [solver environment and human approval process](docs/installation.md). Accepting a plan does not authorize a solve. At project inception the engineer may explicitly waive physical validation for the entire project. Silence is not a waiver, and a waiver is not a pass. The engineer makes the final determination when validation is required. Input approval and numerical checks always apply.

## Contents

- Seven general reference cases and five specialist benchmarks. No historical solutions accompany the benchmarks. B04 covers excavation and support activation; B05 covers pressure and steady-state heat transfer in a three-layer cavern. They are not linked analyses.
- [Six anonymized method profiles](docs/model_library.md), without original models or derived tables. Planning from scratch is supported. Reusing a mesh or construction state requires separately authorized files and evidence.
- The [optional task allocation extension](docs/optional_dispatch.md) is off by default. Model weights and installers for DSH and Abaqus are not included.

## Reading paths

| Task | Read in order |
|---|---|
| Know when to intervene | [Quick start](docs/quickstart.md) → [Requirements](templates/modeling_requirements.md) → [Preview and approval](docs/preview_guide.md) |
| Assess what a case establishes | [12 cases](cases/README.md) → [Verification rules](docs/verification.md) → [Interpreting evidence](docs/knowledge.md) |
| Vary wall thickness after a successful baseline | [Three B02 variants](cases/benchmarks/b02_lame_lined_cavern/parametric/README.md) → [Single and batch workflows](docs/workflow.md) |
| Understand or extend the framework | [Architecture](docs/architecture.md) → [Agent instructions](AGENTS.md) → [19 core skills](docs/skills.md) → [Optional allocation](docs/optional_dispatch.md) → [Commands](docs/commands.md) |
| Trace knowledge or test the software | [Knowledge construction](docs/knowledge_construction.md) · [Knowledge map](knowledge/knowledge_map.md) · [Configuration](config/README.md) · [Software tests](tests/README.md) |

## Provenance and versioning

This translation follows the Chinese source edited after the experiments. Changes to requirements intake, skill selection, documentation and language can affect agent behavior. These instructions are not a transcript of the experimental prompts. Production projects, original ODBs, study-specific batch generators and session logs are excluded. The two editions share executable code; some diagnostics, interface labels and literal commands remain in Chinese.

CAES-CavernMind modifies DSH-Abaqus. The modification date, 2026-12-15, is not a release date. See [provenance and changes](THIRD_PARTY_NOTICES.md) and the [GNU GPL version 3](LICENSE). No formal framework version or citation has been assigned. The approval plugin has its own version number.
