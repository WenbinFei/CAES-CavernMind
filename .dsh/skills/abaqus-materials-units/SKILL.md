---
name: abaqus-materials-units
description: Define and check constitutive laws, density, unit conversions, damping and thermal expansion. Diagnose unexpected response magnitudes.
---

# Materials and units

## Unit systems

Abaqus requires consistent units. See `abq units` for the full table.

| System | Length | Force | Mass | Stress | Density | g |
|---|---|---|---|---|---|---|
| SI | m | N | kg | Pa | kg/m³ | 9.8 |
| m–t–s (project default) | m | kN | t | kPa | t/m³ | 9.8 |
| mm–t–s | mm | N | t | MPa | t/mm³ | 9800 |

- Follow the brief consistently for geometry, E, density, loads, g and results.
- Steel example: SI E=206000000000, ρ=7850; m–t–s E=206000000, ρ=7.85; mm–t–s E=206000, ρ=0.00000000785.
- Check material, direction and units before estimating wave speed by √(E/ρ). This is not the exact speed of every wave type.
- Pressure and traction use stress units, line load force per length, point load force, and gravity body force density times acceleration.
- Check geometric precision for small features. Convert the whole model and retain a conversion table, not just new dimensions. Common errors include concrete density 2.5 rather than 2500 in m–t–s, and g=9800 in mm–t–s.

## Elasticity and density

```python
mat = m.Material(name='Steel')
mat.Elastic(table=((E, NU),))
mat.Density(table=((RHO,),))        # required for gravity, modes or dynamics
```

Use ν < 0.5 for the elastic example. Consider hybrid elements near 0.5.

## Metal plasticity

```python
# (true stress, plastic strain); start at zero plastic strain and yield stress; no stress decrease; perfectly plastic extrapolation
mat.Plastic(table=((3.45e5, 0.0), (4.5e5, 0.05), (5.0e5, 0.15)))
```

- Supply true stress versus logarithmic plastic strain, not engineering or total strain. σ_true = σ_eng(1+ε_eng); ε_pl = ln(1+ε_eng) − σ_true/E. Differences may be negligible at small strains (<2%).
- For linear hardening H = dσ/dε_pl, two rows suffice: `((σy, 0.0), (σy + H·ε1, ε1))`, with ε1 above expected maximum plastic strain. For tangent Et relative to total strain use H = E·Et/(E−Et).
- Check uniaxial total ε = σ/E + ε_pl. Default hardening is isotropic. For appropriate cyclic kinematic behavior use `hardening=KINEMATIC`.
- Match increments to yielding and loading time. Check increment sensitivity of targets and choose geometric nonlinearity for actual deformation. Inspect `PEEQ` (equivalent plastic strain) and `PE`.

## Concrete damaged plasticity (CDP)

```python
mc.ConcreteDamagedPlasticity(table=((30.0, 0.1, 1.16, 0.667, 0.0005),))    # dilation angle, eccentricity, fb0/fc0, K, viscosity
mc.concreteDamagedPlasticity.ConcreteCompressionHardening(table=((fc0, 0.0), (fcu, eps_in1), ...))   # (compressive stress, inelastic strain)
mc.concreteDamagedPlasticity.ConcreteTensionStiffening(table=((ft, 0.0), (ft2, eps_ck1), ...))       # (tensile stress, cracking strain)
mc.concreteDamagedPlasticity.ConcreteCompressionDamage(table=((0.0, 0.0), (dc1, eps_in1), ...))
mc.concreteDamagedPlasticity.ConcreteTensionDamage(table=((0.0, 0.0), (dt1, eps_ck1), ...))
```

- Start compression hardening at zero inelastic strain. Inelastic strain = total strain − σ/E0. Damage remains within 0–1 and nondecreasing with strain.
- Viscosity here illustrates a field. Select from material evidence, procedure and timescale. Document sensitivity. Never adjust solely for convergence.
- Report mesh size for mesh-sensitive tension softening. Damage outputs include `DAMAGEC`, `DAMAGET`, `SDEG`. See `abaqus-geotech` for keyword syntax and conversion of tension softening data.

## Geotechnics and historical parameters

See `abaqus-geotech` for constitutive models, pore pressure, consolidation and CDP tension conversion. See `underground-excavation` for initial equilibrium and support timing. Maintain historical parameters and calibration gaps in [material evidence](../../../knowledge/methods/materials_and_units.md). Record source and target units. Convert modulus, density, loads, fracture energy and thermal parameters separately. Examples are not project defaults.

## Damping

Rayleigh `mat.Damping(alpha=..., beta=...)`: ξ = α/(2ω) + βω/2. Equal ξ at ω1 and ω2 gives α = 2ξω1ω2/(ω1+ω2), β = 2ξ/(ω1+ω2). Check target band, units and effect on stable increments. Never remove damping just for speed.

## Other properties

Use `mat.Expansion(table=((alpha,),))` with `m.Temperature(...)`. For hyperelasticity, creep and other properties use `abq api Material.` then `abq api <method>` for arguments.
