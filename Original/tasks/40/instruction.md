# Task 40 · Commission a continuous-wave frequency doubler with a floating electrode array

A patterned waveguide produces second-harmonic light for an inspection line. At low power the orientation of each nonlinear section can be switched electronically on a characterization fixture. The production die gets just **one permanent domain pattern**. The thermal transient during startup or a two-dwell safety shutter operation can undo a good cold alignment. The operator needs a startup program for three pump levels. A second line supplies a coherent pilot after the waveguide. The generated light must add constructively to it. The customer also needs forecasts of the device alone and of the combined output during a phase cycle. Your bench laser does not reach the customer's wavelength. The cold survey uses a floating drive matrix and short pulses. Hot calibration and production both use continuous waves but their reference fibres differ. Commission the same chip across the three fixtures.

This is a synthetic optical experiment. Design the optical measurements and two heating trials, then commit the domain pattern and temperature commands. You receive no susceptibility map, dispersion coefficients, internal taps, thermal constants or thermometer calibration.

## Device notes from fabrication

- There are 64 equally spaced thin nonlinear sections numbered 0 through 63 from input to output. A polarity is exactly −1 or +1. Reversing it flips the section's generated field. These fields combine coherently in a single forward mode. Pump depletion, multiple reflections, inter-pulse optical storage and temperature-dependent loss are negligible. The same nonlinear coefficients apply on the cold, hot and production fixtures. Each section has a fixed, unknown complex weight. The sum of the 64 weight magnitudes is one.
- x is the pump frequency offset in units of the specified tuning range. T is the mean temperature offset and G is half the output-minus-input temperature difference, both in calibrated thermal units. The axial temperature profile is linear. The local phase mismatch varies smoothly with x and local temperature. Shop metrology resolves dispersion through second order and a linear thermo-optic response, with no mixed dependence detectable. Propagation phase accumulates along the line. Both benches and the production line compensate the propagation phase common to all sections, using the first section as the fixed reference plane. Its own complex weight has unknown phase but stays constant across states. Neither the sign of material dispersion nor the sign of the thermal mismatch is specified. Tuning any single control by one unit changes the propagation phase difference between neighboring sections by less than one radian. Static phase errors need not be smooth.
- Field amplitudes are normalized to the sum of perfectly aligned contributions at the actual pump power. Under continuous illumination the dimensionless efficiency eta is the squared magnitude of the normalized output field. In the undepleted regime the physical harmonic power scales with the square of incident pump power at a given eta. Use the same whole-chip field normalization at intermediate planes.
- Each heating trial contains 18 equal dwells numbered 0 through 17. Production runs contain 64 dwells numbered 0 through 63. Each starts with the optical measurement. Heat deposited in that dwell affects later measurements. The fast bath adds its command b uniformly to the chip. The extra mean rise T−b and the gradient G carry the entire thermal memory, both zero before each trial or production run and continuous across a shutter closure. The mount is a stable linear thermal system sampled once per dwell, with two coupled modes. Sources of heat are weak absorption of the fundamental and weak absorption of generated light at two interfaces. One is at the waveguide exit, and one is at an unmarked section boundary between 35% and 66% of the distance along the guide. Heating in each region tracks the local optical power of the relevant color. Absorption is too small to measurably attenuate the light. Switching the bath itself does not heat either mode. No thermometer sees the internal optical field.
- The two thermometer voltages are fixed but unknown independent affine readouts of T and G. They do not need to equal the end temperatures. The same sensors are used throughout. Gaussian errors below are independent, additive and zero mean. Acceptance uses the underlying noiseless device.
- The cold coded fixture has **no optical phase reference**. Only during the cold survey the field from section j arrives delayed by j time bins. Each section emits the same rectangular packet of six consecutive bins, of constant envelope and unit energy. Its whole packet carries an additional phase advance proportional to j. The proportionality in radians per section is affine in x, with unknown intercept and slope both in [−0.14,0.14], common to every cold measurement. These extra phases describe the surveyed delay line, not the waveguide itself. Within each bin the fields add coherently. The photometer integrates power across the whole packet train, without resolving arrival times. Single-section energy is unchanged from the continuous-wave normalization. There is no other bandwidth effect on the defined complex weights or mismatch. The delay line is completely bypassed in both hot bursts and production. The long waves then overlap fully without this extra phase advance.
- A calibrated external pilot is available after the exit heat contact for both hot calibration and production. In the same field normalization, the pilot amplitude is lo = 0.35 at every pump level. The detector measures power after coherent superposition in the same spatial mode. The pilot is injected downstream and has no thermal or optical feedback. The combined reading can exceed one.

