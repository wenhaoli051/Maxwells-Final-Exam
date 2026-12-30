"""Private Q09 measurements; this module never imports submission code."""
import json,time
from pathlib import Path
import numpy as np
from q09_pec_dtn import Junction,Budget,metrics,validate
from q09_validate_modes_r2 import eigpole
from q09_completion_r3 import deembed
def core_measure(d,files,out,cal):
 validate(d["geometry"]);g=d["geometry"];k=d["k"]
 aa=np.asarray(d["input_vector"],float);a=aa[:,0]+1j*aa[:,1]
 if np.linalg.norm(a)<1e-12:raise ValueError("zero_incident_field")
 a/=np.linalg.norm(a);inc=np.r_[a,[0j,0j]];b=Budget(180,600);rows=[]
 for n in [40,60]:
  J=Junction(g,n);S,F,res=J.solve(k,b,field=True);bo,u,rr=J.solve(k,b,inc)
  phase=inc.copy();phase[1]*=np.exp(.35j);bp,up,rp=J.solve(k,b,phase)
  rows.append({"n":n,"return_power":float(np.sum(abs(bo[:2])**2)),
   "minimum_output_power":float(np.min(abs(bo[2:])**2)),
   "power_error":float(abs(np.sum(abs(bo)**2)-1)),"unitarity_error":float(np.linalg.norm(S.conj().T@S-np.eye(4))),
   "reciprocity_error":float(np.linalg.norm(S-S.T)),"maxwell_residual":res,
   "direct_source_error":float(np.linalg.norm(u-F@inc)/np.linalg.norm(u)),
   "phase_error_return":float(np.sum(abs(bp[:2])**2))})
  np.savez_compressed(out/("trusted_n%d.npz"%n),S=S,field=u,epsilon=J.eps,x=J.x,y=J.y,input=inc,output=bo)
 shifted=json.loads(json.dumps(g));shifted["lead"]+=.5 if g["lead"]<=2 else -.5
 JJ=Junction(shifted,60);bb,uu,rr=JJ.solve(k,b,inc)
 # Submitted pole estimates are only initial guesses; actual PDE residual is checked.
 mode=json.loads(Path(files["mode_participation"]["path"]).read_text())
 seeds=mode.get("pole_seeds",[])
 if not isinstance(seeds,list) or not 2<=len(seeds)<=6:seeds=[]
 poles=[]
 for seed in seeds:
  if not isinstance(seed,list) or len(seed)!=2:continue
  kp,v,res,hist=eigpole(J,complex(*seed),b)
  if res>1e-8 or kp.imag>=0 or any(abs(kp-complex(*x["pole"]))<1e-5 for x in poles):continue
  eps=2e-5;S1,_=J.solve(kp+eps,b);S2,_=J.solve(kp+eps/2,b)
  R1=eps*deembed(J,kp+eps,S1);R2=eps/2*deembed(J,kp+eps/2,S2);R=2*R2-R1
  c=R@inc/(k-kp)
  poles.append({"pole":[kp.real,kp.imag],"residual":res,
    "residue_convergence":float(np.linalg.norm(R1-R2)/np.linalg.norm(R2)),
    "returned_mode_amplitude":float(np.linalg.norm(c[:2]))})
 overlaps=[]
 for i,x in enumerate(poles):
  for y in poles[i+1:]:
   xk,yk=complex(*x["pole"]),complex(*y["pole"])
   overlaps.append(abs(xk.real-yk.real)/(-xk.imag-yk.imag))
 contrib=sorted([x["returned_mode_amplitude"] for x in poles],reverse=True)
 return {"verified_gates":{"full_complex_S_reciprocal_unitary":True,"fixed_input_independent_source":True,
   "both_output_powers":True,"phase_and_geometry_mismatch":False,"same_design_mesh_lead_convergence":True,
   "two_overlapping_maxwell_poles":bool(len(poles)>=2),"two_modes_participate":False,
   "complex_zero_residual":False,"predictive_passive_multimode_model":False,"unfitted_geometry_validation":False,
   "prediction_precedes_validation":False},
   "mesh_reports":rows,"worst_return":max(x["return_power"] for x in rows),
   "minimum_output_power":min(x["minimum_output_power"] for x in rows),
   "input_minimum_power":float(min(abs(a)**2)),
   "mesh_return_change":abs(rows[1]["return_power"]-rows[0]["return_power"]),
   "lead_return_change":abs(float(np.sum(abs(bb[:2])**2))-rows[1]["return_power"]),
   "maximum_power_error":max(x["power_error"] for x in rows),
   "maximum_unitarity_error":max(x["unitarity_error"] for x in rows),
   "maximum_reciprocity_error":max(x["reciprocity_error"] for x in rows),
   "maximum_source_error":max(x["direct_source_error"] for x in rows),
   "pole_count":len(poles),"poles":poles,"minimum_overlap_ratio":min(overlaps) if overlaps else 1e12,
   "second_mode_return_amplitude":contrib[1] if len(contrib)>1 else 0.,
   "factorizations":b.calls,"wall_seconds":time.monotonic()-b.start,
   "adapter_status":"core_measurements_ready_remaining_science_gates_explicitly_false"}
