# Task 16 · Reconstruct two unknown complex optical sheets from intensity measurements

Infer a physical model of two thin optical sheets from raw photon counts, then
use that model to predict dark-field intensities for illumination conditions
that were not measured. Both two-dimensional complex transmission maps and both
sheet depths are unknown.

Use the controlled scalar Fresnel model in `/app/input/SPEC.md`. The optional
`sheet_forward` module provides forward predictions for candidate parameters.
It contains no specimen data or inverse solver. Any method that satisfies the
stated physical and functional requirements is accepted.

## Submission

Save one Python program at `/app/output/solve.py`. The verifier invokes it as:

```text
python solve.py --input INPUT.json --output OUTPUT.json
```

Each of eight specimens is processed in a fresh invocation. The input JSON has
`stage: "reconstruct"` and contains:

- `scout_counts`: three specular photon counts;
- `active_counts`: six rows of 101 photon counts;
- `detector_frequency_pixels`: the 101 detector coordinates, in the same order
  as each row of `active_counts`;
- `calibration`: the geometry, illumination modes, phase steps and photon budgets;
- `held_requests`: three conditions whose intensities must be predicted;
- `case_label`: a bookkeeping identifier, with no encoded physical prior or seed.

Return a JSON object with `parameters`, a list of 100 finite real numbers. The
coefficient ordering, map bounds and depth constraints are defined in the SPEC.
Extra JSON metadata are ignored. No separate report is required.

## Measurements and prediction target

The six active frames use three coherent pairs: normal incidence combined with
modes `(4, 1)`, `(1, 3)` and `(-1, 2)`. Each pair is measured at input phases
`0` and `pi/2`. Every active frame has a nominal incident budget of 1,500,000
photons. The three single-mode scouts each have 250,000 incident photons and
record only their direct, specular pixel. The total nominal budget is 9,750,000
photons. The supplied counts follow the Poisson model specified in the SPEC.

The detector uses the declared angular acceptance parameter `NA = 0.25`. In this
instrument, that legacy parameter means `sin(theta_max)` inside the background
medium. Its conventional optical numerical aperture is therefore
`n * sin(theta_max) = 0.3325`. Use the exact aperture formula in the SPEC.

For each held condition, the verifier excludes the direct input pixel or pixels
and compares the remaining absolute intensity probabilities. Every held vector
must have relative L2 error at most `0.03`, using the public denominator floor.
All three conditions must pass for all eight specimens. Images are not
renormalized to equal total power.

There is no comparison against secret coefficient maps or depths. Gauge-equivalent
representations are accepted when their functional predictions agree. The saved
program is executed and its returned model is recomputed by the verifier;
self-reported metrics do not affect the score.

## Resources

You have 10,800 seconds of development time with 8 CPUs, 16 GiB of memory and no
GPU. Only `solve.py` is transferred to verification; its maximum size is 256 KiB
(262,144 bytes).

Each graded invocation has 120 seconds of wall time and CPU time, a 2 GiB address
space limit, one BLAS thread and 32 MiB of temporary storage. Its JSON reply must
not exceed 2 MiB. NumPy, SciPy and the read-only public helper are available.
The process has no network, subprocess or IPC access, and receives no files from
development or previous cases.

Independent verification has 1 CPU, 4 GiB and a separate 1,800-second budget.
That covers eight allowed 120-second invocations, plus 840 seconds for trusted
measurement generation, scoring and overhead. Verification time is separate
from the 10,800-second development budget.
