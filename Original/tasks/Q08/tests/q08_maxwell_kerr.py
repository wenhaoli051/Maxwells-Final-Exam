"""Q08 2D TE silicon-bar / finite glass slab Maxwell-Kerr author reference.
Scalar electric component is exact for z-invariant TE geometry, not a TCMT surrogate.
Convention exp(-i omega t), h=c=1. Dielectric law eps=eps_linear+chi*|u|^2.
Scientific evaluation is restricted to Linux servers; local AST checking is safe.
"""
import argparse,json,platform,time,hashlib
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu,eigs
PERIOD=1.25;NS=3.575;NG=1.5
GEOMETRY={"bar_height":1.0,"bar_width":.5,"period":1.25,"glass_thickness":.5,
 "bar_index":NS,"glass_index":NG,"exterior_index_top":1.0,"exterior_index_bottom":1.0,
 "interpretation":"Finite glass slab of b=0.5h, air below; no absorbing material"}
class Budget:
 def __init__(self,maxcalls,seconds):self.count=0;self.limit=maxcalls;self.seconds=seconds;self.start=time.monotonic()
 def tick(self):
  if self.count>=self.limit or time.monotonic()-self.start>self.seconds:raise RuntimeError("scientific_budget_exhausted")
  self.count+=1
def enc(v):
 if isinstance(v,np.ndarray):return v.tolist()
 if isinstance(v,np.generic):return v.item()
 if isinstance(v,complex):return [v.real,v.imag]
 raise TypeError(type(v).__name__)
def put(p,v):p.write_text(json.dumps(v,indent=2,default=enc,allow_nan=False)+"\n")
def cellfraction(x,h,a,b):return np.clip((np.minimum(x+h/2,b)-np.maximum(x-h/2,a))/h,0,1)

