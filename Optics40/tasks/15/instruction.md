# Task 15 · Design a diffractive single-cell polarimeter and calibrate it with complementary Stokes states

Use a single periodically repeated dielectric bi-meta-atom to infer all four Stokes parameters, including unknown incident intensity, from one exposure. Only five transmitted diffraction powers are recorded. A known faulty detector may remove any one of the five powers. The same fabricated cell must work at all three specified wavelengths and under small common changes in etched pillar dimensions.

Design the optical cell and calibrate it in two ways. Use complementary incident states to retrieve the three normalized Stokes coordinates at known intensity, then use an absolute-power calibration to retrieve all four Stokes components when the intensity is unknown. Construct a symmetry control that can respond to helicity yet loses information about the input polarization. Explain your design and predict how reversing its structural asymmetry changes the diffraction pattern. Use the installed RCWA solver **S4** (`/opt/em-suite/bin/em-s4`) on the actual periodic structures.

## Geometry and illumination

The lattice is square with period `pitch_um`. Two equal-height a-Si-like elliptical pillars of constant cross-section are on the flat fused-silica interface. Use air above, substrate index 1.45 below, and pillar index `3.68+0.018i` throughout this narrow wavelength window. Illuminate at normal incidence from the substrate. The operating wavelengths are 0.798, 0.808 and 0.818 µm. Illumination is spatially coherent within each polarization component. The five powers are collected independently in air in the following order.

`(0,0), (1,0), (-1,0), (0,1), (0,-1)`

Describe the cell by `[a1,b1,theta1,a2,b2,theta2,x2,y2,height_um,pitch_um]`. Lateral lengths are in units of pitch. Pillar 1 is centered at `(-0.20,0)` and pillar 2 at `(x2,y2)`. The angles are counterclockwise from +x in degrees. Each `a` is the major semi-axis and each `b` is the minor semi-axis. Bounds and the conservative periodic clearance calculation are in `/app/public/raw_s4.py`. The required clearance between circumscribing circles is 0.056 µm at zero bias. A signed common etch offset adds the same physical length to all four semi-axes without changing centers, angles, height or pitch. Blind offsets lie within ±0.0008 µm. For a single exposure the wavelength and missing detector are known. The intensity, polarization and etch offset are unknown.

## What you must establish

