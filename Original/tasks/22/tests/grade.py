"""Independent binary verifier for the stopped Dirac-vortex fibre submission."""

from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,'/app/public')

import numpy as np
from scipy.interpolate import RegularGridInterpolator

from bulk_vector import two_cut_study
from finite_vector import modes
from format import canonical
from study import parse_study, sha
from winding import measure, strongest



PROOF=Path('/run/photonics-required-solver-use.json')
FILES=('design.json','study.json','theory.json','report.md')
GATES=('constructive_dirac_model','primitive_valley_doublets','connected_mass_quartet','sampled_common_mass_gap',
       'physical_mass_winding','actual_open_localized_pole','low_loss_in_bound_window',
       'three_axial_same_modes','mesh_and_PML','unwound_is_negative',
       'Meep_measured_same_grid_bracket','open_spatial_corroboration','required_meep')


class SubmissionError(ValueError):
    """A stopped candidate violates a declared input or output requirement."""

    def __init__(self,message,status='invalid_design'):
        super().__init__(message)
        self.status=status


class VerificationFault(RuntimeError):
    """The trusted verifier could not complete; this is not a scientific zero."""


# These explicit geometry/frequency failures arise from the submitted design.
# Unexpected ValueError/KeyError/etc. in trusted numerical code remain faults.
CANDIDATE_SCIENCE_ERRORS=frozenset((
    'Use a rectangular six-copy commensurate cell with the three-copy half translation',
    'The parent did not tile the actual folded cell',
    'The smaller modulated cell is not a half translation of the rectangle',
    'Reported frequency does not identify either physical valley',
    'Cannot identify holes and connecting silica struts on one triangular basis',
    'Actual neighboring holes do not define separated silica struts',
    'The selected annular readout contains too few complete silica triangles',
))


def read(path,limit=1_000_000):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>limit:
        raise ValueError(f'Expected a bounded ordinary file: {path.name}')
    return json.loads(path.read_bytes())


def proof_rows(candidate):
    a=PROOF.lstat()
    if not stat.S_ISREG(a.st_mode) or a.st_uid!=0 or stat.S_IMODE(a.st_mode)!=0o600:
        raise RuntimeError('The isolated verifier lost its host proof')
    proof=read(PROOF)
    if proof.get('schema')!='photonics-required-solver-use-v1' or proof.get('candidate_sha256')!=candidate:
        raise RuntimeError('Native evidence does not identify this stopped candidate')
    receipts=proof.get('receipts')
    if not isinstance(receipts,list) or len(receipts)>64:
        raise RuntimeError('Malformed native receipt list')
    return receipts,proof.get('attempt',{}).get('status')


def check_winding(design):
    grid=design['parent'][0]
    core,outer=design['core_radius'],design['evaluation_radius']
    data={k:measure(design[k],grid,core,outer) for k in ('vortex','unwound')}
    v,c=(strongest(data[k]) for k in ('vortex','unwound'))
    if v is None or c is None:
        return False,data
    valid=(abs(v['winding'])==1 and c['winding']==0 and v['max_phase_step']<1.0 and c['max_phase_step']<1.0
           and v['harmonics'][str(v['winding'])]>.82 and c['harmonics']['0']>.82)
    return valid,data


def theory_matrix(data):
    keys=('kinetic_x','kinetic_y','mass_real','mass_imag')
    if (set(data)!=set(keys)|{'reported_winding','negative_winding'} or
            type(data['reported_winding']) is not int or abs(data['reported_winding'])!=1
            or data['negative_winding']!=0):
        return False
    generators=[]
    eye=np.eye(4)
    for name in keys:
        try:
            a=np.asarray(data[name],float)
        except (TypeError,ValueError,OverflowError):
            return False
        if a.shape!=(4,4,2) or not np.isfinite(a).all():
            return False
        h=a[...,0]+1j*a[...,1]
        trace=float(.25*np.trace(h.conj().T@h).real)
        if trace<1e-12:
            return False
        h=h/np.sqrt(trace)
        if np.linalg.norm(h-h.conj().T)>1e-7 or np.linalg.norm(h@h-eye)>1e-7:
            return False
        generators.append(h)
    return all(np.linalg.norm(a@b+b@a)<1e-7
               for i,a in enumerate(generators) for b in generators[i+1:])