class Grating:
 def __init__(self,n=40,q=0.,pad=1.0):
  self.n=n;self.q=q;self.pad=pad;self.dy=dy=PERIOD/n;self.dz=dz=dy
  self.y=(np.arange(n)+.5)*dy-PERIOD/2
  nz=int(round((1.5+2*pad)/dz));self.z=-.5-pad+(np.arange(nz)+.5)*dz
  self.nz=nz;Y,Z=np.meshgrid(self.y,self.z,indexing="xy")
  bar=cellfraction(Y,dy,-.25,.25)*cellfraction(Z,dz,0,1)
  glass=cellfraction(Z,dz,-.5,0)
  self.chi=bar.ravel();self.eps=(1+(NS**2-1)*bar+(NG**2-1)*glass).ravel()
  self.N=n*nz;self.weights=np.ones(self.N)*dy*dz
  self.orders=np.rint(np.fft.fftfreq(n)*n).astype(int);self.i0=0
  self.Q=np.exp(1j*self.y[:,None]*(q+2*np.pi*self.orders[None,:]/PERIOD))/np.sqrt(n)
  self.cutoff=4/dy**2*np.sin((q+2*np.pi*self.orders/PERIOD)*dy/2)**2
  dx=sparse.diags([-np.ones(n-1)/dy**2,np.full(n,2/dy**2),-np.ones(n-1)/dy**2],[-1,0,1],shape=(n,n),dtype=complex).tolil()
  dx[0,-1]=-np.exp(-1j*q*PERIOD)/dy**2;dx[-1,0]=-np.exp(1j*q*PERIOD)/dy**2
  dzmat=sparse.diags([-np.ones(nz-1)/dz**2,np.full(nz,2/dz**2),-np.ones(nz-1)/dz**2],[-1,0,1])
  self.L=(sparse.kron(sparse.eye(nz),dx.tocsc())+sparse.kron(dzmat,sparse.eye(n))).tocsc()
  self.bottom=np.arange(n);self.top=np.arange((nz-1)*n,nz*n)
 def port(self,k):
  beta=np.sqrt(k*k-self.cutoff+0j)
  for j in range(len(beta)):
   if k.real*k.real<self.cutoff[j]:
    if beta[j].imag<0:beta[j]*=-1
   elif beta[j].real<0:beta[j]*=-1
  qz=2*np.arcsin(.5*self.dz*beta);lam=np.exp(1j*qz)
  return qz,lam
 def operator(self,k):
  qz,lam=self.port(complex(k))
  T=(self.Q*lam)@self.Q.conj().T/self.dz**2
  ix=np.r_[self.bottom,self.top]
  rr=np.r_[np.repeat(self.bottom,self.n),np.repeat(self.top,self.n)]
  cc=np.r_[np.tile(self.bottom,self.n),np.tile(self.top,self.n)]
  sigma=sparse.coo_matrix((np.r_[T.ravel(),T.ravel()],(rr,cc)),shape=(self.N,self.N)).tocsc()
  A=self.L-sparse.diags(k*k*self.eps)-sigma
  rhs=np.zeros((self.N,2),complex)
  incoming=self.Q[:,0]*np.sqrt(self.n)
  rhs[self.top,0]=incoming*(1/lam[0]-lam[0])/self.dz**2
  rhs[self.bottom,1]=incoming*(1/lam[0]-lam[0])/self.dz**2
  return A,rhs,qz
 def power(self,k,u,amplitude,from_top=True):
  qz,_=self.port(complex(k))
  flux=self.dy*np.maximum(np.real(np.sin(qz)/self.dz),0)/(2*k)
  input_power=flux[0]*self.n*abs(amplitude)**2
  at=self.Q.conj().T@u[self.top];ab=self.Q.conj().T@u[self.bottom]
  if from_top:at[0]-=amplitude*np.sqrt(self.n)
  else:ab[0]-=amplitude*np.sqrt(self.n)
  pp=np.r_[flux*abs(at)**2,flux*abs(ab)**2]
  return {"top_power":float(np.sum(pp[:self.n])/input_power),
          "bottom_power":float(np.sum(pp[self.n:])/input_power),
          "power_error":float(abs(np.sum(pp)/input_power-1)),
          "all_port_powers":pp/input_power,
          "open_orders_each_side":int(np.count_nonzero(flux>1e-12)),
          "input_power_dimensionless":float(input_power)}
 def linear(self,k,budget):
  budget.tick();A,rhs,qz=self.operator(k);u=splu(A).solve(rhs)
  res=float(np.linalg.norm(A@u-rhs)/np.linalg.norm(rhs))
  return u,res
 def norm(self,v):
  energy=float(np.sum(self.eps*abs(v)**2*self.weights))
  return v/np.sqrt(energy)
 def pole(self,seed,budget):
  k=complex(seed);M=sparse.diags(self.eps);history=[];v=None
  for it in range(24):
   budget.tick();A,_,_=self.operator(k)
   vals,vs=eigs(A+sparse.diags(k*k*self.eps),M=M,k=4,sigma=k*k,tol=2e-10,maxiter=1000)
   roots=np.sqrt(vals);roots=np.where(roots.real<0,-roots,roots)
   j=int(np.argmin(abs(roots-k)));kn=roots[j];v=vs[:,j]
   history.append([float(kn.real),float(kn.imag)])
   if abs(kn-k)<2e-10:k=kn;break
   k=.35*k+.65*kn
  A,_,_=self.operator(k);res=float(np.linalg.norm(A@v)/max(np.linalg.norm(self.L@v),1e-30))
  v=self.norm(v);v*=np.exp(-1j*np.angle(v[np.argmax(abs(v))]))
  return k,v,res,history
 def newton(self,k,amplitude,initial,budget,tol=2e-8):
  A,rhs,_=self.operator(k);b=amplitude*rhs[:,0];u=initial.copy()
  scale=max(np.linalg.norm(b),1e-30);hist=[]
  def residual(x):return A@x-k*k*self.chi*abs(x)**2*x-b
  for it in range(32):
   F=residual(u);r=float(np.linalg.norm(F)/scale);hist.append(r)
   if r<tol:return u,True,hist
   xr,xi=u.real,u.imag;g=k*k*self.chi
   J=sparse.bmat([[A.real-sparse.diags(g*(3*xr*xr+xi*xi)),-A.imag-sparse.diags(2*g*xr*xi)],
                 [A.imag-sparse.diags(2*g*xr*xi),A.real-sparse.diags(g*(xr*xr+3*xi*xi))]],format="csc")
   budget.tick();step=splu(J).solve(-np.r_[F.real,F.imag]);du=step[:self.N]+1j*step[self.N:]
   accepted=False
   for fraction in [1.,.5,.25,.125,.0625,.03125,.015625,.0078125]:
    trial=u+fraction*du
    if np.linalg.norm(residual(trial))<np.linalg.norm(F):
     u=trial;accepted=True;break
   if not accepted:return u,False,hist
  return u,False,hist

