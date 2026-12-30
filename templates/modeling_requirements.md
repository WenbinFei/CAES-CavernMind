# Finite element modeling requirements

Use relevant fields only. Do not ask the engineer to reenter available information. A summary may suffice: **ID | condition or value (unit) | source or rationale | status**. Distinguish supplied, delegated to agent, proposed default, pending and not applicable. Recheck affected fields only after local edits.

**Required** means evidence is needed before relevant work, not that the engineer must type it. **As needed** applies only when relevant. Proposed defaults apply only to noncritical items where allowed. Discuss only if inputs conflict or key assumptions are pending. Record A9 separately at inception, never from examples.

## A. Project overview

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| A1 | Object | Describe the component, structure, foundation or assembly in one sentence. | Required |  |
| A2 | Objective | Specific question, e.g. does beam deflection exceed the limit under 50 kN? | Required |  |
| A3 | Evaluation | Quantities, locations, times, required precision and use. Specify discussion-only or input-only stopping points. | Required |  |
| A4 | Analysis | Static, dynamic, modal, buckling, thermal, sequential or coupled. Identify nonlinearities. | Required |  |
| A5 | Units | m–t–s (kN, kPa, t/m³, g=9.8), mm–t–s (N, MPa, t/mm³) or another system. | Required | Default m–t–s |
| A6 | Sources | Names or paths of briefs, code provisions or test data. | As needed |  |
| A7 | Workspace and jobs | Separate variants and jobs in `work/<task>/`. Link INP, ODB and postprocessing files. | Required |  |
| A8 | Deliverables | Required filenames, keys and format (text, tables or figures). | Required |  |
| A9 | Project-wide physical validation | At inception the engineer selects required, not required or undecided. Cite the declaration. It applies throughout. Silence is not a waiver. | Engineer confirmation | Undecided |

A9 does not change human INP approval or numerical checks. If required, state independent references, applicable variants and acceptance conditions. The agent only prepares evidence. See [engineering decisions](../docs/verification.md).

## B. Geometry and idealization

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| B1 | Dimensions | Overall and critical dimensions: length × width × height, span, section, hole diameter, wall thickness. | Required |  |
| B2 | Idealization | 3D solid, shell, beam, truss, plane stress, plane strain or axisymmetry. | Required |  |
| B3 | Symmetry | Half or quarter symmetry, plane locations and orientations. | As needed |  |
| B4 | Simplifications | Omitted fillets, chamfers, bolt holes, welds or small bosses; equivalent stiffness assumptions. | As needed |  |
| B5 | Parts | Number, roles and whether they share a material. | Required |  |
| B6 | Coordinates | Global axes, gravity, tunnel axis and out-of-plane direction in 2D. | As needed |  |
| B7 | Geometry source | Specified dimensions, STEP/IGES/SAT paths or existing INP. | Required |  |
| B8 | Smallest feature | Minimum hole, fillet or contact width to inform choice of m or mm. | As needed |  |

## C. Materials

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| C1 | Material names and types | For example Q345 steel, C30 concrete or silty clay. | Required |  |
| C2 | Elastic constants | Required constants and units. Skip if irrelevant, e.g. pure heat transfer. | As needed |  |
| C3 | Density ρ | Supply density and units for gravity, inertia, modal or transient thermal analysis as relevant. | As needed |  |
| C4 | Constitutive law | Linear elasticity, Mises plasticity, concrete damaged plasticity (CDP), Mohr–Coulomb, Drucker–Prager, hyperelasticity or UMAT. | Required |  |
| C5 | Plasticity | True yield stress versus plastic strain, isotropic or kinematic hardening. | As needed |  |
| C6 | CDP | Dilation angle, eccentricity, fb0/fc0, K, viscosity; compression/tension stress versus inelastic strain and damage factors. | As needed |  |
| C7 | Geotechnical properties | c, φ, dilation angle ψ, E, ν, permeability k, void ratio e and initial porosity. | As needed |  |
| C8 | Damping | Rayleigh α and β or damping ratios by mode. | As needed |  |
| C9 | Thermal properties | Conductivity, specific heat, expansion coefficient and reference temperature. | As needed |  |
| C10 | Orientation | Anisotropy, composite ply angles and thicknesses. | As needed |  |