1. **Calibration from Maxwell fields.** Starting from the two complex Cartesian Fourier fields for independent incident x and y excitation, construct the absolute-power measurement matrix at both Fourier cutoffs (121 and 145) and all three wavelengths for your zero-bias cell. The two columns have a common incident phase convention. Determine the correct normal power factor, use the independently returned power flux to check it, and check the circular sign using direct circular S4 excitations. Use time dependence `exp(-iωt)` and Stokes convention `S0=|Ex|²+|Ey|²`, `S1=|Ex|²−|Ey|²`, `S2=2 Re(Ex Ey*)`, `S3=2 Im(Ex Ey*)`, so `R=(1,−i)/sqrt(2)` has `S3=+1`. Partially polarized states are allowed. A relative phase between the incident columns carries physical information, even though a common phase of the scattered field in one order does not change its power.
2. **Complementary-state calibration at known intensity.** At zero etch bias and at the finer cutoff, launch `H,V`, `D,A`, and `R,L` directly in S4 for each wavelength. For each order report the unpolarized unit-intensity power `d0` and the three signed contrasts `(P_plus − P_minus)/(P_plus + P_minus)` using those pairs in the stated order. A single `d0` must account for all three complementary pair sums. Derive the forward relation between the normalized Stokes coordinates `(S1,S2,S3)/S0` and `P/(S0 d0) − 1`. Build a rank-three decoder for this quantity for all six masks. The verifier tests noise propagation and sign with new partially polarized states at known incident intensity, acquired with Poisson mean `80000000 × normalized power` and Gaussian read noise of standard deviation 6 counts. Use the shared physical incident reference when converting each raw S4 flux to power. Explain what information is lost if each experimental pattern is normalized by its own total over spots.
3. **Absolute-power calibration under etch bias.** Choose your geometry. At each wavelength you may take one factory reference exposure of a known physical Stokes state with `S0=1`, selected by you, while all five detectors work. Design this state and a first-order model of the instrument's dependence on the common etch offset. The reference exposure has Poisson mean `80000000 × normalized power` in each detector, with independent Gaussian read noise of standard deviation 6 counts. For each wavelength, the verifier estimates the offset by fitting the one-dimensional slope predicted by your nominal matrix and matrix derivative to the reference shot, with inverse shot-variance weights based on the zero-bias prediction. It then applies your nominal linear decoder plus the fitted offset times your decoder derivative. A deployment mask retains all five orders or removes one. Each deployment exposure has Poisson mean `600000 × normalized power` and the same read noise. Detector powers are normalized to the incident reference for `S0=1` by dividing by the relevant exposure count. Use the same calibration state and derivatives for every offset. The verifier tests cutoff agreement, transmission, circular contrast and four-spot singular values and evaluates blind etch recovery and Stokes inference at the finer cutoff with new pure and partially polarized states and `S0` in [0.38,1.65].
4. **Construct a genuine symmetry control.** Choose a second valid bi-meta-atom at the same pitch and height, exactly symmetric under `y → −y`. Use `y2=0` and independently aligned pillar axes so the material pattern has this mirror. Make the control respond differently to `R` and `L` somewhere in the five spots. Predict how the mirror acts on input polarization and the outgoing order labels, and explain the resulting rank restriction. Simulate the control and find two distinct physical `S0=1` Stokes states that produce the same five ideal powers to numerical accuracy. Also submit a quantitative prediction for the 0.808 µm matrix of the *mirrored copy of your asymmetric design*, derived from the measured original matrix and the transformation of states and order labels.
5. **Check the role of the resonant cell.** Compare the complex-amplitude, power, and in-pillar fields across the three wavelengths. At each wavelength quantify the part of the response to `S3` that cannot be reproduced by changing `S0`, `S1` and `S2`, both with all spots and with each loss. This is the Euclidean magnitude of the unreplicable response to a unit change of `S3` using the available powers. Also give sampled mean `|E|² / |E_inc|²` in each pillar for direct `R` and `L` excitation at the finer cutoff. State which changes support your physical explanation and which remain ambiguous from these measurements.

The public S4 adapter performs field and flux acquisition. It does not supply the calibration, decoder, symmetry prediction or working geometry. It prints the complex Cartesian Fourier amplitudes at a common air plane (real and imaginary in the last axis), raw S4 order powers, and the raw incident forward and backward powers. This S4 build uses a unit incident magnetic amplitude for each normalized input state. The `--energy` flag also returns a raw positive mean `|E|²` from 144 interior points in each pillar, on three equally spaced heights and equal-area elliptical rings. This is an electric-field diagnostic, not a material-dispersion energy integral. `/opt/em-suite/bin/em-fem-python` provides NumPy and SciPy. You may use lower Fourier cutoffs for screening.

```sh
em-fem-python /app/public/raw_s4.py --geometry A1 B1 T1 A2 B2 T2 X2 Y2 HEIGHT PITCH --wavelength 0.808 --harmonics 145 --states H V D A R L --energy --out raw.json
```

## Submission

Write UTF-8 `/app/submission/design.json` using these keys and dimensions. Wavelength indices are in ascending wavelength order. All numeric values must be real and finite.

