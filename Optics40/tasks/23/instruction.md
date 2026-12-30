# Task 23 · Two data streams in one nonlinear optical waveform

Build a transmitter and receiver for a fibre operating in anomalous dispersion. Each time slot carries two independent complex symbols, one in the continuous scattering data and one in an isolated discrete mode of the same optical waveform.

Read /app/public/protocol.json for the physical units, link, sampling and shared resource limits. Supply all 16 combinations of the two quaternary labels. The assessment propagates the fields independently with multiple longitudinal steps, lumped attenuation, gain and independent noise. A missed discrete mode counts as two incorrect bits.

Derive the dimensionless propagation model and the spectral evolution law, including signs. Validate the forward and inverse construction on the calibration pulse. Describe your waveform alphabet, the way both data streams share the physical window and band, and an executable receiver. Compare a lossless control and one perturbation under the same launch budget. Explain which observables change.

Save /app/submission/design.json, /app/submission/tx.npz, /app/submission/receiver.py and /app/submission/report.md. The NPZ file contains one complex array named waveforms with shape (16, 1536) in the public label order. The command python receiver.py input.npz --distance 0.62 should read an array named waveforms with 1536 samples per row. Print a JSON list containing [continuous_label, discrete_label] for each waveform. Each label is an integer from 0 through 3. Use null for an unresolved label. Distance is the normalized distance in the public protocol. The keys of design.json are as follows.

- lambda_guess is one candidate complex eigenvalue as [real, imag].
- continuous_template contains the 25 reference-phase complex b coefficients, as pairs.
- discrete_scale is the reference-phase coefficient b of the discrete alphabet before multiplication by the label.
- calibration_lambda and calibration_b are the inferred complex eigenvalue and discrete b of the public calibration pulse.

Run /opt/em-suite/bin/em-fem-python /app/public/check_submission.py to validate your files. Save your first valid alphabet early, then update it after link validation. The verifier analyzes the waveforms and decoder parameters independently. The receiver code and report remain available for scientific review.