## D. Contact, connections and constraints

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| D1 | Part relations | Contact, ties or connectors between distinct parts. Document shared-node benchmark idealizations; do not substitute them for actual contact. | As needed |  |
| D2 | Contact properties | Hard or soft normal behavior, separation, tangential friction coefficient and interference. | As needed |  |
| D3 | Surfaces and sliding | Contact formulation, surface selection and sliding assumptions. | As needed |  |
| D4 | Initial gap or interference | Distinguish intended voids, assembly clearance, specified interference and unintended overlap. Record locations and sizes. | As needed |  |
| D5 | Bolt pretension | Force or pretension section. | As needed |  |
| D6 | Reinforcement | Truss or rebar layout and embedment in concrete. | As needed |  |

## E. Initial conditions

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| E1 | Initial stress | In situ stress (lateral coefficient K0 and vertical gradient) or prestress. | As needed |  |
| E2 | Pore pressure and saturation | Water table and pore pressure distribution. | As needed |  |
| E3 | Temperature | Initial field or uniform temperature. | As needed |  |
| E4 | Velocity or displacement | Initial velocity for impact or collision. | As needed |  |
| E5 | Initial contact | Installation configuration, permitted adjustments and limits. Preserve real voids and design gaps. | As needed |  |

## F. Boundary conditions

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| F1 | Supports | For each: position, restrained degrees of freedom, fixed, hinged, sliding or elastic type and spring stiffness. | Required |  |
| F2 | Symmetry | Normal displacement restraints on symmetry planes. | As needed |  |
| F3 | Foundation or far field | Fixed boundaries, springs, infinite elements or viscous boundaries. | As needed |  |
| F4 | Reactions | Supports or sections requiring total reaction output. | As needed |  |

## G. Loads

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| G1 | Type and magnitude | Point force, pressure, line or body load, temperature, seismic or displacement loading. | Required |  |
| G2 | Location and direction | Loaded surface, line or point and axis. | Required |  |
| G3 | Resultant or intensity | For example, 50 kN distributed over 2 m versus 25 kPa pressure. | Required |  |
| G4 | Sequence | Steps, loads in each and unloading. | Required |  |
| G5 | History and amplitude | Dynamic curves, rates and smoothing. | As needed |  |
| G6 | Self-weight | Include gravity? g=9.8 m/s². | As needed |  |
| G7 | Pretension or assembly load | Application and locking steps. | As needed |  |

## H. Analysis steps and solution

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| H1 | Procedures | Specify static, dynamic, thermal, coupled, consolidation or other steps and order by stage. | Required |  |
| H2 | Geometric nonlinearity | Justify NLGEOM for deformation, rotation and procedure. | As needed |  |
| H3 | Increments | Duration, initial and permitted increments. Distinguish physical time from numerical step size. | As needed |  |
| H4 | Solver settings | Select solver and cores within authorization. Run serially without explicit concurrency permission. | As needed |  |
| H5 | Convergence and stability | Tolerance changes, automatic viscous stabilization or arc-length parameters. | As needed |  |
| H6 | Restart | Are restart files needed? | As needed |  |

## I. Elements and mesh

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| I1 | Element family and type | Justify using dimension, physical fields, constitutive model and contact. | Required |  |
| I2 | Global size | Typical edge length. | Required |  |
| I3 | Local refinement | Target sizes near stress concentrations, contact and holes. | As needed |  |
| I4 | Element order | Account for bending, contact, distortion risk and applicability. | As needed |  |
| I5 | Mesh convergence | Target response, comparison scales and criteria. Obtain permission before extra runs. Do not start a batch automatically. | As needed |  |
| I6 | Size limit | Maximum element count or runtime. | As needed |  |

## J. Outputs

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| J1 | Field output | Specify variables for objectives and downstream use, e.g. mechanical U, S, RF or thermal NT. Check availability by step. | As needed |  |
| J2 | History output | Sets, variables and sampling for force–displacement, pore pressure or energy histories. | As needed |  |
| J3 | Frequency | Select frames for key times, peaks, troughs, contact activation and downstream use. Do not always take step ends only. | As needed |  |
| J4 | Monitoring | Coordinates or sets for load points, supports, midspan or monitoring surfaces. | Required |  |
| J5 | Figures | Contour variable, curves, mode shapes and deformed plots. | As needed |  |