def live_data(root,candidate,study_hash,receipts,attempt):
    path=root/'meep'
    if path.is_symlink():
        raise SubmissionError('Meep output must be in the ordinary submission directory')
    meta_path=path/'metadata.json'
    if attempt in ('failure','requested') and not any(
            p.get('origin') in ('codex_cli_mcp','oracle_control')
            and p.get('execution_mode')=='fresh_structure_solve' for p in receipts):
        raise VerificationFault('Registered Meep produced no usable evidence')
    try:
        meta=read(meta_path)
    except (ValueError,UnicodeError) as exc:
        raise SubmissionError(str(exc)) from exc
    if not isinstance(meta,dict):
        raise SubmissionError('The Meep metadata must be a JSON object')
    if meta.get('candidate_sha256')!=candidate or meta.get('study_sha256')!=study_hash:
        raise SubmissionError('The raw Meep output does not identify both stopped inputs')
    expected=meta.get('raw_members_sha256')
    if not isinstance(expected,dict) or set(expected)!={'vortex.npz','unwound.npz'}:
        raise SubmissionError('Both bounded physical-field archives are required')
    if not any(p.get('origin') in ('codex_cli_mcp','oracle_control') and p.get('execution_mode')=='fresh_structure_solve'
               and p.get('metadata_sha256')==sha(meta_path) and p.get('study_sha256')==study_hash
               and p.get('raw_members_sha256')==expected for p in receipts):
        if attempt in ('failure','requested'):
            raise RuntimeError('Registered Meep produced no usable evidence')
        return None
    for filename,digest in expected.items():
        file=path/filename
        if not file.is_file() or file.is_symlink() or file.stat().st_size>128_000_000 or sha(file)!=digest:
            raise SubmissionError('Stopped six-field arrays differ from the protected simulation')
    return meta


def select(bank,limits):
    lo,hi=limits
    selected=[r for r in bank['poles'] if r['array_index'] is not None and lo<r['frequency'][0]<hi]
    best=max(selected,key=lambda r:r['core_energy_fraction'],default=None)
    return best,selected


def overlap(anchor,array):
    grid=np.hypot(anchor['x'][:,None],anchor['y'][None,:])<8.5
    xq,yq=np.meshgrid(anchor['x'],anchor['y'],indexing='ij')
    xy=np.stack((xq,yq),axis=-1)
    b=RegularGridInterpolator((array['x'],array['y']),array['target'],bounds_error=False,fill_value=0.)(xy)[grid]
    a=anchor['target'][grid]
    weight=np.ones(a.shape)
    weight[:,:3]=anchor['epsilon'][grid,None]
    return float(abs(np.sum(weight*a.conj()*b))**2/max(np.sum(weight*abs(a)**2)*np.sum(weight*abs(b)**2),1e-120))


