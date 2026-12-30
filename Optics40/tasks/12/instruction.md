# Task 12 · Design a fixed-plane wide-field achromatic triplet

Design a centered, rotationally symmetric objective from three air-spaced glass elements. It must image objects at infinity onto one flat sensor over the visible operating band and a half-field angle of 18°. The target effective focal length is 50 mm at f/5.6. The first surface vertex is at z = 0 mm and the sensor is fixed at z = 60 mm.

Choose the three glasses, six refracting surface profiles and clear semi-diameters, three center thicknesses, two air spaces, and a circular aperture stop within one of the two inter-element air spaces. Use the material data, geometry bounds, optical conventions and perturbation envelope in `/app/public/spec.json`. The same sensor plane applies to every field, wavelength and perturbation; sensor refocusing is not allowed. The aperture stop also remains fixed under the prescribed perturbations.

The submitted design is evaluated for physical surface and air clearance, effective focal length, f-number defined by the entrance pupil, aperture throughput, distortion, transverse color, fixed-plane polychromatic sagittal and tangential MTF at 20 and 40 lp/mm, and image quality under the specified perturbations. In the polychromatic image, combine weighted intensities on a common sensor grid while preserving the wavelength-dependent image displacements. Perturbed-image MTF is evaluated at 20 lp/mm on axis and at the edge of the field. The verifier includes additional fields and wavelengths within the stated operating range.

Select and implement your own design reasoning, initialization, optimization and numerical analysis. An optional `report.md` may explain the theory, software calculations, sampling, numerical checks, design trade-offs and unresolved limitations. Your scripts and supporting data may also be saved.

## Required submission and optical software

Save `/app/submission/prescription.json` using `/app/public/prescription.schema.json`. This is the required design artifact. Units, curvature and surface conventions, permitted values and submission commands are in `/app/public/RUNNING.md`. Save the first usable design early. Write updated candidates to a temporary file and atomically replace `prescription.json` after the public format check passes. A chat response alone does not submit a prescription.

Use Optiland 0.6.3 to trace your triplet. During development you may run `/opt/q14/bin/python -I -B /app/public/simulate_design.py prescription.next.json`. The environment also provides RayOptics 0.9.10, NumPy and SciPy in `/opt/q14/bin/python`.

After the final prescription edit, save `/app/submission/prescription.json` and call `mcp__trusted_physics.simulate` with an empty argument object. It traces the nine public field and wavelength combinations at the fixed sensor. At least one successful protected trace must match the final saved prescription byte for byte. Import checks, other scripts and traces of an earlier candidate do not satisfy this requirement. The independent RayOptics verifier reconstructs the submitted prescription and evaluates the specified imaging and tolerance criteria. The score is binary: every required physical check and the protected Optiland trace must pass for a score of 1.

## Time and final submission

The answer window is at most 10800 seconds (3 hours). Your environment provides 8 CPU cores and 16 GiB of RAM; plan thread counts and memory use within these limits. As soon as you judge your work complete, confirm that the required files are saved, run the public format check, and confirm that the required protected trace matches the final saved prescription. Then submit your final answer promptly; do not wait for the time limit. If a check remains unresolved, preserve the current usable prescription and state the limitation in the optional report.
