# Two unknown complex sheets: optical model and scoring contract

## Geometry and physical model

The transverse model is a periodic `24 x 24` grid with pitch `0.38 um` and side
length `L = 9.12 um`. The background refractive index is `n = 1.33`, the reference
wavelength is `lambda0 = 0.532 um`, and the input and output planes are at
`z = 0` and `z = 12.6 um`.

The model uses scalar, paraxial Fresnel propagation. Internal backreflection is
outside this controlled model. The two thin sheets have continuous depths that
satisfy:

```text
0.945 <= z1 < z2 <= 9.555 um
z2 - z1 >= 1.5 um
```

At wavelength `lambda`, sheet `l` has transmission

```text
t_l(x, y; lambda) = exp[(lambda0 / lambda) * (-a_l(x, y) + i * phi_l(x, y))].
```

This is a synthetic constant-complex-optical-path scaling law. At every point
of the `24 x 24` model grid, the reference-wavelength fields must satisfy
`0 <= a_l <= 0.15` and `abs(phi_l) <= 0.45 rad`. A numerical tolerance of `1e-12`
is used for these pointwise map bounds. No additional bound is applied between
grid points. Both maps are unknown Fourier structures, not fixed transverse
templates.

## Parameter representation and equivalences

The program returns 100 real parameters. Construct the ordered frequency list
by looping over `my = -2, -1, 0, 1, 2`, then `mx = -2, -1, 0, 1, 2`, and keeping
pairs for which `mx > 0` or `mx == 0 and my > 0`. This gives 12 frequency pairs.
For each pair, the real basis functions are

```text
sqrt(2) * cos[2*pi*(mx*x + my*y)/24]
sqrt(2) * sin[2*pi*(mx*x + my*y)/24],
```

with integer grid coordinates `x, y = 0, ..., 23`. The full absorption basis
starts with the constant function `1`, followed by these 24 functions. The phase
basis omits the constant function. `sheet_forward.BASIS_FREQUENCIES` and
`sheet_forward.BASIS` use this exact order.

The parameter slices are:

| Indices | Meaning |
|---|---|
| `0:24` | Phase coefficients of sheet 1 |
| `24:48` | Phase coefficients of sheet 2 |
| `48:73` | Absorption coefficients of sheet 1, including its constant |
| `73:98` | Absorption coefficients of sheet 2, including its constant |
| `98:100` | Depths `[z1, z2]`, in micrometres |

Bounds apply to the decoded maps and depths. There are no additional secret
coefficient priors.

A constant phase on either sheet is unobservable in the requested intensities.
The representation fixes each phase-map mean to zero. Constant absorption can
also be redistributed between the sheets whenever both resulting maps remain
within their bounds. Such equivalent representations are accepted. The score
does not compare coefficient maps, absorption allocation, phase or depths with
secret parameter truth; it compares their required observable predictions.

## Propagation and power normalization

An integer input mode `q = (qx, qy)` is the plane wave

```text
E(x, y) = exp[2*pi*i*(qx*x + qy*y)/24].
```

It has unit average incident power. Fourier coordinates use
`np.fft.fftfreq(24) * 24`, in that order. For distance `dz` and wavelength
`lambda`, orthonormal Fourier coefficient `q` is multiplied by

```text
exp[-i*pi*lambda*dz/n * ((qx/L)^2 + (qy/L)^2)].
```

Wavelengths and propagation distances are in micrometres. Propagate from the
input to `z1`, multiply by `t1`, propagate by `z2-z1`, multiply by `t2`, then
propagate by `12.6-z2`. Preserve this order. The detector field is the
orthonormal two-dimensional FFT of the output-plane field. Its probability per
incident photon at each frequency pixel is

```text
abs(FFT_ortho(E_out))^2 / 576.
```

Do not subtract a complex blank field or renormalize a frame's total intensity.

The legacy parameter `NA = 0.25` denotes `sin(theta_max)` within the background
medium. Thus the conventional optical numerical aperture is `n * NA = 0.3325`.
The detector retains integer pixels satisfying

