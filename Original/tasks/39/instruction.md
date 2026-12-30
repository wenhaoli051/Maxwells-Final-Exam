# Task 39 · Single-pixel chemical correlations through a resonant Raman chip

Recover complex Raman responses from intensity alone. Determine whether three constituents coexist within the same coherent volume, or occur in separate regions that the microscope cannot resolve. Redesign the sensing chip and binary excitation sequence so that one lost exposure does not destroy the measurement.

## Optical device

Use µm and exp(−iωt). The two-dimensional periodic sensor is invariant along y with electric field along y. The x period is 0.410. The cover at z < 0 has index 1.330. A patterned stack of two dielectric layers extends from z = 0 toward positive z on a semi-infinite substrate of index 1.450. All media are nonmagnetic. The faces of the stack are the external phase planes. Use NGSolve for the open Maxwell problem at every colour on the original and final chips, including evanescent fields and multiple scattering.

Each layer is specified in increasing z by ten real numbers, thickness h followed by a constant and four cosine then four sine coefficients of the relative permittivity modulation, harmonics 1–4 of 2πx/0.410. Add the modulation to 3.05 + 0.004i. Require 0.115 ≤ h ≤ 0.215. On each layer the absolute constant plus the sum of the four harmonic magnitudes must not exceed 1.05. The first harmonic magnitude must be at least 0.12. An etch offset u in [−1,1] adds 0.0015u to both thicknesses after manufacture.

## Spectral interrogation

A unit narrowband Stokes field at vacuum wavelength 1.030 and a broadband beam serving as both pump and probe enter normally from the cover. Pump bins j = 0,…,15 are shifted above the Stokes frequency by Raman wavenumbers 2790 + 21j in cm⁻¹. For a binary amplitude mask the incident electric coefficient of open bin j is source[j] multiplied by exp[i η ((j−7.5)/7.5)²]. Closed bins are dark.

A uniform nonlinear sheet at z = 0 has negligible linear response. Use weak coherent anti-Stokes Raman scattering. For an ordered pump bin i and probe bin j the generated surface polarization divided by vacuum permittivity is 0.00020 µm times χ_i times the local pump and probe fields times the conjugated local Stokes field. Include each ordered pair once, including equal indices. Only the forward zeroth order in the substrate is measured. Express its electric amplitude multiplied by √(1.450/1.330) in units of 0.001, referenced to the lower face. The square-law detector integrates over all anti-Stokes frequencies. There is no external reference.

## Archive

bench.npz gives chip[2,10] at u = 0, complex source[16], binary masks[448,16] and chirp[448] giving η per exposure. pure[3,448] contains separate counts for three homogeneous unit standards. Their unknown complex responses χ[3,16] have real positive first-bin entries on a common calibrated phase scale. mix[9,448] contains counts for nine unresolved specimens.

Each specimen consists of mutually incoherent regions. Inside one region the response is the linear combination of the three standards with real nonnegative loadings c. Recover the spatial second moments T = ⟨c cᵀ⟩ for each specimen, ordered as T00,T11,T22,√2 T01,√2 T02,√2 T12. All exposures have independent Poisson counts with expected value 50 million times the sum of the integrated signal and a background of 0.00020 in signal units.

## New instrument

Choose both layer patterns and twelve distinct binary masks with eight open bins each. There is no chirp (η = 0). For every etch offset and after loss of any one mask, estimate the six second moments using an unbiased linear readout of the remaining background-subtracted counts. The actual etch offset and erased index are known to the reader. Share one unit of exposure equally across retained masks, including the same background rate per unit exposure.

Compare to two references at the same etch offset and dose, each using all archive masks at zero chirp, one on the original chip and one on your new chip. Use minimum total variance among unbiased linear readouts, evaluated at T = (I₃/3 + 11ᵀ/9)/2 where 1 is the three-vector of ones. Require lower total variance and higher integrated signal at this T than both references, even for the least favourable erasure. Treat the six moments as independent coordinates. Include the shot noise of the background.

## Evidence

Submit run.py, report.md and answer.npz. Explain field normalization, phase identifiability, mixed-state inversion, the coherent pathways, erasure robustness and numerical limitations. Retain solver and search records. Use complex128 for fields and susceptibilities, integer masks and float64 otherwise.

* spectra[3,16], moments[9,6], predicted[12,448] give inferred χ, second moments and expected archive counts in pure then mixed order. separated[9,448] repeats the mixed prediction with all cross moments set to zero and diagonal moments unchanged.
* pattern[2,10], select[12,16] give the design. For original and new chip at u = 0, give complex ports[2,48,2] by chip, colour and outgoing face (cover, substrate), and field[2,48,9] at z = 0, x = 0.410(l+½)/9. Include incidence in field. Use unit electric input from the cover at Stokes and pump colours and from the substrate at anti-Stokes colours. Use unscaled electric coefficients for ports. Order colours as Stokes, pumps, then the 31 anti-Stokes bins in increasing frequency.
* anti[3,6,31] gives generated complex output amplitudes on the original chip for each standard and first six archive exposures.
* For the new instrument at u = 0,−1,1 in that order give response[3,12,6] mapping moments to signal rates without exposure or background. For each erased row in order give reader[3,12,6,11] operating on background-subtracted counts in original retained order, and covariance[3,12,6,6] at the stated T.

## Execution and hand-in

Use NGSolve for the required physical calculations. The installed environment provides NGSolve 6.2.2608 in /opt/em-suite/fem/bin/python3. The default python3 is /opt/em-suite/fem/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
