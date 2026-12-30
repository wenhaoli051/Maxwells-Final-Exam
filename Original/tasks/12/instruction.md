# Task 12 · Two Brillouin amplifiers sharing one acoustic guide

Build a single surface-wave device in which two optical pump–Stokes pairs interact with different mechanical resonances. Keep both pumps on. Attain high selective coupling, suppress coherent conversion and predict the complex delay and distributed noise of the loaded amplifier. Choose the buried loading profile, a spatially patterned photoelastic medium and the two pump settings. No wavelength demultiplexer, output alignment or post-processing is available.

## Cross section

Use µm, ns, GHz and exp(iβz−iωt). The structure is mirror symmetric in x. On 0≤x≤1.8 there are twelve columns of width 0.15. The substrate occupies −0.90≤y≤0. In column i replace the upper 0.10 Hᵢ of substrate with nitride. Choose Hᵢ in {0,1,2,3}, neighbouring heights differing by at most one code and 13≤ΣHᵢ≤28 on the half section. The tellurite film occupies 0≤y≤t with t in [0.34,0.46]. Air extends another 0.90 above the film. The interfaces are bonded and the optical media nonmagnetic, isotropic and nondispersive at rest.

| Solid | Optical index | Density in g/cm³ | Longitudinal speed | Shear speed |
|---|---:|---:|---:|---:|
| Substrate | 1.444 | 2.20 | 5.94 | 3.72 |
| Nitride | 2.020 | 3.10 | 10.30 | 5.95 |
| Tellurite | 2.180 | 5.60 | 3.51 | 1.95 |

The registration parameter b spans [−1,1]. At β=7.20(1+0.013b) rad/µm use the lowest positive-frequency **physical vector Maxwell mode** of each symmetry, A then B. A has even electric x component and odd y,z components in x. B has opposite parity. Impose perfect electrical conductor walls at |x|=1.8 and the lower and upper limits of the optical domain. Use air index 1 and c=299.792458 µm/ns. Normalize integrated relative permittivity times squared electric field magnitude to one over the full section. Choose Eₓ,Eᵧ real and E_z imaginary.

The backward Stokes mode in each channel is the time reverse of that channel's pump mode. Neglect their small fractional frequency difference for the spatial profiles. Both beats drive elastic waves at axial wave number 2β. Solve isotropic three-component elastodynamics in the solids with clamped sides at |x|=1.8, clamped bottom and a traction-free top. Use the lowest four frequencies fₘ with odd uₓ and even uᵧ,u_z, in increasing order starting at zero. Take uₓ,uᵧ real and u_z imaginary, with full-section integrated density times squared displacement magnitude equal to one in the numerical units above. Individual mode signs are free.

## Material design

Divide the film into four equal rows from bottom to top within each column. Each cell has two real signed blend parameters Pₓ,Pᵧ in [−1,1] with |Pₓ|+|Pᵧ|≤1.4. Adjacent cells sharing an edge may differ by at most 0.9 in each parameter. Mirror the pattern. Set P_z=(Pₓ+Pᵧ)/2. Per unit local volume strain the diagonal derivatives of inverse relative permittivity are −0.1 Pᵢ. Neglect shear photoelasticity, moving boundaries and all photoelasticity elsewhere. Blending leaves the other properties unchanged.

Define the signed coupling Fₘⱼ by the full-section dielectric perturbation matrix element between the forward pump and backward Stokes mode j induced by mechanical mode m. Specifically take the Stokes bra, the **conjugate** of the +2β strain-induced relative permittivity perturbation and the pump ket. Strip the axial factors and divide by 0.1. Use no additional frequency or energy prefactors. A targets mechanical mode 0 and B targets mode 1.

At b=0 let Uⱼ be the largest absolute target coupling for optical channel j attainable for this geometry if only the separate bounds |Pₓ|, |Pᵧ|≤1 applied. Retain the stated relation for P_z. Use these two fixed scales for all b. Maximize the smaller normalized absolute target coupling over both channels and b=−1,0,1. The design specification for every other coupling is at most 0.6% of that channel's absolute target at the same b. Seek near-optimal performance for the chosen structure under the full constraints. Maintain selectivity between the three registrations.

## Driven response

Let the real positive pump controls be at most 30 each, constant over b. In units of integrated amplitude gain, define the two entries of a modal coupling column cₘ as the corresponding signed Fₘⱼ/Uⱼ times the pump control, with the second entry additionally multiplied by exp(0.6i). The four-pole small-signal constitutive model uses common pump-minus-Stokes detuning ν in GHz and half widths γ=(0.0028,0.0032,0.0035,0.0040). The susceptibility of mode m is χₘ=1/[1+i(ν−fₘ)/γₘ].

Over one unit length the local generator of the two forward-evolving Stokes amplitudes along their path is −0.06 I + Σₘ χₘ cₘ cₘ†. Pumps are undepleted. The additive distributed noise is circular, spatially white and independent between mechanical reservoirs, with covariance per unit length 2(nₘ+1) Re χₘ cₘ cₘ† for occupations n=(100,87,94,105). There is no incident noise or additional noise source.

At either selected resonance seek a field gain of two on its intended channel, the unpumped transmission on the other and percent-level or smaller converted fields for arbitrary coherent excitation. Let T be the complex field transfer. Report the excess delay operator i T⁻¹(∂T/∂ν)/(2π) in ns, without Hermitian projection. Retain all four poles simultaneously. Check the output noise matrix including cross-correlations.

## Evidence

Solve both full vector problems with NGSolve at two spatial resolutions. Explain modal identification, material synthesis, selectivity, noise, delay, convergence and limitations in report.md. Preserve raw fields and search records. Submit run.py, report.md and answer.npz in /app/submission. Use real floating arrays including integer-valued codes except where complex specified.

* height[12], cap[1] give H,t. blend[12,4,2] gives Pₓ,Pᵧ. unit[2] gives U and pump[2] gives controls.
* For b=−1,0,1 use wave[3,2] for vacuum wavelengths, freq[3,4] for acoustic frequencies and force[3,4,2] for F. Repeat all three and the two field arrays below with prefix coarse_ at lower resolution.
* light[3,2,12,9,3] and sound[3,4,12,8,3] give modal fields by b, mode, column center, y and component. Use y=(−0.375,−0.25,−0.15,−0.05,t/8,3t/8,5t/8,7t/8) and add t+0.075 for light. Report real x,y components and the imaginary z component for electric field or displacement. Use acoustic signs consistent with force.
* Complex link[3,2,5,3,2,2] gives response by b, target mode j, detuning ν=fⱼ+kγⱼ with k=(−4,−1,0,1,4), quantity (T, delay, output noise covariance), output row and column.

## Execution and hand-in

Use NGSolve for the required physical calculations. The installed environment provides NGSolve 6.2.2608 in /opt/em-suite/fem/bin/python3. The default python3 is /opt/em-suite/fem/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
