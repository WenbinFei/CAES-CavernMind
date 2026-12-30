---
name: abaqus-geotech
description: Check material, boundary, keyword and output definitions for pore pressure, consolidation, soil strength, viscous boundaries, wave input or concrete tensile damage conversions.
---

# Geotechnics, seismic input and CDP tension

These examples use m–t–s (kN, kPa, t/m³) and are not measured project parameters. See `abaqus-materials-units` for conversions and `underground-excavation` for staging. Scripting names differ from INP keywords, e.g. `MohrCoulombPlasticity` versus `*Mohr Coulomb`. Check authorized examples with `abq examples --kw "*keyword"` rather than guessing.

**Explanations to the right of data and keyword lines are not part of the INP.** INP comments occupy separate lines starting with `**`. Trailing `...` indicates more data of the same form.

## Consolidation: pore pressure dissipation and settlement

```
*Element, type=CPE4P, elset=SOIL            Pore pressure example. Select by dimension, discretization and procedure.
*Material, name=CLAY
*Elastic
20000.0, 0.25
*Permeability, specific=9.8                 specific = unit weight of water, 9.8 in this kN system, not 1 or 9800
2.000e-08, 1.0                              hydraulic conductivity k (length/time using step time units), corresponding void ratio
*Initial Conditions, type=RATIO             initial void ratio (node set, e0) required: INITIAL VOID RATIO HAS NOT BEEN DEFINED if omitted
ALLN, 1.0
*Boundary
ALLN, 1, 1
BASE, 2, 2
*Step, name=Load, inc=10
*Soils, consolidation                       omitting utol uses fixed increments; here one increment applies a sudden load
850.0, 850.0
*Boundary
TOP, 8, 8, 0.0                              drained surface: zero pore pressure. No flow requires no entry here.
*Dsload
TOPS, P, 100.0
*End Step
*Step, name=Consol1, inc=5000
*Soils, consolidation, utol=10.0            example only; choose controls for pressure units and required precision
850.0, 407483.3, 1.0, 8149.7                initial increment, duration, minimum increment, maximum increment
*End Step
```

- Separate sudden loading from subsequent consolidation. Compare loading duration, increments, mesh and pressure-change controls. Do not interpret first-increment jumps or oscillations as physical without checking.
- For homogeneous 1D consolidation check cv = k·M/γw and Tv = cv·t/Hd². Here k is hydraulic conductivity, M constrained modulus and Hd longest drainage distance. In final settlement qH/M, H is compressed layer thickness, not necessarily Hd.
- Compare pressure profiles and settlement at representative times. Record drainage and termination criteria. Check initial pressure, reference water level, preloading state and output definition. State the subtracted baseline for excess pressure rather than inferring it from gravity.
- Interfaces: `m.SoilsStep(...)`, `mat.Permeability(specificWeight=9.8, table=((k, e0),))`, `m.VoidsRatio(name='e0', region=..., voidsRatio1=1.0)`, `m.PorePressureBC(...)`. For quad-only pore-pressure elements use `p.setMeshControls(regions=p.faces, elemShape=QUAD, technique=STRUCTURED)` before `setElementType`.

## Undrained strength and Mohr–Coulomb

```
*Material, name=CLAY_MC
*Elastic
15000.0, 0.49
*Mohr Coulomb                               friction angle, dilation angle (degrees)
0.0, 0.0
*Mohr Coulomb Hardening                     cohesion, plastic strain
50.0, 0.0
*Material, name=CLAY_MISES
*Elastic
15000.0, 0.49
*Plastic                                    Mises yield stress = √3·cu (Tresca cu comparison under plane strain)
86.6025, 0.0
```

Test strength conversion for the chosen yield criterion on a single element. Do not interchange strengths for different stress states. Under displacement control check for a reaction–displacement plateau. Vary element choice and mesh independently and document differences from the reference assumptions. With a kinematic coupling from foundation to reference point, check excluded DOFs for ignored boundary conditions in `.dat`: `DEGREE OF FREEDOM … IS NOT ACTIVE … BOUNDARY CONDITION IS IGNORED`.

## Viscous boundary and wave input

The artificial base absorbs downward waves while nodal forces introduce the incident wave:

```
*Element, type=DASHPOT1, elset=DASH         one grounded dashpot per boundary node (single-node element)
1001, 1
1002, 2
*Dashpot, elset=DASH
1                                           first line: active DOF
200.000,                                    second line: coefficient = density times Vs times tributary area (tangential shear wave)
*Amplitude, name=VINC                       incident velocity history v(t)
0.0000, 0.00000000, 0.0010, 0.00000000, ...
*Boundary
ALLN, 2, 2                                  1D shear column: restrain vertical motion throughout or use *Equation for nodes at equal elevation
*Step, name=Wave, inc=5000
*Dynamic, direct
0.0010, 1.50
*Cload, amplitude=VINC
BASE, 1, 400.000                            equivalent nodal force = 2·ρ·Vs·tributary area·v(t); keep the factor 2
```

- Assign nodal damping and forces by actual tributary area. Check corners, edges, regions and totals. Avoid fixed fractions on irregular meshes.
- For vertical 1D incidence, homogeneous elastic material and a free surface compare superposed incident and reflected amplitudes and arrival H/Vs. Check boundary reflections and residual motion separately.
- Estimate shortest wavelength from the highest relevant frequency. Refine spatial mesh and time sampling separately. Compare peaks and phase.
- Standard: `a.engineeringFeatures.SpringDashpotToGround(name=..., region=..., orientation=None, dof=1, springBehavior=OFF, dashpotBehavior=ON, dashpotCoefficient=c)`. In Explicit use `TwoPointSpringDashpot` to a fixed reference point instead of the grounded option. Use `timeMarks=ON` for exact output time marks when needed.

## Concrete damaged plasticity and tensile softening

```
*Concrete Damaged Plasticity                dilation angle (> 0), eccentricity, fb0/fc0, K, viscosity
35.0, 0.1, 1.16, 0.6667, 0.0
*Concrete Compression Hardening             compressive stress, inelastic strain (first strain zero)
24000.0, 0.0
32000.0, 0.0008
*Concrete Tension Stiffening, type=STRAIN   tensile stress, cracking strain
2500.0, 0.0
1500.0, 0.00015
*Concrete Tension Damage, type=STRAIN       damage, cracking strain
0.0, 0.0
0.35, 0.00015
```

Check tensile data with ε_pl = ε_ck − d/(1−d)·σ/E0. Inspect signs, damage bounds, monotonic converted plastic strain and stability near d=1. Check uniaxial loading, unloading slopes and damage evolution against the law and output components. Do not presume a component equals an equivalent measure. `type=DISPLACEMENT` uses cracking displacement. Changing from strain to displacement or fracture energy takes more than a keyword change. Compare mesh, viscosity and rate effects on peaks and dissipation.
