"""Independent split-step weak-guidance beam propagation and FD endpoint basis."""

import numpy as np

from cross_sections import Slice, input_output_ports, setup_grid, transfer_stats
from lantern_geometry import END, N_BG, N_JACKET, refractive_index, taper_ratio


def average_epsilon(design,scale,grid):
    x,y,dx=grid["x"],grid["y"],grid["dx"]
    vals=[refractive_index(design,scale,x+i*dx/4,y+j*dx/4)**2 for i in (-1,1) for j in (-1,1)]
    return np.mean(vals,axis=0)


def fd_slice(design,scale,wl,grid,retained=12):
    from scipy import sparse
    from scipy.sparse.linalg import eigsh, splu, LinearOperator

    n=grid["count"]
    x=grid["dx"]
    k=2*np.pi/wl
    ne=max(design.indices)+.001
    ep=average_epsilon(design,scale,grid)
    d=sparse.diags([-np.ones(n-1),2*np.ones(n),-np.ones(n-1)],(-1,0,1),shape=(n,n),format="csc")/x**2
    mat=(sparse.kronsum(d,d,format="csc")+sparse.diags((k*k*(ne*ne-ep)).ravel(),format="csc")).tocsc()
    lu=splu(mat)
    aux=LinearOperator(mat.shape,matvec=lu.solve)
    val,vec=eigsh(mat,k=retained,sigma=0,OPinv=aux,which="LM",tol=1e-10,v0=np.random.default_rng(811).normal(size=n*n))
    order=np.argsort(val)
    beta=np.sqrt(k*k*ne*ne-val[order])
    return Slice(scale,beta,vec[:,order],n*n,0)


def device(design,wl,length,*,box=23.5,count=152,max_step=.35):
    from scipy.fft import dstn,idstn

    grid=setup_grid(box,count)
    first=fd_slice(design,1.,wl,grid)
    last=fd_slice(design,END,wl,grid)
    port=input_output_ports(design,first,last,wl,grid)
    n=count
    u=(first.functions@port["input"]).reshape(n,n,3)
    k=2*np.pi/wl
    bref=k*N_JACKET
    q=np.pi*np.arange(1,n+1)/((n+1)*grid["dx"])
    discrete_q=2*np.sin(q*grid["dx"]/2)/grid["dx"]
    lap=-(discrete_q[:,None]**2+discrete_q[None,:]**2)/(2*bref)
    rad=np.maximum(abs(grid["x"]),abs(grid["y"]))/(box*.81)-1.
    absorb=(np.maximum(rad,0)/(.19/.81))**4*.045
    n_steps=int(np.ceil(length/max_step))
    dz=length/n_steps
    green=np.exp(1j*dz*lap)[:,:,None]
    cumulative=[]
    for j in range(n_steps):
        s=taper_ratio((j+.5)/n_steps,design.alpha)
        eps=average_epsilon(design,s,grid)
        thick=np.exp(.5*dz*(1j*k*k*(eps-N_JACKET*N_JACKET)/(2*bref)-absorb))
        u=thick[:,:,None]*u
        u=idstn(green*dstn(u,axes=(0,1),norm="ortho",workers=1),axes=(0,1),norm="ortho",workers=1)
        u=thick[:,:,None]*u
        if j==n_steps-1 or (j+1)%max(n_steps//10,1)==0:
            cumulative.append(np.sum(abs(u)**2,axis=(0,1)))
    coeff=last.functions.conj().T@u.reshape(n*n,3)
    matrix=None if port["output"] is None else port["output"].conj().T@coeff
    if matrix is not None and np.linalg.norm(matrix,2)>1+1e-8:
        raise RuntimeError("BPM guidance submatrix violates passive power inequality.")
    return {"T":matrix,"ports":port,"stats":transfer_stats(matrix),"remaining":np.array(cumulative),
            "zsteps":n_steps,"x":grid["x"],"y":grid["y"],"output_field":u,
            "beta_in":first.beta,"beta_out":last.beta,"unabsorbed":np.sum(abs(u)**2,axis=(0,1))}