def numeric(root,design,study,meta):
    import ngsolve as ng
    ng.SetNumThreads(4)
    theory=two_cut_study(design,study['pwe_center'])
    science={k:theory[k] for k in GATES if k in theory}
    science['primitive_valley_doublets']=theory['parent_valley_doublets']
    physical,data=check_winding(design)
    science['physical_mass_winding']=physical
    limits=study['frequency_windows_fem']
    beta=design['axial_slices']
    radius,core=design['evaluation_radius'],design['core_radius']
    if not all(science.values()):
        # A scientifically invalid layout still receives an actual central
        # vector replay, with explicit evidence for the noncache control.
        record,_=modes(design['vortex'],beta[1],limits[1],radius,core)
        best,_=select(record,limits[1])
        return {**{k:science.get(k,False) for k in GATES},'required_meep':True}, {
            'path':'live_protected_rejected_structure',
            'bulk':theory,'winding':data,'central_fem':record,'sampled_core_pole':best,
            'actual_registered_finite_and_periodic_Meep':True}
    spectra=[]
    for i,(b,win) in enumerate(zip(beta,limits,strict=True)):
        record,arrays=modes(design['vortex'],b,win,radius,core)
        best,local=select(record,win)
        field=None if best is None else {**arrays,'target':arrays['field_bank'][best['array_index']]}
        spectra.append((record,best,field,local))
    center=spectra[1][1]
    fields=spectra[1][2]
    resolved=all(r['arpack_complete'] and p is not None for r,p,_,_ in spectra)
    science['actual_open_localized_pole']=resolved and center['core_energy_fraction']>.43 and center['outer_energy_fraction']<.045
    science['low_loss_in_bound_window']=resolved and center['time_domain_quality_factor']>6000
    science['three_axial_same_modes']=resolved and all(p['core_energy_fraction']>.41 and p['outer_energy_fraction']<.055
        and p['time_domain_quality_factor']>6000 and overlap(fields,f)>.87
        and sum(q['core_energy_fraction']>.37 and q['time_domain_quality_factor']>2500 for q in local)==1
        for _,p,f,local in spectra)
    neg,_=modes(design['unwound'],beta[1],limits[1],radius,core)
    science['unwound_is_negative']=neg['arpack_complete'] and max((r.get('core_energy_fraction',0.) for r in neg['poles']),default=0.)<.22
    refinement=[]
    for args in ((.165,1.30,1.10),(.195,1.55,1.40)):
        r,a=modes(design['vortex'],beta[1],limits[1],radius,core,*args)
        p,_=select(r,limits[1]); match=0.
        if p is not None and fields is not None:
            match=overlap(fields,{**a,'target':a['field_bank'][p['array_index']]})
        refinement.append({'mesh_and_boundary':args,'field_overlap_sq':match,'pole':p})
    science['mesh_and_PML']=all(x['field_overlap_sq']>.93 and x['pole']['time_domain_quality_factor']>6000
                                and abs(x['pole']['frequency'][0]-center['frequency'][0])<.001
                                for x in refinement)
    row=meta['finite']['vortex']
    branches=[]
    for values in row['probe_spectrum'].values():
        n=[r for r in values if r[1]<0 and r[2]<2e-4]
        if n:
            branches.append(max(n,key=lambda r:abs(complex(*r[3:])))[0])
    measured=meta['periodic'][1]['bracket']
    science['Meep_measured_same_grid_bracket']=bool(measured and len(branches)>=2 and np.ptp(branches)<.0004
        and measured[0]+.0002<np.mean(branches)<measured[1]-.0002 and all(p['bracket'] for p in meta['periodic']))
    review={}
    for kind in ('vortex','unwound'):
        with np.load(root/'meep'/(kind+'.npz'),allow_pickle=False) as d:
            final=d['fields'][-1]
            review[kind]=0. if fields is None else overlap(fields,{'x':d['x'],'y':d['y'],'target':final})
    v=row['recorded_windows'][-1]['core_energy']
    n=meta['finite']['unwound']['recorded_windows'][-1]['core_energy']
    science['open_spatial_corroboration']=review['vortex']>.80 and review['unwound']<.24 and v/max(n,1e-180)>1.6
    science['required_meep']=True
    detail={'path':'independent_protected_geometry_replay','bulk':theory,'winding':data,
            'fem_spectra':[r for r,_,_,_ in spectra],'unwound_fem':neg,'mesh_and_PML':refinement,
            'independent_overlap_to_registered_finite_meep':review,'meep_peak_candidates':branches}
    # The conceptual Dirac check is assigned by evaluate() after numeric() returns.
    return {k:bool(science[k]) for k in GATES if k!='constructive_dirac_model'},detail


def fault_result(protocol,error):
    return {'status':'VerificationFault','submission_protocol':protocol,'reward':None,'physics_reward':None,
            'required_solver_pass':False,'checks':{},'reason':f'{type(error).__name__}: {error}'[:360]}


