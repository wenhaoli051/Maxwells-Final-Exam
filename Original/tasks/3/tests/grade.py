"""Independent Maxwell and polarization-current verification for the Q11 rewrite."""

import argparse
import errno
import hashlib
import json
from pathlib import Path
import re
import sys

import meep as mp
import numpy as np


TESTS = Path(__file__).resolve().parent
PUBLIC = Path('/app/public')
sys.path[:0] = [str(TESTS), str(PUBLIC)]

from current_reference import compute
from legacy_ports import evaluate as far_evaluate
from legacy_ports import performance, quality
from registered_observe import measure_registered
from validate_submission import validate


HEADINGS = {'## Current and passivity', '## Propagating and evanescent orders', '## Full-wave validation'}


def valid_report(path):
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size < 16_000:
        return False
    try:
        data = path.read_text(encoding='utf-8')
    except UnicodeError:
        return False
    return HEADINGS <= set(re.findall(r'^## [^\n]+',data,re.MULTILINE))


def array(pairs):
    values = np.asarray(pairs,dtype=float)
    return values[...,0]+1j*values[...,1]


def evaluate(spec, candidate, path, *, guarded_path, report):
    reference = compute(spec, candidate['ridges'], 1., 7., 74)
    trusted = {}
    if guarded_path.is_file():
        binding = json.loads(guarded_path.read_bytes())
        if binding.get('schema') != 'photonics-required-solver-use-v1' or binding.get(
            'candidate_sha256') != hashlib.sha256(path.read_bytes()).hexdigest():
            raise RuntimeError('Protected measurement binding is inconsistent')
        attempts = binding.get('attempt',{})
        if attempts.get('status') in ('failure','diagnose_nonzero'):
            raise RuntimeError('Protected measurement failed before independent verification')
        trusted = binding
    r0, decomposition, currents, near = (array(reference[name]) for name in (
        'background','current_radiation','mean_currents','near_field'))
    audit = candidate['current_audit']
    proposed_r = array(audit['background']) + np.sum(array(audit['current_radiation']),axis=0)
    theory = {
        'independent_background': np.max(abs(array(audit['background'])-r0)) <= 5e-3,
        'independent_separated_currents': np.max(abs(array(audit['mean_currents'])-currents)) <= .035,
        'independent_complex_radiation': np.max(abs(array(audit['current_radiation'])-decomposition)) <= .065,
        'propagating_complex_closure': np.max(abs(proposed_r[2:5]-array(reference['complex_far']))) <= .075,
        'near_scattered_spectrum': np.max(abs(array(audit['near_field'])-near)) <= .085,
        'reactive_work': np.max(np.abs(np.asarray(audit['ridge_real_work'],dtype=float))) <= .002,
        'evanescent_ablation': abs(audit['prop_only_error']-reference['prop_only_error']) <= .09,
    }
    far_ok, far = far_evaluate(spec,candidate)
    rows = []
    for resolution in (125,160):
        row = measure_registered(spec,candidate,resolution)
        checks = {**quality(row), **performance(spec,row,True), 'near_transfer': row['max_all_order_transfer']<=.035}
        rows.append(dict(row,gates=checks))
    low, high = rows
    near_meep = array(high['near_scattered'])
    exact_far = array(high['r'])
    near_difference = float(np.max(abs(near_meep-near)))
    far_difference = float(np.max(abs(exact_far-array(reference['complex_far']))))
    high_mesh_delta_far = float(np.max(abs(exact_far-array(low['r']))))
    high_mesh_delta_near = float(np.max(abs(near_meep-array(low['near_scattered']))))
    solver = trusted.get('receipts',[])
    protected = any(row.get('solver')=='Meep' and row.get('version')=='1.25.0' and
                    row.get('candidate_sha256')==trusted.get('candidate_sha256')
                    for row in solver)
    gates = {**theory,'meep_far_target_and_robustness':far_ok,
             'high_resolution_nominal_and_flux':all(high['gates'].values()),
             'high_resolution_complex_convergence':max(high_mesh_delta_far,high_mesh_delta_near)<=.045,
             'near_theory_meep_agreement':near_difference <= .18,
             'far_theory_meep_agreement':far_difference <= .14,
             'report_contract':valid_report(report), 'protected_meep_use':protected}
    gates = {name:bool(value) for name,value in gates.items()}
    return {'status':'evaluated','reward':int(all(gates.values())), 'gates':gates,
            'physics_reward':int(all(value for name,value in gates.items() if name!='protected_meep_use')),
            'required_solver_pass':protected,
            'comparison':{'near_max_complex_difference':near_difference,'far_max_complex_difference':far_difference,
                          'grid_delta_far':high_mesh_delta_far,'grid_delta_near':high_mesh_delta_near,
                          'trusted_relative_evanescent_norm':reference['prop_only_error']},
            'meep_high_nominal':rows,'meep_far':far,
            'meep_near':[[float(v.real),float(v.imag)] for v in near_meep]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--spec',type=Path,default=PUBLIC/'spec.json')
    cli.add_argument('--directory',type=Path,default=Path('/app/submission'))
    cli.add_argument('--guarded',type=Path,default=Path('/run/photonics-required-solver-use.json'))
    cli.add_argument('--logs',type=Path,default=Path('/logs/verifier'))
    args = cli.parse_args()
    args.logs.mkdir(parents=True,exist_ok=True)
    path = args.directory/'design.json'
    reward = args.logs/'reward.txt'
    reward.unlink(missing_ok=True)
    mp.verbosity(0)
    spec = json.loads(args.spec.read_bytes())
    try:
        cap, _ = validate(path,spec)
    except (FileNotFoundError,PermissionError,IsADirectoryError,ValueError,OverflowError) as error:
        result = {'status':'invalid_submission','reward':0,'reason':str(error)}
    except OSError as error:
        if error.errno not in (errno.ELOOP,errno.EINVAL):
            raise
        result = {'status':'invalid_submission','reward':0,'reason':str(error)}
    else:
        try:
            result = evaluate(spec,cap,path,guarded_path=args.guarded,report=args.directory/'report.md')
        except (OSError,ValueError,KeyError,RuntimeError,np.linalg.LinAlgError) as error:
            result = {'status':'VerificationFault','reward':None,'reason':str(error)}
    (args.logs/'details.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    if result['reward'] is None:
        return 2
    reward.write_text(f"{result['reward']}\n",encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
