"""Native private reconstruction. Participant source is never imported or executed here."""
import argparse,hashlib,json,os,signal,stat,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent

class ProtocolError(ValueError):
 pass


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def regular(p,maximum):
 s=p.lstat()
 if not stat.S_ISREG(s.st_mode)or s.st_nlink!=1 or s.st_size>maximum or p.is_symlink():raise ValueError('unsafe file '+p.name)
 return p.read_bytes()
def trusted_record(path):
 info=path.lstat()
 if info.st_uid!=0 or info.st_mode&0o022 or not stat.S_ISREG(info.st_mode):raise RuntimeError('untrusted attestation owner/mode')
 return json.loads(path.read_bytes())
def method_state(root,digest,proof,adjudication,start=Path('/run/q14-verifier-start.json'),snapshot=Path('/run/q14-stopped-snapshot.json')):
 if not proof.is_file():raise RuntimeError('MissingTrustedExecutionAttestation')
 record=trusted_record(proof);begin=trusted_record(start);stopped=trusted_record(snapshot)
 if begin.get('student_execution_final_sha256')!=sha(proof)or begin.get('snapshot_sha256')!=sha(snapshot)or record.get('stopped_snapshot_sha256')!=sha(snapshot):raise RuntimeError('ExecutionAttestationSHAChainMismatch')
 if stopped.get('inventory_complete')is not True or(stopped.get('state_after')or{}).get('Running')is not False or(stopped.get('post_collection_agent_state')or{}).get('Running')is not False:raise RuntimeError('CompleteStoppedSnapshotRequired')
 if record.get('trial_name')!=stopped.get('trial_name'):raise RuntimeError('WrongStoppedTrial')
 if record.get('schema')!='student-execution-attestation-v1':raise RuntimeError('UnexpectedTrustedAttestationSchema')
 if record.get('geometry_path')!='design.json' or record.get('geometry_sha256')!=digest:raise RuntimeError('FinalGeometryBindingMismatch')
 if record.get('status')!='recorded' or not record.get('selected_execution'):return False,{'status':record.get('status'),'receipt_sha256':sha(proof)}
 selected=record['selected_execution']
 if selected.get('same_final_geometry')is not True or selected.get('same_final_sources')is not True or selected.get('geometry_sha256')!=digest or selected.get('submission_protocol_status')!='pass' or selected.get('stopped_snapshot_sha256')!=sha(snapshot):raise RuntimeError('InvalidSelectedExecutionBinding')
 if adjudication.is_file():
  decision=trusted_record(adjudication)
  if decision.get('geometry_sha256')!=digest or decision.get('execution_final_sha256')!=sha(proof)or decision.get('source_files')!=selected.get('source_files')or decision.get('stage_receipt_sha256')!=selected.get('stage_receipt_sha256'):raise RuntimeError('method adjudication not bound to exact final execution')
  if decision.get('schema')!='new03-method-adjudication-v1'or decision.get('trial_name')!=record.get('trial_name')or decision.get('stopped_snapshot_sha256')!=sha(snapshot):raise RuntimeError('MethodDecisionWrongTrialOrSnapshot')
  value=decision.get('required_Meep_and_NGSolve_calculations');status=decision.get('status')
  if status=='review_pending':
   if value is not None:raise RuntimeError('PendingMethodDecisionMustNotAssignBoolean')
   return None,{'status':'independent_method_review_pending','decision_sha256':sha(adjudication),'receipt_sha256':sha(proof)}
  if status not in('pass','fail')or type(value)is not bool or value!=(status=='pass'):raise RuntimeError('invalid method adjudication status/boolean')
  return value,{'status':'independently_adjudicated','decision_sha256':sha(adjudication),'receipt_sha256':sha(proof)}
 return None,{'status':'recorded_method_review_pending','receipt_sha256':sha(proof),'note':'Execution alone does not establish actual Meep/NGSolve physical work.'}
def stage(command,work,label,deadline):
 remaining=deadline-time.monotonic()
 if remaining<=1:raise TimeoutError('private reconstruction budget exhausted')
 with(work/(label+'.stdout')).open('xb')as so,(work/(label+'.stderr')).open('xb')as se:
  p=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=so,stderr=se,env={**os.environ,'HOME':str(work),'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},start_new_session=True)
  try:rc=p.wait(timeout=remaining)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGKILL);p.wait();raise TimeoutError('private reconstruction timed out at '+label)
 if rc:raise RuntimeError('private stage '+label+' exit '+str(rc)+'; '+(work/(label+'.stderr')).read_text(errors='replace')[-1800:])
 return {'exit_code':rc,'stdout_sha256':sha(work/(label+'.stdout')),'stderr_sha256':sha(work/(label+'.stderr'))}
