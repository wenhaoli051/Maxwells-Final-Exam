# Task 22 · Improve coherent capture across successive microring resonances

Design the geometry of a planar directional coupler and the coherent return circuit for a semiconductor laser. Increase the portion of a bidirectional sweep spent on narrow locking plateaus relative to a matched termination and demonstrate sustained capture at multiple distinct ring resonances in each direction. Explain how the feedback phase, resonance width and carrier response affect the occupied branches and the intervals of lost lock.

## Passive layout and physical calibration

Use a two-dimensional effective-index model with scalar `Ez`, a core index of 2.00 and a cladding index of 1.44. The reference optical frequency is 0.645 cycles/μm. Each coupler contains two equal-width guides, a 4.20 μm straight interaction section, and two equal quintic transitions. A quintic transition changes the guide centers from their interaction separation to 2.56 μm center-to-center, with zero first and second derivatives at both ends. Design the width `width_um` in [0.48, 0.54], the straight-section edge gap `gap_um` in [0.35, 1.05], and the length `taper_um` of each transition in [6, 12]. The longitudinal and transverse reflection symmetries of this geometry can relate its four ports. Verify the port reference planes and do not impose extra symmetry on the complex fields.

**Run Meep** to obtain complex port amplitudes for the submitted geometry, using the installed interpreter `/opt/em-suite/bin/em-fdtd-python`. Keep the matched straight-guide normalization and the DFT field/flux data. Determine the local propagation delay from the actual data. The registered tool establishes that the geometry was simulated. A hand-assigned ideal coupler cannot replace this step. The environment uses ordinary currents and electric/magnetic mode projections, so the workflow does not need the optional Meep EigenModeSource interface.

Use two copies of this coupler for the add-drop ring. From the measured complex amplitudes and group delay choose physical arcs for a nominal 1.45 GHz free spectral range. Use an intrinsic ring power linewidth of 17.1 MHz. The round-trip return through the first arc and mirror branch should accrue 0.30 phase cycles per nominal free spectral range. The relative length contributions of that branch are defined in the accompanying circuit protocol. Choose a single shared reciprocal mirror field magnitude in [0.45, 0.98] and a phase in [−π, π). Both stay fixed throughout both sweeps. Provide the reflected complex amplitude over the full band, including the matched termination control. Preserve passivity and use the same physical reference planes for the frequency and time models.

## Laser and independent checks

Model one laser field and its local carrier population with Henry factor 5, intrinsic and chip coupling rates divided by `2π` of 50 and 11 GHz, and a carrier recombination rate of 1/ns. Use the optical and carrier normalization supplied with the task. Use `exp(−i 2π f t)` and give the frequency and time units. Derive the free-running-to-emitted frequency curve from the complex return, find plausible locking branches and examine their linear behavior. Calculate the small-signal frequency-noise transfer near accessible narrow branches. State the bandwidth of any noise conclusion and how it follows from your model.

At each start, select and justify an available steady branch. Prepare its causal optical history, laser field, and carrier state, and verify the hold before beginning the ramp. For each direction use the same initial hold of 45 ns, a linear ramp between ±4.20 free spectral ranges at `3.40 × FSR / 480 ns` (about 1185.88 ns), and a 30 ns final hold. Use an ordinary launch for the matched termination. Analyze the sweep with a 5 ns trim at each end. Show the emitted frequency, free-running frequency and power, resolve consecutive narrow plateaus, and report transitions and intervals of lost lock. Compare 0.10 ps and 0.05 ps integration steps and save the observables at 0.005 ns spacing for all cases. A useful plateau stays close to one passive line while slowing the emitted-frequency ramp and preserving output power for a finite time. Report how consistently the waveform visits different resonances and how long it spends on these branches. Compare these measurements with your stationary prediction and identify the scope of each type of evidence.

## Submission

Run `/opt/em-suite/bin/em-fdtd-python /app/public/validate.py --init` to create templates. Populate the design and use `--design-only` before the registered Meep run. The registered calibration saves `meep/complex_ports.npz` and `meep/metadata.json`. Retain `design.json`, `theory.json`, those Meep artifacts, `source/`, and `report.md` under `/app/submission`.

Save each complete trajectory as it becomes available. Use `dynamic/increase_coarse.npz`, `increase_fine.npz`, `decrease_coarse.npz`, `decrease_fine.npz`, `matched_increase.npz`, and `matched_decrease.npz`. Each file contains `channels` and a real `values` array. Its eight columns are `time_ns`, `free_ghz`, `emitted_ghz`, `laser_power`, `relative_carrier`, `return_power`, `bus_power`, and `drop_power`, in order. Use `validate.py --case CASE` for early checks and run `validate.py` before stopping. Document how to reproduce the figures and the feedback model. The verifier independently reconstructs the submitted device and returns `1` only if all required checks pass. Save the original results of all completed cases.

In `theory.json` save `frequency_response` with `detuning_ghz`, `mirror_real_imag`, and `matched_real_imag`, using a common increasing detuning grid covering ±6.09 GHz and at least 41 points. Each complex column is stored as real/imaginary pairs. Save at least seven resolved passive peak positions and widths in `passive_peaks_ghz` and `passive_widths_ghz`, the straight-guide local transit `local_transit_ns`, and the emitted detuning of each initial stationary branch in `initial_branches`, indexed by `increase` and `decrease`. For the linear frequency-noise calculation, use the optical frequency forcing at fixed carrier pump, defined by perturbing the free-frequency term in the laser-field equation. Evaluate the output-to-input power transfer at the 17 logarithmically spaced values from 10 kHz to 100 MHz in `noise_frequency_hz`. Save those values in `noise_power_transfer` for each direction. Report the current control, dynamical result and the linear frequency-noise estimate separately.


## Time and final submission

The maximum answer time is 10800 seconds (3 hours). The execution environment provides 8 CPUs and 16 GiB of memory. Submit as soon as you consider the solution complete; do not wait for the time limit. Save a usable design, theory, analysis source and report early, retain completed trajectories as they become available, and keep a complete saved candidate while making later changes. Before submitting, run the public validation checks and ensure that all required files and actual solver results are saved under `/app/submission`. A chat response alone does not submit files.


## Numerical acceptance disclosure (2026-11-27)

The existing numerical limits are published in `/app/public/ACCEPTANCE.json`.
These distinguish physical device performance, mesh/refinement consistency,
and the accuracy of your reported predictions against independent replay.
All applicable checks must pass together; satisfying device performance alone
does not excuse an inconsistent reported spectrum, power or trajectory.
This disclosure does not change any numeric tolerance or the prescribed
experimental conditions. Required registered-solver evidence and the report
obligations above remain unchanged.
