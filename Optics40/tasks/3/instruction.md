# Task 3 · Reactive reflection and the near field of a metagrating

Design one passive, lossless wavefront splitter on a grounded dielectric substrate. Four finite dielectric ridges provide the scattering. Use their widths and positions to route power into the two non-specular reflected Floquet orders, control their relative phase, and suppress specular reflection. Also explain, with a quantitative equivalent-current model, why the reflected near field cannot in general be recovered from those three propagating coefficients alone.

Read `/app/public/spec.json`. The length unit is the free-space wavelength at 10 GHz. The metal plane is at y=0, the substrate is below the ridges and the upper medium is air. The field is invariant along z and incident electric field is along z. The illumination propagates down from air at the positive incidence angles. The phasor convention is `exp(-iωt)`. Order m has transverse angular wave number `K_m=2π(f sinθ+m/P)`, `k0=2πf`, and `ky_m=sqrt(k0²-K_m²)` with positive real or positive imaginary part. There are three propagating orders throughout the public robustness domain. The complex reflected amplitudes are referred to common x=0 and y=0.48, and converted to power using the positive normal wave numbers. At the nominal f=1, θ=7°, target powers are 0.58 and 0.37 in m=−1 and +1 with relative phase −70° for +1 against −1. Validate at two meshes and across the public geometry, frequency and angle interval.

## Current and near-field analysis

1. Derive the periodic TE response of the grounded substrate and its ridge-free reflection. For the actual finite dielectric ridges, build a Maxwell model and compute the polarization current in each ridge. Use the dimensionless scaled current `J=-i(ε_r-1)E_z` with air as reference for the ridge region. Let the total downward incident order-0 electric field at ridge top `y_t=0.33` be 1. Define the Fourier coefficient of each ridge current as the period-average over the ridge field times `exp(-i K_m x)`. Integrate these coefficients over the ridge height. Explain how self and mutual interactions affect the currents, including nonpropagating waves.
2. Use the same layered outgoing Green function to map the separated ridge currents to their complex radiation. Decompose `r_m=a_m+sum_j b_jm` at y=0.48 into ridge-free background `a_m` and four current terms, using the downward incident field at y=0.48 for normalization. Include m=−3,…,+3. Use this decomposition to explain cancellation of the specular order and the non-specular relative phase.
3. At y=0.39, compute the scattered Fourier field normalized to the unit downward field **at ridge top**. Report the relative Euclidean norm of its evanescent part within your converged Fourier basis. Compare the propagation-only reconstruction of these same complex coefficients against the full near field and independently run Meep on the finite-ridge structure. Check the real work `∫dy dx/P Re(E_z* J)` for each lossless ridge. A wave below cutoff can carry reactive field and participate in interference while carrying no isolated normal far-field power.
4. Fourier layer matching, a volume integral equation or another converged equivalent-current method is allowed. `modal_prefit.py` gives the grounded Fourier-mode far reflection for a candidate. Construct the current decomposition and near-field prediction from your own calculation. Call Meep on the final geometry. The protected `simulate` tool measures the nominal far and near fields in the same run at 100 pixels per free-space wavelength. If you change your file, call it again. In the independent verification, 125 and 160 pixels per free-space wavelength are used to compare complex coefficients at nominal incidence because interface discretization can affect phase even after energy conservation and far-field power stabilize. Frequency, angle and linewidth robustness are tested at the lower established 45/65-pixel settings. Examine complex coefficients and mesh convergence alongside power.

## Submission

Write `/app/submission/design.json` with schema `q11_current_design_v1`, four `ridges` in anchor order (objects with only `center` and `width`), and `current_audit`. All complex numbers use ordered real/imaginary pairs. Order indices always run −3 through +3. The nested keys are:

| Key | Shape |
|---|---|
| `background` | 7×2 |
| `current_radiation` | 4×7×2, one row per ridge |
| `mean_currents` | 4×7×2, one row per ridge |
| `near_field` | 7×2 |
| `ridge_real_work` | 4 |
| `prop_only_error` | Real scalar for all retained harmonics |

Include `/app/submission/report.md` with headings `## Current and passivity`, `## Propagating and evanescent orders`, and `## Full-wave validation`. Explain your derivation and compare the two fields at the public normalization planes. Save a complete design early and check format with `/opt/em-suite/bin/em-fdtd-python -B /app/public/validate_submission.py /app/submission/design.json`. Update atomically, rerun the protected solver on the final bytes, and retain the concise report. The independent evaluation uses true Meep far/near and a finite-ridge current reconstruction. The binary result requires the design, physics, and protected final solver call to pass. [Popov, Boust and Burokur, Physical Review Applied 11, 024074 (2019)](https://doi.org/10.1103/PhysRevApplied.11.024074).