def linear_stage(a,out,budget):
 zero=Grating(a.n,0,a.pad);records=[]
 for name,seed in [("bic1",2.567),("bic2",4.390)]:
  k,v,res,hist=zero.pole(seed-1e-8j,budget)
  J=float(np.sum(zero.chi*abs(v)**4*zero.weights))
  frac=float(np.sum(zero.eps*abs(v)**2*zero.chi*zero.weights))
  np.savez_compressed(out/(name+".npz"),field=v,epsilon=zero.eps,chi=zero.chi,y=zero.y,z=zero.z)
  records.append({"name":name,"pole":[k.real,k.imag],"residual":res,"J":J,
     "silicon_weighted_energy_fraction":frac,"history":hist})
 put(out/"bic_modes.json",records)
 qrecords=[]
 for name,seed,theta in [("main2deg",records[0]["pole"][0],2.),("main4deg",records[0]["pole"][0],4.),
                          ("control04deg",records[1]["pole"][0],.4)]:
  q=seed*np.sin(np.deg2rad(theta));G=Grating(a.n,q,a.pad)
  k,v,res,hist=G.pole(seed-1e-4j,budget);gamma=-k.imag
  if gamma<=0 or gamma>.1:raise RuntimeError("unphysical_or_wrong_pole_"+name)
  xs=np.array([-6.,-3.,0.,3.,6.]);modal=[];spectra=[];fields=[]
  for delta in xs*gamma:
   u,r=G.linear(k.real+delta,budget)
   projection=np.sum(G.eps*v.conj()*u[:,0]*G.weights)
   modal.append(projection);fields.append(u[:,0])
   spectra.append({"k":float(k.real+delta),"projection":[projection.real,projection.imag],
        "residual":r,**G.power(k.real+delta,u[:,0],1.)})
  # Linear-only residue/background identification, before nonlinear solves.
  design=np.column_stack([1/(gamma-1j*xs*gamma),np.ones(len(xs)),xs*gamma])
  coeff=np.linalg.lstsq(design,np.array(modal),rcond=None)[0]
  error=float(np.linalg.norm(design@coeff-modal)/np.linalg.norm(modal))
  jindex=0 if name.startswith("main") else 1
  J=records[jindex]["J"];beta=.5*J;eta=k.real*beta
  np.savez_compressed(out/(name+".npz"),field=v,epsilon=G.eps,chi=G.chi,y=G.y,z=G.z,
    linear_fields=np.stack(fields),linear_fit=coeff,weights=G.weights)
  qrecords.append({"name":name,"theta_deg_reference":theta,"q":q,"pole":[k.real,k.imag],
    "gamma":gamma,"pole_residual":res,"J_from_bic":J,"beta":beta,"eta":eta,
    "drive_residue":[coeff[0].real,coeff[0].imag],"linear_modal_fit_error":error,
    "spectra":spectra,"history":hist,"normalization":"sum eps*abs(v)^2*dy*dz=1; exterior tail pad convergence pending"})
 put(out/"quasibic.json",qrecords)
 chosen=qrecords[1] # 4 deg is the fixed pilot main choice, not postselected on nonlinear success.
 put(out/"linear_prediction_input.json",{"geometry":GEOMETRY,"n":a.n,"pad":a.pad,"mode":chosen,
    "mode_file":"main4deg.npz","status":"linear_only_before_nonlinear_validation"})
 return {"status":"linear_candidate_requires_grid_and_padding_convergence","modes":records,
         "quasimodes":[{k:v for k,v in r.items() if k not in ("spectra","history")} for r in qrecords]}

def stability(b,gamma,delta,eta,beta):
 x,y=b.real,b.imag;r2=abs(b)**2;D=delta+eta*r2
 mass=np.eye(2)+beta*(r2*np.eye(2)+2*np.outer([x,y],[x,y]))
 jac=np.array([[-gamma-2*eta*x*y,-D-2*eta*y*y],[D+2*eta*x*x,-gamma+2*eta*x*y]])
 eig=np.linalg.eigvals(np.linalg.solve(mass,jac))
 return [[float(z.real),float(z.imag)] for z in eig],bool(np.max(eig.real)<0)

