# Task 4 · Broadband energy deposition inside a disordered waveguide

## Research objective

Shape one coherent, frequency-independent input vector to deposit energy inside an optically thick, lossless dielectric guide. Determine how bandwidth and target depth change the best input. Explain why optimising the exiting flux and focusing onto a single speckle are different experiments from delivering energy to an extended interior region. In the second part, test the role of correlations with changes that preserve the marginal single-frequency spectra.

## Physical problem

Use a two-dimensional scalar Maxwell model for E_z with exp(-i omega t), relative permeability 1, perfect Dirichlet walls at y=0 and y=9, and clean semi-infinite leads. Length is measured in vacuum wavelengths at the reference frequency f=1, with k0=2 pi f. The dielectric segment occupies 0 <= x < 24 in these units. In the reference grid h=1/8 each area uses a common uniform physical area quadrature. The public deterministic material generator supplies the positive stationary disorder map and the clean collars. The physical formulation is

    (d_x^2 + d_y^2 + k0^2 epsilon(x,y)) E_z = 0.

Derive the finite-difference scattering operator and the flux normalisation for a clean lead mode. Define a common input basis using the first 13 propagating modes in increasing transverse mode number with sine sign convention and incident phase at x=0. Use the same input coefficients at every frequency within a band. Propagating channels beyond the controllable 13 can carry reflected or transmitted power and evanescent channels can affect the near field. Verify outgoing power closure on at least two frequencies and explain what it establishes.

The primary realisation uses seed 409. The extended target at each x/L in {0.30, 0.60, 0.82} is a strip of half-length 0.56 and transverse support |y-4.5|<3.42. The small target uses the same centre in x, transverse centre y=0.43*9, and half-widths 0.22. Use strict support inequalities and the weighted samples h sqrt(epsilon) E_z. This convention integrates the electric energy density up to one common proportionality factor. There is no absorptive sink.

Guide width, length, material and target masks are fixed. Design the input wavefronts by constructing the field transfer matrices. Use the declared design frequencies 0.92, 0.93, ..., 1.08. The verifier uses the specified h=1/8 device lattice for this design; a different numerical material grid can model a different multiply scattering realization. For each strip submit one unit-power complex input vector for each of the following objectives.

- Mono at f=1.
- Mid over 0.96 through 1.04 inclusive.
- Wide over 0.92 through 1.08 inclusive.

Treat each band spectrum as flat in f and use normalised trapezoidal integration of energy. Report the enhancement relative to random unit-power inputs and compare against the narrowband input and the output-flux optimum. Internally and externally optimised wavefronts can perform differently as bandwidth and observation depth change. Fields at different frequencies are not added coherently when computing time-integrated energy. Use the eigenvalue and eigenvector of an operator you derive, and explain why an optimisation that can choose a different input at every f gives a different, unattainable bound. An independent verifier reruns the geometry and excites your submitted drives, including further in-band frequencies.

## Mechanism tests

Use the 12 additional realisations with seeds 109, 127, 149, 167, 181, 193, 211, 229, 251, 277, 293, 311 and the nine coarser mechanism frequencies 0.92, 0.94, ..., 1.08.

