# Software provenance and third-party components

## Upstream project and modifications

CAES-CavernMind is a modified version of **DSH-Abaqus**, not the original upstream distribution. The base code, general skills, tools and some cases originate there. The ZIP comment of `DSH-Abaqus-main.zip` is `8213380e84f5d930037f41a1d61bfaeb7d0db348`. The upstream README identifies GNU GPL version 3. The [full license](LICENSE), including the disclaimer of warranty and limitation of liability, is retained.

**Changes (prepared 2026-12-15):** organized CAES cavern knowledge, method profiles and skills; revised planning and human review guidance; extended staged jobs, batch dependency checks and benchmarks; updated layout, documentation and tests. See [architecture](docs/architecture.md). Manual task allocation is not part of the default workflow.

For [general cases](cases/README.md) C01–C07, `verified` records upstream history. It does not indicate a new run or physical validation of this edition.

## Components and scope

- **three.js r160 and OrbitControls.** The local preview uses [three.module.js](tools/preview/static/three.module.js) and [OrbitControls.js](tools/preview/static/OrbitControls.js). With line endings normalized, these match the r160 [build](https://github.com/mrdoob/three.js/blob/r160/build/three.module.js) and [controls](https://github.com/mrdoob/three.js/blob/r160/examples/jsm/controls/OrbitControls.js), respectively. The first came with DSH-Abaqus. The second was absent from that ZIP. Attribution to the three.js authors and the [MIT license](tools/preview/static/LICENSE-three.txt) are retained.
- **DSH, foundation model services and Abaqus.** Independent dependencies. Installers, credentials and commercial example archives are not distributed. Obtain applicable licenses independently. No prebuilt indexes are included. Build them locally in an authorized environment as described in [setup](docs/installation.md).
- **NumPy.** Required for system Python mesh calculations and some reference solutions. Install in the appropriate local environment.
- **Models and data.** A software license does not substitute for individual disclosure permissions for models, parameters, results, historical experience or derived data. Only six method profiles are included, without original models or derived tables. Check provenance and permissions separately for cases and any additional material.

## Trademarks and independence

Abaqus is a registered trademark of Dassault Systèmes. ANSYS and MAPDL are trademarks of ANSYS, Inc. This project is not affiliated with Dassault Systèmes, ANSYS, Inc. or DeepSeek. Obtain applicable licenses for external solvers independently.
