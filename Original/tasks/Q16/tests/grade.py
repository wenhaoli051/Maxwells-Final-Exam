"""Independent, binary S4 and detector-data verification for the advanced Q16."""

import json
import math
import argparse
import hashlib
from pathlib import Path
import re
import sys

import numpy as np

sys.path.insert(0, '/app/public')
from raw_s4 import N_IN, ORDERS, WAVELENGTHS, simulate, validate


STATE_ORDER = ('H', 'V', 'D', 'A', 'R', 'L')
CUTOFFS = (121, 145)
MASKS = (np.ones(5, dtype=bool), *(np.arange(5) != missing for missing in range(5)))
MIRROR_PERM = (0, 1, 2, 4, 3)
MIRROR_SIGN = np.array((1., 1., -1., -1.))
READ_COUNTS = 6.0
EXPOSURE = 600000.0
CALIBRATION_EXPOSURE = 80000000.0
ETCH_TEST_UM = (-.00062, .00071)
CAP = 100 * 1024
SCHEMA = 'q16_complementary_v1'
SPEC = {'matrix_atol': .0015, 'field_flux': .0003, 'min_singular_after_loss': .0045,
        'min_throughput': .60, 'min_circular_contrast': .075, 'refinement_operator': .045,
        'normalized_error_p95': .18, 'intensity_error_p95': .10, 's3_correct_min': .99}
LOG = Path('/logs/verifier')
REPORT_HEADINGS = {'## Complementary and absolute Stokes calibration', '## Etch and detector controls',
                   '## Origin of the diffraction patterns'}


class InvalidSubmission(ValueError):
    """An invalid model output distinct from verifier/solver failure."""


def write(path, data):
    tmp = path.with_suffix('.pending')
    tmp.write_text(data, encoding='utf-8')
    tmp.chmod(0o644)
    tmp.replace(path)


def number_array(value, shape, limit):
    raw = np.asarray(value)
    if raw.shape != shape or raw.dtype.kind not in 'ifu':
        raise InvalidSubmission(f'Expected real shape {shape}')
    data = raw.astype(float)
    if not np.isfinite(data).all() or np.max(np.abs(data)) > limit:
        raise InvalidSubmission(f'Nonfinite or over-limit data in shape {shape}')
    return data


def load(path):
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= CAP:
        raise InvalidSubmission('Expected regular design.json with at most 100 KiB')
    obj = json.loads(path.read_bytes())
    fields = {'schema', 'geometry', 'matrices', 'decoders', 'decoder_slopes', 'calibration_states', 'matrix_slopes',
              'control_geometry', 'control_matrix', 'control_pair', 'mirror_matrix', 'circular_information', 'pillar_e2',
              'dc_reference','complementary_contrast','normalized_reconstructor'}
    if not isinstance(obj, dict) or set(obj) != fields or obj['schema'] != SCHEMA:
        raise InvalidSubmission('Missing or unexpected schema keys')
    design, control = validate(obj['geometry']), validate(obj['control_geometry'])
    if (abs(control[7]) > 1e-12 or any(abs(a / 90 - round(a / 90)) > 1e-12 for a in (control[2], control[5]))
            or abs(control[-1] - design[-1]) > 1e-12 or abs(control[-2] - design[-2]) > 1e-12):
        raise InvalidSubmission('Use an exact y mirror in the control, with the same height and period')
    obj['geometry'], obj['control_geometry'] = design, control
    specs = {'matrices': ((3, 2, 5, 4), 1.01), 'decoders': ((3, 6, 4, 5), 350),
             'decoder_slopes': ((3, 6, 4, 5), 1e7), 'matrix_slopes': ((3,5,4), 1e3),
             'calibration_states': ((3,4), 1.01),
             'control_matrix': ((5, 4), 1.01), 'control_pair': ((2, 4), 1.01),
             'mirror_matrix': ((5, 4), 1.01), 'circular_information': ((3, 6), 1.01),
             'pillar_e2': ((3, 2, 2), 2000),'dc_reference':((3,5),1.01),
             'complementary_contrast':((3,5,3),2.),'normalized_reconstructor':((3,6,3,5),500.)}
    # Erased filters have zero columns; the reported normalized decoder uses the full five-slot layout.
    for key, (shape, limit) in specs.items():
        obj[key] = number_array(obj[key], shape, limit)
    for j in range(5):
        if any(np.max(np.abs(obj[key][:, j+1, :, j])) > 1e-12 for key in (
                'decoders','decoder_slopes','normalized_reconstructor')):
            raise InvalidSubmission('A missing detector column must vanish in its decoder')
    states = obj['calibration_states']
    if np.max(np.abs(states[:,0]-1)) > 1e-10 or np.max(np.linalg.norm(states[:,1:],axis=1)) > 1+1e-10:
        raise InvalidSubmission('Calibration uses physical unit-intensity Stokes states')
    return obj


