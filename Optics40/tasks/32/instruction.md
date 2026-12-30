# Task 32 · Does the star move, or only its light?

An observatory has detected a velocity modulation in a rotating star. Its fifteen visits were taken near the same date in three consecutive years. The detector footprint moves seasonally. Earth’s atmosphere also imprints a moving forest of weak features on the reduced spectra. Three unresolved temperature populations circulate in the photosphere. Correlated variations of their velocities and strengths can give the same line-averaged Doppler curve as an orbit, even with perfect calibration. The telescope board will fund six additional frequency-comb settings and twelve visits. It needs a transferable detector calibration and a forecast of the isolated reflex velocity over three future years. It will also accept a well-founded non-detection.

The observatory needs a single program to book its follow-up observations and then issue a three-year radial-velocity ephemeris, or to decline the planet claim. This is a synthetic experiment. The star has at most one companion.

## Observatory log

Times are in days from the same epoch. A year is 365.25 days. All detector positions and relative line coordinates use pixels. Velocities use m/s. A displacement to the right is positive. The nominal barycentric velocity has already been removed. The moving footprint still matters because a velocity error depends on where the line falls on the detector.

At each comb setting all twelve emission peaks are observed on a reference bench. Before introducing the footprint error each peak is centered at zero. A given stellar feature and the corresponding comb peak experience the same shift at a given footprint. Each line's response is stable over all seasons. It has a smooth, slowly varying background and a continuous upward transition of several m/s, spread over a few pixels. The transitions are near one another, between pixels −18 and +18, but their locations need not be identical. The monitor records the common zero-point drift on each stellar night, with no footprint error. An ideal monitor line without drift is centered at zero. Comb and monitor lines are symmetric Gaussian emission peaks above a zero baseline.

The footprint excursion includes a commanded grating scan. The target has high ecliptic latitude and its actual projected annual Doppler excursion is much smaller. After the nominal velocity correction, a stationary atmospheric feature would appear displaced by −5.6 sin(2πt/365.25 + phase) pixels from its laboratory position. The dither changes detector coordinates only.

The science spectra include atmospheric transmission. In each window one weak line of the same gas lies within 1.8 pixels of zero at rest. Its optical depth is Gaussian with a stable sigma of 0.85 to 1.15 pixels and unknown stable strength. The gas column and line-of-sight wind can change on every visit, with all twelve windows recorded simultaneously. Peak optical depths stay between 0.015 and 0.20 and wind shifts are within 0.09 pixel. Atmospheric lines follow the same additive detector and monitor displacements as the target in their window but do not share stellar displacements or line offsets. The detector is effectively point sampling the transmitted flux in this synthetic experiment. Comb and monitor spectra are unaffected by the atmosphere.

The underlying stellar spectra are continuum-normalized samples of isolated, well-resolved absorption lines with widths of order 1.5–1.9 pixels (Gaussian sigma). The stellar core has a weak, variable antisymmetric deformation that can be narrower than the core. It preserves both area and first moment about the intrinsic center. Each has an unknown constant offset. The star may show a linear secular trend of at most 0.1 m/s per year. It rotates on timescales of 20–39 days. Its photosphere is variable on rotation and longer timescales up to and including the orbital period range, with some irregular variability. The line responses depend on common stellar conditions, with different sensitivities. There is no external activity monitor.

## Physical information from the stellar survey

This is a weak-line, small-splitting experiment. The gas is resolved by excitation but its speeds differ by far less than the instrumental width. The survey uses the following exact reduced physics.

* The twelve lines are two families of six, in the listed order. Within each family the lower-state excitation energies increase in equal steps, with the same step size for both families. Use the centered step index j = −2.5, −1.5, −0.5, 0.5, 1.5, 2.5. Three distinct temperature populations, cold through hot, remain at constant temperatures. Absorption obeys Boltzmann scaling. Relative to a reference temperature, each population has one unknown positive excitation ratio per step, increasing strictly with temperature. These ratios are the same for both families. The reference temperature only sets a convention.
* For each visit, family and population there is an unknown positive opacity normalization. Its contribution to the Gaussian core depth is this normalization times its excitation ratio raised to j, times the line's strength factor. The six nominal strength factors in either family are [0.40, 0.78, 1.27, 1.27, 0.78, 0.40]. Each of the twelve factors has its own unknown static multiplicative error of up to 15 percent. These factors already include the correction to the reference temperature. The measured intrinsic core depth is the sum of the three contributions. Within a given line and visit the three contributions have a common width. The line center before the instrumental and static offsets is the absorption-weighted mean of the three population velocities. The weak deformation described above is applied after this averaging. There is no separately resolved triplet in a line profile.
* The populations have mass fractions 0.40, 0.23 and 0.37, respectively, measured independently. Internal perturbations conserve total line-of-sight momentum at every visit. The bulk stellar velocity consists only of the secular trend and possible reflex velocity, up to a constant. The same three velocities apply to all twelve lines. Coherent activity can occur at the candidate period. No statistical independence of brightness, internal velocity and orbital phase may be assumed.

Only the calibration and isolated orbital prediction will be assessed. Temperatures, velocity fields and line strengths need not be reported.

