# Task 38 submission and numerical conventions

This is a plane-wave problem with a four-dimensional time evolution at each momentum. The container provides Python, NumPy and SciPy. Derive and implement the propagation and Fourier representations yourself. No spatial mesh is needed.

All frequencies, times and momenta use the normalized units in the instruction. A Floquet multiplier is the eigenvalue of the one-period propagator for T=2π/Ω. Report multipliers as JSON [real, imaginary] pairs, in any order. Define the amplitude growth rate by log|multiplier|/T. Use positive dissipation in the energy identity (dH/dt=P_{mathrm{pump}}-P_{mathrm{diss}}).

## Main declaration

`submission.json` has keys `schema_version` (the string `q10-v2`), `question` (the string `q10`), `design` (object with `kind` and `omega`), and `evidence` (paths keyed by `band_edges`, `floquet`, `time_history` and `derivation_checks`). Each declared file must be JSON. Use `strength` and `resonance` for the two mechanisms. Write the physical derivation and interpretation in `report.md`.

## Band edges and Floquet samples

- `band_edges` contains `cases`, with exactly 18 rows keyed by `kind`, `omega` and `m`. Each row records the increasing pairs `lossless_edges` and `weak_edges`. For m=0.1 also provide `damped_positive_edges` and `damped_usable_edges` for γ=0.01. Give an empty list if that interval is absent.
- `floquet` contains `modulated`, with 48 rows covering k=1,3,5,8, both mechanisms, the three Ω values and γ=0,0.01 at m=0.1. Each row has keys `kind`, `omega`, `gamma`, `k` and three sets of four multipliers named `monodromy`, `harmonic_7` and `harmonic_11`. Fourier orders run from −N to +N. Explain how you select the four physical branches from replicas.
- `floquet.static` contains the three m=0 and γ=0 cases k=0.5,2,5 with Ω=1.8 for the period. Each row has `k` and four `multipliers`.

## Direct time evolution and equation checks

Use the state X=[E,B,Q,V], with V=Q̇, and initial complex vector [1, 0.3+0.1i, 0.2−0.1i, 0.1+0.4i] at t=0. Use a single Fourier component, with the Hermitian-square convention that its electromagnetic energy is (|E|²+|B|²)/2. This fixes the common scale for its oscillator energy and work.

- `time_history` has `checks`, with six rows for both mechanisms and k=1,5,8 at Ω=1.9, m=0.1 and γ=0.01. Integrate 12 periods. Give `kind`, `k`, `coarse_history` and `fine_history`. Each history has one [time, Euclidean norm of X, total energy] row at the end of each period. Use separate time resolutions, state them in your report and give `net_work`, a list of the 12 accumulated values of the time integral of pump work minus dissipated power, starting at t=0.
- `derivation_checks` has `checks`, with one row per `kind` at k=0.85, Ω=1.8, γ=0.01, m=0.1, t=0.37 and the state vector above. Supply the 4×4 `evolution_matrix_EBQV` with each complex element as a pair, and `energy_pump_dissipation`, the three scalars [total energy, instantaneous signed pump power, instantaneous positive dissipated power].

For the exact lossless edges, check the collision of the relevant pair of Floquet multipliers at −1 and use continuation from the unmodulated lower-polariton crossing. A finite growth cutoff is a separate definition used only for the usable damped interval. The verifier compares the declared quantitative results with independent reference calculations. Derivation, branch tracking and the scope of conclusions are separately reviewed from the report and code.
