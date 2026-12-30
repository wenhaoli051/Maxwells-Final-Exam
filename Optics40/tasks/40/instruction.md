# Task 40 · Opposite thermal rotations of one Casimir rotor

Design one buried optical texture that turns a passive birefringent rotor in opposite directions under two counterclockwise cycles of vacuum gap and temperature. Require reliable orientational order throughout both cycles and actual mean rotation in the presence of rotational diffusion. Demonstrate the competition between the static and finite-frequency electromagnetic fluctuations.

## Device

Two plane bodies are separated by vacuum of width d. The fixed body has twelve homogeneous biaxial nanolayers on a semi-infinite substrate. The facing body is a semi-infinite rotor whose in-plane angle θ increases from x towards y and has period π. Both bodies and the field share a temperature T at each setting. Use local reciprocal nonmagnetic response with no separate dc conductivity. Disregard edges, expansion, tilt, gap motion due to pressure and parasitic torques.

Lengths below are in μm. At imaginary angular frequency iξ put s=ξ/c in μm⁻¹ and fᵣ(s)=1/[1+(s/r)²]. The material tensor specified by b and a complex number w is the real relative permittivity

    [ b+Re w   Im w       0 ]
    [ Im w     b−Re w     0 ]
    [ 0        0          b ] .

All axes are in a common laboratory frame. The rotor has b=1+1.1 f₅.₅ and w=0.50 f₅.₅ exp(2iθ). For the substrate and all nanolayers use b=1+0.40 Σᵣ fᵣ, summing over r=(0.15,0.75,2.0,6.5) μm⁻¹. The substrate has w=0.

Order the layers from the gap inwards, numbered j=0,…,11. Choose each thickness hⱼ in [0.020,0.160]. Use three layers of each of the four materials in any order. A layer of type k∈{0,1,2,3} has w=zⱼ fᵣ with r the kth entry above. Choose a fixed in-plane texture zⱼ with |zⱼ|≤0.37. Its magnitude sets the oscillator-strength imbalance between orthogonal principal axes. Its phase is twice the first axis angle. A zero imbalance is allowed.

Use NGSolve for the actual stratified electromagnetic boundary problems on two spatial discretizations. Retain retardation, polarization conversion, finite layer thickness and all multiple reflections. The static term is the thermal electrostatic limit. Use the interaction free energy of the two bodies relative to infinite separation.

## Angular observable

For each setting let F(θ) be the equilibrium interaction free energy per unit area. Separate the zero Matsubara contribution, with its half weight, and all positive Matsubara terms. For each sector report the first four angular coefficients Cₙ, n=1,…,4. Use the convention

    8πd² F(θ)/(k_B T) = constant + Σₙ≥₁ Re[Cₙ exp(−2inθ)] .

Use consistent area units. The rotor model uses harmonics 1 through 4 only. Its angular potential equals this retained part of the free energy per area times an active area of 6.0×10⁸ μm², with the angular constant discarded. Account for the angular anisotropy of the optical response even when the net torque is small.

As an independent field diagnostic, measure transmission into the fixed body with tangential electric data prescribed at its outer surface and decay in its substrate. Give the tangential E response at all 13 interfaces, including that surface, to each of the two unit laboratory tangential electric vectors. The in-plane Fourier factor is exp[iq(x cos α+y sin α)]. Use (s,q,α) in order

    (0.75,0.90,1.13),  (2.20,1.55,0.21),  (4.60,0.80,2.24).

Angles are in radians and wave numbers in μm⁻¹. Separately report the electrostatic potential at all interfaces for unit surface potential and (q,α)=(1.20,0.39).

## Thermal protocol

Each cycle has 24 settings in order, u=2πj/24, j=0,…,23. Return to setting zero after setting 23. The gap is in μm and temperature in K.

    cycle 1     d=0.60+0.23 cos u     T=430+190 sin u
    cycle 2     d=1.58+0.55 cos u     T=285+145 sin u

At each setting let the angle equilibrate on its circle. Record the complex orientational order ⟨exp(2iθ)⟩. Switch d and T instantaneously without changing the angle. During relaxation at the new setting use overdamped rotational Brownian motion driven by the new potential, with constant positive rotational mobility and Einstein diffusion at the new temperature. Record the limiting mean displacement of the continuously lifted angle, divided by π, starting from the previous equilibrium ensemble. This mean includes passages across the angular seam. Each entry j corresponds to the jump from j to j+1 modulo 24.

Require well-resolved, small changes of preferred orientation and a winding of +1 for the first cycle and −1 for the second in the complex order parameter. Obtain close to +1 and −1, respectively, for the sums of actual mean displacements in units of π. Achieve substantial destructive interference between the two sectors in the first angular harmonic on both cycles. Repeat the order and displacement measurements using only the static sector and then only the positive-frequency sector at the same temperatures.

Preserve the two full-cycle effects, order and competition at sampled common errors ξ₁,ξ₂,ξ₃ in [−1,1]. Multiply every thickness by 1+0.00060ξ₁, each texture zⱼ by exp[0.00045 i ξ₂ cos(1.83 j)] and every temperature by 1+0.00050ξ₃. Keep the design fixed.

## Submission

Submit run.py, report.md and answer.npz in /app/submission. Explain the design, field equations and matching, zero-frequency physics, convergence of angular and frequency integrals, and how thermal relaxation changes the net rotation. Save nominal arrays in float64 and complex128.

- thickness[12], material[12] and complex texture[12] give hⱼ, material indices and zⱼ.
- Complex spectrum[2,24,2,4] gives Cₙ by cycle, setting, sector (zero then positive) and harmonic.
- traces[3,13,2,2] gives interface fields by probe, interface, output component and input component, in x,y order. electrostatic[13] gives the potential.
- Repeat spectrum, traces and electrostatic with prefix coarse_ on the coarser discretization.
- Complex order[3,2,24] and real steps[3,2,24] give order and mean displacement by potential (full, static, positive), cycle and setting.

## Execution and hand-in

Use NGSolve for the required physical calculations. The installed environment provides NGSolve 6.2.2608 in /opt/em-suite/fem/bin/python3. The default python3 is /opt/em-suite/fem/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