1. For each extended strip and small target obtain one positive deposition matrix H(f) per frequency. Let N=13 and H'(f)=H(f)/(tr(H(f))/N)-I. Define K(f,g)=mean Re tr(H'(f)H'(g))/N with the mean over structures. For normalised spectral weights w_j, report the variance ratio (w^T K w)/(sum_j w_j^2 K_jj) and effective count (sum_j w_j K_jj)/(w^T K w). Explain which terms are removed by independent frequency randomisation and what an effective count below independent samples means. Include a K heat map or tabulated cuts.
2. For each structure and target independently rotate H(f) by a unitary similarity at each frequency. A deterministic Haar draw uses NumPy default_rng(83047+i), where i is the seed's index in the list, draws real and imaginary standard normal square matrices for each successive f, computes QR and multiplies each column of Q by R_jj/|R_jj|. Reinitialise the random stream for each target. Compute the wide-band maximum-to-mean eigenvalue ratio for each original and rotated set, then average the ratios over structures. Check that the single-frequency spectra are unchanged and interpret the change in the broadband enhancement.
3. At each depth, the spatially averaged complex E_z over the small target defines a row b(f) in input space. Report w^T C w for C(f,g)=mean |b(f)^dagger b(g)|^2/(||b(f)||^2||b(g)||^2). In the extended strip use the two transverse intervals y/9 in (0.16,0.33) and (0.67,0.84), with the same x support and electric-energy weights. Form the two deposition matrices U(f), V(g), and denote their per-structure centred trace-normalised versions by U' and V'. Report w^T D w for D(f,g)=mean Re tr(U'(f)V'(g))/(N(N+1)). This connected covariance conditions on the structure and averages over a common Haar input. Derive its normalisation and compare its depth dependence with that of C. State what your finite ensemble can resolve. A finite-sample proxy alone cannot identify a universal diffusion law.

## Tools and submission

Use **SciPy 1.12.0 with its compiled SuperLU sparse solver** for actual finite-difference Maxwell propagation in this structure. The supplied assembly uses absorbing/outgoing lead self-energies. NumPy and the rest of SciPy are available for numerical analysis. The public module /app/public/waveguide.py contains the guide builder, the lead calibration, and helpers for sampling fields. /app/public/simulate.sh accepts repeated --frequency flags, an optional --seed, and --output /tmp/your_data.npz. You may build another driver that runs the installed SuperLU on this physical dielectric geometry. The published workflow used Kwant. This task's installed engine uses sparse factorization of the same type of discrete open waveguide. Call the protected mcp__trusted_physics.simulate tool with an empty argument object on the final saved design to record the required simulation. The shell command is available for development runs. The default call uses /app/submission/design.json, propagates all 17 design frequencies for seed 409, and records structure-bound execution evidence. If you edit the design, run it again on the final file. A handwritten receipt does not count.

Save files to /app/submission as soon as you have a candidate. Use atomic renewal by writing a temporary and renaming it.
- design.json is an object with exactly schema="coherent-drive-v1" and drives. The keys of drives are "area-0.30", "area-0.60", "area-0.82". Each value has exactly "mono", "mid", "wide". Each band value is a list of 13 [real, imaginary] pairs in increasing mode number. The squared norm must be one.
- diagnostics.json is an object with exactly schema="deposition-diagnostics-v1" and depths with keys "0.30", "0.60", "0.82". Each depth has "area" and "spot", each with finite numbers named "effective_count", "variance_ratio", "correlated_gain", "spectral_null_gain". The same depth also has the two finite numbers "same_spot_field_correlation" and "distant_areas_intensity_correlation".
- report.md gives the derivation, actual propagation settings and closure results, spectral/target/negative comparisons, and interpretation. Include your analysis code and any compact figure in the submission directory.

Run /app/public/check_submission.sh --checkpoint early to validate just the staged design. Run /app/public/check_submission.sh near the end to check the design, diagnostics and UTF-8 report together. Finish the required files and solver call before the time limit. The numerical assessment uses an all-must-pass binary score, including the independent physical wavefront checks, quantitative mechanism checks and actual structure computation through the installed SciPy/SuperLU interface.

## Finite Haar-sample convention (2026-11-27)

For the independently rotated spectral null, the canonical convention is
`H_rot(f) = U(f).conj().T @ H(f) @ U(f)`. The inverse convention
`U(f) @ H(f) @ U(f).conj().T` is also accepted, since the earlier wording did
not specify orientation. Use one convention consistently for all structures,
depths and target types, with the prescribed seeds and QR rule. The grader
compares the complete diagnostic set with one convention; it does not mix
favourable scalar results across conventions. The two conventions have the
same single-frequency spectrum and Haar distribution, but need not have the
same finite-sample broadband statistic. The existing numerical tolerances
and device-performance requirements are unchanged.
