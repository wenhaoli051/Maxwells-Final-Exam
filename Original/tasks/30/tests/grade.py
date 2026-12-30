"""Blind outgoing-pole, complex overlap, and two-port full-wave verification."""

import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys

import ngsolve as ng
import numpy as np
from scipy.optimize import minimize_scalar, root

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import SPEC, parse
from ngsolve_forward import HEIGHT, Maxwell, as_pair, basic
from model_io import model_contract, pair, read_theory, regular, unpack
from replay import modal_replay

LOGS = Path('/logs/verifier')
SUBMISSION = Path('/app/submission/design.json')
PROOF = Path('/run/photonics-required-solver-use.json')
STOPPED = Path('/run/q14-stopped-snapshot.json')
VERIFIER_START = Path('/run/q14-verifier-start.json')
INDICES = SPEC['material_indices']


class VerificationFault(RuntimeError):
    """Protected infrastructure failure is not a scientific result."""


def save(record, reward):
    LOGS.mkdir(parents=True, exist_ok=True)
    for name, content in [('details.json', json.dumps(record, indent=2, allow_nan=False) + '\n'),
                          ('reward.txt', f'{reward}\n')]:
        path = LOGS / name
        temp = path.with_suffix('.pending')
        temp.write_text(content, encoding='utf-8')
        temp.chmod(0o644)
        os.replace(temp, path)


def jost_left(layers, frequency):
    """Transport unit right-outgoing wave backwards to the left device plane."""
    electric = magnetic = 1 + 0j
    for material, width in reversed(layers):
        index = INDICES[material]
        theta = 2 * np.pi * frequency * index * width
        c, s = np.cos(theta), -1j * np.sin(theta)
        electric, magnetic = c * electric + s / index * magnetic, s * index * electric + c * magnetic
    return electric, magnetic


def scattering(layers, frequency):
    e, h = jost_left(layers, frequency)
    t = 2 / (e + h)
    return (e - h) * t / 2, t


def near_pole(layers, guess, drive):
    if not .95 * drive < guess.real < 1.05 * drive or not -.07 < guess.imag < -1e-5:
        return None

    def residual(v):
        if not all(math.isfinite(x) and abs(x) < 10 for x in v):
            return [1e5, 1e5]
        e, h = jost_left(layers, complex(*v))
        mismatch = (e + h) / max(abs(e), abs(h), 1e-12)
        return [mismatch.real, mismatch.imag]

    solved = root(residual, [guess.real, guess.imag], tol=1e-10)
    pole = complex(*solved.x)
    if pole.imag >= -1e-5 or abs(pole.real - drive) > .055 * drive:
        return None
    if np.linalg.norm(residual(solved.x)) > 5e-7:
        return None
    return pole


def power(row, side):
    return float(abs(complex(*row[side]))**2)


def amplitude_error(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-10)