A planet contributes a common translation. The catalog accepts bound Keplerian solutions with period P in [245,475] days, eccentricity e in [0,0.55] and velocity semi-amplitude sqrt(A²+B²) in [0.40,2.00] m/s. The time origin is fixed. Use the stellar reflex convention v(t)=A(cos ν(t)+e)+B sin ν(t), with true anomaly ν measured from pericentre and mean anomaly M(t)=mean0+2πt/P. Angles are radians. Individual normalized intensity samples have independent additive Gaussian noise with standard deviation 0.00003 for comb and stellar data and 0.00004 for the monitor. Previous observations are unchanged when passed to later stages. Assessment uses noiseless detector shifts and orbital velocities.

## Input

Implement `python solve.py INPUT.json OUTPUT.json`. Every invocation receives one complete JSON object and must write one JSON object. Input fields use these dimensions in outer-to-inner order. M is the number of comb exposures and N is the number of retained visits.

| Field | Shape | Meaning |
| --- | --- | --- |
| stage | integer | 1, 2 or 3 |
| scale, phase | scalars | 650 m/s per pixel and annual footprint phase in radians |
| pixels | 21 | Shared pixel centers from −10 to 10 |
| cal_x | M | Comb footprints in acquisition order |
| comb | M × 12 × 21 | Emission samples by footprint, line and pixel |
| check_x | 81 | Footprints for the detector calibration |
| times, track, dither | N each | Visit dates, resulting footprints, applied offsets |
| science | N × 12 × 21 | Stellar samples by visit, line and pixel |
| monitor | N × 21 | Nightly reference samples |
| forecast_t | 81 | Future dates for testing the orbital model |

No stage receives correctness feedback. The verifier executes your program in a fresh process at every stage.

### 1. Choose the comb settings

Use the first seven comb exposures and fifteen stellar visits. Return {"x":[...]} containing six real settings in [−30,30]. Every two new settings must be separated by at least 0.5 pixel. You may revisit a position from the original seven.

### 2. Commit the calibration and schedule

You now have all thirteen comb exposures and the original stellar visits. Return three fields.

* **correction** is a real array of shape [81,12]. Give each noiseless comb displacement at every check_x in m/s, with the same sign as the error. A positive correction is subtracted from the measured velocity.
* **times** contains twelve increasing dates. Book six within 110 days of 3 × 365.25 and six within 110 days of 4 × 365.25. Consecutive visits must be separated by at least two days.
* **dither** contains twelve corresponding offsets in [−3,3] pixels. A stellar visit at date t has footprint 26 sin(2πt/365.25 + phase) + dither.

The detector calibration is scored as committed here. One of the twelve new visits will be lost to weather. No replacement visit is available.

### 3. Make the orbital decision

The final input contains all thirteen comb exposures, all fifteen original visits and the eleven retained new visits. Predict the isolated reflex signal. For a detection return {"signal":true,"period":P,"ecc":e,"mean0":M0,"ab":[A,B]} within the catalog limits. For a non-detection return {"signal":false,"period":0,"ecc":0,"mean0":0,"ab":[0,0]}.

## Acceptance

All three stage replies must be valid. Additional fields are ignored. Required numeric entries must be finite real JSON numbers of absolute value less than 100000000. Only signal takes a JSON boolean. Range endpoints are inclusive unless stated otherwise. A system passes if every applicable test holds, without rounding.

1. RMS error across the 81 × 12 detector corrections is at most 0.17 m/s.
2. The presence or absence of a planet is correct.
3. If a planet exists, abs(P / P_true − 1) is at most 0.018 and abs(e − e_true) is at most 0.10.
4. RMS error of the isolated velocity on all 81 forecast_t dates is at most 0.18 m/s. A non-detection predicts zero on every date.

## Development and submission

The files in /app/input named example_input.json, example_campaign.json and example_decision.json illustrate the three stages of one survey with arbitrary requests. The optional development utility supports these commands from /app/input. The first computes raw line moments without calibration or atmospheric removal. The second takes a whitespace-separated two-column file of dates and nonconstant measured values and returns a Lomb–Scargle periodogram over 10 to 500 days.

    python rvtools.py inspect example_input.json /tmp/summary.json
    python rvtools.py periods /tmp/series.txt /tmp/spectrum.json

Save a runnable version of /app/output/solve.py early and update it as you work. Only that regular self-contained file, at most 256 KiB, is transferred to the verifier. No extra tools or data files are copied. Each invocation must exit normally and write one UTF-8 JSON object of at most 2 MiB without duplicate keys to the requested path. A missing submission scores zero. A timeout, invalid response or nonzero exit fails that system.

The reward is 1 when all 12 systems pass in full, and 0 otherwise. Each case is evaluated on its own inputs.

Development has 8 CPUs, 16 GiB memory, no GPU and no network. Each verifier invocation runs Python 3.12 with -I -B, NumPy and SciPy in a separate directory, one process, one thread, maximum 60 seconds wall time including imports, 2 GiB address space and 32 MiB scratch. Network access, subprocesses and persistence across calls are unavailable.

You have 10800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
