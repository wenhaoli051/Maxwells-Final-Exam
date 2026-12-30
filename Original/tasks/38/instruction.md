# Task 38 · A two-ended oscillator that rejects a second pulse

Build a Mamyshev oscillator in an implanted silicon nitride guide. A pulse must sustain itself by crossing the spectral gap between its two reflectors on every transit. Deliver short energetic pulses at **both** ends with one common external dispersion setting. Suppress a competing delayed pulse, avoid a dynamically unstable operating point and quantify the coherent response to pump modulation.

## Waveguide

Use NGSolve for the fundamental transverse scalar electric mode at the three optical frequencies specified below. In µm the box is [−4,4] × [−3,3] with zero electric field on its boundary. A nitride ridge consists of two rectangular tiers centred at x = 0. The lower tier starts at y = 0. Choose lower and upper widths W,w and heights H,h in [1.48,1.95], [1.05,1.65], [0.16,0.24], [0.12,0.19] with W−w ≥ 0.16. An implanted region of width B in [0.68,1.30] with B ≤ w−0.15 spans H−0.04 ≤ y ≤ H+h−0.03, centred at x = 0. The rest of the box outside the ridge is silica.

The carrier wavelength is 1.557 µm. At angular offsets d = −0.014, 0, +0.014 rad/fs use nitride index 1.997+0.030d+0.002d² and silica index 1.444+0.015d−0.008d². Use c = 0.299792458 µm/fs and exp(iβz−iωt). Use the quadratic interpolant of the three propagation constants for group velocity and dispersion. Normalize the real electric mode by unit integral of its square over the box, with positive central field.

The power gain uses the implanted fraction Γ of the carrier mode's squared field. Define effective area A in µm² as the reciprocal of the integral of the normalized fourth power over nitride alone. Use the standard scalar Kerr coefficient with this area and n₂ = 2.4×10⁻¹⁹ m²/W. The implant has no additional index contrast.

## Cavity and pulse

Choose one physical length L in [0.30,0.50] m. On each transit a lumped approximation to erbium amplification acts first. The entire incident pulse receives natural-log power gain Γ P L/(1+E/(s A)), where E is the incoming pulse energy in pJ. Choose the fully inverted material gain setting P in [12,90] m⁻¹ and reservoir loading s in [2,22] pJ/µm². They are common to both directions. Use instantaneous energy saturation in this effective model. There is no further inversion memory.

Between amplification and the far reflector use single-mode cubic nonlinear Schrödinger propagation in retarded time over L, including second-order dispersion, instantaneous self-phase modulation and 0.32 m⁻¹ distributed power attenuation. Neglect counterpropagating interactions, nonlinear loss, Raman response and self-steepening. Use the same propagation convention in either direction, following the wave.

Use a periodic 32 ps envelope window with 512 equispaced time samples, starting at t = 0. Spectrum bin k represents k/32 THz offset, in unshifted FFT storage. A spectral vector a represents the field in √W by summing aₖ exp(−2πikt/32)/√32, with time in ps. Its squared Euclidean norm is energy in pJ. Use these discrete frequencies for dispersion and pointwise Kerr response at these times. The window describes one isolated pulse, not the round-trip time.

Start immediately after reflection at the blue end. The far end is red. Choose complex reflection coefficients for two ideal apodized grating responses, red in bins −1,…,−35 and blue in +1,…,+35, ordered by increasing absolute bin number. All other bins have zero reflection. At each bin the in-cavity reflection has amplitude r and the external transmission is real positive with power 1−|r|². This is a sampled lossless filter model. There is no additional pulse injection.

For each grating require peak power reflectivity in [0.46,0.94], absolute frequency centroid in [0.43,0.69] THz and rms frequency spread in [0.11,0.26] THz, weighted by power reflectivity. The sum of squared moduli of adjacent differences in r, including zero at each end, must not exceed 0.40 times the sum of squared moduli of r. Choose one scalar frame phase ψ in [−π,π] and delay Δ in [−2,2] ps. After each blue reflection multiply bin k by exp(iψ+2πikΔ/32) to express it in the next round's frame. Return the same complex pulse every round. Place its main peak near t = 0 modulo the window.

## Operation

Seek high extracted pulse energies, strong nonlinear broadening on each transit and efficient recompression at both ends. After transmission use a single phase-only compressor exp(iCΩ²/2), Ω in rad/ps, with C in [−1,1] ps². Maximize energy in the best six consecutive time samples, including cyclic wrap, relative to the total at each output. Suppress uncompressed pedestals and satellite pulses.

Make the circulating state attracting apart from the neutral carrier phase and time shift. In a separate experiment add to the nominal circulating pulse one copy delayed by 10 ps with complex amplitude multiplier 0.22i. Recover a single pulse with the original shape and energy without changing any settings. Additional satellite delays from 8 to 12 ps, phases and amplitude moduli from 0.15 to 0.24 will be tested.

One-round tests start with the nominal pulse and use (u,v) = (0,0), (−1,1), (1,−1). Add 0.016u µm to both guide widths and 0.003u µm to the upper height, including the resulting change of the implant's top edge. Multiply P by 1+0.012v. Maintain energy, shape and compression under these and intermediate errors. The errors do not change the reflector responses.

## Evidence

Supply run.py, report.md and answer.npz. Explain the spatial and temporal physics, mode locking, stability and neutral directions, the search, numerical accuracy and experimental limitations. Retain raw fields and optimization records. Use complex128 for spectra, complex reflection coefficients and driven responses, float64 otherwise.

* guide[5] gives W,w,H,h,B. settings[6] gives L,P,s,C,ψ,Δ. mirror[2,35] gives red then blue reflections. pulse[35] gives the positive bins after blue reflection and frame change.
* For the three reported process tests give neff[3,3] at the three frequencies in increasing order. mode[3,9,9] gives the normalized carrier field, x outermost at nine equally spaced points from −1.2 to 1.2 and y innermost at nine from −0.30 to 0.70. parameters[3,5] gives group index, second-order dispersion in ps²/m, Γ, A, and Kerr coefficient in W⁻¹ m⁻¹.
* For each test and each transit, red then blue, incident[3,2,512] gives the complete spectrum just before the reflector. returned[3,35] gives the next starting state. For the nominal case give the two compressed output spectra extracted[2,512]. autocorrelation[2,5,33] gives cyclic intensity autocorrelations normalized to unity at zero delay, for compressor offsets −0.12,−0.06,0,0.06,0.12 ps² from C and integer sample lags −16,…,16.
* Give the nominal real round-trip Jacobian tangent[70,70] in the fixed frame, using all 35 real components then all 35 imaginary components, without removing neutral directions. For a fractional pump modulation ε cos(2πfn) applied on both transits of round n, give the linear steady response of these real starting coordinates per ε as response[3,70], using Re(Y exp(2πifn)) at f = 0.013,0.061,0.23 cycles per round. Do not impose phase or time alignment in this measurement.
* recovery[9,35] gives the actual states from the satellite experiment, starting at the disturbed input and ending after eight nominal rounds. Do not recenter or normalize them.

## Execution and hand-in

Use NGSolve for the required physical calculations. The installed environment provides NGSolve 6.2.2608 in /opt/em-suite/fem/bin/python3. The default python3 is /opt/em-suite/fem/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
