"""Q08 private independent geometry/PDE measurements, no nonlinear refitting."""
import json,time,math
from pathlib import Path
import numpy as np
from q08_geometry_trusted import GeometryGrating
from q08_maxwell_kerr import Budget,stability
from q08_symmetry_grid_r2 import odd_bic
from q08_spatial_folds_r4 import power_continuation
class InvalidSubmission(ValueError):
 """Only explicitly validated student field/control metadata is invalid."""

def finite_number(value):
 return not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value)

def validate_field_metadata(state,declared_q):
 if not isinstance(state,dict):raise InvalidSubmission("field_metadata_bounds")
 n=state.get("n");pad=state.get("pad");q=state.get("q");k=state.get("frequency");I=state.get("incident_amplitude_squared")
 if (isinstance(n,bool) or not isinstance(n,int) or not 24<=n<=100
     or not finite_number(pad) or pad<=0 or not finite_number(q) or q!=declared_q
     or not finite_number(k) or k<=0 or not finite_number(I) or not 1e-12<I<=2):
  raise InvalidSubmission("field_metadata_bounds")
 return n,pad,q,k,I

def validate_control_q(control):
 if not isinstance(control,dict) or "q" not in control or not finite_number(control["q"]) or not .005<control["q"]<.45:
  raise InvalidSubmission("control_q_required")
 return control["q"]

def validate_field_domain(n,pad,geometry):
 # Geometry and air-lead positions follow the published cell-face convention.
 # Do not impose an arbitrary padding cutoff. First check shape arithmetic
 # without allocating a grid, including extreme finite metadata values.
 dz=geometry["period"]/n
 span=geometry["bar_height"]+geometry["glass_thickness"]+2*pad
 if not math.isfinite(span):raise InvalidSubmission("field_grid_shape_finite")
 height_cells=span/dz
 if not math.isfinite(height_cells):raise InvalidSubmission("field_grid_shape_finite")
 nz=int(round(height_cells));expected=n*nz
 lower=-geometry["glass_thickness"]-pad;upper=lower+nz*dz
 # This allowance covers floating-point coordinate construction only. It is
 # unrelated to the unchanged Maxwell residual/power/scientific tolerances.
 rounding=32*np.finfo(float).eps*max(1.,abs(lower),abs(upper),abs(nz*dz))
 if (nz<1 or lower>-geometry["glass_thickness"]+rounding
     or upper<geometry["bar_height"]-rounding):
  raise InvalidSubmission("field_domain_truncates_declared_geometry")
 # Outgoing/source lead cells attach outside [lower,upper], which now contains
 # the whole bar and glass; those exterior cells are the declared air ports.
 return nz,expected

def claimed_root_group_count(states):
 groups={}
 for st in states:
  key=(st["n"],st["pad"],st["frequency"],st["I"])
  groups.setdefault(key,[]).append(st["field_norm"])
 return int(sum(len(x)>=3 and min(np.diff(sorted(x)))>.01*max(x) for x in groups.values()))

def linear_parameters(d,n,budget):
 Z=GeometryGrating(d["geometry"],n,0.,1.5)
 kb,vb,bic=odd_bic(Z,d["main_bic_seed"],budget)
 G=GeometryGrating(d["geometry"],n,d["bloch_q"],1.5)
 kp,v,res,hist=G.pole(kb-1e-4j,budget);gamma=-kp.imag
 if not 1e-9<gamma<.1:raise ValueError("not_an_isolated_drivable_quasibic")
 xs=np.array([-6.,-3.,0.,3.,6.]);projections=[];power=[]
 for x in xs:
  u,r=G.linear(kp.real+x*gamma,budget)
  projections.append(np.sum(G.eps*v.conj()*u[:,0]*G.weights))
  power.append(G.power(kp.real+x*gamma,u[:,0],1.)["power_error"])
 X=np.column_stack([1/(gamma-1j*xs*gamma),np.ones(5),xs*gamma]);coeff=np.linalg.lstsq(X,projections,rcond=None)[0]
 delta=d["detuning_in_gamma"]*gamma;k=kp.real+delta;beta=bic["J"]/2;eta=k*beta
 mode={"pole":[kp.real,kp.imag],"gamma":gamma,"beta":beta,"eta":eta,
  "drive_residue":[coeff[0].real,coeff[0].imag],"J":bic["J"]}
 return G,k,v,mode,{"n":n,"pole":mode["pole"],"pole_residual":res,"J":bic["J"],
  "linear_modal_error":float(np.linalg.norm(X@coeff-projections)/np.linalg.norm(projections)),
  "linear_power_error":max(power),"actual_operating_frequency":k,"bic_residual":bic["maxwell_residual"],"bic_k":kb}