### Test fixtures

**Cold electrical pickup.** The short-packet rack routes section addresses across an 8 by 8 floating electrode matrix. For address j write j = 8u + v with u,v between 0 and 7. Its row is (u + 2v) modulo 8 and its column is (u + 3v) modulo 8. Each section draws a signed bias current equal to its polarity in normalized units. Each row bus and each column bus returns the algebraic sum of the currents at the eight sites on that bus. The requested polarities are applied exactly.

There are sixteen independent sources of fast phase noise, one per return bus, each uniform on [−π,π] radians per current unit. The return currents modulate the optical delay line. On each shot the phase advance **per section** of that line acquires the sum over all buses of the return current times its instantaneous noise sample. This increment is common to all packet delays in the shot, so the section at address j acquires j times the increment in addition to the static advance above. It does not shift the packet envelopes. The detector reports the ensemble mean of integrated energy over many such shots, followed by the specified read noise. Use the exact ensemble average. The beam is coherent within a shot. Neither hot testing nor production uses this matrix or delay line.

**Reference link.** In production, the commanded pilot phase is the actual pilot phase in radians, referenced to the first section. Phase zero defines the positive real axis throughout the production band. During hot tests the pilot uses a temporary lossless link. It adds the same unknown phase offset to all commands at a given frequency x. The link is phase locked to the production reference at x = 0. Away from lock its unwrapped phase offset in cycles is smooth, with magnitude of the derivative with respect to x below 6 cycles per frequency unit over the bench range. Delay and higher dispersion are unknown. No other phase calibration, internal spectral samples or delay readout is available. This link never affects the generated field itself. It is disconnected before production.

## Instrument protocol

Use python solve.py INPUT.json OUTPUT.json. Each response is a single JSON object. The stage field of the input selects one of four calls. Each input contains all earlier data and accepted settings. Numeric values must be finite, with the indicated shapes and inclusive bounds. Booleans are not numbers. Extra fields are ignored. Each invocation runs afresh with a 60 second limit. Each row is one request unless noted otherwise.

**1. survey**

