# Running task 12

Read `spec.json` for the glass data, geometry, sampling conventions and optical criteria. `prescription.schema.json` defines the required data format. The writable directory is `/app/submission`. The environment provides Optiland 0.6.3 and RayOptics 0.9.10 in `/opt/q14/bin/python`, along with NumPy and SciPy. Optiland's CPU backend supports sequential ray tracing and optical optimization. RayOptics can trace the resulting prescription independently. You may write your own optimization and supplementary analysis code; the required final protected Optiland trace remains mandatory. The verifier reconstructs the prescription in a separate environment and reads the JSON as data.

## Prescription coordinates

- Use mm for lengths and the wavelength units named in `spec.json`. A positive radius of curvature places the center of curvature on the image side of the vertex. An infinite base radius is encoded as JSON `null`.
- Number refracting surfaces 1–6 from object to image. The glass elements occupy surface pairs 1–2, 3–4 and 5–6. All vertices lie on +z in the nominal centered design. The first vertex is at 0 mm. Each of the five `gaps_mm` entries is the next vertex distance along +z, in the order glass, air, glass, air, glass. Center thicknesses are 1–15 mm, air gaps are 0.5–18 mm, and their sum is at most 45 mm. The image plane is fixed at 60 mm, measured from the first vertex.
- List the three SCHOTT glass names in object-to-image order. Each `semi_diameter_mm` is a clear radius. Use 1–18 mm for each refracting surface and 1–12 mm for the circular stop. Specify `after_surface` as 2 or 4 using one-based surface numbering and give its absolute `z_mm` inside that air gap.
- Use the even asphere sag below, relative to its vertex. An omitted `conic`, `a4_per_mm3` or `a6_per_mm5` is zero. Here r is radial height in mm, c is inverse base radius in mm⁻¹, k is `conic`, and A₄ and A₆ are the named polynomial coefficients. For a null base radius take c = 0. Inspect the radicand and real surface separation out to the clear edges.

```text
sag(r) = c r² / [1 + sqrt(1 − (1 + k) c² r²)] + A₄ r⁴ + A₆ r⁶
```

## Design and submission

Optiland provides sequential ray tracing and optimization; RayOptics is also installed. Choose your own design, optimization and analysis procedure. Keep prescriptions, scripts and evidence from your calculations in `/app/submission`. The fixed sensor, spectral weights and wavelength-dependent image shifts are part of the physical evaluation convention.

Save your first usable prescription early. When you have an updated design, write it to `prescription.next.json` in the submission directory. Check that file and atomically replace the required `prescription.json` on the same filesystem.

```sh
cd /app/submission
/opt/q14/bin/python -B /app/public/validate_prescription.py prescription.next.json &&
    mv -f prescription.next.json prescription.json
```

The format checker validates declared fields, bounds, vertex track and axial stop position. It does not trace rays, check surface clearance or return a score. The independent verifier checks clearance, optics and robustness. Record any checks you could not complete in your optional report.

## Required optical software

Use Optiland 0.6.3 to trace your triplet. You may run `/opt/q14/bin/python -I -B /app/public/simulate_design.py prescription.next.json` while developing. The installed `/opt/q14/bin/python` has Optiland, NumPy, SciPy and RayOptics. Use the public format checker and save real candidates early.

After your final edit, save `/app/submission/prescription.json` and call `mcp__trusted_physics.simulate` with an empty argument object. It traces the nine public field and wavelength combinations at the fixed sensor. At least one successful protected trace must match the final saved prescription byte for byte. Additional scripts, import checks and traces of an earlier candidate do not satisfy this gate. The independent RayOptics verifier retains all imaging and tolerance criteria. A score of 1 requires all physical checks and the protected Optiland trace.

## Time and final submission

The answer window is at most 3 hours. Your environment provides 8 CPU cores and 16 GiB of RAM; plan thread counts and memory use within these limits. When you judge the work complete, confirm that `prescription.json` and any supporting files are saved, run the public format check, and confirm that the final protected Optiland trace matches the saved prescription. Then submit promptly; do not wait for the time limit. Preserve a usable prescription even if optional checks remain incomplete.
