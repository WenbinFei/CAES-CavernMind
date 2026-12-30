# B02 · Lamé solution and mesh comparison

## Conditions

Check zero normal displacement on symmetry edges, plane strain, unit thickness, pressure direction, coordinates and inner and outer wall locations.

## Comparison

Let a and b be inner and outer radii, p the internal pressure and external pressure zero. With A = pa²/(b²−a²), compare σθ = A(1+b²/r²), σr = A(1−b²/r²) and σz = 2νA. Check inner displacement u(a) = (1+ν)pa[b²+(1−2ν)a²]/[E(b²−a²)].

## Records and limits

Record input version, job, status, extraction location, step/frame, component and units. Report the independent reference or comparison case, current value and absolute difference side by side. Avoid a relative-error decision near zero. Agree on objectives and tolerances with the engineer in advance. Mark missing current output as unchecked; never substitute historical values.

The script retains stresses by element identifier and uses mean nodal radius, not individual integration-point comparisons. Verify current qualified fine-grid provenance before comparing meshes.

[Reproduction](README.md) · [Verification and engineering declaration](../../../docs/verification.md)
