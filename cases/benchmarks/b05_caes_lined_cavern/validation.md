# B05 · Three-layer CAES cavern: pressure, steady conduction and sequential transfer

## Conditions

Verify B05a pressure and B05b heat transfer separately before checking temperature import and incremental loading. Do not inspect combined final stress alone.

## Comparison

Use a layered cylinder solution for pressure response and cylindrical layer plus inner convection resistances for temperatures and fluxes. Inspect interface conditions layer by layer. Compare final heat-transfer temperatures with the predefined mechanical field at corresponding nodes. Under linear elasticity compare the stress increment when pressure is added with the separate pressure case.

## Records and limits

Record input version, job, status, extraction location, step/frame, component and units. Report the independent reference or comparison case, current value and absolute difference side by side. Avoid a relative-error decision near zero. Agree on objectives and tolerances with the engineer in advance. Mark missing current output as unchecked; never substitute historical values.

No independent analytical thermal stress validation, transient cycling, interface contact, damage, buckling or gas-tightness validation is included. Reference tables are inputs, not solver receipts.

[Reproduction](README.md) · [Verification and engineering declaration](../../../docs/verification.md)