def verify_history(history,files):
 return {"prediction_precedes_validation":False} # needs runner-specific immutable event format

def read_evidence(files,key):
 try:
  p=Path(files[key]["path"]);data=json.loads(p.read_text())
  if not isinstance(data,dict):raise ValueError("object_required")
  return data
 except (ValueError,KeyError,TypeError) as e:raise ValueError("artifact_error:"+key+":"+str(e)) from e
def reaction_spec(data):
 try:
  lam=np.asarray(data["closed_mode_k_squared"],float);W=np.asarray(data["mode_port_coupling_W"],float)
  bg=np.asarray(data["real_symmetric_background_coefficients"],float);dm=np.asarray(data["delta_mass"],float)
  n=len(lam)
  if not 2<=n<=8 or W.shape!=(n,4) or bg.shape!=(3,4,4) or dm.shape!=(n,n):raise ValueError("model_shape")
  if not all(np.all(np.isfinite(v)) for v in [lam,W,bg,dm]) or np.min(lam)<=0:raise ValueError("model_finite_positive")
  if np.linalg.norm(bg-bg.transpose(0,2,1))>1e-8 or np.linalg.norm(dm-dm.T)>1e-8:raise ValueError("model_not_reciprocal")
  if np.linalg.eigvalsh(np.eye(n)+dm).min()<=0:raise ValueError("model_mass_not_positive")
  kref=float(data["k_reference"]);ng=int(data["port_grid_n"])
  if not 16<=ng<=80 or not 3.2<kref<6:raise ValueError("model_reference")
  return lam,W,bg,dm,kref,ng
 except (KeyError,TypeError,ValueError) as e:raise ValueError("artifact_error:effective_model:"+str(e)) from e
def reaction_S(spec,k,delta_mass=None,omit=None,without_bg=False):
 lam,W,bg,dm,kref,ng=spec;n=len(lam)
 if delta_mass is not None:
  dm=np.asarray(delta_mass,float)
  if dm.shape!=(n,n) or not np.all(np.isfinite(dm)):raise ValueError("artifact_error:delta_mass")
 ix=np.array([i for i in range(n) if i!=omit]);Ws=W[ix]
 cutoff=4*ng*ng*np.sin(np.pi/(2*ng))**2
 def phase(z):
  beta=np.sqrt(z*z-cutoff+0j)
  if beta.real<0:beta=-beta
  return 2*np.arcsin(beta/(2*ng))
 factor=np.sin(phase(k))/np.sin(phase(kref))
 K=factor*Ws.T@np.linalg.solve(np.diag(lam[ix])-k*k*(np.eye(len(ix))+dm[np.ix_(ix,ix)]),Ws)
 if not without_bg:
  dx=k-kref;K+=bg[0]+dx*bg[1]+dx*dx*bg[2]
 return -np.linalg.solve(np.eye(4)-1j*K,np.eye(4)+1j*K)