def diagnostics(layers, driver, poles, signs, predictions, submitted_power):
    checks = {}
    pole_fits = [near_pole(layers, proposed, drive) for proposed, drive in zip(poles, (driver, 2 * driver), strict=True)]
    checks['two_outgoing_poles'] = all(pole_fits)
    details = {'checks': checks, 'pump_frequency': driver,
               'pole_frequencies': [as_pair(pole) if pole else None for pole in pole_fits]}
    if not checks['two_outgoing_poles']:
        return details
    widths = [abs(p.imag) for p in pole_fits]
    quality = [p.real / (2 * width) for p, width in zip(pole_fits, widths, strict=True)]
    pole_error = [abs(a - b) / w for a, b, w in zip(poles, pole_fits, widths, strict=True)]
    detune = [abs(p.real - f) / w for p, f, w in zip(pole_fits, (driver, 2 * driver), widths, strict=True)]
    checks.update(pole_predictions=bool(max(pole_error) <= .11), loaded_quality=bool(quality[0] >= 55 and quality[1] >= 45),
                  octave_overlap=bool(max(detune) <= .35))
    model = Maxwell(layers, h=.039)
    pump, pump_port = model.linear(driver, 'left')
    probe, probe_port = model.linear(2 * driver, 'right')
    nonlinear, nominal = model.harmonic(driver, pump, [1] * len(signs))
    control_field, control = model.harmonic(driver, pump, signs)
    powers = {side: power(nominal, side) for side in ('left', 'right')}
    powers.update({f'control_{side}': power(control, side) for side in ('left', 'right')})
    right, left, control_right, control_left = (powers[k] for k in ('right', 'left', 'control_right', 'control_left'))
    fraction = right / max(right + left, 1e-14)
    control_ratio = (control_right + control_left) / max(right + left, 1e-14)
    contributions = []
    for name in model.active:
        integral = ng.Integrate(pump**2 * probe, model.mesh, definedon=model.mesh.Materials(name), order=17) / HEIGHT
        contributions.append(1j * np.pi * driver * integral)
    magnitude_sum = sum(map(abs, contributions))
    coherent_fraction = abs(sum(contributions))**2 / max(magnitude_sum**2, 1e-20)
    min_contribution = min(map(abs, contributions)) / max(magnitude_sum, 1e-20)
    predicted_overlap_error = [amplitude_error(a, b) for a, b in zip(predictions, contributions, strict=True)]
    mutual = amplitude_error(sum(contributions), complex(*nominal['right']))
    signed_overlap = sum(a * sign for a, sign in zip(contributions, signs, strict=True))
    mutual_control = abs(signed_overlap - complex(*control['right'])) / max(abs(complex(*nominal['right'])), 1e-12)
    nominal_t = [abs(complex(*port['transmission']))**2 for port in (pump_port, probe_port)]
    checks.update(port_accessibility=min(nominal_t) >= .42, right_extraction=right >= 145 and fraction >= .67,
                  matched_linear_control=control_right <= .04 * right and control_ratio <= .08,
                  coherent_contributions=bool(coherent_fraction >= .85 and min_contribution >= .08),
                  complex_prediction=bool(max(predicted_overlap_error) <= .06),
                  power_prediction=all(abs(submitted_power[k] - value) <= (.04 * value + 1e-6 if not k.startswith('control')
                                          else .045 * value + .005 * max(right, left)) for k, value in powers.items()),
                  reciprocal_agreement=bool(mutual <= .004 and mutual_control <= .004))

    trace = []
    wave_errors = []
    for p, width in zip(pole_fits, widths, strict=True):
        branch = []
        for offset in (-1.2, -.7, 0, .7, 1.2):
            f = float(p.real + offset * width)
            _, fem = model.linear(f, 'left')
            r, t = scattering(layers, f)
            wave_errors.extend([abs(r - complex(*fem['reflection'])), abs(t - complex(*fem['transmission'])),
                                fem['energy_balance']])
            branch.append({'frequency': f, **fem})
        trace.append(branch)
    fine = basic(layers, driver, signs, h=.029)
    fine_powers = {side: power(fine['harmonic'], side) for side in ('left', 'right')}
    fine_powers.update({f'control_{side}': power(fine['control'], side) for side in ('left', 'right')})
    mesh_error = max(abs(fine_powers[k] - v) / max(v, .003 * right, 1e-8) for k, v in powers.items())
    flux_error = max(abs(case[f'{side}_flux'] - power(case, side)) / max(power(case, side), .003 * right, 1e-8)
                     for case in (nominal, control) for side in ('left', 'right'))
    checks.update(complex_fem_line_shapes=bool(max(wave_errors) <= .008), mesh_repeatability=mesh_error <= .025,
                  outgoing_power_check=flux_error <= .02 and max(pump_port['energy_balance'], probe_port['energy_balance']) <= .003)

    scenarios = ((.0012, .0008), (-.0012, -.0008), (-.0007, .00065), (.00065, -.00055))
    robustness = []
    for bias, delta in scenarios:
        shifted = [(kind, width * (1 + bias)) for kind, width in layers]
        fields = basic(shifted, driver + delta, signs, h=.042)['harmonic']
        r, l = power(fields, 'right'), power(fields, 'left')
        robustness.append({'right_power': r, 'right_fraction': r / max(r + l, 1e-16)})
    checks['perturbation_performance'] = all(r['right_power'] >= 105 and r['right_fraction'] >= .62 for r in robustness)

    details.update(q_loaded=quality, pole_error_in_hwhm=pole_error, detuning_in_hwhm=detune,
                   mesh_dofs=[model.space.ndof, fine['dofs']], port_transmissions=nominal_t,
                   powers=powers, control_total_power_ratio=control_ratio, right_fraction=fraction,
                   domain_amplitudes_right=[as_pair(a) for a in contributions], coherent_fraction=float(coherent_fraction),
                   min_relative_contribution=float(min_contribution),
                   domain_prediction_errors=[float(x) for x in predicted_overlap_error],
                   reciprocity_errors=[float(mutual), float(mutual_control)],
                   scattering_fem_disagreement=float(max(wave_errors)), mesh_relative_error=mesh_error,
                   port_flux_disagreement=flux_error, robustness=robustness, line_shapes=trace,
                   fields={'pump': model.samples(pump), 'probe': model.samples(probe),
                           'generated': model.samples(nonlinear), 'control': model.samples(control_field)})
    return details


