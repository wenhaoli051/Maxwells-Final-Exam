"""Evaluate the stopped design, cold Maxwell solve and carrier-dependent sideband result."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import numpy as np

TESTS = Path(__file__).resolve().parent
ROOT = Path('/app/submission')
RUNTIME = Path('/run')
LOGS = Path('/logs/verifier')
BOOK = TESTS/'private'/'acceptance.json'
BOOK_SHA256 = 'bb5ccb5d85796f89ab06b5fdaeaada29fc50a217105b7d6db7552f5c144bc44b'
sys.path.insert(0,str(TESTS))
sys.path.insert(0,'/app/public')

from validate import COLD, GRIDS, REQUIRED, check_full, cw_spec, load_arrays, parse_design, read_json
from bright_readout import score_inputs
from cold_readout import check as compare_cold
from threshold_readout import complete_threshold_readout
from outgoing_carrier_sidebands_r2 import TangentSideband
from outgoing_carrier_sidebands_r1 import solve_near
from nonlinear_outgoing_cw_r1 import C, WIDTH
from read_broad_competing_windows_r1 import union_rectangles
from adaptive_winding import denominators as guarded_denominators, winding, find_more


SHA = re.compile('[0-9a-f]{64}')
CONTROLS = ('mobile_carrier','frozen_carrier')
PUMP = 62.715068960901576


def trusted_file(path,limit):
    metadata = path.lstat()
    if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid!=0 or stat.S_IMODE(metadata.st_mode)!=0o600
            or metadata.st_nlink!=1 or not 0<metadata.st_size<=limit):
        raise RuntimeError(f'Invalid root-owned verifier record {path.name}')
    return path.read_bytes()


def digest(path):
    state = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(2**20),b''):
            state.update(block)
    return state.hexdigest()


def stopped_members(root,runtime):
    raw = trusted_file(runtime/'q14-stopped-snapshot.json',32*2**20)
    snapshot = json.loads(raw)
    config = json.loads(trusted_file(runtime/'q14-verifier-start.json',131072))
    rows = snapshot['artifact_entries']
    tree = sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if (snapshot['schema']!='q14-stopped-snapshot-v1' or config['schema']!='q14-verifier-start-v1'
            or snapshot['artifact_tree_sha256']!=tree or config['snapshot_sha256']!=sha256(raw).hexdigest()
            or snapshot['post_collection_agent_state']['Running'] is not False
            or config['prescription_sha256']!=digest(root/'design.json')):
        raise RuntimeError('The verifier did not receive an authentic stopped submission')
    inventory = {row['path']:row for row in rows}
    if len(inventory)!=len(rows):
        raise RuntimeError('Duplicate paths in the stopped inventory')
    source = [path.relative_to(root) for path in (root/'source').rglob('*') if path.is_file()]
    hashes = {}
    for name in [Path('design.json'),*REQUIRED,*source]:
        path = root/name
        info = path.lstat()
        row = inventory.get(name.as_posix(),{})
        checksum = digest(path)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or row.get('kind')!='file'
                or row.get('nlink')!=1 or row.get('bytes')!=info.st_size or row.get('sha256')!=checksum):
            raise RuntimeError(f'{name} differs from the protected stopped snapshot')
        hashes[name.as_posix()] = checksum
    return hashes


def solver_proof(hashes,metadata,runtime):
    raw = json.loads(trusted_file(runtime/'photonics-required-solver-use.json',262144))
    attempt = raw['attempt']
    health = {'complete','not_requested','failure','diagnose_nonzero','deadline_limited','invalid_candidate'}
    rows = raw['receipts']
    geometry = hashes['design.json']
    if (raw['schema']!='photonics-required-solver-use-v1' or raw['candidate_sha256']!=geometry
            or attempt.get('geometry_sha256')!=geometry or attempt.get('status') not in health
            or not isinstance(rows,list) or len(rows)>128):
        raise RuntimeError('The verified Meep history did not bind to this stopped geometry')
    if not rows and attempt['status'] in ('failure','diagnose_nonzero'):
        raise RuntimeError('The trusted Meep execution failed on the saved design')
    required = {'candidate_sha256':geometry,'solver':'Meep','version':'1.25.0','actual_meep_runs':3,
                'metadata_sha256':hashes['cold/metadata.json'],'raw_members_sha256':metadata['raw_members_sha256']}
    count = sum(isinstance(row,dict) and row.get('origin') in ('codex_cli_mcp','oracle_control')
                and bool(SHA.fullmatch(str(row.get('receipt_sha256',''))))
                and all(row.get(k)==v for k,v in required.items()) for row in rows)
    return {'passed':bool(attempt['status']=='complete' and count),'actual_receipts':int(count),'attempt':attempt['status']}


def assessment_cold(root,index,metadata,book):
    result = {}
    sections = {'uniform':np.full(100,3.5),'modulated':index}
    for name,profile in sections.items():
        raw = load_arrays(root/'cold'/f'{name}.npz',COLD)
        metrics = compare_cold(profile,raw)
        flags = {key:metrics[key]<=limit for key,limit in book['cold_gates_max'].items()}
        try:
            thresholds = complete_threshold_readout(profile,metadata['cases'][name]['observed_poles_by_probe'],PUMP)
            flags['threshold_competition'] = thresholds['at_least_three_both_rules']
        except ValueError as reason:
            thresholds = {'unresolved_cold_spectrum':str(reason)}
            flags['threshold_competition'] = False
        result[name] = {'metrics':metrics,'gates':flags,'thresholds':thresholds,'profile':profile}
    return result


def matching_poles(trusted,submitted,book):
    truth = [complex(*row['pole_real_imag']) for row in trusted]
    found = [complex(*row['pole_real_imag']) for row in submitted]
    # Physical conjugate copies describe the same oscillation pair.
    pos = [(abs(z.imag),z.real,row) for z,row in zip(found,submitted,strict=True) if z.imag>=0.]
    if not pos and found:
        pos = [(abs(z.imag),z.real,row) for z,row in zip(found,submitted,strict=True)]
    pairing = []
    for pole,expected in zip(truth,trusted,strict=True):
        hits = [(a,b,row) for a,b,row in pos if abs(a-pole.imag)<=book['pole_frequency_error']]
        if len(hits)!=1:
            return False
        _,growth,measured = hits[0]
        if (abs(growth-pole.real)>book['pole_growth_error'] or any(abs(measured[key]-expected[key])>bound
            for key,bound in book['pole_spatial_metrics_max_error'].items())):
            return False
        pairing.append(hits[0])
    return bool(len(pos)==len(truth) and len({id(row) for _,_,row in pairing})==len(truth))


def guarded_ranges(seeds):
    final = []
    for low,high in union_rectangles(seeds):
        lo,hi = low-.25,high+.25
        if final and lo<=final[-1][1]:
            final[-1][1] = hi
        else:
            final.append([lo,hi])
    return final


def certify_windows(medium,seeds,control,poles):
    mobile = control=='mobile_carrier'
    windows = []
    for low,high in guarded_ranges(seeds):
        bound = guarded_denominators(medium,low,high,radius=3.25)
        checks = []
        probes = []
        if bound['passed']:
            cached = {}
            def evaluate(s):
                if s not in cached:
                    cached[s] = medium.determinant(s,mobile)
                return cached[s]
            box = (-3.25,3.25,low,high)
            for rules in (((18,128),(36,256)),((40,512),(80,1024))):
                tested = [winding(evaluate,box,a,b) for a,b in rules]
                checks,probes = [x[0] for x in tested],tested[-1][1]
                if all(row['valid'] and row['count']==checks[-1]['count'] for row in checks):
                    break
        found = [x['pole_real_imag'] for x in poles if low<x['pole_real_imag'][1]<high and abs(x['pole_real_imag'][0])<3.25]
        resolved = (len(checks)==2 and all(row['valid'] for row in checks)
                    and checks[0]['count']==checks[1]['count']==len(found))
        windows.append({'offset_rad_per_ps':(low+high)/2.,'merged_guarded_range_rad_ps':[low,high],
                        'trusted_root_count':checks[-1]['count'] if resolved else None,
                        'contains_verified_poles':found,'bounds':bound,'contour':checks,
                        'near_boundary_probes':[[z.real,z.imag] for z in probes]})
    return windows


def each_state(cavity,grid,root,work,optical,declared,book):
    name = f'{cavity}_{grid}'
    claimed = load_arrays(root/'cw'/f'{name}.npz',cw_spec(GRIDS[grid]))
    if not np.isclose(float(claimed['pump_effective_a_cm2']),PUMP,rtol=0,atol=1.e-9):
        return name,{'gates':{'matched_effective_pump':False}}
    nominal = optical[cavity]['thresholds']['under_common_pump']['gauss_31']
    if len(nominal)<3:
        return name,{'gates':{'threshold_competition':False}}
    index = optical[cavity]['profile']
    splits = GRIDS[grid]//len(index)
    try:
        check = score_inputs(index,splits,claimed,PUMP)
    except ValueError as reason:
        return name,{'gates':{'bright_eigenstate_physically_resolved':False},'message':str(reason)}
    k = float(claimed['k_rad_per_um'])
    values = {key:float(check[key]) for key in book['bright_gates_max']}
    flags = {key:value<=book['bright_gates_max'][key] for key,value in values.items()}
    flags['bright_emission'] = check['emitted_power']>=book['minimum_cw_output_common_units']
    flags['first_onset_branch_frequency'] = abs(k-nominal[0]['k_rad_per_um']) <= book['maximum_first_branch_frequency_motion_rad_um']
    summary = {'gates':flags,'metrics':values,'emitted_power':float(check['emitted_power']),'k_rad_per_um':k}
    if not all(flags.values()):
        return name,summary
    # Feed only the independently reconstructed field and carriers to the stability solver.
    directory = work/name
    directory.mkdir(mode=0o700)
    state,profile = directory/'trusted_cw.npz',directory/'trusted_index.npz'
    np.savez_compressed(state,field=check['field'],relative_sheet_carrier=check['particle_over_dark'],k_rad_per_um=k,
                        pump_effective_a_cm2=PUMP,left_outgoing=claimed['left_outgoing'])
    np.savez_compressed(profile,profile=index)
    medium = TangentSideband(state,profile,splits)
    controls = medium.static_checks()
    flags['phase_and_discrete_tangent_checks'] = controls['passed']
    summary['self_checks'] = controls
    if not controls['passed']:
        return name,summary
    seeds = sorted({float(abs(row['k_rad_per_um']-k)*C) for row in nominal
                    if abs(row['k_rad_per_um']-k)*C>2.})
    for control in CONTROLS:
        poles = solve_near(medium,seeds,control=='mobile_carrier',directory,name)
        rectangles = guarded_ranges(seeds)
        output = [row for row in poles['pole_fields'] if any(low<row['pole_real_imag'][1]<high
                  and abs(row['pole_real_imag'][0])<3.25 for low,high in rectangles)]
        windows = certify_windows(medium,seeds,control,output)
        # A positive contour count supplies a generic guard against a missed root basin.
        for window in windows:
            samples = window['contour']
            known = list(window['contains_verified_poles'])
            if len(samples)!=2 or not all(row['valid'] for row in samples) or samples[0]['count']!=samples[1]['count']:
                continue
            shortage = samples[1]['count']-len(known)
            low,high = window['merged_guarded_range_rad_ps']
            for _ in range(max(0,min(4,shortage))):
                mobile = control=='mobile_carrier'
                proposed,_ = find_more(medium,lambda z:medium.determinant(z,mobile),mobile,(-3.25,3.25,low,high),
                                       [{'pole_real_imag':p} for p in known],
                                       [complex(*z) for z in window['near_boundary_probes']],1)
                extra = proposed[0] if proposed else None
                if extra is None:
                    break
                fields,metrics = medium.propagate(extra,control=='mobile_carrier',inspect=True)
                issued = directory/f'{control}_extra_{len(output)}.npz'
                np.savez_compressed(issued,z_um=(np.arange(len(fields))+.5)*medium.dx,sideband_fields=fields,pole_ps=extra)
                added = [extra.real,extra.imag]
                known.append(added)
                output.append({'pole_real_imag':added,'file':issued.name,'sha256':digest(issued),**metrics})
        output.sort(key=lambda row:row['pole_real_imag'][1])
        if any(row['trusted_root_count'] is None for row in windows):
            windows = certify_windows(medium,seeds,control,output)
        claims = declared[name][control]
        summary[control] = {'poles':output,'nominated':seeds,'certified_windows':windows}
        flags[control+'_all_nominated_resolved'] = bool(seeds and output and all(
            row['trusted_root_count'] is not None for row in windows))
        flags[control+'_matches_saved'] = matching_poles(output,claims['poles'],book)
        zeros = [row['offset_rad_per_ps'] for row in windows if row['trusted_root_count']==0]
        reported_zero = claims.get('certified_empty_offsets_rad_per_ps',[])
        tolerance = book['pole_frequency_error']
        flags[control+'_empty_windows_reported'] = bool(len(zeros)==len(reported_zero) and all(
            sum(abs(seed-value)<=tolerance for value in reported_zero)==1 for seed in zeros))
    return name,summary


def relative(cases,book):
    pair = {}
    for grid in GRIDS:
        uniform,changed = [cases[f'{medium}_{grid}'] for medium in ('uniform','modulated')]
        maxima = [max(row['pole_real_imag'][0] for row in cavity['mobile_carrier']['poles'])
                  for cavity in (uniform,changed)]
        pair[grid] = {'uniform_max_growth':maxima[0],'modulated_max_growth':maxima[1],
                       'output_ratio':changed['emitted_power']/uniform['emitted_power']}
    high,low = pair['10nm'],pair['5nm']
    minimum_uniform = min(high['uniform_max_growth'],low['uniform_max_growth'])
    maximum_layered = max(high['modulated_max_growth'],low['modulated_max_growth'])
    spatial_uncertainty = max(abs(high[key]-low[key]) for key in ('uniform_max_growth','modulated_max_growth'))
    paired = True
    for name in ('uniform','modulated'):
        for control in CONTROLS:
            lo,hi = [[complex(*r['pole_real_imag']) for r in cases[f'{name}_{grid}'][control]['poles']]
                     for grid in ('10nm','5nm')]
            matches = [[r for r in lo if abs(r.imag-z.imag)<=book['pole_frequency_error']] for z in hi]
            if len(lo)!=len(hi) or any(len(r)!=1 for r in matches):
                paired = False
                continue
            paired = paired and all(np.sign(z.real)==np.sign(r[0].real)
                and min(abs(z.real),abs(r[0].real))>book['growth_resolution_floor']
                and abs(z.real-r[0].real)<book['pole_growth_error'] for z,r in zip(hi,matches,strict=True))
    return {'two_meshes_independent_pole_match':bool(paired),
            'uniform_competing_growth_resolved':minimum_uniform>=book['growth_resolution_floor'],
            'relative_competing_growth_reduced':minimum_uniform-maximum_layered >= book['relative_reduction_margin']*max(
                spatial_uncertainty,book['growth_resolution_floor']),
            'useful_same_pump_output_retained':min(row['output_ratio'] for row in pair.values())>=book['minimum_output_ratio']},pair


def submission(root):
    index = parse_design(root/'design.json')
    check_full(root,index)
    metadata = read_json(root/'cold'/'metadata.json',262144)
    cases = read_json(root/'sidebands.json',262144)
    if set(metadata['cases'])!={'uniform','modulated'}:
        raise ValueError('Keep both dark-device observations emitted by the solver')
    for specimen in metadata['cases'].values():
        poles = specimen['observed_poles_by_probe']
        if (not isinstance(poles,list) or len(poles)!=3 or any(not isinstance(p,list) or len(p)>135 for p in poles)
                or any(not isinstance(r,dict) or any(type(r[key]) not in (float,int) or not np.isfinite(r[key])
                      for key in ('frequency_cycles_um','decay_cycles_um','Q')) for p in poles for r in p)):
            raise ValueError('Keep the original three probe lists and finite Meep resonance records')
    return index,metadata,cases


def physical(root,index,metadata,cases,book):
    cold = assessment_cold(root,index,metadata,book)
    gates = {'submission_protocol':True}
    gates.update({f'cold_{name}_{key}':flag for name,value in cold.items() for key,flag in value['gates'].items()})
    details = {'cold':{name:{key:v for key,v in data.items() if key!='profile'} for name,data in cold.items()}}
    if all(gates.values()):
        with TemporaryDirectory(prefix='new11-judged-') as location,ThreadPoolExecutor(max_workers=4) as pool:
            states = dict(pool.map(lambda case:each_state(*case,root,Path(location),cold,cases,book),
                                   ((c,g) for c in cold for g in GRIDS)))
        gates.update({f'{name}_{key}':flag for name,value in states.items() for key,flag in value['gates'].items()})
        details['trusted_bright_and_sideband'] = states
        if all(gates.values()):
            relative_flags,comparison = relative(states,book)
            gates.update(relative_flags)
            details['relative_comparison'] = comparison
    return gates,details


def evaluate(root,runtime,book):
    try:
        index,metadata,cases = submission(root)
    except (OSError,ValueError,TypeError,BadZipFile,KeyError,EOFError) as reason:
        return {'status':'graded','reward':0,'physics_reward':None,'gates':{'submission_protocol':False},
                'details':{'submission_error':str(reason)}}
    hashes = stopped_members(root,runtime)
    proof = solver_proof(hashes,metadata,runtime)
    gates,details = physical(root,index,metadata,cases,book)
    details['provenance'] = proof
    physics = bool(all(gates.values()))
    return {'status':'graded','reward':int(physics and proof['passed']),'physics_reward':int(physics),
            'candidate_sha256':hashes['design.json'],'gates':{**gates,'protected_meep':proof['passed']},'details':details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission',type=Path,default=ROOT)
    parser.add_argument('--logs',type=Path,default=LOGS)
    args = parser.parse_args()
    args.logs.mkdir(parents=True,exist_ok=True)
    marker = args.logs/'reward.txt'
    marker.unlink(missing_ok=True)
    try:
        if BOOK_SHA256 is None or digest(BOOK)!=BOOK_SHA256:
            raise RuntimeError('New11 current scientific acceptance is still an unsealed draft')
        report = evaluate(args.submission,RUNTIME,json.loads(BOOK.read_bytes()))
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,FloatingPointError,ArithmeticError) as reason:
        report = {'status':'VerificationFault','reward':None,'physics_reward':None,'reason':str(reason)}
    (args.logs/'diagnostics.json').write_text(json.dumps(report,allow_nan=False,indent=2)+'\n',encoding='utf-8')
    if report['reward'] is None:
        return 2
    marker.write_text(f"{report['reward']}\n",encoding='utf-8')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
