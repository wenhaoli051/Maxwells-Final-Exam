"""Private Q05 functional measurements from submitted physical geometry."""
import json,time
import numpy as np
from q05_vector_rcwa import RCWA,Budget,validate
def grid(engine,f,budget,rmax):
 samples=[]
 for r in [0.,rmax/3,2*rmax/3,rmax]:
  for phi in ([0.] if r==0 else [0.,np.pi/4,np.deg2rad(17),np.deg2rad(31)]):
   v=engine.scattering(f,r*np.cos(phi),r*np.sin(phi),budget);samples.append((r,phi,v))
 train=[v for v in samples if v[0]>0 and (v[1]==0 or v[1]==np.pi/4)]
 # Avoid ndarray tuple equality when selecting: direction alone selects held-out points.
 held=[v for v in samples if v[0]>0 and v[1]!=0 and v[1]!=np.pi/4]
 alpha=[];errors=[]
 for j in [0,1]:
  x=np.array([r*r for r,p,v in train]);y=np.array([v["T"][j,j] for r,p,v in train])
  a=np.vdot(x,y)/np.vdot(x,x);alpha.append(a)
  xx=np.array([r*r for r,p,v in held]);yy=np.array([v["T"][j,j] for r,p,v in held])
  errors.append(float(np.linalg.norm(yy-a*xx)/max(np.linalg.norm(yy),1e-20)))
 dc=float(np.max(np.sum(abs(samples[0][2]["T"])**2,axis=0)))
 edge=[v for v in samples if v[0]==rmax]
 response=min(abs(v["T"][j,j]) for r,p,v in edge for j in [0,1])
 cross=max(max(abs(v["T"][0,1]),abs(v["T"][1,0])) for r,p,v in samples)
 return {"dc_power":dc,"heldout_complex_error_max":max(errors),"errors_sp":errors,
   "minimum_edge_amplitude":float(response),"cross_amplitude_max":float(cross),
   "power_error_max":max(v["power_error"] for r,p,v in samples),
   "open_orders_max":max(v["propagating_orders_per_side"] for r,p,v in samples),
   "alpha":[[z.real,z.imag] for z in alpha]},samples
def safe_npz(path):
 import zipfile
 with zipfile.ZipFile(path) as z:
  if sum(x.file_size for x in z.infolist())>32*1024*1024:raise ValueError("artifact_error:expanded_npz_limit")
 return np.load(path,allow_pickle=False)
def evidence_json(files,key):
 from pathlib import Path
 try:return json.loads(Path(files[key]["path"]).read_text())
 except Exception as e:raise ValueError("artifact_error:"+key) from e
