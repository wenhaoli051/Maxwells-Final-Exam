# Task 34 · A printable receiver for grazing light

Design an end-face microstructure and a fixed electronic readout for a multicore fibre angular radiometer. The seven input directions are 20° through 80° in 10° steps at azimuth zero. At each of five wavelengths the incident powers are arbitrary, mutually incoherent and independent of those at the other wavelengths. Use Meep.

## Device

Use µm and exp(−iωt). Seven widely separated independent cores face air at z=0. In z<0 each has n=1.449 out to radius 4.1 in cladding of n=1.444. On each core print a rotationally symmetric relief of n=1.534, one to nine disjoint raised annuli starting at z=0, with no mandatory periodicity or common height. All media are nonmagnetic, dispersionless and lossless. Use open boundaries.

Nominal centre radii, radial widths and heights are multiples of 0.01. The footprint must lie within 0.19≤r≤18, minimum edge gap 0.32, width range [0.35,3] and height range [0.45,1.95]. Fabrication adds a common width error b in [−0.035,0.035] at fixed centres and a common height error d in [−0.04,0.04]. A pointing encoder reports a common offset of 0.5u degrees to be added to all incident directions, −1≤u≤1.

## Measurement convention

Define the port through emission from a transverse electric current sheet at z=−3, proportional to (x̂+iŷ) exp[−(r/5.2)²] through r=16 and zero outside. For each λ in (1.51,1.53,1.55,1.57,1.59), the complex Cartesian pupil amplitude F is the area integral of the tangential electric field at z=2.5 weighted by W(r) exp(−2πi x sinθ/λ), divided by π·5.2². Use radial midpoints r=(k+½)/8, k=0…143. W is unity through 14, then a half cosine to zero at 18. Normalize fields and amplitudes by the complex bare-facet Fₓ(0) separately at each wavelength. The calibrated intensity response is (|Fₓ|²+cos²θ |Fᵧ|²)/2 after normalization. This is a finite-pupil response relative to bare boresight.

Make each core sensitive to its corresponding angle while limiting the summed response to other channels relative to its own. Achieve unbiased nominal linear reconstruction with low RMS noise per recovered channel for independent unit-variance read noise. Minimize the largest absolute error of any recovered channel on any unit single-direction input throughout the tolerance range. No retuning or new calibration after printing. The instrument replay uses 22 Meep cells per µm, Courant 0.5 and a domain extending to r=22 and z=±7 including outer 1.5 PML.

## Submission

In report.md explain the physics, design search, errors, sensitivity and limiting angles. Retain the Meep runs. Supply answer.npz with

* design[7,9,3] in increasing radius per core, columns centre, width, height. Pad unused rows with zeros at the end.
* field[22,5,144,2] giving normalized complex (Eᵣ,Eφ) at azimuth zero. First bare, then seven cores in order for each successive (b,d) of (0,0), (0.035,−0.04), (−0.035,0.04).
* amplitude[22,5,171,2] giving normalized complex F in (x,y), and power[22,5,171] giving intensity, for θ=0…85° at intervals of 0.5°.
* decoder[3,5,7,7] maps measured column vectors to incident powers. Its three fixed coefficient arrays multiply 1, u and u² in order. Evaluate bias and noise over the full pointing range. All arrays other than field and amplitude are real floating point.

## Execution and hand-in

Use Meep for the required physical calculations. The installed environment provides Meep 1.25.0 in /usr/bin/python3. The default python3 is /usr/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