| Key | Contents |
|---|---|
| `schema` | `q16_complementary_v1` |
| `geometry`, `control_geometry` | Two separate length-10 lists in the order above |
| `matrices` | `[3,2,5,4]` for wavelength, cutoff (121 then 145), order, Stokes component |
| `decoders`, `decoder_slopes` | Each `[3,6,4,5]` for wavelength, mask, reconstructed component, input order. Mask 0 retains all, masks 1 through 5 omit orders 0 through 4 respectively. Omitted input columns are exactly zero. Slopes are derivatives with respect to the signed common etch offset in µm at zero bias. |
| `matrix_slopes` | `[3,5,4]` for wavelength, order, Stokes component. Derivative of the normalized power matrix at the finer cutoff, per µm at zero bias. |
| `calibration_states` | `[3,4]` known physical reference Stokes state at each wavelength with `S0=1` |
| `control_matrix` | `[5,4]` at 0.808 µm, 145 |
| `control_pair` | `[2,4]` with two distinct physical Stokes vectors of unit intensity |
| `mirror_matrix` | `[5,4]` predicted for the reflected copy of the asymmetric cell at 0.808 µm, 145 |
| `circular_information` | `[3,6]` at 145, in the mask order above |
| `dc_reference` | `[3,5]` positive unpolarized power `d0` at unit incident intensity at the finer cutoff |
| `complementary_contrast` | `[3,5,3]` for wavelength, order, then `H−V,D−A,R−L` |
| `normalized_reconstructor` | `[3,6,3,5]` mapping `P/(S0 d0) − 1` to the three normalized Stokes coordinates, in the same mask order. Omitted columns are exactly zero. |
| `pillar_e2` | `[3,2,2]` at 145 for wavelength, incident `R` then `L`, pillar 1 then pillar 2 |

### File and numeric admission limits

`design.json` must be an ordinary file, not a symbolic link, of 1 to **102400 bytes (100 KiB)**. Its top-level JSON object must have **exactly** the 16 keys in the table above: `schema`, `geometry`, `control_geometry`, and the 13 named arrays. Extra or missing top-level keys are rejected. Every array must have exactly the listed shape and real integer or floating-point values; booleans, strings, complex encodings, `NaN` and infinities are not numeric array submissions. The absolute value of **every element** must not exceed its following inclusive admission limit:

| Array | Maximum absolute element |
|---|---:|
| `matrices`, `control_matrix`, `control_pair`, `mirror_matrix`, `circular_information`, `calibration_states`, `dc_reference` | 1.01 |
| `decoders` | 350 |
| `decoder_slopes` | 10000000 |
| `matrix_slopes` | 1000 |
| `pillar_e2` | 2000 |
| `complementary_contrast` | 2 |
| `normalized_reconstructor` | 500 |

These are file/representation admission bounds, not a substitute for the physical accuracy requirements. Geometry ranges and clearance continue to use `/app/public/raw_s4.py`; they have not been widened. In each of `decoders`, `decoder_slopes` and `normalized_reconstructor`, mask `j+1` must have every entry in input column `j` within `1e-12` of zero, for `j=0,...,4`. Each reference Stokes state must have `S0` within `1e-10` of 1 and a polarization-vector norm at most `1+1e-10`. All `dc_reference` entries must be strictly positive. The control must have `|y2| <= 1e-12`, each of its axis angles must be within `1e-12` in units of 90° of an integer multiple of 90°, and its height and pitch must each agree with the design within `1e-12` µm.

`report.md` must also be an ordinary, non-symbolic-link UTF-8 file of **120 to 65536 bytes**, containing all three exact headings stated below. The public shape checker checks these declared prerequisites without running S4 or accessing hidden evaluation data; passing it does not establish scientific correctness or replace the protected final-file simulation.

In `/app/submission/report.md`, use the headings `## Complementary and absolute Stokes calibration`, `## Etch and detector controls` and `## Origin of the diffraction patterns`. Give your derivation, compare both calibrations, and explain the mirror control and spectral/field evidence. Use `/app/public/shape_check.py` to verify submission structure. Save a complete file early. Call the protected `simulate` tool with no arguments on the final saved `design.json` and inspect its S4 output. It runs all six calibration states for the main and control cells at the center wavelength. Repeat it after editing `design.json`. The verifier independently reruns the physical cases above, tests all detector masks and awards 1 only when every scientific gate and the exact-final-file S4 call pass.
