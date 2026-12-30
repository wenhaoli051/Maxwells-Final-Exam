# Task 36 · Coherent self-imaging in a spatially multiplexed loop

Three amplified four-mode links must share one programmable glass circuit design. On any link install a single processor after the fibre and recirculate through the **same span and settings** on every visit. At 4, 8 and 12 visits recover every complex input vector in its original port basis with negligible distortion, differential delay or noise enhancement. There is no output equalizer. Infer the links from intensity measurements and design the processor, heater cross section and three static power patterns.

## Link calibration

Use exp(−iωt), optical wavelength 1.55 µm and normalized detuning x=40 ps times angular frequency offset, −1≤x≤1. All port amplitudes are flux-normalized. The span transfer in fixed physical port bases is S diag(D) V†. S,V are unknown frequency-independent unitaries. The four channels have

    D_j = exp[a_j + b_j x + i (t_j x + d_j x²/2)].

Each of the four parameter columns sums to zero. Sort by increasing a. Each a lies within 0.018 of its corresponding entry of (−0.135,−0.045,0.045,0.135). Bounds on |b|, |t| and |d| are 0.035, 7 and 3. Scalar carrier phase and common propagation time have been removed. A frequency-independent scalar phase and internal basis conventions are unobservable. Keep one consistent representative throughout the records.

The file public/bench.npz contains 16 complex unit states as rows of states, 17 detunings in x and power[3,17,16,16]. Each reading is the squared modulus of the projection onto the selected output state with one input state launched, indexed by link, frequency, output state and input state. Errors are independent additive normal with standard deviation 1.5×10⁻⁶. No processor or recirculation is present during calibration.

## Processor

Build 28 successive banks. At the entrance to each choose any subset of disjoint nearest-neighbour couplers on the four rails. A coupler of sign s=±1 has diagonal entries cos θ and off-diagonal entries i sin θ, θ=s(π/4+δ). Unpaired rails pass unchanged. After these couplers the four heaters of this bank act together. Use one common coupler layout and cross section for all links. Use no external phase trims. Neglect parasitic optical coupling, differential cold path lengths and chip dispersion within the band.

All transverse lengths are in µm. Rails are centered at X=(−1.5,−0.5,0.5,1.5)p and y=0. Choose pitch p in [27,37], core width w in [4,5.6] and heater width H in [4,8]. The local optical problem of each rail is scalar with zero field on |X−X_rail|=10 or |y|=10. The rectangular core has height 4 and index 1.468 in 1.444 cladding. Only the real positive fundamental mode participates. Normalize integrated squared field to one. Only the core index responds to temperature with derivative 4.6×10⁻⁵ K⁻¹. Use first-order propagation phase from the spatially varying index perturbation. Increasing propagation constant advances phase.

Each bank is 8 mm long and thermally independent of other banks. Solve steady conduction with uniform conductivity 1.40 W/(m K) over |X|≤2p, −25≤y≤8. Hold the bottom at ambient, insulate the sides and deposit each heater's power uniformly as inward flux across its width on the top face directly over its rail. The rest of the top is insulated. Ignore end effects. Choose nonnegative powers up to 300 mW each, at most 17000 mW total per program.

## Operating tests

For each link, require the end-to-end map T after each specified visit count to be near identity up to one scalar phase, taken from its trace. Minimize worst Euclidean field error for unit coherent inputs. Measure differential delay by the largest singular value of the trace-free part of −i T⁻¹ ∂T/∂ω, retaining its full complex structure. After each visit add independent circular complex noise of covariance I in the four ports. Start noiseless and do not rescale between visits. Limit worst final noise variance in any normalized output projection relative to the number of visits.

Nominally δ=0 and powers are exact. Hidden conditions combine a common |δ|≤0.009 rad, one common heater power factor in [0.985,1.015], and changes of a and t in the original modal bases. Add independently selected offsets up to ±0.023 to a and ±0.31 to t, centering each offset vector by subtracting its own mean before addition. Within a run all changes persist across visits. Power limits apply before errors. Aim for percent-level field errors, a few ps of residual delay at nominal and at most a few tens of ps under drift, with noise enhancement modest compared with unity.

## Evidence

Use NGSolve for both transverse optical and thermal fields at two resolutions. Retain field and design records. In report.md address ambiguity, physical synthesis, convergence, noise, sensitivity and limitations. Submit run.py, report.md and answer.npz in /app/submission. Use real floating arrays including integer-valued codes and complex floating arrays where specified.

* device[3] gives w,p,H. mask[28,3] gives signs on rail pairs 01,12,23, using zero for absence. power[3,28,4] gives heater powers in mW.
* neff[1] gives effective index. mode[9,7] gives the optical field at local coordinates −4,…,4 by −3,…,3. temp[4,13,5] gives temperature rise per unit **line power of 1 W/m** in each heater at X/p=−1.8,−1.5,…,1.8 and y=(−17,−5,0,4,6). phase[4,4] gives rad/mW by rail and heater. Repeat these four arrays with prefix coarse_ at lower resolution.
* coeff[3,4,4] gives a,b,t,d as columns and complex basis[3,2,4,4] gives S,V. Complex chip[3,4,4] gives the single-visit processor alone. Complex span[3,9,4,4] gives the fibre alone at x=−1,−0.75,…,1.
* Complex prop[3,9,2,3,4,4] gives nominal records by link, same nine detunings, visit count (4,12), quantity (T, trace-free delay matrix in ps, accumulated covariance), row and column. Preserve the phase of your model in these records.

## Execution and hand-in

Use NGSolve for the required physical calculations. The installed environment provides NGSolve 6.2.2608 in /opt/em-suite/fem/bin/python3. The default python3 is /opt/em-suite/fem/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
