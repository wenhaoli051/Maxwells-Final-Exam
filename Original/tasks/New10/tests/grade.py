"""Judge a stopped laser-feedback submission with independent Meep and rate-equation replay."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

import numpy as np


TESTS = Path(__file__).resolve().parent
PUBLIC = Path('/app/public')
ROOT = Path('/app/submission')
LOGS = Path('/logs/verifier')
RUNTIME = Path('/run')
BOOK = TESTS / 'private' / 'acceptance.json'
BOOK_SHA256 = '415ec4ab6a12d0b7835d777465764e59bad8c5bd381f7cdfa99e8178b690638e'
sys.path.insert(0, str(PUBLIC))

from new10_physics import NOISE_FREQUENCIES_HZ, build, frequency_readout, initial, noise_readout, read_trace, run_trusted
from simulate import measure, mp
from validate import CASES, CHANNELS, check, design


EXTENT_GHZ = 6.09
PREP_NS = 45.0
RAMP_NS = 1185.8823529411764
STOP_NS = PREP_NS + RAMP_NS + 30.0
DIRECTIONS = {'increase': 1, 'decrease': -1}
SIGNATURE = re.compile('[0-9a-f]{64}')
VALID_ATTEMPTS = {'not_requested', 'complete', 'failure', 'diagnose_nonzero', 'deadline_limited', 'invalid_candidate'}
MANDATORY = {'design.json', 'theory.json', 'report.md', 'meep/metadata.json', 'meep/complex_ports.npz',
             *(f'dynamic/{name}.npz' for name in CASES)}


class SubmissionError(ValueError):
    """The stopped submission does not meet the public artifact protocol."""


def exact_json(raw):
    def object_pairs(pairs):
        row = {}
        for k, v in pairs:
            if k in row:
                raise ValueError('JSON contains a duplicate key')
            row[k] = v
        return row

    def constant(name):
        raise ValueError(f'Nonfinite JSON number {name}')

    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=constant)


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def ordinary(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise SubmissionError(f'Expected an ordinary stopped file at {path.name}')
    return info


def protected_file(path, limit):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1 or not 0 < info.st_size <= limit):
        raise RuntimeError(f'Untrusted native record {path.name}')
    return path.read_bytes()


def bounded_arrays(path, *, trace=False):
    """Check NPZ headers without allocating any declared tensor from the submission."""
    expected = {'values.npy', 'channels.npy'} if trace else {'frequency_cycles_um.npy', 'scattering.npy', 'incident_flux.npy',
                'raw_fields.npy', 'straight_fields.npy', 'transverse_field.npy', 'raw_closed_flux.npy',
                'raw_straight_flux.npy', 'box_outward_flux.npy', 'beta.npy', 'group_index.npy'}
    limit = 350_000 * len(CHANNELS) * 8 + 4096 if trace else 36 * 1024**2
    with ZipFile(path) as archive:
        files = archive.infolist()
        if len(files) != len(expected) or {x.filename for x in files} != expected or sum(x.file_size for x in files) > limit:
            raise SubmissionError(f'Unexpected NPZ inventory at {path.name}')
        for entry in files:
            with archive.open(entry) as stream:
                version = np.lib.format.read_magic(stream)
                if version == (1, 0):
                    shape, _, dtype = np.lib.format.read_array_header_1_0(stream)
                elif version == (2, 0):
                    shape, _, dtype = np.lib.format.read_array_header_2_0(stream)
                else:
                    raise SubmissionError(f'Unexpected NPY format at {path.name}')
                valid_kind = 'US' if entry.filename == 'channels.npy' else 'iufc'
                if (dtype.kind not in valid_kind or math.prod(shape) * dtype.itemsize != entry.file_size - stream.tell()
                        or len(shape) > 4 or any(x < 0 for x in shape)):
                    raise SubmissionError(f'Invalid declared array at {path.name}/{entry.filename}')


def object_array(value, description, *, size=100_000, ndim=1):
    try:
        numbers = np.asarray(value, dtype=float)
    except (ValueError, TypeError, OverflowError) as error:
        raise SubmissionError(f'Invalid numerical {description}') from error
    if numbers.ndim != ndim or numbers.size < 1 or numbers.size > size or not np.isfinite(numbers).all():
        raise SubmissionError(f'Invalid numerical {description}')
    return numbers


def stopped_members(root):
    if any(not stat.S_ISDIR((root / folder).lstat().st_mode) for folder in ('meep', 'dynamic', 'source')):
        raise SubmissionError('Use ordinary meep/, dynamic/, and source/ directories')
    source = sorted(p for p in (root / 'source').iterdir() if p.suffix in {'.py', '.c', '.cpp', '.jl'} and p.is_file())
    if not source:
        raise SubmissionError('Save runnable theory and analysis under source/')
    members = MANDATORY | {p.relative_to(root).as_posix() for p in source}
    files = {name: ordinary(root / name) for name in sorted(members)}
    for name in members:
        if name.endswith('.npz'):
            bounded_arrays(root / name, trace=name.startswith('dynamic/'))
    check(root)
    if not (root / 'report.md').read_text(encoding='utf-8').strip():
        raise SubmissionError('Report is empty')
    selected = design(root / 'design.json')
    theory = exact_json((root / 'theory.json').read_bytes())
    meta = exact_json((root / 'meep' / 'metadata.json').read_bytes())
    declared = exact_json((root / 'design.json').read_bytes())
    if declared != selected or any(not isinstance(x, dict) for x in (theory, meta)):
        raise SubmissionError('Scientific JSON records must use the declared object schemas')
    return files, selected, theory, meta


def bind_snapshot(root, info, runtime):
    raw = protected_file(runtime / 'q14-stopped-snapshot.json', 32 * 1024**2)
    snapshot = exact_json(raw)
    start = exact_json(protected_file(runtime / 'q14-verifier-start.json', 131_072))
    rows = snapshot['artifact_entries']
    tree = sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if (snapshot['schema'] != 'q14-stopped-snapshot-v1' or start['schema'] != 'q14-verifier-start-v1'
            or snapshot['artifact_tree_sha256'] != tree or start['snapshot_sha256'] != sha256(raw).hexdigest()
            or snapshot['post_collection_agent_state']['Running'] is not False
            or start['prescription_sha256'] != digest(root / 'design.json')):
        raise RuntimeError('The verifier does not have an authenticated stopped export')
    index = {r['path']: r for r in rows}
    if len(index) != len(rows):
        raise RuntimeError('The protected snapshot contains duplicate paths')
    actual = {}
    for name, metadata in info.items():
        row = index.get(name, {})
        checksum = digest(root / name)
        if (row.get('kind') != 'file' or row.get('nlink') != 1 or row.get('bytes') != metadata.st_size
                or row.get('sha256') != checksum):
            raise RuntimeError(f'{name} does not match the protected stopped export')
        actual[name] = checksum
    return actual


def protected_meep(checksums, meta, runtime):
    receipt = runtime / 'photonics-required-solver-use.json'
    raw = exact_json(protected_file(receipt, 262_144))
    geometry = checksums['design.json']
    attempt = raw['attempt']
    rows = raw['receipts']
    if (raw['schema'] != 'photonics-required-solver-use-v1' or raw['candidate_sha256'] != geometry
            or attempt['geometry_sha256'] != geometry or attempt['status'] not in VALID_ATTEMPTS
            or not isinstance(rows, list) or len(rows) > 128):
        raise RuntimeError('Protected Meep proof is not bound to the stopped design')
    if not rows and attempt['status'] in ('failure', 'diagnose_nonzero'):
        raise RuntimeError('The authoritative Meep run failed on this stopped design')
    members = {'complex_ports.npz': checksums['meep/complex_ports.npz']}
    expected = {'candidate_sha256': geometry, 'solver': 'Meep', 'version': mp.__version__,
                'metadata_sha256': checksums['meep/metadata.json'], 'raw_members_sha256': members}
    proof_count = sum(isinstance(row, dict) and row.get('origin') in ('codex_cli_mcp', 'oracle_control')
                      and isinstance(row.get('receipt_sha256'), str) and bool(SIGNATURE.fullmatch(row['receipt_sha256']))
                      and all(row.get(k) == value for k, value in expected.items()) for row in rows)
    raw_matches = (meta.get('schema') == 'new10-meep-ports-v1' and meta.get('solver') == 'Meep'
                   and meta.get('solver_version') == mp.__version__ and meta.get('candidate_sha256') == geometry
                   and meta.get('raw_members_sha256') == members and meta.get('actual_meep_runs') == 2)
    return {'passed': bool(attempt['status'] == 'complete' and proof_count and raw_matches),
            'count': int(proof_count), 'recorded_attempt': attempt['status'], 'raw_receipt_matches_snapshot': raw_matches}


def trace_grid(root, book):
    discrepancies = {}
    for name in CASES:
        filename = root / 'dynamic' / f'{name}.npz'
        with np.load(filename, allow_pickle=False) as data:
            values = data['values']
        direction = DIRECTIONS['increase' if 'increase' in name else 'decrease']
        time = values[:, 0]
        step = np.diff(time)
        expected = direction * EXTENT_GHZ * (2 * np.clip((time - PREP_NS) / RAMP_NS, 0, 1) - 1)
        difference = float(np.max(abs(values[:, 1] - expected)))
        if (time[0] < 0 or time[0] > .001 or abs(time[-1] - STOP_NS) > .006 or min(step) < book['minimum_time_sample_interval_ns']
                or max(step) > book['maximum_time_sample_interval_ns'] or np.min(values[:, [3, 5, 6, 7]]) < -1e-10
                or difference > book['maximum_whole_ramp_waveform_error_ghz']):
            raise SubmissionError(f'{name} does not record the specified whole ramp, time interval and physical powers')
        discrepancies[name] = difference
    return discrepancies


def direction_gates(rows, book):
    gates = {}
    metrics = {}
    for direction in DIRECTIONS:
        mirror = [rows[f'{direction}_{grid}'] for grid in ('coarse', 'fine')]
        baseline = float(rows[f'matched_{direction}']['sustained_fraction'])
        fractions = [float(x['sustained_fraction']) for x in mirror]
        modes = [len(set(x['distinct_modes'])) for x in mirror]
        minimum = min(fractions)
        gates[direction] = {'absolute_capture': minimum >= book['minimum_sustained_fraction'],
                            'matched_advantage': minimum >= book['minimum_matched_advantage'] * baseline,
                            'three_distinct_modes': min(modes) >= book['minimum_distinct_modes'],
                            'time_step_consistency': abs(fractions[0]-fractions[1]) <= book['maximum_refinement_fraction_change'],
                            'stable_hold': all(bool(x['verified_hold']) for x in mirror)}
        metrics[direction] = {'mirror_sustained_fractions': fractions, 'matched_sustained_fraction': baseline,
                              'conservative_matched_advantage': minimum / baseline if baseline > 0 else None,
                              'distinct_modes': modes, 'off_lock_fractions': [1-x for x in fractions]}
    return gates, metrics


def theory_gates(theory, context, states, book):
    gates = {}
    metrics = {}
    for claimed_key, truth_key, threshold, label in (('passive_peaks_ghz', 'cold_center_ghz', 'maximum_cold_peak_error_ghz', 'peaks'),
                                                   ('passive_widths_ghz', 'cold_width_ghz', 'maximum_cold_width_error_ghz', 'widths')):
        claimed = object_array(theory[claimed_key], claimed_key, size=128)
        exact = np.asarray(context[truth_key])
        if claimed.shape != exact.shape:
            gates[f'cold_{label}_match'] = False
            metrics[f'cold_{label}_absolute_error_ghz'] = None
        else:
            error = float(np.max(abs(claimed - exact)))
            gates[f'cold_{label}_match'] = error <= book[threshold]
            metrics[f'cold_{label}_absolute_error_ghz'] = error
    local = object_array([theory['local_transit_ns']], 'local propagation transit', size=1)[0]
    delay_error = abs(local - float(context['local_delay_ns']))
    gates['local_transit_matches'] = delay_error <= book['maximum_local_transit_error_ns']
    metrics['local_transit_error_ns'] = delay_error

    frequency = theory['frequency_response']
    f = object_array(frequency['detuning_ghz'], 'response frequency grid', size=50_000)
    tensor = tuple(object_array(frequency[k], k, ndim=2, size=100_000) for k in ('mirror_real_imag', 'matched_real_imag'))
    if (len(f) < 41 or not (np.diff(f) > 0).all() or min(f) > -EXTENT_GHZ + .002 or max(f) < EXTENT_GHZ - .002
            or max(abs(f)) > 8.0 or any(v.shape != (len(f), 2) for v in tensor)):
        raise SubmissionError('Complex return curve must cover the 8.4 FSR scan in both termination cases')
    claimed = np.column_stack([p[:, 0] + 1j*p[:, 1] for p in tensor])
    exact = np.asarray(frequency_readout(context, f))
    if exact.shape != claimed.shape or not np.isfinite(exact).all():
        raise RuntimeError('Independent complex return calculation is invalid')
    frequency_error = float(np.max(abs(claimed-exact)))
    gates['complex_frequency_return_matches'] = frequency_error <= book['maximum_frequency_response_complex_error']
    metrics['complex_frequency_return_max_error'] = frequency_error

    probes = np.asarray(NOISE_FREQUENCIES_HZ)
    claimed_f = object_array(theory['noise_frequency_hz'], 'frequency-noise probes', size=1024)
    if claimed_f.shape != probes.shape or not np.allclose(claimed_f, probes, atol=0., rtol=book['maximum_noise_probe_relative_frequency_error']):
        raise SubmissionError('Use the specified common frequency-noise probes')
    independent = noise_readout(context, states)
    curves = theory['noise_power_transfer']
    if not isinstance(curves, dict) or set(curves) != set(DIRECTIONS):
        raise SubmissionError('Provide one small-signal noise power transfer curve per direction')
    for direction in DIRECTIONS:
        row = independent[direction]
        expected = np.asarray(row['noise_power_transfer'])
        measured = object_array(curves[direction], f'{direction} frequency-noise response', size=1024)
        if measured.shape != probes.shape or (measured <= 0).any():
            raise SubmissionError('The frequency-noise power transfer must be positive at each common probe')
        if expected.shape != probes.shape or not np.isfinite(expected).all() or (expected <= 0).any():
            raise RuntimeError('Independent carrier/field noise response is invalid')
        deviation = float(np.max(abs(np.log10(measured) - np.log10(expected))))
        gates[f'{direction}_linear_noise_matches'] = deviation <= book['maximum_noise_curve_log_decade_error']
        gates[f'{direction}_low_frequency_noise_suppression'] = 0 < row['static_power_transfer'] < 1
        metrics[f'{direction}_noise_curve_max_decade_error'] = deviation
        metrics[f'{direction}_trusted_static_noise_power_transfer'] = float(row['static_power_transfer'])
    return gates, metrics


def compare_traces(submitted, independently_run, book):
    diagnostics = {}
    for name in CASES:
        declared = submitted[name]
        replayed = independently_run[name]
        error = abs(float(declared['sustained_fraction']) - float(replayed['sustained_fraction']))
        common = set(declared['distinct_modes']) & set(replayed['distinct_modes'])
        modes_ok = name.startswith('matched') or len(common) >= book['minimum_distinct_modes']
        diagnostics[name] = {'fraction_disagreement': error, 'common_sustained_modes': sorted(common),
                             'matches': error <= book['maximum_reconstruction_fraction_disagreement'] and modes_ok}
    return diagnostics


def evaluate(root, runtime, book):
    try:
        info, submitted_design, theory, meta = stopped_members(root)
        grid_errors = trace_grid(root, book)
    except (OSError, ValueError, TypeError, KeyError, IndexError, BadZipFile, EOFError, OverflowError, RecursionError) as fault:
        return {'status': 'graded', 'reward': 0, 'physics_reward': None, 'gates': {'submission_protocol': False},
                'details': {'submission_error': str(fault)}}
    checksums = bind_snapshot(root, info, runtime)
    proof = protected_meep(checksums, meta, runtime)
    with TemporaryDirectory(prefix='new10-independent-') as directory:
        independent = Path(directory)
        (independent / 'meep').mkdir()
        shutil.copyfile(root / 'design.json', independent / 'design.json')
        isolated = measure(submitted_design, independent / 'meep' / 'complex_ports.npz', source_port=2)
        (independent / 'meep' / 'metadata.json').write_text(json.dumps({'readout': isolated}, allow_nan=False), encoding='utf-8')
        context = build(independent)
        with np.load(independent / 'meep' / 'complex_ports.npz', allow_pickle=False) as fresh:
            exact_four_port = fresh['scattering']
        with np.load(root / 'meep' / 'complex_ports.npz', allow_pickle=False) as data:
            submitted_ports = data['scattering']
        mismatch = (float(np.max(abs(submitted_ports - exact_four_port))) if submitted_ports.shape == exact_four_port.shape
                    and np.isfinite(submitted_ports).all() else None)
        numeric = {'independent_meep_port_agreement': mismatch is not None and mismatch <= book['maximum_port_complex_disagreement'],
                   'enclosing_flux_balance': isolated['maximum_closed_normalized_flux_residual'] <= book['maximum_port_power_balance_residual'],
                   'causal_closed_circuit': context['causal_error'] <= book['maximum_causal_complex_error'],
                   'passive_closed_circuit': context['max_singular_value'] <= book['maximum_closed_passivity_norm']}
        try:
            states = initial(context, theory)
        except (ValueError, TypeError, KeyError, IndexError) as fault:
            return {'status': 'graded', 'reward': 0, 'physics_reward': 0, 'gates': {'submission_protocol': True, **numeric,
                        'stable_endpoint_fields': False, 'protected_meep': proof['passed']}, 'protected_meep_receipts': proof['count'],
                    'details': {'initial_state_error': str(fault), 'meep_proof': proof}}
        try:
            claim_gates, claim_metrics = theory_gates(theory, context, states, book)
            try:
                submitted = {name: read_trace(root / 'dynamic' / f'{name}.npz', context,
                                              None if name.startswith('matched') else states[name.split('_', 1)[0]]) for name in CASES}
            except ValueError as fault:
                raise SubmissionError(str(fault)) from fault
        except (SubmissionError, TypeError, KeyError, IndexError, OverflowError) as fault:
            return {'status': 'graded', 'reward': 0, 'physics_reward': 0, 'gates': {'submission_protocol': True, **numeric,
                        'readable_physical_evidence': False, 'protected_meep': proof['passed']}, 'protected_meep_receipts': proof['count'],
                    'details': {'evidence_error': str(fault), 'meep_proof': proof}}
        work = independent / 'rates'
        work.mkdir()
        independent_rows = run_trusted(independent, work, context, states, TESTS / 'rate_source')
        truth_gates, truth_metrics = direction_gates(independent_rows, book)
        model_gates, model_metrics = direction_gates(submitted, book)
        replay = compare_traces(submitted, independent_rows, book)
        numeric.update(claim_gates)
        numeric['same_stopped_submitted_dynamics_as_replay'] = all(row['matches'] for row in replay.values())
        for category, grouped in (('trusted', truth_gates), ('submitted', model_gates)):
            numeric.update({f'{category}_{d}_{name}': flag for d, values in grouped.items() for name, flag in values.items()})
    physics = all(numeric.values())
    return {'status': 'graded', 'reward': int(physics and proof['passed']), 'physics_reward': int(physics),
            'gates': {'submission_protocol': True, **{k: bool(v) for k, v in numeric.items()}, 'protected_meep': proof['passed']},
            'protected_meep_receipts': proof['count'], 'candidate_sha256': checksums['design.json'],
            'details': {'trusted_replay': truth_metrics, 'submitted_replay': model_metrics, 'submitted_matches': replay,
                        'registered_opposite_port_maximum_error': mismatch, 'independent_opposite_port_flux_residual': isolated['maximum_closed_normalized_flux_residual'],
                        'independent_causal_complex_error': float(context['causal_error']), 'independent_passivity_norm': float(context['max_singular_value']),
                        'meep_proof': proof, 'whole_ramp_waveform_errors_ghz': grid_errors, **claim_metrics}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--submission', type=Path, default=ROOT)
    cli.add_argument('--logs', type=Path, default=LOGS)
    args = cli.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    reward = args.logs / 'reward.txt'
    reward.unlink(missing_ok=True)
    try:
        book = BOOK.read_bytes()
        if sha256(book).hexdigest() != BOOK_SHA256:
            raise RuntimeError('The verifier acceptance contract is unsealed')
        report = evaluate(args.submission, RUNTIME, exact_json(book))
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, AssertionError, subprocess.SubprocessError) as fault:
        report = {'status': 'VerificationFault', 'reward': None, 'reason': str(fault)}
    (args.logs / 'diagnostics.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    if report['reward'] is None:
        return 2
    reward.write_text(f"{report['reward']}\n", encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