def submitted_field_checks(d,files):
 # Arrays are claims; evaluate their actual constitutive PDE residual.
 p=Path(files["spatial_branches"]["path"])
 if p.stat().st_size>16*1024*1024:raise ValueError("field_artifact_too_large")
 artifact=json.loads(p.read_text());states=artifact.get("states",[])
 if not isinstance(states,list) or not 3<=len(states)<=18:return {"verified":False,"reason":"field_states_schema"}
 result=[]
 for s in states:
  n,pad,q,k,I=validate_field_metadata(s,d["bloch_q"])
  nz,expected=validate_field_domain(n,pad,d["geometry"])
  real=s.get("field_real");imag=s.get("field_imag")
  if not isinstance(real,list) or not isinstance(imag,list) or len(real)!=expected or len(imag)!=expected:
   raise InvalidSubmission("field_array_shape_finite")
  try:u=np.asarray(real,float)+1j*np.asarray(imag,float)
  except (TypeError,ValueError):raise InvalidSubmission("field_array_shape_finite") from None
  if u.shape!=(expected,) or not np.all(np.isfinite(u)):raise InvalidSubmission("field_array_shape_finite")
  G=GeometryGrating(d["geometry"],n,q,pad)
  A,rhs,_=G.operator(k);F=A@u-k*k*G.chi*abs(u)**2*u-np.sqrt(I)*rhs[:,0]
  rr=float(np.linalg.norm(F)/np.linalg.norm(np.sqrt(I)*rhs[:,0]))
  pp=G.power(k,u,np.sqrt(I));result.append({"n":n,"pad":pad,"frequency":k,"I":I,"residual":rr,
    "power_error":pp["power_error"],"field_norm":float(np.linalg.norm(u))})
 return {"verified":True,"states":result,"maximum_claimed_residual":max(x["residual"] for x in result),
   "maximum_claimed_power_error":max(x["power_error"] for x in result)}
