# Task 18 · Design two measurements of a coating with depth-dependent stress

A coating contains a lateral process stripe. The two sides of the stripe have
different thickness steps and anisotropic stresses. Within each side, the
stress axes rotate continuously through the film thickness. You must construct
a physical forward model, choose two measurements, and infer a specimen model
that predicts independent optical conditions.

Save one program at `/app/output/solve.py`. It is executed as
`python solve.py --input INPUT.json --output OUTPUT.json` in two fresh processes
per specimen. Implement stages `choose` and `infer`. There are eight specimens;
all must meet the four functional criteria below. Equivalent models are accepted.

Read `/app/input/SPEC.md` for the complete material, Maxwell, phase, collection
and noise conventions. `optics_math` provides generic homogeneous Maxwell and
polarization algebra. `collection_tools` applies the known factory collector
to Jones arrays supplied by your program. Neither module solves the unknown
depth-dependent film or fits its parameters. NumPy and SciPy are available.

## The specimen model

Return `parameters` in this order:

`[d0,d1,d2,dn,b1,b2,tau,step_left,a_left,b_left,step_right,a_right,b_right]`.

- Outside the stripe, thickness is `d0+d1*x+d2*x*x` nm, with bounds
  `d0:[375,675]`, `d1:[-92,92]`, `d2:[-28,28]`.
- Each stripe half adds its own thickness step in `[-52,52]` nm.
- The mean film index is `n=1.72+0.095*((600/lambda_nm)^2-1)+dn+0.010i`,
  with `dn:[-0.045,0.045]`. Air has index1. The semi-infinite substrate has
  index `1.53+0.018*((600/lambda_nm)^2-1)`.
- Let `S(a,b)=[[a,b],[b,-a]]` and let `R(t)` be the real two-dimensional
  rotation through angle `t`. The background in-plane permittivity is
  `n*n*I+S(b1,b2)`, with `b1,b2:[-0.078,0.078]`.
- Within stripe half `j`, at normalized depth `u` from air to substrate,
  the in-plane relative permittivity is
  `n*n*I+S(b1,b2)+R(tau*u)*S(a_j,b_j)*R(tau*u).T`.
  `a_j,b_j:[-0.19,0.19]`, and the shared `tau:[-pi/2,pi/2]` is in radians.
  There is no discrete stressed-layer label or unknown layer fraction.
- Everywhere `epsilon_zz=n*n`, other normal tensor couplings are zero,
  and relative permeability is1. The added tensor is real symmetric;
  this is a passive reciprocal local material, not optical gain.
- Return `stripe:[center,half_width]`, with center in `[-0.73,0.73]` and
  half-width in `[0.052,0.12]`. The center divides the two process domains.

Only observable predictions are scored. For example, if stress vanishes,
`tau` can be unobservable. No unique hidden parameter value is required.

## Stage choose

Input contains `stage:"choose"`, `initial`, `locator`, `fixture_center` and
`relay`. The initial calibration has12 outside-stripe settings,8 normalized
Mueller entries and absolute total reflectance per setting, with their
independent Gaussian standard deviations. Settings have the form
`[wavelength_nm,incidence_deg,azimuth_deg,slit_center,slit_half_width]`.
The locator reports a coarse stripe scan, its footprint radius and sigma;
its mean is `offset+contrast*stripe_overlap_fraction`, with offset in
`[0.03,0.08]` and contrast in `[0.65,1]`.

Return `exposures` (two settings), `budget_share_first`, and `polarizations`
(two objects, each with `input:[alpha,delta]` and `analyzer:[beta,epsilon]`).
The unit Jones state represented by `(a,d)` is `[cos(a),exp(i*d)*sin(a)]`.
The analyzer transmits its rank-one projector, rejecting the orthogonal port.

Exposure limits are central wavelength `[490,674]` nm, incidence `[46,76]`
degrees, azimuth `[0,180]` degrees, center `[-0.86,0.86]`, half-width
`[0.100,0.145]`, `abs(center)+half_width<=1` and
`abs(center-fixture_center)<=0.040`. The first share is in `[0.26,0.74]`;
the second is its complement. Jones amplitudes `alpha,beta` are in `[0,pi/2]`
and phases `delta,epsilon` in `[-pi,pi]`, all in radians.

Every exposure returns seven simultaneous channels at center wavelength plus
`[-64,-41,-21,0,21,41,64]` nm. With `v=offset/64`, the calibrated actual slit
center is command center plus
`cos((azimuth-relay[0])*pi/180)*(relay[1]*v+relay[2]*v*v)`.
Initial and held settings already give actual centers; do not apply this twice.

## Stage infer

Input repeats the original information, your `chosen_plan`, and two `shots`.
Each shot supplies its exposure, fraction, Jones polarization controls,
seven source phases, seven known reference throughputs, seven calibrated
scalar intensities and their sigma. Only14 active intensities are measured.
No additional specimen Jones, Mueller, M00 or total-reflectance channel is
supplied. First/second source phases are known0 andpi/2, respectively.

Return `parameters:[13 numbers]` and `stripe:[2 numbers]`. Additional JSON
metadata are ignored. The saved program is actually executed and its returned
model is independently recomputed; a written report is not a substitute.

## Functional verification and resources

Twelve new incoherent calibrated settings at462–765nm test left/right domains,
background, mixed apertures and two wide-minus-narrow aperture pairs. Angles
are within46–76degrees and azimuths within0–180degrees. All criteria must hold:

- normalized Mueller maximum absolute error at most0.050 and RMS at most0.012;
- maximum error of wide-minus-narrow depolarization-index difference at most0.016,
  with index `sqrt(clip((sum(Mij^2)-1)/3,0,1))`;
- maximum total unpolarized reflectance error at most0.0026 of incident power.

These are different observables: normalized polarimetry does not normalize
away the absolute-reflectance requirement. Parameter differences never add
another hidden acceptance criterion.

The solve limit is 3 hours, 8 CPUs, 16 GiB, 0 GPUs. Each fresh CLI stage has120seconds wall
and CPU,2GiB address space,one BLAS thread and32MiB ephemeral scratch. Program
size is at most256KiB and output JSON at most2MiB. Previous-stage files, other
development files, network, subprocesses and IPC are unavailable in grading.
The separate verifier has2400seconds,1CPU and4GiB. A trusted instrument fault
is an infrastructure error rather than a fabricated scientific zero.

Physical limits are closed. Arithmetic roundoff at inclusive bounds is handled
by the documented four-operand-ULP rule in SPEC; this is not physical slack.