def flux_matrix(data):
    if tuple(data['states']) != STATE_ORDER:
        raise RuntimeError('Six independent polarization states required for power calibration')
    power = np.asarray(data['transmitted_power_raw']) / np.asarray(data['incident_forward_and_backward_power_raw'])[:, :1]
    h, v, d, a, r, l = power
    return np.column_stack(((h+v)/2, (h-v)/2, (d-a)/2, (r-l)/2))


def electric_matrix(data):
    if data['states'][:2] != ['H', 'V']:
        raise RuntimeError('First two field excitations must be H and V')
    raw = np.asarray(data['cartesian_e_re_im'])[:2]
    electric = (raw[..., 0] + 1j * raw[..., 1]).transpose(1, 2, 0)
    f = data['geometry'][-1] / data['wavelength_um']
    kz = np.sqrt([f*f - m*m - n*n for m, n in ORDERS])
    admittance = N_IN * kz / f
    h = (electric.conj().transpose(0, 2, 1) @ electric) * admittance[:, None, None]
    matrix = np.column_stack(((h[:, 0, 0].real+h[:, 1, 1].real)/2,
                              (h[:, 0, 0].real-h[:, 1, 1].real)/2, h[:, 0, 1].real, h[:, 0, 1].imag))
    power = np.asarray(data['transmitted_power_raw'])[:2] / np.asarray(data['incident_forward_and_backward_power_raw'])[:2, :1]
    discrepancy = float(np.max(np.abs(power.T - np.diagonal(h, axis1=1, axis2=2).real)))
    if discrepancy > SPEC['field_flux'] or not np.isfinite(matrix).all():
        raise RuntimeError(f'Independent raw E/power conflict ({discrepancy:.4g})')
    return matrix, discrepancy


def get(design, wavelength, bias, cutoff, near=False, six=False):
    states = STATE_ORDER if six else ('H', 'V')
    data = simulate(design, wavelength, bias, cutoff, states, near)
    if data['actual_harmonics'] != cutoff:
        raise RuntimeError('S4 returned a different Fourier set size')
    matrix, error = electric_matrix(data)
    if six and np.max(np.abs(flux_matrix(data)-matrix)) > SPEC['field_flux']:
        raise RuntimeError('S4 H,V fields and independent six-state powers disagree')
    return matrix, data, error


def information(matrix):
    values = []
    for keep in MASKS:
        retained = matrix[keep]
        u = retained[:, :3]
        q = retained[:, 3]
        values.append(float(np.linalg.norm(q - u @ np.linalg.lstsq(u, q, rcond=None)[0])))
    return values


