"""Q09 independent bounded follow-up; imports the frozen structural solver.
All physics is server-only. Report evidence, never declare benchmark release.
"""
import argparse, hashlib, json, platform, time
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import eigs
from scipy.optimize import root
from q09_pec_dtn import Junction, Budget, metrics, write, PORTS

def jsoncopy(v):return json.loads(json.dumps(v))
def eigpole(J,seed,budget):
    """Newton correction of an actual outgoing Maxwell nonlinear eigenproblem.
    A is complex symmetric; v.T (not v.H) is its algebraic left vector.
    """
    k=complex(seed);history=[];v=None
    for it in range(22):
        budget.tick();A,_,_=J.operator(k)
        vals,vecs=eigs(A,k=3,sigma=0.,which="LM",tol=2e-10,maxiter=1200)
        ix=int(np.argmin(abs(vals)));mu=vals[ix];v=vecs[:,ix]
        res=float(np.linalg.norm(A@v)/max(np.linalg.norm(J.L@v),1e-30))
        history.append({"k":[k.real,k.imag],"mu":[mu.real,mu.imag],"residual":res})
        if res<2e-10:break
        step=2e-5
        Ap,_,_=J.operator(k+step);Am,_,_=J.operator(k-step)
        derivative=(v@((Ap-Am)@v))/(2*step*(v@v))
        if abs(derivative)<1e-10:raise RuntimeError("pole_derivative_degenerate")
        dk=mu/derivative
        if abs(dk)>.22:dk*=.22/abs(dk)
        k-=dk
        if not (3.2<k.real<6.1 and -.9<k.imag<.02):
            raise RuntimeError("pole_left_declared_search_box")
    A,_,_=J.operator(k)
    res=float(np.linalg.norm(A@v)/max(np.linalg.norm(J.L@v),1e-30))
    norm=np.sqrt(np.sum(J.eps*abs(v)**2)*J.h**2);v/=norm
    return k,v,res,history



