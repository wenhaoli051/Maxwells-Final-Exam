# Task 30 · Public calculation interface

The installed finite-element solver is NGSolve 6.2.2608. The Python entrypoint `/opt/em-suite/bin/em-fem-python` includes NGSolve, NumPy and SciPy. The solver handles the invariant normal-incidence TE geometry in a two-dimensional mesh. Its stdout contains actual complex reflected/transmitted amplitudes for the pump and reciprocal harmonic probe, and the two outgoing harmonic amplitudes and fluxes for the device and comparison. `--samples` also gives physical field samples within each layer. The optional `--frequency` changes the real pump drive for exploratory runs. The solver reports the actual fields without assigning pole locations or providing design or optimization parameters.

```sh
/opt/em-suite/bin/em-fem-python /app/public/ngsolve_forward.py /app/submission/design.json --samples
/opt/em-suite/bin/em-fem-python /app/public/check_submission.py /app/submission/design.json
```

After saving your final `design.json`, call `mcp__trusted_physics.simulate` with `{}`. Its protected receipt binds the real sweep to the submitted file. An exploratory geometry can be run through the raw solver even before predictions are available. Use placeholders for the prediction fields while exploring, then replace them with your final values and run the protected call. The two pole linewidths must be outgoing for the protected sweep.

`design.json` has exactly the following keys.

| Key | Value |
|---|---|
| `schema` | `q24_aperiodic_shg_v2` |
| `layers` | Ordered array of `[material, width]` pairs. `material` is `L`, `H`, or `N`. Widths use the normalized length in the problem. |
| `pump_frequency` | Real dimensionless pump drive frequency. |
| `pole_frequencies` | Two `[real, imaginary]` pairs of normalized frequency, pump pole first. |
| `control_signs` | One integer sign `-1` or `1` per `N` layer from left to right, with both signs present. |
| `domain_amplitudes_right` | One `[real, imaginary]` pair per `N` layer, for its contribution to the right port in the functioning device. |
| `harmonic_power` | Object with keys `right`, `left`, `control_right`, and `control_left`. Values are nonnegative normalized powers. |

The public file `spec.json` gives the numeric geometry and fabrication bounds. `theory.json` contains `schema` (`q24_two_pole_theory_v1`), `local_sweep`, `relative_rms_error`, and `power_peak_frequency`. `local_sweep` contains seven records in order. Each record has `frequency`, `pole_prediction` and `fem_right`. Use `f=f0+δ|Im(p1)|` for each δ from `model_contract.json`. For each frequency `pole_prediction` is the normalized complex prediction from your pole model and `fem_right` is the absolute complex right wave from the protected sweep. Use `[real, imag]` pairs. Relative error is `||predicted−FEM/FEM_center||₂/||FEM/FEM_center||₂` for the complex samples. Compute the continuous maximum of `|A_R(f)/A_R(f0)|²` from the reduced model within the sweep interval and report its frequency. `report.md` should compare the sampled line shapes, derive the pump-depletion validity condition, and explain the approximation's limitations.

Files `design.json`, `theory.json` and `report.md` are required in `/app/submission`. `validate_submission.py design.json --design-only` validates candidate layout early. Omit `--design-only` to check final file format. Run the protected simulation with your final design bytes before time expires.
