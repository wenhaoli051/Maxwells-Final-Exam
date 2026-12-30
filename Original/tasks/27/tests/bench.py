"""Calibrated-error private two-input Hamiltonian transfer scorer. Import performs no work.

Pending/invalid fixtures or trusted numerical faults are never submission score0.
No identification/control solution is included. Legal privileged author controls
calibrate functional error; this does not establish a public cold algorithm.
Native/isolation qualification remains pending for this scoring version.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp

INDEX=1.6
EPSILON=INDEX**2
TAU=.0925
FREQUENCY=1.35
END=5.
OFF=2.5
TARGET_GAIN=.5
OPERATOR_ERROR_LIMIT=.1911
MAXIMUM_WORK_EIGENVALUE=1e-4
TRUSTED_CLOSURE_LIMIT=1e-6
SCIENTIFIC_VERSION='B201-fixed-rank1-memory-transfer-draft-20261121'
SCORING_VERSION='B201-author-witness-error-calibration-v1-20261123'
CALIBRATION_SCOPE='four original author-calibrated instances; not independent generalization'
THETA=2*np.pi*FREQUENCY*(END-.50)
BETA=np.array([np.cos(THETA),np.sin(THETA)])
TARGET=np.outer(BETA,[TARGET_GAIN,0.])
PROTOCOL={
 'initial':'D=B_field=x=v=0;q externally clamped1 during source drive',
 'seeds':'E_A/E_C=derivative of sin(pi*t)^2*cos/sin(2*pi*(1.3*t+1.75*t^2))/(6*pi) on[0,1],zero otherwise',
 'source':'electric only;J_D=D_dot+ikB_field;B_field=-ik*g by Faraday;not reset or clamped',
 'ramp':'from1to1.25,E=B_field=0,q externally and continuously clamped1to0,D=q*S;material continues freely',
 'release':'at1.25 remove sources;readout clock0,D=B_field=q=0,material carried continuously',
 'calorimetry':'Q_A,Q_C,Q_AC are eventual bath heat after q0 field-free release,normalized byepsilon_b',
 'bright':'fresh replay E_A/sqrt(Q_A)',
 'dark':'fresh replay (E_C-rho*E_A)/sqrt(Q_C-G_AC^2/Q_A),G_AC=(Q_AC-Q_A-Q_C)/2,rho=G_AC/Q_A',
 'no_hidden_state_or_kernel_choice':True}


class TrustedFixtureError(RuntimeError):pass


def checked(value,shape):
 def no_bool(x):
  if isinstance(x,(bool,np.bool_)):raise ValueError('Boolean numeric coordinate')
  if isinstance(x,(list,tuple)):
   for y in x:no_bool(y)
 no_bool(value);a=np.asarray(value)
 if a.shape!=shape or a.dtype.kind not in'fiu' or not np.isfinite(a).all():raise ValueError('Finite real numeric shape required:'+str(shape))
 return a.astype(float)


def material(device):
 try:
  M=device['M']
  if type(M)is not int or M not in(2,3,4,5):raise ValueError('order')
  f=checked(device['frequency'],(M,));g=checked(device['damping'],(M,));w=checked(device['weights'],(M,));chi=float(device['chi_static'])
  if not np.isfinite(chi)or min(f)<1.8 or max(f)>4.5 or min(np.diff(f))<.40-1e-12:raise ValueError('frequency')
  if min(g)<.06 or max(g)>.30 or min(w)<.05-1e-12 or abs(sum(w)-1)>1e-10 or not 2.5<=chi<=4.:raise ValueError('passivity')
 except(ValueError,TypeError,KeyError,OverflowError)as exc:raise TrustedFixtureError('Invalid material')from exc
 om=2*np.pi*f
 return om,g,np.sqrt(chi*w*om**2)


def seed(t):
 if t<=0 or t>=1:return np.zeros(2)
 phi=2*np.pi*(1.3*t+1.75*t*t);s=np.sin(np.pi*t)**2;ds=np.pi*np.sin(2*np.pi*t);dp=2*np.pi*(1.3+3.5*t)
 return np.array([ds*np.cos(phi)-s*dp*np.sin(phi),ds*np.sin(phi)+s*dp*np.cos(phi)])/(6*np.pi)


def coefficients(calorimetry):
 try:
  if set(calorimetry)!={'Q_A','Q_C','Q_AC'}:raise ValueError('heat schema')
  qa,qc,qac=checked([calorimetry[k]for k in['Q_A','Q_C','Q_AC']],(3,))
  gac=(qac-qa-qc)/2;s=qc-gac*gac/qa if qa>0 else -1
  if min(qa,qc)<1e-10 or s/max(qa,qc)<1e-8:raise ValueError('singular heat Gram')
 except(ValueError,TypeError,KeyError,OverflowError)as exc:raise TrustedFixtureError('Invalid public calorimetry')from exc
 return np.array([[1/np.sqrt(qa),0],[-gac/qa/np.sqrt(s),1/np.sqrt(s)]])


def prepare(device,calorimetry):
 om,g,sf=material(device);M=len(om);coef=coefficients(calorimetry)
 def rhs(t,y):
  z=y.reshape(2,2*M+2);x,v=z[:,:M],z[:,M:2*M];E=coef@seed(t)
  # q=1 while E!=0. During declared q ramp E=0 and Faraday B=0.
  return np.c_[v,E[:,None]*sf-om**2*x-g*v,E*np.sum(sf*v,axis=1)/EPSILON,np.sum(g*v*v,axis=1)/EPSILON].ravel()
 sol=solve_ivp(rhs,(0.,1.25),np.zeros(2*(2*M+2)),method='DOP853',rtol=4e-11,atol=8e-13,max_step=.0025)
 if not sol.success or not np.isfinite(sol.y).all():raise TrustedFixtureError('Preparation integration failed')
 z=sol.y[:,-1].reshape(2,2*M+2);x,v=z[:,:M],z[:,M:2*M]
 G=(v@v.T+(x*om**2)@x.T)/(2*EPSILON)
 closure=float(max(abs(np.diag(G)-z[:,2*M]+z[:,2*M+1])))
 if max(closure,float(np.max(abs(G-np.eye(2)))))>TRUSTED_CLOSURE_LIMIT:raise TrustedFixtureError('Preparation Gram/work closure')
 return z,G,{'preparation_rhs_calls':sol.nfev,'normalization_error':float(np.max(abs(G-np.eye(2)))),'source_work_closure':closure,'source_coefficients':coef.tolist()}


def validate_control(response):
 if not isinstance(response,dict)or set(response)!={'knots','command'}:raise ValueError('Reply exactly knots,command')
 knots=response['knots']
 if not isinstance(knots,list)or not 2<=len(knots)<=13:raise ValueError('2through13knots required')
 t=checked(knots,(len(knots),));u=checked(response['command'],(len(knots),))
 if abs(t[0])>1e-9 or abs(t[-1]-OFF)>1e-9 or min(np.diff(t))<=0:raise ValueError('Strict0to2.5knots')
 if min(u)<-1e-9 or max(u)>1+1e-9 or abs(u[0])>1e-9 or abs(u[-1])>1e-9:raise ValueError('Amplitude/endpoints')
 t[0]=0.;t[-1]=OFF;u[0]=u[-1]=0.;u=np.clip(u,0.,1.)
 if min(np.diff(t))<=0:raise ValueError('Rounded endpoints not strict')
 slew=float(max(abs(np.diff(u)/np.diff(t))));fluence=float(sum(np.diff(t)*(u[:-1]**2+u[:-1]*u[1:]+u[1:]**2)/3))
 if slew>40+1e-9 or fluence>.27+1e-9:raise ValueError('Slew/fluence exceeded')
 return t,u,{'maximum_slew':slew,'fluence':fluence,'knots':len(t)}


def transfer(device,calorimetry,knots,command):
 om,g,sf=material(device);M=len(om);prepared,G,prep_report=prepare(device,calorimetry)
 qi,wi,li=2+2*M,3+2*M,4+2*M;wci,lci,dim=5+2*M,6+2*M,7+2*M;k=2*np.pi*INDEX*FREQUENCY
 y0=np.zeros((2,dim));y0[:,2:2+M]=prepared[:,:M];y0[:,2+M:2+2*M]=prepared[:,M:2*M]
 def rhs(t,y):
  z=y.reshape(2,dim);x,v=z[:,2:2+M],z[:,2+M:2+2*M];q=z[:,qi];S=np.sum(sf*x,axis=1);E=(z[:,0]-q*S)/EPSILON;dq=(np.interp(t,knots,command)-q)/TAU
  dz=np.empty_like(z);dz[:,0]=-k*z[:,1];dz[:,1]=k*E;dz[:,2:2+M]=v;dz[:,2+M:2+2*M]=q[:,None]*sf*E[:,None]-om**2*x-g*v;dz[:,qi]=dq
  dz[:,wi]=-E*S*dq/EPSILON;dz[:,li]=np.sum(g*v*v,axis=1)/EPSILON
  dz[:,wci]=-.5*dq[0]*(E[0]*S[1]+E[1]*S[0])/EPSILON;dz[:,lci]=np.sum(g*v[0]*v[1])/EPSILON
  return dz.ravel()
 sol=solve_ivp(rhs,(0.,END),y0.ravel(),method='DOP853',rtol=4e-10,atol=8e-12,max_step=.010)
 if not sol.success or not np.isfinite(sol.y).all():raise TrustedFixtureError('Readout integration failed')
 z=sol.y[:,-1].reshape(2,dim);x,v=z[:,2:2+M],z[:,2+M:2+2*M];q=z[:,qi];E=(z[:,0]-q*np.sum(sf*x,axis=1))/EPSILON
 A=np.stack([E/np.sqrt(2),z[:,1]/(INDEX*np.sqrt(2))]);MT=(v@v.T+(x*om**2)@x.T)/(2*EPSILON)
 W=np.diag(z[:,wi]);L=np.diag(z[:,li]);W[0,1]=W[1,0]=z[0,wci];L[0,1]=L[1,0]=z[0,lci]
 residual=float(np.max(abs(A.T@A+MT+L-G-W)))
 if residual>TRUSTED_CLOSURE_LIMIT or min(np.linalg.eigvalsh(MT))<-1e-8 or min(np.linalg.eigvalsh(L))<-1e-8 or min(q)<-1e-9:raise TrustedFixtureError('Trusted energy/matrix/passivity fault')
 error=float(np.linalg.svd(A-TARGET,compute_uv=False)[0]);workmax=float(np.linalg.eigvalsh(W)[-1]);qfinal=float(max(abs(q)))
 plus=(A[0]-1j*A[1])/np.sqrt(2)
 return {'operator_error':error,'work_maximum_eigenvalue':workmax,'q_final':qfinal,'A':A.tolist(),'target_matrix':TARGET.tolist(),'W':W.tolist(),'L':L.tolist(),'M_T':MT.tolist(),'initial_energy_Gram':G.tolist(),'matrix_energy_closure':residual,'preparation':prep_report,'readout_rhs_calls':sol.nfev,'a_plus_columns':[[float(a.real),float(a.imag)]for a in plus],'a_minus_columns':[[float(a.real),float(-a.imag)]for a in plus]}


def private_cases():
 obj=json.loads((Path(__file__).resolve().parent/'fixtures/private_cases.json').read_text(encoding='utf-8'))
 if obj.get('status')!='generation_complete'or obj.get('scientific_version')!=SCIENTIFIC_VERSION or len(obj.get('cases',[]))!=4:raise TrustedFixtureError('generation_pending_or_wrong_version')
 if sorted(row['device']['M']for row in obj['cases'])!=[2,3,4,5]:raise TrustedFixtureError('Expected fixed one-of-each-order')
 return obj['cases']


def make_case(row):
 material(row['device']);coefficients(row['calorimetry']);spec=row['spectroscopy']
 try:
  if set(spec)!={'time','E_calibration','P_observed','noise_sigma','actuator'}:raise ValueError('spectroscopy keys')
  t=checked(spec['time'],(1201,));checked(spec['E_calibration'],(1201,));checked(spec['P_observed'],(1201,))
  if max(abs(t-np.arange(1201)*.01))>1e-12 or spec['noise_sigma']!=.001:raise ValueError('spectroscopy sampling')
 except(ValueError,KeyError,TypeError)as exc:raise TrustedFixtureError('Invalid preserved spectroscopy')from exc
 request={'stage':'design','spectroscopy':spec,'calorimetry':row['calorimetry'],'preparation_protocol':PROTOCOL,'readout':{'frequency':FREQUENCY,'T':END,'off_time':OFF,'beta':BETA.tolist(),'target_matrix':TARGET.tolist(),'operator_error_limit':OPERATOR_ERROR_LIMIT,'maximum_work_eigenvalue':MAXIMUM_WORK_EIGENVALUE},'known_actuator':{'tau':TAU,'initial_q':0.},'case_label':'specimen'}
 return request,{'device':row['device'],'calorimetry':row['calorimetry']}


def score(request,private,response):
 t,u,controls=validate_control(response);actual=transfer(private['device'],private['calorimetry'],t,u)
 criteria={'fixed_coherent_transfer':actual['operator_error']<=OPERATOR_ERROR_LIMIT,'no_significant_coherent_input_work':actual['work_maximum_eigenvalue']<=MAXIMUM_WORK_EIGENVALUE,'closed_coupling':actual['q_final']<1e-8}
 return {'passed':all(criteria.values()),'criteria':criteria,'control':controls,'actual':actual,'reference_complete':False,'target_feasibility_proven':False,'scope':'fixed nonzero rank1 terminal transfer candidate;real standing inputs;not permanent dark or electrical-efficiency claim'}