def validate_declared_contract(d):
 o=d['optical'];leads=o['leads'];ids=[r['id']for r in leads];lm={r['id']:r for r in leads};op=d['operating_point']
 if len(ids)!=len(set(ids)):raise ValueError('Duplicate lead ID')
 if {(r['channel'],r['boundary_side'])for r in leads}!={(c,s)for c in('bus','resonator')for s in('x_minus','x_plus')}:raise ValueError('Four physical uniform leads required')
 if {op['carrier_mode_id'],op['auxiliary_mode_id']}!={'A','B'}or{m['id']for m in d['modes']}!={'A','B'}:raise ValueError('Distinct neutral physical modes required')
 if any(m['beta_rad_per_um']is None or m['field_evidence_path']is None or m['field_sha256']is None for m in d['modes']):raise ValueError('Final mode identification incomplete')
 for r in o['regions']:
  if r['z_interval_um'][0]>=r['z_interval_um'][1]:raise ValueError('Unordered physical height interval')
 for l in leads:
  if l['uniform_x_interval_um'][0]>=l['uniform_x_interval_um'][1]:raise ValueError('Unordered uniform lead interval')
 cuts=[o['bus_incident_cut'],o['bus_transmitted_cut'],*o['resonator_output_cuts']]
 if len({r['id']for r in cuts})!=len(cuts)or len({tuple(r['center_um'])for r in o['resonator_output_cuts']})!=4:raise ValueError('Distinct cut IDs and four distinct output planes required')
 if any(c['lead_id']not in lm for c in cuts):raise ValueError('Unknown cut lead')
 if any(c['size_yz_um']!=[2.4,2.0]for c in cuts):raise ValueError('Required full optical aperture')
 if any(lm[c['lead_id']]['channel']!='bus'for c in(o['bus_incident_cut'],o['bus_transmitted_cut'])):raise ValueError('Bus observations must identify bus leads')
 rc=o['resonator_output_cuts']
 if len({r['lead_id']for r in rc})!=1 or lm[rc[0]['lead_id']]['channel']!='resonator':raise ValueError('Four resonator observations must share a physical output lead')
 if o['source']['incident_lead_id']not in lm or lm[o['source']['incident_lead_id']]['channel']!='bus':raise ValueError('Source must identify a physical bus lead')
 if d['acoustic']['reference_lead_id']not in lm or lm[d['acoustic']['reference_lead_id']]['channel']!='resonator':raise ValueError('Acoustic section must identify a resonator lead')

def finalize_existing(a):
 """Rebind a reviewed method decision to existing immutable independent physics, with zero solver calls."""
 original=a.logs/'diagnostics.json';raw=original.read_bytes();old=json.loads(raw);work=a.logs/'independent_science'
 if old.get('schema')!='new03-native-generic-verification-v1'or old.get('status')not in('method_review_pending','graded'):raise RuntimeError('NoCompletedIndependentPhysicsToFinalize')
 digest=sha(a.submission/'design.json')
 if old.get('design_sha256')!=digest or sha(work/'design.json')!=digest or old.get('independent_derived_sha256')!=sha(work/'derived/derived.json')or old.get('source_binding_sha256')!=sha(work/'SOURCE_BINDING.json'):raise RuntimeError('SavedIndependentPhysicsSHAChanged')
 binding=json.loads((work/'SOURCE_BINDING.json').read_bytes());actual_sources={str(f.relative_to(HERE)):sha(f)for f in sorted((HERE/'backend').glob('*'))if f.is_file()};actual_inputs={f.name:sha(f)for f in(HERE/'inputs').iterdir()if f.is_file()}
 if binding.get('design_sha256')!=digest or binding.get('private_sources')!=actual_sources or binding.get('public_inputs_sha256')!=actual_inputs:raise RuntimeError('IndependentVerifierSourceOrInputChanged')
 if old.get('execution_final_sha256')!=sha(a.proof)or old.get('stopped_snapshot_sha256')!=sha(Path('/run/q14-stopped-snapshot.json')):raise RuntimeError('OriginalExecutionOrSnapshotChanged')
 checks=old.get('checks',{})
 expected={'locally_resolved_optical_port_phasors','finite_cut_uncaptured_signed_flux','retained_late_window_stability','carrier_mode_near_critical','auxiliary_mode_underloaded','independent_elastic_work_balance_and_refinement','small_strain_regime_sampled_retained_domain','bare_resonance_and_signed_direction_checks','two_independent_knobs_resolve_model_phase','stable_directional_envelope','matched_input_directions_clear','reverse_input_directions_extinguished','shifted_output_channels_weak','conservative_photon_balance'}
 if set(checks)!=expected or any(type(v)is not bool for v in checks.values())or old.get('physics_reward')!=int(all(checks.values())):raise RuntimeError('SavedPhysicsAssessmentMalformed')
 method,record=method_state(a.submission,digest,a.proof,a.method_adjudication);reward=0 if old['physics_reward']==0 or method is False else 1 if method is True else None
 result={**old,'status':'graded'if reward is not None else'method_review_pending','reward':reward,'required_solver_pass':method,'method':record,'method_check':{'actual_self_program_Meep_and_NGSolve':method},'zero_PDE_finalization':{'original_diagnostics_sha256':hashlib.sha256(raw).hexdigest(),'independent_derived_sha256':old['independent_derived_sha256'],'source_binding_sha256':old['source_binding_sha256'],'new_solver_calls':0}}
 final=a.logs/'diagnostics_final.json'
 if final.exists():raise RuntimeError('FinalizationAlreadyExistsNoOverwrite')
 save(final,result)
 if reward in(0,1):(a.logs/'reward.txt').write_text(str(reward)+'\n')
 return 0 if reward in(0,1)else 2

