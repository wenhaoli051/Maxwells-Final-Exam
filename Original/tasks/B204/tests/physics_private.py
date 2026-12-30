"""Actual disclosed chi3 propagation; no cache or import-time budget clock.

Each physical score starts an active-only ODE budget after all learner waiting.
Numerical refinement is bounded and never replays or repairs a learner program.
"""
import time
import numpy as np
from scipy.integrate import solve_ivp

class TrustedNumericsError(RuntimeError):pass
class TrustedNumericalPending(TrustedNumericsError):
 def __init__(self,message,evidence):super().__init__(message);self.evidence=evidence
class ActiveBudget:
 def __init__(self):self.started=time.monotonic();self.rhs_calls=0;self.trajectories=0
 def check(self,rhs=False):
  if rhs:self.rhs_calls+=1
  if self.rhs_calls>250000 or self.trajectories>2 or time.monotonic()-self.started>=120:raise TrustedNumericalPending('Private active-only ODE budget exhausted',self.state())
 def state(self):return{'active_wall_seconds':time.monotonic()-self.started,'RHS_calls':self.rhs_calls,'trajectories':self.trajectories,'wall_limit_seconds':120,'RHS_limit':250000,'trajectory_limit':2,'learner_wait_time_included':False}
class Model:
 def __init__(self,public):
  p=public['physics'];self.h=np.asarray(p['H0_over_kappa0'],float);self.b=np.asarray(p['B_over_sqrt_kappa0'],float);self.gamma=p['gamma_over_kappa0'];self.T=public['control']['duration_kappa0_t'];self.end=self.T+120.;self.a0=-1j*self.h-self.b@self.b.T/2-self.gamma*np.eye(3)
  n=p['nonlinear_material_response'];self.eta=n['eta_dimensionless'];self.chi=n['chi_dimensionless']
  if(self.eta,self.chi,self.T)!=(.2,1.,6.):raise TrustedNumericsError('Frozen public nonlinear law differs')
 def command(self,t,c):return np.sqrt(2/self.T)*np.dot(c,np.sin(np.arange(1,7)*np.pi*t/self.T))if 0<t<self.T else 0j
 def integrate(self,f,c,budget,refined=False):
  budget.trajectories+=1;budget.check();g=np.eye(3)-f;eta,chi=self.eta,self.chi
  def fun(t,z):
   budget.check(rhs=True);a=z[:3]+1j*z[3:6];s=self.command(t,c);q=float(np.vdot(a,g@a).real);film=float(np.vdot(a,f@a).real)
   if q < -1e-10 or film < -1e-10:raise TrustedNumericsError('Negative material participation')
   da=self.a0@a-(eta+1j*chi)*q*(g@a)+self.b[:,0]*s;sout=self.b.T@a-np.array([s,0j]);dz=np.empty(10)
   dz[:3]=da.real;dz[3:6]=da.imag;dz[6]=2*self.gamma*film;dz[7]=2*self.gamma*q+2*eta*q*q;dz[8]=float(np.vdot(sout,sout).real);dz[9]=abs(s)**2
   if not np.isfinite(dz).all():raise TrustedNumericsError('Nonfinite private RHS')
   return dz
  tolerance={'rtol':2e-12,'atol':2e-14,'max_step':.02}if refined else{'rtol':2e-10,'atol':2e-12,'max_step':.04}
  sol=solve_ivp(fun,(0,self.end),np.zeros(10),method='DOP853',t_eval=[self.T,self.end],**tolerance);budget.check()
  if not sol.success or sol.y.shape!=(10,2)or not np.isfinite(sol.y).all():raise TrustedNumericsError('Trusted DOP853 integration failed')
  zt,z=sol.y[:,0],sol.y[:,1];aT=zt[:3]+1j*zt[3:6];aend=z[:3]+1j*z[3:6];tail=float(np.vdot(aend,aend).real);useful=float(np.vdot(aT,f@aT).real);dose=float(z[7]);closure=float(abs(z[9]-sum(z[6:9])-tail));energy=float(np.vdot(c,c).real)
  if not np.isfinite(np.r_[z,zt,useful,dose,closure]).all()or min(z[6:9]) < -1e-8 or closure>1e-6 or abs(z[9]-energy)>1e-6:raise TrustedNumericsError('Trusted integration energy/nonfinite qualification failed')
  return{'useful_fraction':useful,'whole_metal_lower':dose,'whole_metal_upper':dose+tail,'tail_energy_bound':tail,'energy_closure':closure,'input_integral':float(z[9]),'film_dose':float(z[6]),'outgoing_energy':float(z[8]),'terminal_field':{'real':aT.real.tolist(),'imag':aT.imag.tolist()},'ODE_tolerances':tolerance,'ODE_end_time':self.end,'refined':refined}
 def score(self,f,c):
  activity=ActiveBudget();coarse=self.integrate(f,c,activity)
  def states(row,gu,gm):
   u='fail'if row['useful_fraction']+gu<.055 else'pass'if row['useful_fraction']-gu>=.055 else'unresolved'
   m='fail'if row['whole_metal_lower']-gm>.12 else'pass'if row['whole_metal_upper']+gm<=.12 else'unresolved'
   return{'useful_energy':u,'whole_metal_dose':m}
  verdict=states(coarse,1e-6,1e-6);row=coarse;du=dm=0.;refined=False
  # Overall acceptance is AND. A trusted,resolved failure already decides it;
  # uncertainty in another criterion is diagnostic,not a reason to erase zero.
  if'fail'not in verdict.values()and'unresolved'in verdict.values():
   row=self.integrate(f,c,activity,refined=True);refined=True;du=abs(row['useful_fraction']-coarse['useful_fraction']);dm=abs(row['whole_metal_lower']-coarse['whole_metal_lower']);verdict=states(row,max(1e-8,10*du),max(1e-8,10*dm))
   if du>1e-8:verdict['useful_energy']='unresolved'
   if dm>1e-8:verdict['whole_metal_dose']='unresolved'
  if'fail'not in verdict.values()and'unresolved'in verdict.values():
   raise TrustedNumericalPending('Numerical uncertainty affects overall scientific verdict',{'coarse':coarse,'refined':row if refined else None,'criterion_states':verdict,'useful_change':du,'metal_change':dm,'activity':activity.state(),'not_rigorous_global_error_bound':True})
  uncertain=[name for name,state in verdict.items()if state=='unresolved']
  truth=lambda state:True if state=='pass'else False if state=='fail'else None
  return{**row,'useful_criterion':truth(verdict['useful_energy']),'metal_criterion':truth(verdict['whole_metal_dose']),'overall_physical_passed':all(v=='pass'for v in verdict.values()),'criterion_states':verdict,'unresolved_not_needed_for_overall_failure':uncertain,'private_activity':activity.state(),'numerical_mode':'bounded_double_precision_refinement'if refined else'qualified_double_precision_coarse_resolved_overall','refinement_changes':{'useful':du,'metal':dm},'not_rigorous_global_error_bound':True,'old_Gramian_or_cached_waveform_used':False}
