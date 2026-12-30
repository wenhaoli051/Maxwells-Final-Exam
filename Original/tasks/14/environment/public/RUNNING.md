# Running task 14

The environment provides `/opt/em-suite/bin/em-fem-python` with NumPy and SciPy, and public Maxwell helpers in `/app/public`. Set `PYTHONPATH=/app/public` to import them. `AnalyticRCWA(geometry, m)` uses `(2m+1)^2` Fourier orders. Choose all five geometry fields yourself. `Budget(n, seconds)` limits calls and time. The accepted geometry and file contracts are in `submission.schema.json` and `PUBLIC_SUBMISSION_GUIDE.json`.

`q05_maxwell_helpers` provides seed-based numerical utilities `pol`, `root_complex`, `gamma_fields` and `actual_image`. The root helper is local in frequency, so choose and verify your own seeds and branch. The outgoing-mode fields can be obtained from a driven-residue limit; a real-frequency near field alone does not identify a pole. All helpers use the unit cell, physical slab thickness and both polarizations. Use the `input_Ex` and `output_E` arrays described in the guide. The image utility does not choose your geometry or derive the effective Hamiltonian.

Use relative paths for evidence. Each evidence file is at most 16 MiB, all linked evidence totals at most 64 MiB, and NPZ members must be non-object numeric arrays. Complex JSON values use `[real, imag]`. Use distinct held-out general directions and complex outgoing roots with negative imaginary parts. The independently regenerated image is compared using its complex fields. The official numerical replay uses two truncations, independent branch recentering and no phase fitting of the image.

For the report, describe the fit directions, held-out conditions, apparent pole linewidth, normalization, and whether the comparison changes background or modal dispersion. Save an executable reproduction script and the original data. The same-`C4v` comparison may retain performance.