def noise_metrics(matrix, decoders, seed):
    rng = np.random.default_rng(seed)
    size = 256
    directions = rng.normal(size=(size, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    directions[:32] = np.resize(np.array([[0., 0., 1.], [0., 0., -1.]]), (32, 3))
    purity = rng.uniform(.23, 1., size)
    purity[:64] = 1.
    intensity = rng.uniform(.38, 1.65, size)
    polarization = directions * purity[:, None]
    states = intensity[:, None] * np.column_stack((np.ones(size), polarization))
    signal = states @ matrix.T
    if np.min(signal) < -1e-5:
        raise RuntimeError('Nonphysical trusted analyzer produces negative intensity')
    counts = rng.poisson(np.maximum(0., EXPOSURE * signal)) + rng.normal(0., READ_COUNTS, signal.shape)
    counts = counts / EXPOSURE
    results = []
    strong = np.abs(polarization[:, 2]) >= .55
    for keep, decoder in zip(MASKS, decoders, strict=True):
        predicted = counts[:, keep] @ decoder[:, keep].T
        s0 = predicted[:, 0]
        rel = np.abs(s0 / intensity - 1)
        valid = s0 > .10
        pred_pol = predicted[:, 1:] / np.maximum(s0, .10)[:, None]
        err = np.linalg.norm(pred_pol-polarization, axis=1)
        sign = np.mean((np.sign(pred_pol[strong, 2]) == np.sign(polarization[strong, 2])) & valid[strong])
        results.append({'intensity_p95': float(np.quantile(rel, .95)), 'polarization_p95': float(np.quantile(err, .95)),
                        'sign_rate': float(sign), 'positive_intensities': bool(valid.all())})
    return results


def calibrated_decoder(candidate, i, measured, seed):
    rng = np.random.default_rng(seed)
    state = candidate['calibration_states'][i]
    expected = candidate['matrices'][i, 1] @ state
    response = candidate['matrix_slopes'][i] @ state
    w = 1 / np.maximum(expected, 1e-6)
    data = measured @ state
    observed = (rng.poisson(np.maximum(0., CALIBRATION_EXPOSURE*data)) + rng.normal(0., READ_COUNTS, 5))/CALIBRATION_EXPOSURE
    denominator = np.dot(response*w, response)
    bias = float(np.dot(w*response, observed-expected)/denominator) if denominator > 1e-12 else 0.
    bounded = float(np.clip(bias, -.0008, .0008))
    return bounded, candidate['decoders'][i] + bounded*candidate['decoder_slopes'][i]


def complementary_validation(candidate, index, sampled):
    power = np.asarray(sampled['transmitted_power_raw']) / np.asarray(
        sampled['incident_forward_and_backward_power_raw'])[:,:1]
    plus, minus = power[[0,2,4]], power[[1,3,5]]
    sums = plus + minus
    dc = np.mean(sums,axis=0)/2
    if np.min(dc) < 1e-7 or np.max(np.abs(sums - 2*dc)) > .0005:
        raise RuntimeError('Independent paired calibration lacks valid power balance')
    contrast = ((plus-minus)/sums).T
    actual_matrix = np.column_stack((dc,dc[:,None]*contrast))
    reported_dc = candidate['dc_reference'][index]
    reported = candidate['complementary_contrast'][index]
    checks = {'paired_dc':bool(np.max(np.abs(dc-reported_dc)) <= .001),
              'paired_contrast':bool(np.max(np.abs(contrast-reported)) <= .012)}
    rng = np.random.default_rng(871093 + index)
    states = rng.normal(size=(192,3))
    states /= np.linalg.norm(states,axis=1)[:,None]
    states *= rng.uniform(.3,1.,len(states))[:,None]
    states[:6] = np.r_[np.eye(3),-np.eye(3)]
    flux = np.column_stack((np.ones(len(states)),states)) @ actual_matrix.T
    flux = np.maximum(0.,flux)
    noisy = (rng.poisson(CALIBRATION_EXPOSURE*flux) + rng.normal(0.,READ_COUNTS,flux.shape))/CALIBRATION_EXPOSURE
    normalized = noisy/np.maximum(1e-7,reported_dc)-1
    cutoff = min(np.linalg.svd(contrast[keep],compute_uv=False)[-1] for keep in MASKS)
    decoders = candidate['normalized_reconstructor'][index]
    calibr_error = max(np.linalg.norm(decoder[:,keep] @ contrast[keep]-np.eye(3),2)
                       for keep,decoder in zip(MASKS,decoders,strict=True))
    errors = [float(np.quantile(np.linalg.norm(normalized @ decoder.T - states,axis=1),.95)) for decoder in decoders]
    checks.update(rank3_all_masks=bool(cutoff >= .007), decoder_identity=bool(calibr_error <= .10),
                  known_unit_blind_states=bool(max(errors) <= .11))
    return checks, {'normalized_known_intensity_p95':errors, 'uncalibrated_singular_floor':float(cutoff),
                    'decoder_identity_error':float(calibr_error), 'max_dc_difference':float(np.max(abs(dc-reported_dc)))}


def evaluate(candidate):
    checks = {}
    details = {'spectral': [], 'blinded_detector': []}
    geometry = candidate['geometry']
    nominal = []
    for i, wavelength in enumerate(WAVELENGTHS):
        matrices = []
        for j, cutoff in enumerate(CUTOFFS):
            matrix, data, error = get(geometry, wavelength, 0., cutoff, near=j==1, six=j==1)
            matrices.append(matrix)
            delta = float(np.max(np.abs(matrix - candidate['matrices'][i, j])))
            checks[f'calibration_{i}_{cutoff}'] = delta <= SPEC['matrix_atol']
            row = {'wavelength': wavelength, 'cutoff': cutoff, 'matrix': matrix.tolist(), 'field_flux_error': error,
                   'calibration_error': delta, 'elapsed_s': data['elapsed_s']}
            if j == 1:
                e2 = N_IN**2 * np.asarray(data['pillar_mean_e2_raw'])[-2:]
                independent = np.asarray(information(matrix))
                row.update(pillar_e2=e2.tolist(), circular_information=independent.tolist())
                checks[f'field_spectrum_{i}'] = bool(np.max(np.abs(e2-candidate['pillar_e2'][i]) / np.maximum(.06,e2)) <= .025)
                checks[f'independent_circular_information_{i}'] = bool(np.max(np.abs(independent-candidate['circular_information'][i])) <= .0012)
                complementary, compact = complementary_validation(candidate,i,data)
                checks.update({f'complementary_{i}_{gate}': passed for gate, passed in complementary.items()})
                row['complementary_calibration'] = compact
            details['spectral'].append(row)
        nominal.append(matrices[-1])
        checks[f'convergence_{i}'] = bool(np.linalg.norm(matrices[0]-matrices[1], 2) <= SPEC['refinement_operator'])
        biased = [get(geometry, wavelength, bias, 145)[0] for bias in ETCH_TEST_UM]
        true_slope = (biased[1]-biased[0])/(ETCH_TEST_UM[1]-ETCH_TEST_UM[0])
        slope_error = float(np.linalg.norm(candidate['matrix_slopes'][i]-true_slope) / max(.05,np.linalg.norm(true_slope)))
        checks[f'physical_etch_slope_{i}'] = slope_error <= .075
        for k, (bias, basis, tested) in enumerate(((0., 121, matrices[0]), (0., 145, matrices[1]),
                                                 (ETCH_TEST_UM[0], 145, biased[0]), (ETCH_TEST_UM[1], 145, biased[1]))):
            minimum = float(min(np.linalg.svd(tested[keep], compute_uv=False)[-1] for keep in MASKS[1:]))
            total = tested.sum(axis=0)
            throughput = float(total[0]-np.linalg.norm(total[1:]))
            handedness = float(2*np.linalg.norm(tested[:, 3]))
            checks[f'physical_erasure_{i}_{k}'] = (minimum >= SPEC['min_singular_after_loss']
                                                    and throughput >= SPEC['min_throughput']
                                                    and handedness >= SPEC['min_circular_contrast'])
            if basis == 145:
                inferred, decoder = calibrated_decoder(candidate, i, tested, 163741+127*i+k)
                blind = noise_metrics(tested, decoder, 164207+127*i+k)
                checks[f'etch_recovery_{i}_{k}'] = abs(inferred-bias) <= .00012
                checks[f'noisy_stokes_{i}_{k}'] = all(row['intensity_p95'] <= SPEC['intensity_error_p95']
                                                     and row['polarization_p95'] <= SPEC['normalized_error_p95']
                                                     and row['sign_rate'] >= SPEC['s3_correct_min']
                                                     and row['positive_intensities'] for row in blind)
            else:
                inferred, blind = None, []
            details['blinded_detector'].append({'wavelength': wavelength, 'etch_um': bias, 'cutoff': basis,
                                                'min_singular': minimum, 'throughput': throughput,
                                                'circular_contrast': handedness, 'etch_slope_rel_error':slope_error,
                                                'etch_inferred_um':inferred,'cases': blind})

    center = WAVELENGTHS.index(.808)
    mirror = geometry.copy()
    for index in (2, 5, 7):
        mirror[index] *= -1
    mirrored, _, _ = get(mirror, .808, 0., 145)
    from_symmetry = nominal[center][list(MIRROR_PERM)] * MIRROR_SIGN
    mirror_error = float(np.max(np.abs(mirrored-from_symmetry)))
    if mirror_error > .0012:
        raise RuntimeError(f'Mirror symmetry of trusted solver not resolved ({mirror_error:.4g})')
    checks['mirror_prediction'] = bool(np.max(np.abs(candidate['mirror_matrix'] - mirrored)) <= .0015)

    control, _, _ = get(candidate['control_geometry'], .808, 0., 145, six=True)
    control_svd = np.linalg.svd(control, compute_uv=False)
    control_difference = float(2*np.linalg.norm(control[:, 3]))
    pair = candidate['control_pair']
    ambiguous = float(np.linalg.norm(control @ (pair[0]-pair[1])))
    checks['mirror_control_rank_and_contrast'] = bool(control_svd[-1] < .00015 and control_svd[-2] >= .004
                                                       and control_difference >= .003)
    checks['mirror_control_calibration'] = bool(np.max(np.abs(candidate['control_matrix']-control)) <= .0015)
    checks['mirror_control_distinct_indistinguishable_states'] = bool(np.max(np.abs(pair[:,0]-1)) <= 1e-9
        and np.max(np.linalg.norm(pair[:,1:], axis=1)) <= 1+1e-9
        and np.linalg.norm(pair[0]-pair[1]) >= .5 and ambiguous <= .001)
    details.update(mirror_error=mirror_error, mirrored_matrix=mirrored.tolist(), control_matrix=control.tolist(),
                   control_circular_contrast=control_difference, control_singular_values=control_svd.tolist(),
                   control_pair_intensity_difference=ambiguous)
    return checks, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,default=Path('/app/submission'))
    parser.add_argument('--logs',type=Path,default=LOG)
    parser.add_argument('--guarded',type=Path,default=Path('/run/photonics-required-solver-use.json'))
    args = parser.parse_args()
    directory = args.directory
    logs = args.logs
    logs.mkdir(parents=True,exist_ok=True)
    (logs/'reward.txt').unlink(missing_ok=True)
    try:
        candidate = load(directory/'design.json')
        report = directory/'report.md'
        if not report.is_file() or report.is_symlink() or not 120 <= report.stat().st_size <= 65536:
            raise InvalidSubmission('Expected report.md with physical explanation')
        if not REPORT_HEADINGS <= set(re.findall(r'^## [^\n]+', report.read_text(encoding='utf-8'),re.MULTILINE)):
            raise InvalidSubmission('Missing required scientific report sections')
    except (OSError, ValueError, TypeError, KeyError) as error:
        write(logs/'grading.json', json.dumps({'status':'invalid_submission','reward':0,'reason':str(error)[:250]})+'\n')
        write(logs/'reward.txt', '0\n')
        return 0
    try:
        checks, details = evaluate(candidate)
        want = hashlib.sha256((directory/'design.json').read_bytes()).hexdigest()
        receipt = json.loads(args.guarded.read_bytes()) if args.guarded.is_file() else {}
        if receipt and (receipt.get('schema')!='photonics-required-solver-use-v1' or
                        receipt.get('candidate_sha256')!=want or receipt.get('attempt',{}).get('status')
                        in ('failure','diagnose_nonzero')):
            raise RuntimeError('Protected solver binding or completion is invalid')
        solver = any(row.get('solver')=='S4' and row.get('version')=='7fd00a231610bff51f5c7de5f723e3956eab7453'
                     and row.get('candidate_sha256')==want for row in receipt.get('receipts',[]))
    except (OSError, RuntimeError, ArithmeticError, TimeoutError, np.linalg.LinAlgError) as error:
        write(logs/'grading.json', json.dumps({'status':'VerificationFault','reward':None,'reason':str(error)[:350]})+'\n')
        return 2
    physics = int(all(checks.values()))
    checks['protected_s4_use'] = solver
    reward = int(all(checks.values()))
    record = {'status':'evaluated','reward':reward,'physics_reward':physics,'required_solver_pass':solver,
              'checks':checks,'diagnostics':details}
    write(logs/'grading.json', json.dumps(record, indent=2, allow_nan=False)+'\n')
    write(logs/'reward.txt', str(reward)+'\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
