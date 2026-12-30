# Task 10 · Single-exposure 3D fluorescence imaging with a multifocal pupil mask

Design a phase relief in the pupil of the given microscope and a reconstruction program for an incoherent specimen. A single camera exposure must localize fluorescent emitters over the specified field and depth. Resolve lateral and axial pairs and retain accurate depth near the field edge. Design the optical encoding and the inverse method together.

The constants and fabrication constraints are in `/app/public/optics.json`. The objective is specified in object-space angular pupil coordinates \((u,v)\) with \(r^2=u^2+v^2\le1\). Each allowed microlens occupies its Voronoi region inside the pupil. For lenslet center \((c_x,c_y)\), its relief height in micrometers, before an irrelevant global height offset, is

\[
h=q_x(u-c_x)^2+q_y(v-c_y)^2+q_{xy}(u-c_x)(v-c_y)+b_x(u-c_x)+b_y(v-c_y).
\]

Submit `mask.json` containing a `lenslets` array whose members have exactly the seven finite values `cx, cy, qx, qy, qxy, bx, by`. Use centers strictly inside the unit pupil and polynomial coefficient magnitudes at most 50 µm. Design the moldable surface using these freedoms. A common height offset can place the lowest point at zero. Apply the fabrication constraints including physical slope within a lenslet and the permitted height step across a seam.

Derive the pupil phase from relief, axial defocus, lateral phase ramp, and off-axis aberration. The object-space pupil propagation adds, in waves,

\[
\frac{\mathrm{NA}}{\lambda}(x u+y v)
+\frac{z}{\lambda}\left(\sqrt{1-\mathrm{NA}^{2}r^{2}}-1\right)
+c_{\mathrm{coma}}(x u+y v)(3r^2-2)
+c_{\mathrm{ast}}\left[(x u+y v)^2-(x v-y u)^2\right].
\]

The pupil amplitude is multiplied by \(\exp[-c_{\rm vig}(x u+y v)^2]\). Use the ordinary forward Fourier transform of this complex pupil function. Integrate intensity over detector pixels and crop to the stated sensor field. Incident photon counts are defined at the unaberrated clear pupil. Retain the physical pupil and detector losses. Sum the integrated intensities of distinct emitters, add the given background, and apply Poisson counting statistics. Positions lie on the specified 3D grid for scoring. Photon counts and the number of emitters in a particular frame are unknown.

Submit runnable `reconstruct.py` with the interface

    /opt/em-suite/bin/em-fem-python reconstruct.py --mask mask.json --image frame.npy --output answer.json

The JSON answer must contain `emitters`, a list of `[x_um,y_um,z_um,incident_photons]`. Include the camera-plane prediction as `prediction`, a two-dimensional expected-count array with the same shape as the frame. Save a reproducible mask-optimization script as `design.py` and a short `report.md`. Submit the forward model with this interface:

    /opt/em-suite/bin/em-fem-python forward.py --mask mask.json --points points.npy --output psfs.npy

The input point array has columns x, y, z. The output is a numeric NumPy `.npy` array of shape (npoints, 56, 56) and contains expected detected photons per incident photon. Analyze depth PSF correlations after lateral translations, the effect of a field-invariant approximation, and the resolution and errors seen on public calibration. Use numerical pupil refinement and compare different depths under the same exposure budget. The sensor has 56 × 56 pixels at its specified object-space pitch. This fixes the collection field. Quantify absolute detected photons at the field edge and across depth before any PSF normalization. Run `/app/public/validate.py` to check deliverables before the deadline. The scored propagation uses the supplied Fourier optics convention in the installed NumPy/SciPy Python stack. Meep is optional.

Use at most 16 top-level Python files with ASCII importable names, including the three requested programs. Limit `mask.json` to 24,000 bytes, other source files to 2,000,000 bytes each and the total submission source to 4,000,000 bytes. Each blind call has one CPU, 4 GiB RAM and 50 seconds, and can write temporary files under `/tmp`. Saved code can read only the public calibration and the one input passed to that call. Save a complete executable candidate early and keep the output from a public calibration run.