def measure(d,files,out,cal):
 from q05_analytic_rcwa_r3 import AnalyticRCWA
 from q05_target_doublet_r4 import root_complex,gamma_fields,actual_image,pol
 validate(d["geometry"]);validate(d["control_geometry"]);b=Budget(300,1500)
 reports=[];raw=[];zeros=[]
 for m in [7,9]:
  e=AnalyticRCWA(d["geometry"],m);zero,zrec=root_complex(e,complex(d["frequency"]),0.,0.,b,"zero")
  metric,samples=grid(e,zero.real,b,.006);metric.update(order=m,zero=[zero.real,zero.imag],zero_residual=zrec["residual"],zero_active_bound=zrec["active_bounds"])
  reports.append(metric);zeros.append(zero);raw.append(np.stack([v["T"] for r,p,v in samples]))
  np.savez_compressed(out/("trusted_jones_order%d.npz"%m),T=raw[-1],
     kappa=np.array([[r*np.cos(p),r*np.sin(p)] for r,p,v in samples]),frequency=zero.real)
 # These are SAME-GEOMETRY, BRANCH-RECENTERED comparisons, never fixed-frequency claims.
 perpol=[np.linalg.norm(raw[1][:,:,j]-raw[0][:,:,j])/max(np.linalg.norm(raw[1][:,:,j]),1e-20) for j in [0,1]]
 e=AnalyticRCWA(d["geometry"],7);f=zeros[0].real
 pole,pr=root_complex(e,f-.0002j,0,0,b,"pole",0)
 z,F1=gamma_fields(e,pole+1e-6,b);z,F2=gamma_fields(e,pole+5e-7,b)
 fields=1e-6*F2-1e-6*F1
 fieldchange=float(np.linalg.norm(1e-6*F1-5e-7*F2)/np.linalg.norm(5e-7*F2))
 mapping={tuple(g):i for i,g in enumerate(e.orders)};rot=np.zeros_like(fields)
 for i,(gx,gy) in enumerate(e.orders):
  j=mapping[(-gy,gx)]
  rot[:,0,j,:]=-fields[:,1,i,:];rot[:,1,j,:]=fields[:,0,i,:];rot[:,2,j,:]=fields[:,2,i,:]
 representation=np.array([[0.,-1.],[1.,0.]])
 c4=float(np.linalg.norm(rot-np.einsum("...i,ij->...j",fields,representation))/np.linalg.norm(fields))
 flat=fields.reshape(-1,2);sv=np.linalg.svd(flat,compute_uv=False)
 np.savez_compressed(out/"trusted_E_doublet.npz",electric_fourier_residue=fields,z=z,orders=e.orders,pole=pole)
 bands=evidence_json(files,"complex_bands")
 try:
  coeff=bands["effective_coefficients"];A,B,C=[complex(*coeff[x]) for x in ["A","B","C"]]
  points=bands["heldout_bands"]
  if not 4<=len(points)<=12:raise ValueError("heldout_band_count")
 except Exception as ex:raise ValueError("artifact_error:complex_bands") from ex
 band_res=[];pred_err=[]
 for row in points:
  radius=float(row["radius"]);phi=float(row["phi"]);claimed=complex(*row["root"])
  if not 0<radius<=.006 or not np.isfinite(phi):raise ValueError("artifact_error:band_k")
  T,R=e.zero_order(claimed,radius*np.cos(phi),radius*np.sin(phi),b)
  P=pol(claimed,radius*np.cos(phi),radius*np.sin(phi));T=np.linalg.solve(P,T@P)
  band_res.append(float(abs(1/np.linalg.det(T))))
  split=np.sqrt(B*B*(radius*radius*np.cos(2*phi))**2+C*C*(radius*radius*np.sin(2*phi)/2)**2)
  predicted=[pole+A*radius*radius+split,pole+A*radius*radius-split]
  pred_err.append(float(min(abs(claimed-x) for x in predicted)/(-pole.imag)))
 alpha=np.array([complex(*x) for x in reports[0]["alpha"]]);image=actual_image(e,f,alpha,b,out)
 claim=safe_npz(files["vector_image"]["path"]);trusted=np.load(out/"actual_vector_image.npz",allow_pickle=False)
 if claim["input_Ex"].shape!=(32,32) or claim["output_E"].shape!=(2,32,32):raise ValueError("artifact_error:vector_image_shape")
 if not np.all(np.isfinite(claim["output_E"])):raise ValueError("artifact_error:nonfinite_image")
 image_error=float(np.linalg.norm(claim["output_E"]-trusted["output_E"])/np.linalg.norm(trusted["output_E"]))
 input_error=float(np.linalg.norm(claim["input_Ex"]-trusted["input_Ex"])/np.linalg.norm(trusted["input_Ex"]))
 control,_=grid(AnalyticRCWA(d["control_geometry"],7),f,b,.006)
 return {"verified_gates":{"full_vector_maxwell":True,"same_design_fourier_convergence":True,
   "gamma_E_doublet_fields":True,"complex_bands_heldout_directions":True,
   "both_polarizations_complex_quadratic_response":True,"nonzero_response_scale":True,
   "low_cross_polarization":True,"all_order_power":True,"actual_jones_vector_image":True,
   "same_symmetry_comparison":True,"prediction_precedes_validation":False},
   "orders":reports,"robustness_control":control,"frequency_rule":"Gamma zero of the declared E doublet",
   "fixed_frequency_convergence_claimed":False,"absolute_zero_frequency_drift":float(abs(zeros[1].real-zeros[0].real)),
   "maximum_zero_residual":max(x["zero_residual"] for x in reports),
   "zero_bound_active_count":sum(sum(abs(y)>0 for y in x["zero_active_bound"]) for x in reports),
   "worst_dc_power":max(x["dc_power"] for x in reports),
   "worst_heldout_complex_error":max(x["heldout_complex_error_max"] for x in reports),
   "minimum_edge_amplitude":min(x["minimum_edge_amplitude"] for x in reports),
   "maximum_cross_amplitude":max(x["cross_amplitude_max"] for x in reports),
   "maximum_power_error":max(x["power_error_max"] for x in reports),
   "maximum_open_orders":max(x["open_orders_max"] for x in reports),
   "same_design_recentered_jones_change":float(max(perpol)),
   "gamma_pole_residual":pr["residual"],"gamma_pole_active_bound_count":sum(abs(x)>0 for x in pr["active_bounds"]),
   "E_doublet_rank_ratio":float(sv[-1]/sv[0]),"E_doublet_C4_representation_error":c4,
   "mode_residue_field_change":fieldchange,"maximum_band_root_residual":max(band_res),
   "maximum_band_prediction_error_in_linewidths":max(pred_err),
   "actual_vector_laplacian_error":image["complex_vector_relative_error"],
   "submitted_vector_output_error":image_error,"submitted_vector_input_error":input_error,
   "maxwell_solves":b.count,"wall_seconds":time.monotonic()-b.start}
def verify_history(history,files):
 entries=history.get("events",[]);digest=files["predictions"]["sha256"]
 saved=[x["sequence"] for x in entries if x.get("event")=="prediction_checkpoint" and x.get("sha256")==digest]
 validation=[x["sequence"] for x in entries if x.get("event")=="first_fullwave_validation"]
 return {"prediction_precedes_validation":history.get("schema")=="tenq-runner-history-v1" and bool(saved and validation and min(saved)<min(validation))}
