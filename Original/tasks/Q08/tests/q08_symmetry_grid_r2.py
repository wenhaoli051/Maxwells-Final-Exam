"""Q08 symmetry-resolved BIC and same-geometry convergence diagnostic."""
import argparse,hashlib,json,platform,time
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import eigsh
from q08_maxwell_kerr import Grating,Budget,put,linear_stage,nonlinear_stage
def odd_bic(G,seed,budget):
    if G.n%2:raise ValueError("even_n_required")
    half=G.n//2;cols=[];rows=[];vals=[]
    for iz in range(G.nz):
        for j in range(half):
            c=iz*half+j
            rows.extend([iz*G.n+j,iz*G.n+(G.n-1-j)])
            cols.extend([c,c]);vals.extend([1/np.sqrt(2),-1/np.sqrt(2)])
    P=sparse.coo_matrix((vals,(rows,cols)),shape=(G.N,G.N//2)).tocsc()
    M=(P.T@sparse.diags(G.eps)@P).tocsc();k=float(seed);history=[]
    for it in range(22):
        budget.tick();A,_,_=G.operator(k);B=(P.T@(A+sparse.diags(k*k*G.eps))@P).real.tocsc()
        eigen,vs=eigsh(B,k=4,M=M,sigma=k*k,which="LM",tol=2e-10,maxiter=1000)
        roots=np.sqrt(np.maximum(eigen,0));ii=int(np.argmin(abs(roots-k)));kn=float(roots[ii]);v=P@vs[:,ii]
        history.append(kn)
        if abs(kn-k)<2e-10:k=kn;break
        k=.35*k+.65*kn
    A,_,_=G.operator(k);v=G.norm(v.astype(complex))
    r=float(np.linalg.norm(A@v)/np.linalg.norm(G.L@v))
    J=float(np.sum(G.chi*abs(v)**4*G.weights))
    energy=float(np.sum(G.eps*G.chi*abs(v)**2*G.weights))
    parity=float(np.linalg.norm(v.reshape(G.nz,G.n)+v.reshape(G.nz,G.n)[:,::-1])/np.linalg.norm(v))
    return k,v,{"k":k,"maxwell_residual":r,"J":J,"silicon_energy_fraction":energy,
       "odd_parity_residual":parity,"below_first_exterior_diffraction":bool(k*k<G.cutoff[1]),"history":history}