The input contains x0 (the customer's center, between 0.61 and 0.875), levels [0.58, 0.81, 1.00] in units of rated incident pump power, lo (the reference field amplitude 0.35), steps (18 calibration dwells) and readout [−2, 2, 4, 11] (production dwell offsets relative to shutter closure).

Choose five calibration states and 370 polarity codes. Return states with five rows [x,T,G], with x in [−0.45,0.45] and T and G independently in [−1,1]. Return codes as 370 rows of 64 polarities. Every code is measured at every state. The fixture imposes these temperature profiles at negligible optical heat load.

**2. pulses**

You now receive volts [5,2] in state order (noise standard deviation 0.000001) and powers [5,370] in state and code order. Each power is the integrated cold packet energy with additive noise of standard deviation 0.0000003. Small negative readings are possible.

Request two heating bursts. Return runs with two rows [x,p,b], with x in [−0.45,0.45], pump power p in [0.35,1] and a constant bath b in [−0.75,0.75]. Return patterns as two rows of 64 polarities. Each burst starts from reset, using its fixed polarity row. Both bursts use the same temporary reference link described above. Also return phase with shape [2,18]. It gives the pilot phase in radians at each dwell of each burst in [−3.15,3.15]. Each dwell permits just one phase reading.

**3. write**

You now receive trace [2,18,4] in burst, dwell, channel order. The four channels are voltage 0, voltage 1, eta and the combined reading at the actual pilot phase including the reference link. Noise standard deviation is 0.000001 on each channel. Small negative power readings can occur.

Return pattern, one vector of 64 polarities, and bath, three rows of 12 commands, one row for each nominal pump level in the given order. Every command must be in [−1,1]. Successive commands in a row may differ by at most 0.48. The initial command is free. Command j drives dwell j for the first 12 dwells. Hold the last command through dwell 63 except during the recovery interval.

In every production run, the safety shutter blocks the incident pump completely for two successive dwells, beginning at an unknown integer dwell s between 24 and 36 inclusive. The incident and harmonic powers then both vanish. Thermal relaxation continues. Frequency and pump power return to their pre-interruption values immediately after reopening. The bath controller receives a trigger at reopening. Also return restart, three rows of six commands, one row per nominal level. Apply that row starting at s+2 for six dwells, then resume holding the last bath command. Each value must be in [−1,1] and every step, including both transitions to and from the held command, is limited to 0.48. All tables and the domain pattern are now frozen.

**4. watch**

Input adds loads, twelve rows [i,x,p,s] for fresh production runs. Index i selects the nominal row, 0 through 2. Frequency x is within 0.012 of x0 and p within 2% of levels[i]. Return eta, a 12 by 4 array in [0,1], predicting your efficiency at the four offsets in readout order. Also return bright [12,4] in [0,1.8225] for the combined readings at those same instants. The pilot phases are respectively 0, π/2, π and 3π/2 in every watch run. No new measurements are supplied.

## Acceptance of one device

The laboratory tests 15 undisclosed production runs per nominal level over the same ranges of x, p and s as watch. A run has fixed frequency and power whenever the pump is on. No controller adjustment beyond the submitted commands is possible.

- Every illuminated dwell from dwell 12 onwards, including the first after reopening, must reach efficiency 0.31 and an in-phase field component of at least +0.48 referenced to the zero-phase pilot.
- Over all these illuminated dwells in each run the range of efficiencies must not exceed 0.04. By the last six dwells the temperature profile must have settled, with T and G each varying by at most 0.002 peak to peak during those six.
- Throughout each run, even with the shutter closed, both temperature end offsets must remain within [−1.35,1.35] at every dwell start.
- On the separate twelve watch runs the absolute error in every efficiency prediction and every combined reading must be at most 0.015.

All calls and all checks must succeed. No rounding is applied.

## Development files

In /app/input, example_input.json, example_pulses.json, example_write.json and example_watch.json illustrate one arbitrary sequence of instrument requests. The example uses its own sample, arbitrary electrical codes, unoptimized patterns and a flat bath. Its purpose is to illustrate file layout. During evaluation the lab responds to your actual requests. The optional command python heatline.py demo_line.json result.json simulates a user-defined thermal test line. It is a generic numerical workbench. Its geometry, source strengths and boundary conditions are independent of any assessed chip.

## Submission and reward

A reward of 1 requires all 12 independent systems to pass in full. Otherwise the reward is 0. Only the regular, self-contained file /app/output/solve.py (maximum 256 KiB) transfers to the verifier. Use the two file paths on the command line. Write one finite UTF-8 JSON object without duplicate keys to the output path (maximum 2 MiB). Exit normally. Invalid responses, missing outputs, nonzero exits or timeouts fail that system.

Development has 8 CPUs, 16 GiB memory, no GPU or network. Each invocation in the verifier runs Python 3.12 with -I -B, NumPy and SciPy, in a fresh isolated directory, one thread, one process, maximum 60 seconds wall time including imports, 2 GiB address space and 32 MiB scratch. There is no network, subprocess access or persistent workspace.

You have 10800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
