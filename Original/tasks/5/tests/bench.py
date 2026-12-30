"""Actual learner-selected weak query and nonlinear pump/ringdown scoring."""
from pathlib import Path
import copy,json,math
import numpy as np
from physics_private import Model,TrustedNumericsError,TrustedNumericalPending
from peak_certificate import certify_peak,TrustedPeakUnresolved
VERSION='B204-chi3-selective-material-intervention-v2-20261121'
class TrustedInputError(RuntimeError):pass
class SubmissionOutputError(ValueError):pass
def read_fixture():
 data=json.loads((Path(__file__).parent/'fixtures/private_cases.json').read_bytes())
 if data.get('status')!='fixed3_chi3_fixture_bound'or data.get('scientific_version')!=VERSION or len(data.get('cases',[]))!=3:raise TrustedInputError('New fixed3 fixture generation pending')
 if[row['case_index']for row in data['cases']]!=[1,2,3]:raise TrustedInputError('Fixed case order differs')
 if any(set(row)!={'case_index','material_F','quadrature_error'}for row in data['cases']):raise TrustedInputError('Unexpected private initialization/cache fields')
 return data
def finite(value):
 try:
  if type(value)not in(int,float):raise ValueError('Finite real required')
  value=float(value)
 except(OverflowError,TypeError):raise ValueError('Finite real required')from None
 if not math.isfinite(value):raise ValueError('Finite real required')
 return value
DOCUMENT=read_fixture();PUBLIC=DOCUMENT['public_packet'];RECORDS=DOCUMENT['cases'];MODEL=Model(PUBLIC)
class QueryCount:
 def __init__(self):self.counters={'transfer_predictions':0}
 def tick(self):
  self.counters['transfer_predictions']+=1
  if self.counters['transfer_predictions']>3:raise TrustedNumericsError('Actual weak-query schedule exceeded')
COUNTS=QueryCount()
def choose_request(case):return{'stage':'choose','public':copy.deepcopy(PUBLIC)}
def checked_probe(reply):
 if not isinstance(reply,dict)or not isinstance(reply.get('probe'),dict):raise ValueError('Expected probe object')
 p=reply['probe'];delta=finite(p['delta_over_kappa0']);nu=finite(p['frequency_offset_over_kappa0'])
 if not -.6<=delta<=.6 or not -1.5<=nu<=1.5:raise ValueError('Probe outside published closed ranges')
 return{'delta_over_kappa0':delta,'frequency_offset_over_kappa0':nu}
def pump_request(case,probe):
 COUNTS.tick();f=np.asarray(case['material_F'],float)
 if f.shape!=(3,3)or not np.isfinite(f).all():raise TrustedInputError('Malformed material matrix')
 h=MODEL.h+probe['delta_over_kappa0']*f;den=MODEL.b@MODEL.b.T/2+MODEL.gamma*np.eye(3)+1j*(h-probe['frequency_offset_over_kappa0']*np.eye(3));a=np.linalg.solve(den,MODEL.b[:,0]);s=-np.array([1.,0.])+MODEL.b.T@a
 error=np.asarray(case['quadrature_error'],float);observed=np.array([s[0].real,s[0].imag,s[1].real,s[1].imag])+error
 if observed.shape!=(4,)or not np.isfinite(observed).all():raise TrustedNumericsError('Nonfinite weak-response generation')
 return{'stage':'pump','public':copy.deepcopy(PUBLIC),'locked_probe':dict(probe),'measurement':{'reflection':{'real':float(observed[0]),'imag':float(observed[1])},'transmission':{'real':float(observed[2]),'imag':float(observed[3])},'quadrature_error_bound':.001}}
def checked_coefficient(reply):
 if not isinstance(reply,dict)or not isinstance(reply.get('coefficients'),dict):raise ValueError('Expected coefficients object')
 d=reply['coefficients'];r=d['real'];i=d['imag']
 if not isinstance(r,list)or not isinstance(i,list)or len(r)!=6 or len(i)!=6:raise ValueError('Expected real[6] and imag[6]')
 return np.array([finite(v)for v in r])+1j*np.array([finite(v)for v in i])
def physical_score(case,c):
 with np.errstate(over='ignore',invalid='ignore'):energy=float(np.vdot(c,c).real)
 if not math.isfinite(energy):raise SubmissionOutputError('Derived pulse energy nonfinite')
 if abs(energy-1)>1e-7:return{'passed':False,'classification':'invalid_pump_energy','energy_fraction':energy,'criteria':{'unit_incident_energy':False},'normalization_performed_by_grader':False}
 peak=certify_peak(c,T=6.,cap=None,max_seconds=3.,max_cells=32768)
 if not peak['passed']:return{'passed':False,'classification':'invalid_pump_peak','energy_fraction':energy,'peak':peak,'criteria':{'unit_incident_energy':True,'continuous_peak':False},'normalization_performed_by_grader':False}
 actual=MODEL.score(np.asarray(case['material_F'],float),c);criteria={'unit_incident_energy':True,'useful_energy':actual['useful_criterion'],'whole_metal_dose':actual['metal_criterion'],'continuous_peak':True}
 return{'passed':actual['overall_physical_passed'],'classification':'scored_scientific_result','criteria':criteria,'criterion_states':actual['criterion_states'],'unresolved_not_needed_for_overall_failure':actual['unresolved_not_needed_for_overall_failure'],'energy_fraction':energy,'useful_fraction':actual['useful_fraction'],'whole_metal_fraction_lower':actual['whole_metal_lower'],'whole_metal_fraction_upper':actual['whole_metal_upper'],'peak':peak,'nonlinear_actual':actual,'normalization_performed_by_grader':False,'reference_complete':False}