## K. Verification and resources

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| K1 | Theory or tests | Analytical solutions, hand calculations or experimental data for comparison. | As needed |  |
| K2 | Allowable deviation | Confirm by target and reference. Mark unknown limits pending. No universal pass threshold. | As needed |  |
| K3 | Resources | Cores, memory, time and concurrency authorization within engineer limits. | As needed |  |
| K4 | Human review | Confirm the current input in preview before solving. | Required | Approval mandatory |

## Specialist conditions: skip irrelevant sections

### L. Modal, buckling and dynamic analysis

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| L1 | Modes | Number of leading frequencies and shapes required. | Required |  |
| L2 | Frequency band | Frequency range of interest. | As needed |  |
| L3 | Buckling | Number of modes and initial imperfections. | As needed |  |
| L4 | History or spectrum | Earthquake motion file or peak and duration, response spectrum or impact pulse. | As needed |  |
| L5 | Explicit quasi-static criteria | Kinetic-to-internal energy limit, loading duration and stable time increment. | As needed |  |

### M. Geotechnics, consolidation and earthquakes

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| M1 | Strata | Thickness, elevation and material per layer. | Required |  |
| M2 | Groundwater | Water table elevation and pore pressures. | Required |  |
| M3 | Consolidation | Seepage duration, permeability and drainage boundaries. | As needed |  |
| M4 | Undrained strength | Treatment of cu or φ=0. | As needed |  |
| M5 | Boundaries | Fixed, viscous or infinite elements. Seismic input via acceleration or displacement baseline. | As needed |  |
| M6 | Geostatic balance | Initial equilibration step and target unbalanced force ratio. | As needed |  |

### N. Thermomechanical coupling and temperature

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| N1 | Heat source and ambient temperature | Heat flux, convection coefficient and ambient temperature history. | Required |  |
| N2 | Coupling | Sequential (heat then stress) or fully coupled. | Required |  |
| N3 | Thermal boundaries | Insulation, radiation and thermal contact resistance. | As needed |  |

### O. User materials and special elements

| ID | Parameter | Guidance | Priority | User value |
|---|---|---|---|---|
| O1 | UMAT/VUMAT | Subroutine path, number of state variables and parameters to pass. | Required |  |
| O2 | User element | Type number and node count. | As needed |  |
| O3 | Compilation | Fortran compiler configuration and integration with Abaqus. | As needed |  |

## P. Underground engineering and CAES (as needed)

| ID | Check | Record |
|---|---|---|
| P1 | Excavation and support | In situ stress basis, sequence, unloading method, cumulative release, remaining fraction and support timing. Identify load sources for nodal force methods. |
| P2 | Interfaces and installation | Installation time, target contour and retained voids. For deformation fitting record displacement source, mapping and residual interference. Never apply the displacement twice. |
| P3 | Operation | Pressure and temperature participation, loading path, cycles and timescale. Distinguish air temperature, wall temperature and convection. |
| P4 | Job dependencies | For each load, geometry, state or temperature record source variant, job version, step/frame, units, generation-time or solve-time use and checks. |

Do not assume a job count, reaction calculation or coupling route. List actual upstream needs using [stage dependencies](../knowledge/methods/multi_stage_dependencies.md). For discussion only, flag omissions without deciding for the engineer.

## Conditions summary (update as information arrives)

| Item | Current value | Status |
|---|---|---|
| Analysis type | Undecided | Missing |
| Units | m–t–s (default) | Confirm |
| Geometry | Not supplied | Missing |
| Materials | Not supplied | Missing |
| Boundaries and loads | Not supplied | Missing |
| Job name | Undecided | Missing |
| Project-wide physical validation requirement and source | Undeclared | Confirm |

## Physical validation opinion (only when A9 requires it; engineer only, or attach signed record)

- Intended use, variants, jobs and result versions:
- Independent basis, comparisons and limitations:
- Engineer's decision (pass / fail / more evidence needed) and reasons:
- Engineer, date and record ID:
