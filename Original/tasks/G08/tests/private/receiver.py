import os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import time
import numpy as np
from scipy.special import jv
waves=np.array([1.51,1.53,1.55,1.57,1.59])
r=(np.arange(144)+.5)/8
angles=.5*np.arange(171)
pupil=.5+.5*np.cos(np.pi*np.clip((r-14)/4,0.,1.))


def measure(arg):
    import meep as mp
    mp.verbosity(0)
    V=mp.Vector3
    index,res=arg
    t0=time.monotonic()
    def block(d,width,z,height,n):
        return mp.Block(center=V(d,0,z),size=V(width,mp.inf,height),material=mp.Medium(index=n))
    G=[block(0,mp.inf,-4.,8.,1.444),block(0.,8.2,-4.,8.,1.449)]
    for d,width,h in index:
        if h>0:G.append(block(d,width,h/2,h,1.534))
    def profile(v):
        return float(np.exp(-((8.+v.x)/5.2)**2))
    pulse=mp.GaussianSource(frequency=1/1.55,fwidth=.23,cutoff=4)
    src=[mp.Source(pulse,component=c,center=V(8,0,-3),size=V(16),amplitude=u,amp_func=profile)
         for c,u in [(mp.Er,1.),(mp.Ep,1j)]]
    sim=mp.Simulation(dimensions=mp.CYLINDRICAL,m=1,cell_size=V(22,0,14),
        force_complex_fields=True,geometry=G,resolution=res,Courant=.5,
        sources=src,boundary_layers=[mp.PML(1.5)])
    probes=[V(float(x),0,2.5) for x in r]
    times=[];trace=[]
    def sample(s):
        times.append(s.meep_time())
        trace.append([s.get_field_point(c,v) for c in (mp.Er,mp.Ep) for v in probes])
    sim.run(mp.at_every(2*.5/res,sample),until=66.)
    sim.reset_meep()
    times=np.asarray(times)
    trace=np.array(trace)
    ph=np.exp(2j*np.pi*times[None,:]/waves[:,None])
    full=ph@trace
    early=ph[:,times<54]@trace[times<54]
    drift=np.linalg.norm(early-full)/np.linalg.norm(full)
    if not np.isfinite(drift):raise ValueError('invalid field')
    
    return full.reshape(len(waves),2,len(r)).transpose(0,2,1),drift

def acquire(index,res):
    with ProcessPoolExecutor(max_workers=int(os.environ.get('FIBER_WORKERS','7'))) as pool:
        raw,drift=zip(*pool.map(measure,[(j,res) for j in index]))
    return np.array(raw),np.array(drift)


def angular(fields,theta=None):
    phi=2*np.pi*np.arange(208)/208
    radial=(np.arange(144)+.5)/8
    w=radial*np.cos(.5*np.pi*np.clip((radial-14)/4.,0.,1.))**2
    q=np.sin(np.arange(171)*np.pi/360.) if theta is None else np.sin(np.deg2rad(theta))
    out=[]
    phase=np.stack([np.exp(1j*phi)*np.cos(phi),np.exp(1j*phi)*np.sin(phi)],axis=-1)
    for j,lam in enumerate([1.51,1.53,1.55,1.57,1.59]):
        arg=2*np.pi/lam*np.outer(q,radial)
        K=np.exp(-1j*arg[:,:,None]*np.cos(phi))@phase
        K*=w[None,:,None]*2./(208*8*5.2**2)
        R,P=fields[:,j,:,0],fields[:,j,:,1]
        out.append(np.stack((R@K[:,:,0].T-P@K[:,:,1].T,R@K[:,:,1].T+P@K[:,:,0].T),axis=-1))
    F=np.stack(out,axis=1)
    return F,(abs(F[...,0])**2+(1-q*q)*abs(F[...,1])**2)*.5