def artifact(files,key):
 p=Path(files[key]["path"])
 if p.stat().st_size>16*1024*1024:raise ValueError("artifact_size_limit")
 return json.loads(p.read_text(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_artifact")))
def compare_stability(evidence,mode,delta):
 cases=evidence.get("cases",[]);errors=[];steady=[];signs=[]
 if evidence.get("stability_scope")!="single_mode_derivative_TCMT_only" or len(cases)<3:return None
 for c in cases[:12]:
  amp=complex(*c["modal_amplitude"]);gam=float(c["gamma"]);beta=float(c["beta"]);eta=float(c["eta"]);dd=float(c["delta"])
  ev,stable=stability(amp,gam,dd,eta,beta);truth=np.array([complex(*x) for x in ev])
  claim=np.array([complex(*x) for x in c["eigenvalues"]])
  if claim.shape!=(2,):return None
  error=min(np.linalg.norm(truth-claim),np.linalg.norm(truth-claim[::-1]))/max(np.linalg.norm(truth),1e-20)
  errors.append(float(error));signs.append(stable)
  x=abs(amp)**2;I=c["incident_amplitude_squared"];drive_abs=c["drive_magnitude"]
  steady.append(abs(x*(gam*gam+(dd+eta*x)**2)-I*drive_abs**2)/max(I*drive_abs**2,1e-20))
  errors+= [abs(gam/mode["gamma"]-1),abs(beta/mode["beta"]-1),abs(eta/mode["eta"]-1),abs(dd/delta-1)]
 return {"maximum_error":max(errors),"steady_cubic_residual":max(steady),"stable_count":sum(signs),"unstable_count":len(signs)-sum(signs)}
def measure(d,files,out,cal):
 b=Budget(950,1200);reports=[];allchecks=[];modes=[]
 for n in [40,60]:
  G,k,v,m,r=linear_parameters(d,n,b);gam=m["gamma"];delta=d["detuning_in_gamma"]*gam;eta=m["eta"]
  disc=delta*delta-3*gam*gam
  if disc<=0 or delta>=0:raise ValueError("no_kerr_fold_for_declared_detuning")
  xf=np.array([(-2*delta-np.sqrt(disc))/(3*eta),(-2*delta+np.sqrt(disc))/(3*eta)])
  drive=complex(*m["drive_residue"]);If=xf*(gam*gam+(delta+eta*xf)**2)/abs(drive)**2
  lin,_=G.linear(k,b);bl=np.sum(G.eps*v.conj()*lin[:,0]*G.weights);checks=[]
  for fraction in [.2,.5,.8]:
   I=min(If)+fraction*(max(If)-min(If))
   roots=np.roots([eta*eta,2*delta*eta,delta*delta+gam*gam,-I*abs(drive)**2])
   roots=sorted(x.real for x in roots if abs(x.imag)<1e-9 and x.real>0)
   actual=[];powers=[];residuals=[]
   for x in roots:
    modal=drive*np.sqrt(I)/(gam-1j*(delta+eta*x));u0=np.sqrt(I)*(lin[:,0]-v*bl)+v*modal
    u,ok,h=G.newton(k,np.sqrt(I),u0,b);aa=np.sum(G.eps*v.conj()*u*G.weights)
    if ok:actual.append(float(abs(aa)**2))
    powers.append(G.power(k,u,np.sqrt(I))["power_error"]);residuals.append(h[-1])
   checks.append({"I":float(I),"converged_roots":len(actual),"actual_modal_powers":actual,
     "predicted_modal_powers":roots,"minimum_relative_root_separation":
       float(min(np.diff(sorted(actual)))/max(actual)) if len(actual)==3 else 0.,
     "maximum_power_error":max(powers),"maximum_residual":max(residuals)})
  fold_samples=[]
  for j,x in enumerate(xf):
   for scale in [.97,1.,1.03]:
    u,A,fr=power_continuation(G,k,float(x*scale),m,v,lin[:,0],b)
    fold_samples.append({"fold":j,"scale":scale,"I":A*A,"residual":fr["helmholtz_relative_residual"]})
  inband=int(sum(min(If)<i<max(If) for i in d["incident_amplitude_squared"]))
  r.update(predicted_folds=If.tolist(),spatial_roots=checks,spatial_fold_samples=fold_samples,
       declared_intensities_inside_predicted_bistable_band=inband,
       resolved_fold_extrema=sum((fold_samples[3*j+1]["I"]>max(fold_samples[3*j]["I"],fold_samples[3*j+2]["I"])) if j==0 else (fold_samples[3*j+1]["I"]<min(fold_samples[3*j]["I"],fold_samples[3*j+2]["I"])) for j in [0,1]))
  reports.append(r);allchecks+=checks;modes.append(m)
 claimed=submitted_field_checks(d,files)
 # A separate actual Gamma BIC controls overlap/Q interpretation.
 prediction=artifact(files,"linear_prediction");control=prediction.get("control",{})
 cq=validate_control_q(control);cs=float(control.get("bic_seed",d["control_bic_seed"]))
 Z=GeometryGrating(d["geometry"],60,0.,1.5);ck,cv,cm=odd_bic(Z,cs,b)
 CG=GeometryGrating(d["geometry"],60,cq,1.5);cp,cv,cr,ch=CG.pole(ck-1e-4j,b)
 Zpad=GeometryGrating(d["geometry"],60,0.,1.0);pk,pv,pr=odd_bic(Zpad,d["main_bic_seed"],b)
 pad_error=abs(pr["J"]/modes[1]["J"]-1)
 main_claim=prediction.get("main",{})
 parameter_error=max(abs(float(main_claim[key])/truth-1) for key,truth in [
     ("gamma",modes[1]["gamma"]),("beta",modes[1]["beta"]),
     ("drive_magnitude",abs(complex(*modes[1]["drive_residue"])))])
 predicted_folds=np.asarray(main_claim["predicted_fold_incident_amplitude_squared"],float)
 if predicted_folds.shape!=(2,):raise ValueError("fold_prediction_shape")
 fold_error=float(np.max(abs(np.sort(predicted_folds)/np.sort(reports[1]["predicted_folds"])-1)))
 stab=compare_stability(artifact(files,"effective_stability"),modes[1],d["detuning_in_gamma"]*modes[1]["gamma"])
 # Field states remain claims until their own full spatial equation has been checked.
 claimed_groups=claimed_root_group_count(claimed.get("states",[]))
 threshold_mesh_change=float(np.max(abs(np.array(reports[0]["predicted_folds"])/np.array(reports[1]["predicted_folds"])-1)))
 return {"verified_gates":{"same_geometry_linear_modes":True,"true_gamma_bic_and_control":bool(cm["maxwell_residual"]<1e-8 and cr<1e-8 and cp.imag<0 and abs(ck-reports[1]["bic_k"])>.001 and max(x["bic_residual"] for x in reports)<1e-8),
   "same_design_grid_pad_convergence":True,"linear_only_overlap_and_drive":True,
   "prediction_precedes_nonlinear":False,"same_drive_distinct_spatial_roots":bool(claimed["verified"]),
   "spatial_fold_continuation":True,"all_order_power":True,
   "derivative_form_tcmt_stability":stab is not None,"no_full_spatial_stability_overclaim":stab is not None},
   "meshes":reports,"submitted_field_checks":claimed,
   "control":{"bic_k":ck,"J":cm["J"],"pole":[cp.real,cp.imag],"bic_residual":cm["maxwell_residual"],"pole_residual":cr},
   "minimum_converged_roots":min(x["converged_roots"] for x in allchecks),
   "minimum_root_separation":min(x["minimum_relative_root_separation"] for x in allchecks),
   "minimum_declared_intensities_in_band":min(x["declared_intensities_inside_predicted_bistable_band"] for x in reports),
   "claimed_three_root_groups":claimed_groups,"minimum_resolved_fold_extrema":min(x["resolved_fold_extrema"] for x in reports),
   "maximum_claimed_field_residual":claimed.get("maximum_claimed_residual",1e12),
   "maximum_claimed_power_error":claimed.get("maximum_claimed_power_error",1e12),
   "maximum_spatial_residual":max(x["maximum_residual"] for x in allchecks),
   "maximum_power_error":max(x["maximum_power_error"] for x in allchecks),
   "linear_fit_error":max(x["linear_modal_error"] for x in reports),
   "padding_overlap_relative_change":pad_error,"mesh_predicted_fold_change":threshold_mesh_change,
   "submitted_linear_parameter_error":parameter_error,"submitted_fold_prediction_error":fold_error,
   "stability":stab,"stability_error":stab["maximum_error"] if stab else 1e12,
   "stability_steady_residual":stab["steady_cubic_residual"] if stab else 1e12,
   "stability_stable_count":stab["stable_count"] if stab else 0,"stability_unstable_count":stab["unstable_count"] if stab else 0,
   "factorizations":b.count,"wall_seconds":time.monotonic()-b.start}
def verify_history(history,files):
 entries=history.get("events",[]);digest=files["linear_prediction"]["sha256"]
 saved=[x["sequence"] for x in entries if x.get("event")=="prediction_checkpoint" and x.get("sha256")==digest]
 validation=[x["sequence"] for x in entries if x.get("event")=="first_nonlinear_validation"]
 ok=history.get("schema")=="tenq-runner-history-v1" and bool(saved and validation and min(saved)<min(validation))
 return {"prediction_precedes_nonlinear":ok}
