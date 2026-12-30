# Material, Maxwell and calibrated measurement contract

This is a controlled local-planar anisotropic Jones screen with a paraxial
coherent collector. Lateral edge scattering, shadowing and full finite-beam
Maxwell coupling are outside this defined model. A complete solution need not
use a named algorithm, but must implement the disclosed material family.

## Coordinates, tensor and boundaries

Physical lateral position is `X=80000*x` nm. The substrate plane is `z=0`;
the top air/film interface is `z_top=-d(x)`. Let
`u=(z-z_top)/d(x)`, increasing from0 at air to1 at substrate. Positive tensor
rotation is from laboratory+x to+y. `R(t)=[[cos(t),-sin(t)],[sin(t),cos(t)]]`.
The material tensor, index laws and all13 bounds are in instruction.md.
The film is continuous in depth; no fictitious internal reflection plane is
introduced by an effective thin-sheet replacement.

Use time dependence `exp(-i*omega*t)` and conserved `q=kx/k0=sin(theta)` in
the incidence plane, `k0=2*pi/lambda_nm`. Rotate the laboratory in-plane tensor
to the incidence frame using
`Q=[[cos(az),sin(az)],[-sin(az),cos(az)]]`, so `epsilon_inc=Q*epsilon_lab*Q.T`.
The normal component remains `n*n` and there are no normal couplings.

The tangential state is `F=(Ex,Ey,Z0*Hx,Z0*Hy)` and obeys
`dF/dz=i*k0*A(epsilon(z),q)*F`. One may obtain `A` directly from
`Ez=-q*(Z0Hy)/epsilon_zz`, `Z0Hz=q*Ey`, `D=epsilon*E`, and
`A*F=(Z0Hy+q*Ez,-Z0Hx,q*(Z0Hz)-Dy,Dx)`.
The generic `optics_math.maxwell_generator` implements this local algebra.
Ordered propagation and the candidate depth profile are to be constructed by
the program. In general different depths do not commute.

Enforce tangential-field continuity at both outer interfaces. Incident,
reflected and transmitted states use the unit-p/s electric-amplitude basis
returned by `plane_wave_basis`. Reflected p has positive tangential Ex.
For a top-to-bottom transfer `T`, solve
`[T*F_ref,-F_trans]*[r;t]=-T*F_inc`.
The longitudinal wavevector has the outgoing/decaying branch. The ambient
and substrate are homogeneous half-spaces; no bottom reflector is present.

Jones order is(p,s). Stokes order is(I,Q,U,V), with
`V=-2*Im(Ep*conj(Es))`. Normalized Mueller means the incoherent aperture's
absolute Mueller divided by its M00. Total R is that absolute M00 for unit
incident unpolarized power, not a selected analyzer-port ratio.

Numerical evaluation must resolve continuous ordered propagation adequately.
The verifier uses a high-order ordered propagator; equivalent converged
matrix-ODE or layered methods are accepted. A coarse fixed midpoint stack is
not the definition of the physical material. No specific integrator is required.

## Known spatial source and collector

For an actual slit `(center,half_width)`, use `xi=(x-center)/half_width`.
The two source functions are unit-amplitude rectangular modes on[-1,0] and[0,1].
Their calibrated coherence matrix is
`Gamma=[[1,.75*exp(i*psi)],[.75*exp(-i*psi),1]]/2`.
First/second exposure phases are respectively0 andpi/2 in every spectral
channel. They are factory calibration, not fitted specimen unknowns.

The local Jones matrix `J_top(x)` is referenced to each local top interface.
To use a common laboratory plane multiply by
`exp[-2i*k0*cos(theta)*(d(x)-525nm)]`.
The film propagation is included once; this additional factor is the external
air path. The525nm reference is a common phase gauge, not a thickness prior.

For each source half `a`,
`D_a(t)=integral_half J_top(x)*plane_phase*exp(-i*t*xi) dxi/sqrt(2*pi)`.
The collected polarization map integrates
`sum_ab Gamma_ab D_a rho D_b^dagger` over `t in[-.8,.8]`.
Here `t=delta_kx*half_width*80000nm`. Fixed t-pupil is not a fixed camera NA.
This calibrated scalar/paraxial convention defines power for the task.

Use seven Gauss nodes on each spatial interval split at the stripe boundaries,
stripe center and source center, and24 Gauss nodes over the pupil. These
transverse numerical rules specify the factory operator. The supplied
`slit_samples` and `collected_mueller` perform only this generic operation on
Jones/thickness arrays you supply; no specimen response is computed for you.

For a uniform identity-Jones reflector let
`C=integral sinc(t/2)^2/(2*pi)dt` and
`Xc=integral cos(t)*sinc(t/2)^2/(2*pi)dt` on the same pupil.
The known reference throughput is `eta=C+.75*Xc*cos(psi)`.
For input `u` and analyzer `v`, measured mean intensity is
`trace(vv^dagger Phi(uu^dagger))/eta`.
Equivalently it is `.5*s(v).T*Mraw*s(u)/eta` with the stated Stokes sign.
It is not divided by specimen M00, specimen reflected power, or a fitted gain.

## Synthetic calibrated precision

Each of the two exposures with share `f` and half-width `h` returns seven
independent Gaussian calibrated intensities with standard deviation
`.00035*sqrt(.018/(f*h))`. Fractions sum1. This is a disclosed synthetic
precision law, not an absolute photon count or a claim of equal photon costs
for full Mueller tomography and a selected polarization port. A realized
Gaussian reading can be slightly negative; the passive physical mean cannot.

Initial normalized Mueller entries have independent sigma0.00065 and initial
total R has independent sigma0.00031. Locator sigma is0.0025. All source,
relay and collector calibration is known. Active spectral wavelengths span
426–738nm under the permitted commands; the same material laws apply there.
Held incoherent predictions are uniform-slit Jones intensity averages over
the announced462–765nm range. Their total R, normalized Mueller and aperture
depolarization contrasts are independently recomputed from your returned model.

## Interfaces, equivalent models and machine endpoints

The CLI and resources are in instruction.md and stage_schema.json. No layer
label is required. When a rotation/stress combination is unobservable, any
model making the required predictions passes; hidden parameter truth is not
an extra score.

Inclusive mixed-slit bounds use four times the largest binary64 ULP of the
actual operands and declared bound. For example the center-difference guard
uses `4*max(ulp(center),ulp(fixture_center),ulp(.040))`; the width guard uses
`4*max(ulp(width),ulp(.100),ulp(.145))`. Inferred material/geometry interval
checks similarly use `4*max(ulp(value),ulp(low),ulp(high))`. This only handles
floating-point construction of closed endpoints. It is not an optical or
statistical tolerance; materially exterior values remain invalid.