def main():
 p=argparse.ArgumentParser();p.add_argument('--submission',type=Path,default=Path('/app/submission'));p.add_argument('--logs',type=Path,default=Path('/logs/verifier'));p.add_argument('--seconds',type=int,default=10800);p.add_argument('--finalize-existing',action='store_true');p.add_argument('--mpi',type=int,default=80);p.add_argument('--proof',type=Path,default=Path('/run/student-execution-final.json'));p.add_argument('--method-adjudication',type=Path,default=Path('/run/new03-method-adjudication.json'));a=p.parse_args();a.logs.mkdir(parents=True,exist_ok=True);out={'schema':'new03-native-generic-verification-v1','status':'in_progress','reward':None,'physics_reward':None,'student_code_executed_by_grader':False,'student_arrays_used_as_truth':False};deadline=time.monotonic()+a.seconds
 try:
  if a.finalize_existing:
   return finalize_existing(a)
  if not all((a.submission/f).is_file()for f in('design.json','observations.json','report.md')):
   out.update(status='submission_incomplete',reward=0,physics_reward=None,required_solver_pass=False)
  else:
   import jsonschema
   try:
    raw=regular(a.submission/'design.json',2_000_000);d=json.loads(raw);jsonschema.Draft202012Validator(json.loads((HERE/'inputs/design.schema.json').read_bytes())).validate(d)
    validate_declared_contract(d)
   except (json.JSONDecodeError,ValueError,KeyError,jsonschema.ValidationError)as error:raise ProtocolError(str(error))from error
   digest=hashlib.sha256(raw).hexdigest();method,method_record=method_state(a.submission,digest,a.proof,a.method_adjudication);work=a.logs/'independent_science';work.mkdir(exist_ok=False);design=work/'design.json';design.write_bytes(raw)
   sources={str(f.relative_to(HERE)):sha(f)for f in sorted((HERE/'backend').glob('*'))if f.is_file()};save(work/'SOURCE_BINDING.json',{'design_sha256':digest,'private_sources':sources,'public_inputs_sha256':{f.name:sha(f)for f in(HERE/'inputs').iterdir()if f.is_file()}})
   mpi=['mpiexec','--bind-to','none','--use-hwthread-cpus']+(['--allow-run-as-root']if os.geteuid()==0 else[])+['-n',str(a.mpi)]
   stages={}
   stages['optical']=stage(mpi+['/opt/em-suite/bin/em-fdtd-python','-B',str(HERE/'backend/optical_measure.py'),str(design),str(work/'optical')],work,'optical',deadline)
   stages['elastic']=stage(['/opt/em-suite/bin/em-fem-python','-B',str(HERE/'backend/elastic_measure.py'),str(design),str(work/'elastic')],work,'elastic',deadline)
   stages['derive']=stage(['/opt/em-suite/bin/em-fem-python','-B',str(HERE/'backend/derive.py'),str(design),str(work/'optical'),str(work/'elastic'),str(work/'derived')],work,'derive',deadline)
   sys.path.insert(0,str(HERE/'backend'));from score import evaluate
   derived=json.loads((work/'derived/derived.json').read_bytes());assert derived['design_sha256']==digest
   method,method_record=method_state(a.submission,digest,a.proof,a.method_adjudication)
   result=evaluate(d,derived,{'required_Meep_and_NGSolve_calculations':method}if method is not None else None,interval_seconds=min(90,max(1,deadline-time.monotonic())))
   # A proved scientific failure already forces an AND-zero; pending method cannot turn it into a pass.
   reward=0 if result['physics_reward']==0 or method is False else 1 if method is True else None
   out.update(status='graded'if reward is not None else'method_review_pending',reward=reward,physics_reward=result['physics_reward'],required_solver_pass=method,method=method_record,checks=result['checks'],method_check=result['method_check'],details=result['details'],stages=stages,design_sha256=digest,independent_derived_sha256=sha(work/'derived/derived.json'),source_binding_sha256=sha(work/'SOURCE_BINDING.json'),execution_final_sha256=sha(a.proof),stopped_snapshot_sha256=sha(Path('/run/q14-stopped-snapshot.json')))
 except ProtocolError as error:out.update(status='submission_protocol_error',reward=0,physics_reward=None,reason=str(error)[:800])
 except Exception as error:out.update(status='VerificationFault',reward=None,physics_reward=None,reason=str(error)[:2200],error_type=type(error).__name__)
 save(a.logs/('diagnostics_finalize_fault.json'if a.finalize_existing else'diagnostics.json'),out)
 if out['reward']in(0,1):(a.logs/'reward.txt').write_text(str(out['reward'])+'\n')
 return 0 if out['reward']in(0,1)else 2
if __name__=='__main__':raise SystemExit(main())
