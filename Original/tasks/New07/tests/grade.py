"""Trusted nonlinear scattering and propagation assessment."""
import json
from pathlib import Path
import sys
from time import monotonic
import zipfile

import numpy as np
from scipy.optimize import root

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, '/app/public')
from check_submission import input_files
from nfdm_pilot import LENGTH, PROBES, SYMBOLS, continuous, jost, propagate


N = 1536
T0 = -24.
DT = 48 / N
T = T0 + (np.arange(N) + .5) * DT
GRAY = (0, 1, 3, 2)
ASE_SEED = 8300781


def complex_array(pairs):
    data = np.asarray(pairs)
    return data[..., 0] + 1j * data[..., 1]


def physical_root(q, guess):
    def residual(value):
        a = jost(q, T0, DT, complex(*value))[0][0]
        return [a.real, a.imag]

    found = root(residual, [guess.real, guess.imag], tol=1e-8, options={'maxfev': 36})
    lam = complex(*found.x)
    if (not np.isfinite(lam) or abs(lam.real) > .25 or not .12 < lam.imag < .71 or
            np.linalg.norm(residual(found.x)) > 4e-5):
        return None, None
    return lam, jost(q, T0, DT, lam)[1][0]


def spectral_channel(fields, challenge, guess, template, scale, distance):
    bits = np.zeros(2, dtype=int)
    missed = 0
    errors = np.zeros(2)
    shape, eigen = [], []
    estimated = []
    for index, q in zip(challenge, fields, strict=True):
        a, b = divmod(index, 4)
        spectrum = continuous(q, T0, DT)[1] * np.exp(-4j * PROBES**2 * distance)
        c = np.vdot(template, spectrum) / np.vdot(template, template)
        shape.append(float(np.linalg.norm(spectrum - c * template) / np.linalg.norm(template)))
        lam, norming = physical_root(q, guess)
        eigen.append(float(abs(lam - guess)) if lam is not None else None)
        labels = [int(np.argmin(abs(c - SYMBOLS))), None]
        values = [c, norming * np.exp(-4j * lam**2 * distance) / scale if lam is not None else None]
        if lam is not None:
            labels[1] = int(np.argmin(abs(values[1] - SYMBOLS)))
        for i, (actual, sent) in enumerate(zip(values, (a, b), strict=True)):
            if actual is None:
                bits[i] += 2
                missed += 1
            else:
                errors[i] += abs(actual - SYMBOLS[sent])**2
                bits[i] += (GRAY[labels[i]] ^ GRAY[sent]).bit_count()
        estimated.append([[float(v.real), float(v.imag)] if v is not None else None for v in values])
    return {'bit_errors': bits.tolist(), 'bits_per_stream': 2 * len(fields), 'missing_roots': missed,
            'evm': [float(x) if j == 0 or not missed else None for j, x in enumerate(np.sqrt(errors / len(fields)))],
            'max_continuous_shape_error': max(shape), 'max_eigenvalue_offset': max(x for x in eigen if x is not None)
            if any(x is not None for x in eigen) else None,
            'channel_labels': challenge, 'estimated_constellation': estimated}


def evaluate(design, waveforms):
    tick = monotonic()
    guess = complex_array(design['lambda_guess'])
    template = complex_array(design['continuous_template'])
    scale = complex_array(design['discrete_scale'])
    if not (.18 <= guess.imag <= .64 and abs(guess.real) <= .20 and
            .14 <= np.linalg.norm(template) <= 20 and .1 <= abs(scale) <= 6):
        return {'nontrivial_scattering_alphabet': False}, {}
    power = abs(waveforms)**2
    energy = power.sum(axis=1)
    if min(energy) <= 0:
        return {'nontrivial_scattering_alphabet': False}, {}
    spectrum = abs(np.fft.fft(waveforms, axis=1))**2
    high = abs(2 * np.pi * np.fft.fftfreq(N, DT)) > 3.
    budget = {'max_energy': float(max(energy) * DT), 'max_power': float(power.max()),
              'guard_fraction': float(max(power[:, abs(T) > 20].sum(axis=1) / energy)),
              'high_freq_fraction': float(max(spectrum[:, high].sum(axis=1) / spectrum.sum(axis=1)))}
    valid_budget = budget['max_energy'] <= 2.2 and budget['max_power'] <= 1.1 and budget['guard_fraction'] <= .001 and budget['high_freq_fraction'] <= .025
    if not valid_budget:
        return {'valid_finite_launch_budget': False}, {'budget': budget}
    calibration = .5 / np.cosh(.5 * T)
    lam, coefficient = physical_root(calibration, .25j)
    if lam is None:
        raise RuntimeError('Independent solver failed on the analytic calibration')
    valid_calibration = abs(lam - complex_array(design['calibration_lambda'])) < .012 and abs(
        coefficient - complex_array(design['calibration_b'])) < .08
    sequence = np.random.default_rng(ASE_SEED).permutation(16).tolist()
    launch = spectral_channel(waveforms, list(range(16)), guess, template, scale, 0.)
    ideal_sequences = [1, 7, 8, 14]
    ideal = spectral_channel([propagate(waveforms[i].copy(), DT, 56) for i in ideal_sequences],
                             ideal_sequences, guess, template, scale, LENGTH)
    noisy = spectral_channel([propagate(waveforms[i].copy(), DT, 51, noise_seed=ASE_SEED + r + 1)
                              for r, i in enumerate(sequence)], sequence, guess, template, scale, LENGTH)

    def pair_ok(row, evm, shape, eigen, allowed_errors):
        return (not row['missing_roots'] and max(row['bit_errors']) <= allowed_errors and
                max(row['evm']) <= evm and row['max_continuous_shape_error'] <= shape and
                row['max_eigenvalue_offset'] is not None and row['max_eigenvalue_offset'] <= eigen)

    gates = {'valid_finite_launch_budget': valid_budget, 'analytic_calibration': bool(valid_calibration),
             'launch_two_stream_scattering_labels': pair_ok(launch, .14, .18, .026, 0),
             'independent_ideal_evolution': pair_ok(ideal, .17, .21, .036, 0),
             'hidden_noisy_link_two_streams': pair_ok(noisy, .22, .40, .065, 1)}
    return gates, {'budget': budget, 'launch': launch, 'ideal': ideal, 'noisy': noisy,
                   'verifier_runtime_s': monotonic() - tick}


def main(submission, output):
    try:
        design, waveforms = input_files(submission)
    except (ValueError, OSError, KeyError, TypeError, OverflowError, zipfile.BadZipFile) as e:
        result = {'status': 'invalid_submission', 'gates': {'public_submission_contract': False},
                  'reason': str(e), 'reward': 0}
    else:
        gates, details = evaluate(design, waveforms)
        result = {'status': 'graded', 'gates': gates, 'details': details, 'reward': int(all(gates.values()))}
    output.mkdir(parents=True, exist_ok=True)
    (output / 'grade.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    (output / 'reward.txt').write_text(str(result['reward']) + '\n')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
