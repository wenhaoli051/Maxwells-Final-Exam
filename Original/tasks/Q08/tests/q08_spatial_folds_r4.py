"""Q08 spatial folds via modal-power continuation of full nonlinear Helmholtz.
The modal power is a continuation coordinate, not a substituted field ansatz.
"""
import argparse,json,platform,time,hashlib
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.optimize import minimize_scalar
from q08_maxwell_kerr import Grating,Budget,put
from q08_linear_spatial_r3 import prepare

def power_continuation(G,k,x,mode,v,linear,budget):
 gamma=mode["gamma"];beta=mode["beta"];eta=k*beta;delta=k-mode["pole"][0]
 drive=complex(*mode["drive_residue"])
 A=float(np.sqrt(x*(gamma*gamma+(delta+eta*x)**2))/abs(drive))
 bm=drive*A/(gamma-1j*(delta+eta*x))
 cproj=G.eps*v.conj()*G.weights
 bl=cproj@linear;u=A*(linear-v*bl)+v*bm
 H,rhs,_=G.operator(k);src=rhs[:,0];hist=[]
 def values(uu,aa):
  F=H@uu-k*k*G.chi*abs(uu)**2*uu-aa*src
  bb=cproj@uu;cc=(abs(bb)**2-x)/x
  rr=float(np.linalg.norm(F)/max(np.linalg.norm(aa*src),1e-30))
  return F,bb,cc,rr+abs(cc)
 for it in range(26):
  F,bb,cc,merit=values(u,A);hist.append(float(merit))
  if merit<3e-9:break
  xr,xi=u.real,u.imag;g=k*k*G.chi
  Jac=sparse.bmat([[H.real-sparse.diags(g*(3*xr*xr+xi*xi)),-H.imag-sparse.diags(2*g*xr*xi)],
      [H.imag-sparse.diags(2*g*xr*xi),H.real-sparse.diags(g*(xr*xr+3*xi*xi))]],format="csc")
  grad=np.r_[2*np.real(bb.conjugate()*cproj),-2*np.imag(bb.conjugate()*cproj)]/x
  budget.tick();lu=splu(Jac);sol=lu.solve(np.column_stack([-np.r_[F.real,F.imag],np.r_[src.real,src.imag]]))
  u0,ua=sol[:,0],sol[:,1];den=grad@ua
  if abs(den)<1e-18:raise RuntimeError("continuation_bordered_jacobian_degenerate")
  dA=float((-cc-grad@u0)/den);duvec=u0+ua*dA;du=duvec[:G.N]+1j*duvec[G.N:]
  accepted=False
  for scale in [1.,.5,.25,.125,.0625,.03125,.015625]:
   if A+scale*dA<=0:continue
   if values(u+scale*du,A+scale*dA)[3]<merit:
    u+=scale*du;A+=scale*dA;accepted=True;break
  if not accepted:raise RuntimeError("continuation_linesearch_failed")
 F,bb,cc,merit=values(u,A)
 return u,A,{"target_modal_power":x,"actual_modal_power":float(abs(bb)**2),
  "incident_amplitude_squared":float(A*A),"constraint_relative_error":float(abs(cc)),
  "helmholtz_relative_residual":float(np.linalg.norm(F)/np.linalg.norm(A*src)),
  "history":hist,**G.power(k,u,A)}

