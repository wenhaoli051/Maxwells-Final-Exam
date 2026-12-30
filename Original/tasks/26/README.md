# Task 26 · Use one optical probe to switch a microlaser

Development candidate extending task 26 v2. The old task's successful programs inferred carriers from long unperturbed telemetry and optimized one trapezoid. This version begins with short passive telemetry and offers one spatial depletion probe. The submitted code predicts a second physical trajectory to verify that its state reconstruction transfers to a different carrier perturbation. The existing nominal switching conditions and pump resources remain in force.

The author implementation jointly fits initial modal powers and carriers. It selects the spatial probe that minimizes local posterior carrier variance at the prescribed readout times. Switching controls are optimized against the three separate hold and leakage constraints. The independent verifier reconstructs the measurement and uses adaptive integration for the two checked trajectories. Local author evidence and native qualification are tracked separately.
