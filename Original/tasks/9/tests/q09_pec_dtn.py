"""Q09: full 2-D PEC Ez Maxwell scattering, discrete exact waveguide DtN.
Server-only scientific computation. Local inspection may AST-parse this file.
Time convention exp(-i omega t), c=mu=1, port width=1.
"""
import argparse, json, time, os, platform, hashlib
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu, eigs
from scipy.optimize import least_squares

PORTS=("left","bottom","right","top")
DEFAULT={"cavity_x":2.0,"cavity_y":2.0,"lead":1.5,
 "rods":[{"x":-.35,"y":.22,"r":.28,"epsilon":4.0},
         {"x":.38,"y":-.22,"r":.28,"epsilon":4.0}]}
class Budget:
    def __init__(self,max_calls,seconds):
        self.calls=0;self.max_calls=max_calls;self.start=time.monotonic();self.seconds=seconds
    def tick(self):
        if self.calls>=self.max_calls or time.monotonic()-self.start>self.seconds:
            raise RuntimeError("bounded_scientific_budget_exhausted")
        self.calls+=1

def circle_fraction(x,y,h,rod):
    # Gaussian area quadrature through each cell, no fitted dielectric profile.
    xi,wi=np.polynomial.legendre.leggauss(12)
    xx=x[:,None]+.5*h*xi[None,:]
    width=np.sqrt(np.maximum(0.,rod["r"]**2-(xx-rod["x"])**2))
    lo=np.maximum(y[:,None]-.5*h,rod["y"]-width)
    hi=np.minimum(y[:,None]+.5*h,rod["y"]+width)
    lengths=np.maximum(hi-lo,0.)
    lengths[np.abs(xx-rod["x"])>=rod["r"]]=0.
    return (lengths@wi)/(2*h)

def validate(g):
    if set(g)!={"cavity_x","cavity_y","lead","rods"}:raise ValueError("geometry_schema")
    if not all(np.isfinite(g[k]) for k in ("cavity_x","cavity_y","lead")):raise ValueError("nonfinite")
    if not (1.6<=g["cavity_x"]<=2.4 and 1.6<=g["cavity_y"]<=2.4 and 1.0<=g["lead"]<=2.5):raise ValueError("bounds")
    if not 1<=len(g["rods"])<=3:raise ValueError("rod_count")
    for r in g["rods"]:
        if set(r)!={"x","y","r","epsilon"} or not all(np.isfinite(v) for v in r.values()):raise ValueError("rod_schema")
        if not (.12<=r["r"]<=.42 and 1.5<=r["epsilon"]<=6):raise ValueError("rod_bounds")
        if abs(r["x"])+r["r"]>.5*g["cavity_x"]-.08 or abs(r["y"])+r["r"]>.5*g["cavity_y"]-.08:raise ValueError("wall_gap")
    for i,a in enumerate(g["rods"]):
        for b in g["rods"][i+1:]:
            if np.hypot(a["x"]-b["x"],a["y"]-b["y"])-a["r"]-b["r"]<.06:raise ValueError("rod_gap")