def nonlinear_stage(a,out,budget):
 parent=Path(a.linear).resolve();d=json.loads((parent/"linear_prediction_input.json").read_text());mode=d["mode"]
 G=Grating(d["n"],mode["q"],d["pad"]);data=np.load(parent/d["mode_file"])
 v=data["field"];gamma=mode["gamma"];eta=mode["eta"];beta=mode["beta"]
 drive=complex(*mode["drive_residue"]);delta=-3.5*gamma;k=mode["pole"][0]+delta
 xfold=np.array([(-2*delta-np.sqrt(delta*delta-3*gamma*gamma))/(3*eta),
                 (-2*delta+np.sqrt(delta*delta-3*gamma*gamma))/(3*eta)])
 Ifold=xfold*(gamma*gamma+(delta+eta*xfold)**2)/abs(drive)**2
 lo,hi=sorted(Ifold);intensities=np.linspace(lo*1.02,hi*.98,6)
 predictions=[];branch=[]
 lin,_=G.linear(k,budget);b_lin=np.sum(G.eps*v.conj()*lin[:,0]*G.weights)
 for idx,I in enumerate(intensities):
  roots=np.roots([eta*eta,2*delta*eta,delta*delta+gamma*gamma,-I*abs(drive)**2])
  realroots=sorted([z.real for z in roots if abs(z.imag)<1e-7*max(abs(z.real),1e-20) and z.real>0])
  for j,x in enumerate(realroots):
   bm=drive*np.sqrt(I)/(gamma-1j*(delta+eta*x));ev,stable=stability(bm,gamma,delta,eta,beta)
   predictions.append({"intensity":float(I),"x":float(x),"branch":j,"modal_amplitude":[bm.real,bm.imag],
      "tcmt_jacobian_eigenvalues":ev,"tcmt_stable":stable})
 # Predictions are committed before any nonlinear spatial branch solve.
 put(out/"predictions_before_fullwave.json",{"k":k,"delta":delta,"gamma":gamma,"eta":eta,"beta":beta,
    "fold_modal_powers":xfold,"fold_incident_amplitude_squared":Ifold,"predictions":predictions,
    "fit_sources":"linear quasi-BIC scattering and normalized Gamma BIC field only",
    "physical_incident_intensity_W_m2":"I_dimless/(2*n_s^2*n2_SI), n2_SI=5e-18",
    "stability_scope":"original derivative-form single-mode TCMT only"})
 for idx,pred in enumerate(predictions):
  I=pred["intensity"];bm=complex(*pred["modal_amplitude"])
  initial=np.sqrt(I)*(lin[:,0]-v*b_lin)+v*bm
  u,ok,hist=G.newton(k,np.sqrt(I),initial,budget)
  modal=np.sum(G.eps*v.conj()*u*G.weights)
  power=G.power(k,u,np.sqrt(I))
  row={"id":idx,**pred,"converged":ok,"newton_residuals":hist,
       "actual_modal_power":float(abs(modal)**2),"actual_modal_amplitude":[modal.real,modal.imag],
       "max_nonlinear_epsilon_shift":float(np.max(G.chi*abs(u)**2)),**power}
  branch.append(row)
  np.savez_compressed(out/("field_%03d.npz"%idx),u=u,y=G.y,z=G.z,epsilon=G.eps,chi=G.chi,
    incident_amplitude_squared=I,k=k,q=G.q)
 put(out/"spatial_branches.json",branch)
 grouped=[]
 for I in intensities:
  group=[r for r in branch if abs(r["intensity"]-I)<1e-12*max(I,1e-30)]
  values=[r["actual_modal_power"] for r in group if r["converged"]]
  distinct=len(values)==3 and min(np.diff(sorted(values)))>.03*max(values)
  grouped.append({"intensity":float(I),"three_distinct_roots":bool(distinct),
       "converged_count":len(values),"maximum_power_error":max(r["power_error"] for r in group)})
 return {"status":"nonlinear_spatial_candidates_require_grid_convergence_and_review",
    "frequency":k,"branch_checks":grouped,"stationary_solution_count":len(branch),
    "three_branch_points":sum(g["three_distinct_roots"] for g in grouped),
    "full_spatial_dynamic_stability_claimed":False}