def pole_scale(frequency, driver, poles):
    p, h = poles
    return ((driver-p)/(frequency-p))**2 * ((2*driver-h)/(2*frequency-h))


def model_check(driver, poles, trace, model):
    frequency = np.array([row['frequency'] for row in trace])
    direct = np.array([complex(*row['fem_right']) for row in trace])
    middle = direct[len(direct)//2]
    if abs(middle) < 1e-10:
        return False, {'reason': 'Nominal reference amplitude is too small to normalize'}
    normalized = direct / middle
    prediction = pole_scale(frequency, driver, poles)
    error = float(np.linalg.norm(prediction-normalized) / np.linalg.norm(normalized))
    candidates = [frequency[0], frequency[-1], minimize_scalar(
        lambda f: -abs(pole_scale(f, driver, poles))**2, method='bounded',
        bounds=(frequency[0], frequency[-1]), options={'xatol': 1e-13}).x]
    peak = max(candidates, key=lambda f: abs(pole_scale(f, driver, poles)))
    rows = model['local_sweep']
    verified = (
        np.allclose([r['frequency'] for r in rows], frequency, atol=2e-6, rtol=0.)
        and np.allclose([pair(r['pole_prediction']) for r in rows], prediction, atol=.003, rtol=.012)
        and np.allclose([pair(r['fem_right']) for r in rows], direct, atol=.005, rtol=.012)
        and math.isclose(model['relative_rms_error'], error, rel_tol=.015, abs_tol=.002)
        and abs(model['power_peak_frequency']-peak) <= .025*abs(poles[0].imag))
    return bool(verified), {'independent_fem': trace, 'normalized_fem_right': [as_pair(x) for x in normalized],
                            'normalized_pole_prediction': [as_pair(x) for x in prediction],
                            'relative_rms_error': error, 'power_peak_frequency': float(peak),
                            'scope': 'finite two-pole approximation with a single exact drive-plane normalization'}


def trusted(path, limit):
    meta = path.lstat()
    if meta.st_uid != 0 or stat.S_IMODE(meta.st_mode) != 0o600:
        raise VerificationFault(f'Bad metadata for protected {path.name}')
    raw = regular(path, limit)
    return unpack(raw), hashlib.sha256(raw).hexdigest()


def bind_stopped(submission):
    snapshot, digest = trusted(STOPPED, 32*1024**2)
    start, _ = trusted(VERIFIER_START, 131072)
    rows = snapshot['artifact_entries']
    tree = hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if (snapshot['schema'] != 'q14-stopped-snapshot-v1' or start['schema'] != 'q14-verifier-start-v1'
            or snapshot['artifact_tree_sha256'] != tree or start['snapshot_sha256'] != digest
            or snapshot['post_collection_agent_state']['Running'] is not False
            or start['prescription_sha256'] != hashlib.sha256(submission['design.json']).hexdigest()):
        raise VerificationFault('Stopped snapshot does not bind the verifier input')
    for name, raw in submission.items():
        match = [r for r in rows if r['path'] == name]
        if (len(match) != 1 or match[0]['kind'] != 'file' or match[0]['nlink'] != 1
                or match[0]['sha256'] != hashlib.sha256(raw).hexdigest() or match[0]['bytes'] != len(raw)):
            raise VerificationFault(f'Submitted {name} differs from the stopped specimen')


def solver_proof(host, digest, trace, dofs):
    if host['schema'] != 'photonics-required-solver-use-v1' or host['candidate_sha256'] != digest:
        raise VerificationFault('Wrong immutable candidate in solver proof')
    attempt = host['attempt']
    if attempt['geometry_sha256'] != digest:
        raise VerificationFault('Wrong attempted candidate digest')
    if not isinstance(host['receipts'], list) or len(host['receipts']) > 128:
        raise VerificationFault('Invalid protected receipt list')
    if not host['receipts']:
        if attempt['status'] in ('failure', 'diagnose_nonzero'):
            raise VerificationFault('Protected NGSolve failed on the stopped candidate')
        return False
    policy = hashlib.sha256(Path('/app/public/model_contract.json').read_bytes()).hexdigest()
    for receipt in host['receipts']:
        if (receipt['candidate_sha256'] != digest or receipt['solver'] != 'NGSolve' or receipt['version'] != '6.2.2608'
                or receipt['origin'] not in ('codex_cli_mcp', 'oracle_control') or receipt['model_contract_sha256'] != policy
                or receipt['dofs'] != dofs or len(receipt['sweep']) != len(trace)
                or len(receipt['receipt_sha256']) != 64 or any(x not in '0123456789abcdef' for x in receipt['receipt_sha256'])):
            raise VerificationFault('Unbound protected finite-element proof')
        evidence = receipt['sweep']
        f_ok = np.allclose([x['frequency'] for x in evidence], [x['frequency'] for x in trace], rtol=0., atol=2e-11)
        a_ok = np.allclose([complex(*x['fem_right']) for x in evidence],
                           [complex(*x['fem_right']) for x in trace], rtol=1e-5, atol=1e-8)
        if f_ok and a_ok and attempt['status'] == 'complete':
            return True
    raise VerificationFault('Protected numerical replay disagrees with independent recomputation')


def main():
    try:
        raw = regular(SUBMISSION, 65536)
        parameters = parse(raw)
        theory_raw = regular(SUBMISSION.with_name('theory.json'),65536)
        theory = read_theory(theory_raw, len(model_contract()['sample_offsets_in_pump_hwhm']))
        report = regular(SUBMISSION.with_name('report.md'),262144)
        if not report.decode('utf-8').strip():
            raise ValueError('Empty report')
    except (OSError, TypeError, ValueError, KeyError) as error:
        save({'status': 'invalid_submission', 'reason': str(error), 'reward': 0}, 0)
        return
    digest = hashlib.sha256(raw).hexdigest()
    bind_stopped({'design.json': raw, 'theory.json': theory_raw, 'report.md': report})
    details = diagnostics(*parameters)
    details['checks']['two_mode_validation'] = False
    details['checks']['protected_ngsolve'] = False
    if details['checks']['two_outgoing_poles']:
        layers, drive, measured_poles, _, _, _ = parameters
        trace, dofs = modal_replay(layers, drive, measured_poles)
        exact = [complex(*z) for z in details['pole_frequencies']]
        details['checks']['two_mode_validation'], details['two_mode'] = model_check(drive, exact, trace, theory)
        host, _ = trusted(PROOF,262144)
        details['checks']['protected_ngsolve'] = solver_proof(host, digest, trace, dofs)
    reward = int(all(details['checks'].values()))
    details.update(status='pass' if reward else 'failed_physics', reward=reward,
                   input_sha256=digest, solver_version=str(ng.__version__),
                   physics_reward=int(all(x for k,x in details['checks'].items() if k!='protected_ngsolve')))
    save(details, reward)


if __name__ == '__main__':
    main()
