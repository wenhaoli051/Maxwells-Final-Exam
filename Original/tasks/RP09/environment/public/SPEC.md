# Active identification and pump switching of a microlaser

Three normalized modal powers I and four carrier reservoirs N satisfy:

```text
dI/dt = (W N - loss) * I + 0.00015
dN/dt = (P-N)/tau - 0.65*N*(I @ W)
```

Products between vectors on the right are elementwise. The known W matrix describes each mode's overlap with four gain regions. A short external pulse depletes a selected region by multiplying its carrier density by `1 - fraction`; across this idealized instantaneous pulse the modal powers and other reservoirs are continuous. The regions are spatially distinct but the detectors only read modal powers. The pumping model is a rate approximation, with no coherent optical fields.

The source preparation can be repeated across the probe and control shots. Their exact initial carrier and modal states are shared. The device is under the uniform supplied `common_pump` unless a later redistributing drive is applied. At scout times 0, .03, .06, .09, .12 and .15 modal powers are recorded. Log-power noise is independently Gaussian with standard deviation .002. Initial carriers are positive and in [.38,1.86]; their spatial state is unknown. Different carrier distributions can yield identical instantaneous modal gain.

## First pass

With `stage="design"` the input contains `overlap`, `decay`, `relaxation`, `common_pump`, `target`, `hold`, `scout_times`, `scout_modal_powers`, `permitted_depletion_fraction`, and `readout_times`. Select a region with `{"probe_region": 2}`. Integers 0–3 select a region. Value −1 spends the same time and reads the same number of samples without depletion. The depletion, where applicable, occurs at t=.15. Further modal readings follow at t=.30, .45, .60, .75. No other observation is available.

## Second pass

With `stage="reconstruct"` the input includes the same science fields, `probe_region`, `readout_modal_powers`, and `transfer_depletion` specifying a region and a separate legal depletion fraction. The source preparation repeats from t=0 under `common_pump` without the probe and advances to t=.75, when control time begins. For the transfer forecast only, the different prescribed depletion is applied at that control origin. Every transfer uses the **same selected pump waveform** as the nominal control.

The control pump is `P=common_pump+axis*f(t)`. Four components of `axis` are in [−1,1] and sum to zero. The waveform is a trapezoid defined by `[time_start, ramp, plateau, amplitude]`. Outside the trapezoid the redistribution is zero. The start, plateau and amplitude are nonnegative, ramp is positive, amplitude≤1.2, amplitude/ramp≤.62, and amplitude*(ramp+plateau)≤8.2. Components of the pump are nonnegative and the trapezoid ends by `hold`.

Return exactly these fields:
- `trapezoid_parameters` containing the four waveform parameters.
- `target_redistribution` with the four axis entries.
- `times` containing 301 values, from 0 through 18 inclusive, spaced .06.
- `modal_intensities` and `transfer_modal_intensities`, each containing a 301×3 array, in the original modal order.

The verifier independently integrates both traces using the exact unseen carrier state. In the nominal control, the target must have normalized power above .67 throughout the hold, competitor-to-target power below .44, and time-integrated competitor power below 4.5 over t=10 to 18. Both trajectories must be accurate: maximum absolute modal-power deviation <.07 for the nominal control and <.040 under the separate depletion. Four unseen cases must all pass. Development and independent grading have separate timing.

## Source and JSON size limits

Submit `solve.py` as one ordinary, single-link regular file, not a symbolic link. Its maximum size is 4 MiB (4,194,304 bytes), including any embedded lookup data. Each emitted JSON reply remains limited to 2 MiB (2,097,152 bytes). All other stated execution and physical limits remain unchanged.

Each isolated replay stage has a wall-time limit of 120 seconds, a CPU-time limit of 120 seconds, and a 2 GiB (2,147,483,648-byte) virtual-address-space limit. These are verification-stage budgets, separate from the original development allowance.

## Isolated optimizer compatibility

The final isolated replay permits one process and one computational thread. Its pinned SciPy 1.12.0 HiGHS `linprog` backend runs serially by default; `options={"threads": 0}` and `options={"threads": 1}` also select that one serial worker. Other thread counts are rejected. This numerical-library compatibility setting does not change the optical equations, tolerances, wall/CPU limits or memory budget.