```text
qx^2 + qy^2 <= (NA * n * L / lambda)^2.
```

At `lambda0`, this aperture contains 101 pixels. The input supplies their
`[qx, qy]` coordinates in the exact flattened order used by the count arrays.
Collection loss outside the aperture is retained.

## Observations

Three scout measurements use the single modes `(0, 0)`, `(1, 0)` and `(0, 1)`.
Each has a nominal incident budget of 250,000 photons. Only its direct,
specular pixel count is recorded. These are three scalar counts; there are no
additional scout images or complex-field measurements.

The six active frames use normal incidence paired with `(4, 1)`, `(1, 3)` and
`(-1, 2)`, in that order. For each pair, the input phase is first `0`, then
`pi/2`. The input field is

```text
[E_(0,0) + exp(i*phase) * E_q] / sqrt(2).
```

The relative phase is calibrated at the input plane `z = 0`. Every active frame
has a nominal incident budget of 1,500,000 photons and records the same 101
aperture pixels. The complete nominal budget is
`6 * 1,500,000 + 3 * 250,000 = 9,750,000` photons.

Each recorded count is an independent Poisson draw conditional on its physical
mean. Its mean equals the stated incident budget multiplied by the corresponding
absolute intensity probability. There is no unknown gain, phase drift, position
anchor or additional instrument nuisance.

## Program interface

Save `/app/output/solve.py` and implement

```text
python solve.py --input INPUT.json --output OUTPUT.json
```

The input JSON has `stage: "reconstruct"` and includes `scout_counts[3]`,
`active_counts[6,101]`, `detector_frequency_pixels[101,2]`, `calibration`,
`held_requests` and `case_label`. The calibration states the geometry,
illumination and budgets described above. The case label is a bookkeeping
identifier; it encodes no physical prior or seed and is not part of the
prediction criterion.

Return `{"parameters": [...]}` with 100 finite real numbers in the stated order.
Boolean values are not accepted as numbers. Extra JSON metadata are ignored.
The optional `sheet_forward` module computes predictions for candidate models;
it contains no specimen generator, truth or inverse solver.

## Held functional evaluation

The following conditions are not included in the observations:

1. Normal incidence plus `(-3, 2)`, phase `pi/5`, wavelength `0.515 um`.
2. Normal incidence plus `(2, -3)`, phase `4*pi/5`, wavelength `0.550 um`.
3. A single mode `(-4, 0)`, wavelength `0.532 um`.

Each uses the same propagation model and wavelength scaling. For a coherent
pair, both modes have amplitude `1/sqrt(2)`; a single mode has unit amplitude.
The verifier excludes the direct input pixel or pixels from the wavelength's
camera aperture and compares the remaining absolute dark-field probability
vectors. For each query, the error is

```text
norm(predicted - true) / max(norm(true), 1e-12).
```

Every query must have error at most `0.03`, and all three queries must pass for
all eight specimens. This floor handles vanishing dark-field signals. No image
or per-frame normalization is applied, so a prediction cannot obtain credit
merely from the bright transmitted beam.

Held propagation is recomputed with a dense-matrix Fresnel implementation.
The returned parameters are checked against the declared family and their
functional predictions are evaluated. A report's wording or self-reported score
does not affect the result.

## Resources

Development time is 10,800 seconds with 8 CPUs, 16 GiB of memory and no GPU. Only
the single `solve.py` file is transferred to grading. Its size limit is 256 KiB
(262,144 bytes).

Each specimen is processed in one fresh, unprivileged invocation with 120 seconds
of wall time and CPU time, a 2 GiB address space limit, one BLAS thread and 32 MiB
of temporary storage. The JSON reply is limited to 2 MiB. NumPy, SciPy and the
read-only public helper are available. Network, subprocess and IPC access are
disabled. Files from development or previous invocations are not provided.

Independent verification has 1 CPU, 4 GiB and a separate 1,800-second budget:
eight allowed 120-second invocations require at most 960 seconds, leaving
840 seconds for trusted measurement generation, scoring and overhead.