class Junction:
    def __init__(self,g,n):
        validate(g);self.g=g;self.n=n;self.h=h=1./n
        # Outer reference planes lie on the global grid. At least 1 width of straight lead.
        ex=np.ceil((.5*g["cavity_x"]+g["lead"])*n)/n
        ey=np.ceil((.5*g["cavity_y"]+g["lead"])*n)/n
        xs=np.arange(-round(ex*n),round(ex*n)+1)*h
        ys=np.arange(-round(ey*n),round(ey*n)+1)*h
        X,Y=np.meshgrid(xs,ys,indexing="xy")
        mask=((abs(X)<g["cavity_x"]/2-1e-10)&(abs(Y)<g["cavity_y"]/2-1e-10))|((abs(Y)<.5-1e-10)&(abs(X)<=ex+1e-10))|((abs(X)<.5-1e-10)&(abs(Y)<=ey+1e-10))
        self.mask=mask;self.X=X;self.Y=Y
        ids=np.full(mask.shape,-1,int);ids[mask]=np.arange(mask.sum());self.ids=ids
        self.x=X[mask];self.y=Y[mask];self.size=len(self.x)
        eps=np.ones(self.size)
        for rod in g["rods"]:eps+=(rod["epsilon"]-1)*circle_fraction(self.x,self.y,h,rod)
        self.eps=eps
        # -Laplacian with Dirichlet PEC sidewalls. Four exact leads are attached below.
        rows=list(np.arange(self.size));cols=list(np.arange(self.size));vals=[4./h**2]*self.size
        for di,dj in [(0,1),(1,0)]:
            ia=ids[:ids.shape[0]-di or None,:ids.shape[1]-dj or None]
            ib=ids[di:,dj:]
            ok=(ia>=0)&(ib>=0);a=ia[ok];b=ib[ok]
            rows.extend(a);cols.extend(b);vals.extend([-1/h**2]*len(a))
            rows.extend(b);cols.extend(a);vals.extend([-1/h**2]*len(a))
        self.L=sparse.coo_matrix((vals,(rows,cols)),shape=(self.size,self.size)).tocsc()
        self.port_ids=[ids[:,0][ids[:,0]>=0],ids[0,:][ids[0,:]>=0],
                       ids[:,-1][ids[:,-1]>=0],ids[-1,:][ids[-1,:]>=0]]
        if len({len(p) for p in self.port_ids})!=1:raise ValueError("port_grid_mismatch")
        m=len(self.port_ids[0]);j=np.arange(1,m+1)
        self.Q=np.sqrt(2/(m+1))*np.sin(np.pi*j[:,None]*j[None,:]/(m+1))
        self.cutoff=4/h**2*np.sin(np.pi*j/(2*(m+1)))**2
    def longitudinal(self,k):
        beta=np.sqrt(k*k-self.cutoff+0j)
        # Continue each open/closed channel from the real reference frequency.
        for j in range(len(beta)):
            if k.real*k.real<self.cutoff[j]:
                if beta[j].imag<0:beta[j]*=-1
            elif beta[j].real<0:beta[j]*=-1
        qh=2*np.arcsin(.5*self.h*beta)
        return qh,np.exp(1j*qh)
    def operator(self,k,incoming_ports=()):
        qh,lam=self.longitudinal(complex(k))
        rr=[];cc=[];vv=[]
        for p,ix in enumerate(self.port_ids):
            mode_lam=lam.copy()
            if p in incoming_ports:
                # Reverse propagating channels only, retain evanescent decay.
                mode_lam[0]=1/mode_lam[0]
            T=(self.Q*mode_lam)@self.Q.T/self.h**2
            rr.extend(np.repeat(ix,len(ix)));cc.extend(np.tile(ix,len(ix)));vv.extend(T.ravel())
        sigma=sparse.coo_matrix((vv,(rr,cc)),shape=self.L.shape).tocsc()
        A=self.L-sparse.diags(k*k*self.eps)-sigma
        return A,qh,lam
    def solve(self,k,budget,incident=None,field=False):
        budget.tick()
        A,qh,lam=self.operator(k)
        if not (self.cutoff[0]<k.real**2<self.cutoff[1]):raise ValueError("not_single_mode")
        # Discrete TE/TM-z energy flux through a grid face; h integrated in Q norm.
        flux=np.sin(qh[0])/(2*k)
        normalization=np.sqrt(flux)
        src=np.zeros((self.size,4),complex)
        for p,ix in enumerate(self.port_ids):
            src[ix,p]=self.Q[:,0]*(1/lam[0]-lam[0])/(self.h**2*normalization)
        lu=splu(A)
        if incident is None:
            sol=lu.solve(src)
            S=np.array([normalization*self.Q[:,0]@sol[ix,:] for ix in self.port_ids])-np.eye(4)
            residual=np.linalg.norm(A@sol-src)/np.linalg.norm(src)
            return (S,sol,residual) if field else (S,residual)
        incident=np.asarray(incident,complex)
        b=src@incident
        sol=lu.solve(b)
        outgoing=np.array([normalization*self.Q[:,0]@sol[ix] for ix in self.port_ids])-incident
        residual=np.linalg.norm(A@sol-b)/max(np.linalg.norm(b),1e-30)
        return outgoing,sol,residual
    def eigen_resonance(self,seed,budget,incoming=()):
        k=complex(seed);v=None;hist=[]
        mass=sparse.diags(self.eps)
        for it in range(18):
            budget.tick();A,_,_=self.operator(k)
            operator=A+sparse.diags(k*k*self.eps)
            vals,vecs=eigs(operator,k=3,M=mass,sigma=k*k,which="LM",tol=1e-9,maxiter=1000)
            roots=np.sqrt(vals);roots=np.where(roots.real<0,-roots,roots)
            idx=np.argmin(abs(roots-k));kn=roots[idx];v=vecs[:,idx]
            hist.append([float(kn.real),float(kn.imag)])
            if abs(kn-k)<1e-9:k=kn;break
            k=.4*k+.6*kn
        # Recompute actual nonlinear eigenproblem residual.
        A,_,_=self.operator(k,incoming)
        residual=np.linalg.norm(A@v)/max(np.linalg.norm(self.L@v),1e-30)
        return k,v,residual,hist

def metrics(S):
    _,s,vh=np.linalg.svd(S[:2,:2]);a=vh[-1].conj();a/=np.linalg.norm(a)
    a*=np.exp(-1j*np.angle(a[0]))
    return {"reflection_power":float(s[-1]**2),
      "unitarity_error":float(np.linalg.norm(S.conj().T@S-np.eye(4))),
      "reciprocity_error":float(np.linalg.norm(S-S.T)),
      "input_vector":[[float(x.real),float(x.imag)] for x in a],
      "single_port_reflections":[float(np.sum(abs(S[:2,j])**2)) for j in range(2)]},a

def encode(obj):
    if isinstance(obj,complex):return [obj.real,obj.imag]
    if isinstance(obj,np.generic):return obj.item()
    if isinstance(obj,np.ndarray):return obj.tolist()
    raise TypeError(type(obj).__name__)
def write(p,obj):p.write_text(json.dumps(obj,indent=2,default=encode,allow_nan=False)+"\n")



