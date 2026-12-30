# Task 32 · Competing modes in an injection-driven open microlaser

A pumped dielectric slab extends from \(x=0\) to \(x=1\). The index is 3, the left end is a perfect electric mirror, and the right facet radiates into vacuum. A spatially uniform two-level gain medium has unsaturated inversion \(D_0=0.13\), transition frequency \(20.5\), polarization decay rate \(3\), and population decay rate \(0.001\). Use units \(L=c=1\). The incoming wave is coherent, with complex amplitude \(B\) at \(x=1\) and angular frequency \(20.3\). Diagnose the asymptotic emission at the two specified drive amplitudes. Determine which autonomous modes persist and whether the cavity emits at the drive frequency concurrently. Establish any change of active set from the open-cavity equations and then check it in time domain.

Construct your frequency-domain theory from the supplied Maxwell–Bloch convention. Find the open passive poles, the unsaturated thresholds of the two startup modes, and the self-consistent saturated inversion for the unforced and both driven states. Derive the outgoing-wave condition for each free-running mode and the inhomogeneous condition for the driven response. Use the saturated medium to locate the complex poles of the dormant branches. Account for spatial hole burning and explain when the stationary-inversion approximation is appropriate. Calculate the driven outgoing complex field at the facet using the prescribed common phase reference.

Use the installed **Maxwell–Bloch** solver for the actual open-slab time-domain calculations. Apply the same weak broadband initial field in all cases. The unforced and driven trajectories have separate time histories. The start of the injection ramp need not coincide with a settled unforced state. Compare the two pre-ramp windows and explain any remaining growth. Use two late windows to classify eventual emission and compare the finer meshes as specified in the protocol. Separate the coherent component from the autonomous spectrum using the complex field. Report the signed frequency shift predicted by your theory and discuss whether the finite observation windows can resolve it.

The prescribed evolution uses \(E,H,p\) as complex analytic fields with the convention \(e^{-i\omega t}\):

- \(\partial_t(\epsilon E+p)=\partial_x H\) and \(\partial_t H=\partial_x E\)
- \(\dot p=-(\gamma_\perp+i\omega_a)p-i\gamma_\perp D E\)
- \(\dot D=\gamma_\parallel[D_0-D+\operatorname{Im}(E^*p)]\)

The right-going vacuum characteristic has \(H=-E\). The supplied program stores the outgoing field after subtracting the known incident wave at the detector. Its remaining coherent component is a physical part of the response. The drive is referenced to the facet at \(x=1\).

Read `/app/public/protocol.json`. Initialize the submission with `/opt/em-suite/bin/em-fem-python /app/public/validate.py --init`. This creates the prescribed `design.json` so you can start the registered `simulate` tool early. The tool runs all five prescribed cases and stores completed traces under `/app/submission/cases`. You may run shorter exploratory jobs with `/usr/local/bin/maxwell-bloch`. The registered tool binds the required final runs to `design.json`.

Fill `answer.json` with the continuum theory and interpreted simulation results. See the validator for exact fields. Include runnable theory and spectrum analysis in `source/` and a short `report.md` that explains the physical mechanism and numerical limits. Validate and save all files before the deadline. The verifier uses an independent stationary calculation and independently reads the saved complex traces. The score is 1 only if every required check passes.

## Tracked dormant branches (2026-11-27)

The stationary `dormant_poles` check tracks the two modes identified by the
unforced startup and unsaturated thresholds. Their dormant counts are 0 for
`free`, 1 for `drive_a`, and 2 for `drive_b`. At each driven state include the
suppressed continuation of each tracked startup mode. Pole real frequencies
must agree within 0.015; imaginary parts must be negative and agree within
`3e-5 + 0.20*abs(reference_imaginary_part)`. Each tracked pole must match a
distinct submitted pair, including its real and imaginary parts together.
You may also report additional damped poles. They do not replace required
tracked branches and are not numerically certified by this check. The
active-set, forced-field, population and time-domain requirements remain
unchanged; no score is awarded solely for providing extra poles.
