# B01 · Circular tunnel: Kirsch solution and nodal reaction release

## Conditions

Check HOLD reaction instances, signs, degrees of freedom and coverage. Check boundaries and net loads before and after RELEASE to prevent double-counting restraints and support forces.

## Comparison

For isotropic initial stress, take compressive magnitude p, hole radius a and sampling radius r. With tension positive, σθ = −p(1 + a²/r²) and σr = −p(1 − a²/r²). Project stresses along the specified radius and record actual sampling positions. Report absolute differences near zero radial stress at the wall.

## Records and limits

Record input version, job, status, extraction location, step/frame, component and units. Report the independent reference or comparison case, current value and absolute difference side by side. Avoid a relative-error decision near zero. Agree on objectives and tolerances with the engineer in advance. Mark missing current output as unchecked; never substitute historical values.

The fine mesh uses HOLD reactions; the coarse mesh uses analytically consistent nodal forces. Both discretization and load construction change. Do not attribute the entire difference to mesh size.

[Reproduction](README.md) · [Verification and engineering declaration](../../../docs/verification.md)
