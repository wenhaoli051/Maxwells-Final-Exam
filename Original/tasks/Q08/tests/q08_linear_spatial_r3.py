"""Q08 corrected BIC control, precommitted linear prediction, spatial Kerr roots.
Each mesh predicts independently; absolute operating frequencies are not claimed fixed
under refinement. No coefficient is fitted to nonlinear solutions.
"""
import argparse,hashlib,json,platform,time
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from q08_maxwell_kerr import Grating,Budget,put,GEOMETRY,nonlinear_stage
from q08_symmetry_grid_r2 import odd_bic

def prepare(n,pad,out,budget):
 out.mkdir();Z=Grating(n,0.,pad);records=[];fields=[]
 for label,seed in [("main_bic",2.63),("control_bic",4.22)]:
  k,v,r=odd_bic(Z,seed,budget);r["label"]=label;records.append(r);fields.append(v)
  np.savez_compressed(out/(label+".npz"),field=v,epsilon=Z.eps,chi=Z.chi,y=Z.y,z=Z.z)
 put(out/"bic_modes.json",records);modes=[]
 for label,bi,q in [("main",0,.18350675425530039),("control",1,records[1]["k"]*np.sin(np.deg2rad(.4)))]:
  G=Grating(n,q,pad);k,v,res,history=G.pole(records[bi]["k"]-1e-4j,budget);gamma=-k.imag
  if not 1e-9<gamma<.1:raise RuntimeError("wrong_quasibic_pole")
  xs=np.array([-6.,-3.,0.,3.,6.]);proj=[];spectra=[];ff=[]
  for x in xs:
   kk=k.real+x*gamma;u,rr=G.linear(kk,budget)
   a=np.sum(G.eps*v.conj()*u[:,0]*G.weights);proj.append(a);ff.append(u[:,0])
   spectra.append({"k":kk,"projection":[a.real,a.imag],"residual":rr,**G.power(kk,u[:,0],1.)})
  X=np.column_stack([1/(gamma-1j*xs*gamma),np.ones(len(xs)),xs*gamma])
  coeff=np.linalg.lstsq(X,np.array(proj),rcond=None)[0]
  J=records[bi]["J"];beta=J/2;operation_k=k.real-3.5*gamma;eta=operation_k*beta
  record={"name":label,"q":q,"pole":[k.real,k.imag],"pole_residual":res,"gamma":gamma,
   "J_from_bic":J,"beta":beta,"eta":eta,"eta_frequency":operation_k,
   "drive_residue":[coeff[0].real,coeff[0].imag],
   "linear_modal_fit_error":float(np.linalg.norm(X@coeff-proj)/np.linalg.norm(proj)),
   "silicon_energy_fraction":records[bi]["silicon_energy_fraction"],
   "spectra":spectra,"mode_file":label+".npz"}
  np.savez_compressed(out/record["mode_file"],field=v,epsilon=G.eps,chi=G.chi,y=G.y,z=G.z,
      linear_fields=np.stack(ff),linear_fit=coeff,weights=G.weights)
  # The comparative threshold is a linear-model prediction, not a nonlinear fit.
  delta=-3.5*gamma
  xf=np.array([(-2*delta-np.sqrt(delta**2-3*gamma**2))/(3*eta),
               (-2*delta+np.sqrt(delta**2-3*gamma**2))/(3*eta)])
  record["predicted_fold_incident_amplitude_squared"]=(xf*(gamma**2+(delta+eta*xf)**2)/abs(coeff[0])**2).tolist()
  modes.append(record)
 put(out/"linear_modes_prediction.json",modes)
 put(out/"linear_prediction_input.json",{"geometry":GEOMETRY,"n":n,"pad":pad,"mode":modes[0],
   "mode_file":"main.npz","status":"committed_linear_only_before_any_nonlinear_solve",
   "frequency_refinement":"mode-relative detuning held fixed; actual absolute frequencies reported"})
 return modes