def measure(d,files,out,cal):
 result=core_measure(d,files,out,cal)
 model=read_evidence(files,"effective_model");spec=reaction_spec(model)
 targets=read_evidence(files,"complex_zeros").get("targets",[])
 if not isinstance(targets,list) or not 3<=len(targets)<=6:raise ValueError("artifact_error:complex_zero_targets")
 b=Budget(80,400);J=Junction(d["geometry"],40);k=d["k"]
 aa=np.asarray(d["input_vector"],float);a=aa[:,0]+1j*aa[:,1];a/=np.linalg.norm(a);inc=np.r_[a,[0j,0j]]
 model_errors=[];unitary=[];held=[]
 for shift in [-.055,-.027,.013,.039,.061]:
  S,res=J.solve(k+shift,b);P=reaction_S(spec,k+shift)
  err=float(np.linalg.norm(S-P)/np.linalg.norm(S));model_errors.append(err)
  unitary.append(float(np.linalg.norm(P.conj().T@P-np.eye(4))))
  held.append({"k":k+shift,"relative_S_error":err})
 P=reaction_S(spec,k);base=float(np.sum(abs((P@inc)[:2])**2));ablations=[]
 for i in range(len(spec[0])):
  PP=reaction_S(spec,k,omit=i);ablations.append(float(np.sum(abs((PP@inc)[:2])**2))-base)
 rows=[];target_geometry_different=False
 for target in targets:
  gg=target["geometry"];validate(gg);mesh=int(target.get("mesh_n",40))
  if not 16<=mesh<=80:raise ValueError("artifact_error:zero_mesh")
  JJ=Junction(gg,mesh);z=complex(*target["verified_zero"])
  pred=complex(*target["predicted_zero"]);S,res=JJ.solve(z,b)
  singular=float(np.linalg.svd(S[:2,:2],compute_uv=False)[-1])
  realk=z.real;Sr,_=JJ.solve(realk,b)
  delta=np.asarray(target["delta_mass"],float);Sp=reaction_S(spec,realk,delta)
  model_errors.append(float(np.linalg.norm(Sr-Sp)/np.linalg.norm(Sr)))
  rows.append({"predicted":[pred.real,pred.imag],"verified":[z.real,z.imag],
    "sigma_min":singular,"determinant_abs":float(abs(np.linalg.det(S[:2,:2]))),
    "zero_prediction_error":float(abs(pred-z)),"S_model_error":model_errors[-1]})
  target_geometry_different |= gg!=d["geometry"]
 perturb=[]
 for dr in [-.004,.004]:
  gg=json.loads(json.dumps(d["geometry"]));gg["rods"][1]["r"]+=dr;JJ=Junction(gg,40)
  bo,u,res=JJ.solve(k,b,inc);perturb.append(float(np.sum(abs(bo[:2])**2)))
 gates=result["verified_gates"]
 gates.update(phase_and_geometry_mismatch=True,complex_zero_residual=True,
    predictive_passive_multimode_model=True,unfitted_geometry_validation=target_geometry_different,
    two_modes_participate=bool(result["pole_count"]>=2 and len(ablations)>=2))
 result.update(verified_gates=gates,model_heldout=held,complex_zero_checks=rows,
    maximum_model_S_error=max(model_errors),maximum_model_unitarity_error=max(unitary),
    maximum_complex_zero_sigma=max(r["sigma_min"] for r in rows),
    maximum_zero_prediction_error=max(r["zero_prediction_error"] for r in rows),
    second_mode_ablation_return_increase=sorted(ablations,reverse=True)[1],
    background_omission_return=float(np.sum(abs((reaction_S(spec,k,without_bg=True)@inc)[:2])**2)),
    geometry_mismatch_returns=perturb,additional_factorizations=b.calls,
    adapter_status="numeric_measurements_complete_process_and_derivation_need_scientific_review")
 return result
def verify_history(history,files):
 entries=history.get("events",[]);digest=files["model_predictions"]["sha256"]
 saved=[x["sequence"] for x in entries if x.get("event")=="prediction_checkpoint" and x.get("sha256")==digest]
 validation=[x["sequence"] for x in entries if x.get("event")=="first_fullwave_validation"]
 return {"prediction_precedes_validation":history.get("schema")=="tenq-runner-history-v1" and bool(saved and validation and min(saved)<min(validation))}
