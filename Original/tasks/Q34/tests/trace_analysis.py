"""Trusted readout for stopped native Maxwell–Bloch fields."""

import numpy as np
from scipy.signal import butter, sosfiltfilt

from simulate_design import specs
from validate import PROTOCOL, read


BANDS_MIN = 13.5
BANDS_MAX = 16.5
CUTOFF = .043


def windows(path, case, seed, bands, side):
    case_path = path / "cases" / case / str(seed)
    if read(case_path / "receipt.json").get("parameters") != specs(case, seed):
        raise ValueError(f"{case}/{seed} parameters differ or receipt is incomplete")
    status = dict(line.split(maxsplit=1) for line in (case_path / "field_status.txt").read_text().splitlines())
    if (status["device"] != PROTOCOL["device"] or int(status["cells"]) != PROTOCOL["cells"]
            or abs(int(status["steps"]) * float(status["dt"]) - PROTOCOL["stop"]) >= .08):
        raise ValueError(f"{case}/{seed} integration ended before the registered physical time")
    field = np.loadtxt(case_path / "field_trace.csv", skiprows=1, delimiter=",")
    if field.ndim != 2 or field.shape[1] != 7 or not np.isfinite(field).all():
        raise ValueError(f"{case}/{seed} result is not a finite two-facet trace")
    time = field[:, 0]
    dt = PROTOCOL["dt_fraction"] / 10
    if (time[0] > dt + .0001 or time[-1] < PROTOCOL["stop"] - .1
            or not np.allclose(np.diff(time), dt, rtol=3e-6, atol=2e-8)):
        raise ValueError(f"{case}/{seed} wrong trace cadence")
    if not (all(BANDS_MIN < b < BANDS_MAX for b in bands) and all(np.diff(bands) > 6 * CUTOFF)):
        raise RuntimeError("frozen readout has invalid demodulation bands")
    i = {"left": 5, "right": 1}[side]
    outgoing = field[:, i] + 1j * field[:, i + 1]
    sos = butter(4, CUTOFF * dt / np.pi, output="sos")
    mask = (time >= PROTOCOL["noise_start"] + 16 / CUTOFF) & (time < time[-1] - 16 / CUTOFF)
    base = np.stack([sosfiltfilt(sos, outgoing * np.exp(1j * freq * time))[mask] for freq in bands], axis=1)
    power = np.median(abs(base)**2, axis=0)
    if not np.all(power > 0) or np.any(np.quantile(abs(base)**2, .002, axis=0) < .05 * power):
        raise ValueError(f"{case}/{seed} lacks stable phase demodulation at {side}")
    return dt, np.unwrap(np.angle(base), axis=0), power


def phase_statistics(records, lags):
    counts, sumx, sumxx = [], [], []
    for dt, phase, _ in records:
        n, a, b = [], [], []
        for lag in lags:
            stride = int(round(lag / dt))
            indices = [np.arange(i, len(phase) - stride, stride) for i in np.linspace(0, stride, 4, endpoint=False).astype(int)]
            increments = [phase[idx + stride] - phase[idx] for idx in indices]
            n.append([len(v) for v in increments])
            a.append([v.sum(axis=0) for v in increments])
            b.append([v.T @ v for v in increments])
        counts.append(n)
        sumx.append(a)
        sumxx.append(b)
    return counts, sumx, sumxx


def readout(root, case, bands, side):
    cfg = PROTOCOL["cases"][case]
    lags = np.array(cfg["lags"])
    raw = [windows(root, case, seed, bands, side) for seed in cfg["seeds"]]
    stats = phase_statistics(raw, lags)
    seed_count = len(raw)
    rng = np.random.default_rng(63479)
    weights = np.vstack((np.ones(seed_count, dtype=int),
                         rng.multinomial(seed_count, np.full(seed_count, 1 / seed_count), size=2048)))
    count, first, second = [np.einsum("ds,s...->d...", weights, value) for value in stats]
    centered_second = second - np.einsum("...i,...j->...ij", first, first) / count[..., None, None]
    cov = (centered_second / (count - 1)[..., None, None]).mean(axis=2)
    contrast = lags - lags.mean()
    slopes = np.einsum("l,dlij->dij", contrast / (contrast @ contrast), cov)
    return {"bands": list(bands), "lags": lags.tolist(), "cutoff": CUTOFF, "lag_covariance": cov[0].tolist(),
            "covariance_slope": slopes[0].tolist(), "angular_fwhm": np.diag(slopes[0]).tolist(),
            "interval_95": np.quantile(slopes[1:], [.025, .975], axis=0).tolist(),
            "median_observed_power": np.median([row[2] for row in raw], axis=0).tolist()}