def candidate_inputs(root):
    """Parse candidate-owned files before entering trusted evidence/numerics."""
    for name in FILES:
        path=root/name
        try:
            info=path.lstat()
        except FileNotFoundError as exc:
            raise SubmissionError(f'Missing required file: {name}','submission_incomplete') from exc
        if not stat.S_ISREG(info.st_mode):
            raise SubmissionError(f'Expected a regular required file: {name}','submission_incomplete')
    # The public parsers raise ValueError for schema/range violations. Unexpected
    # KeyError/TypeError in those implementations are not assumed to be student errors.
    try:
        candidate=sha(root/'design.json')
        design=canonical(root/'design.json')
        study=parse_study(root/'study.json',len(design['uniform_samples']))
        conceptual=read(root/'theory.json')
        if not isinstance(conceptual,dict) or not 0<(root/'report.md').stat().st_size<=2_000_000:
            raise ValueError('Include the theory record and scientific report')
    except (ValueError,UnicodeError) as exc:
        raise SubmissionError(str(exc)) from exc
    return candidate,design,study,conceptual


def evaluate(root):
    protocol=False
    details={}
    try:
        candidate,design,study,conceptual=candidate_inputs(root)
        protocol=True
        receipts,attempt=proof_rows(candidate)
        if any(not isinstance(row,dict) for row in receipts):
            raise VerificationFault('Malformed native receipt record')
        study_hash=sha(root/'study.json')
        meta=live_data(root,candidate,study_hash,receipts,attempt)
        if meta is None:
            return {'status':'solver_missing','submission_protocol':True,'reward':0,
                    'physics_reward':None,'required_solver_pass':False,'checks':{'required_meep':False}}
        try:
            checks,details=numeric(root,design,study,meta)
        except ValueError as exc:
            if str(exc) in CANDIDATE_SCIENCE_ERRORS:
                raise SubmissionError(str(exc)) from exc
            raise
        checks={k:bool(v) for k,v in checks.items()}
        checks['constructive_dirac_model']=theory_matrix(conceptual)
        return {'status':'graded','submission_protocol':True,'reward':int(all(checks.values())),
                'physics_reward':int(all(v for k,v in checks.items() if k!='required_meep')),
                'required_solver_pass':checks['required_meep'],'checks':checks,'details':details}
    except SubmissionError as e:
        return {'status':e.status,'submission_protocol':protocol,'reward':0,'physics_reward':None,
                'required_solver_pass':False,'checks':{},'reason':str(e)[:360]}
    except Exception as e:
        return fault_result(protocol,e)


def clear_publication(out):
    """Discard only this verifier's prior score/diagnostic publication files."""
    for name in ('reward.txt','reward.txt.tmp','diagnostics.json','diagnostics.json.tmp'):
        (out/name).unlink(missing_ok=True)


def atomic_diagnostics(out,result):
    data=json.dumps(result,indent=2,allow_nan=False)+'\n'
    temporary=out/'diagnostics.json.tmp'
    temporary.write_text(data,encoding='utf-8')
    os.replace(temporary,out/'diagnostics.json')


def publish_result(out,result):
    # Never let a previous score survive an incomplete current publication.
    (out/'reward.txt').unlink(missing_ok=True)
    (out/'reward.txt.tmp').unlink(missing_ok=True)
    atomic_diagnostics(out,result)
    reward=result['reward']
    if reward is None:
        return 2
    if type(reward) not in (int,float) or reward not in (0,1):
        raise VerificationFault('Trusted verifier returned a nonbinary reward')
    temporary=out/'reward.txt.tmp'
    temporary.write_text(f'{reward}\n',encoding='utf-8')
    os.replace(temporary,out/'reward.txt')
    return 0


def main(out=Path('/logs/verifier'),root=Path('/app/submission')):
    try:
        out.mkdir(parents=True,exist_ok=True)
        clear_publication(out)
        return publish_result(out,evaluate(root))
    except Exception as exc:
        # A cleanup/publication fault may not leave a normal current score.
        result=fault_result(False,exc)
        try:
            (out/'reward.txt').unlink(missing_ok=True)
            (out/'reward.txt.tmp').unlink(missing_ok=True)
            atomic_diagnostics(out,result)
        except Exception:
            # Even diagnostic publication may fail; the nonzero exit remains.
            print('VerificationFault: trusted diagnostic publication failed',file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
