"""Independent block Green-function solution of the open, matched discrete waveguide."""

import numpy as np
from scipy.linalg import solve

from waveguide import boundary_observables, channels


def recursive_fields(guide,frequency):
    modes,phase,velocity=channels(guide,frequency)
    nx,ny=guide.epsilon.shape
    n=guide.controllable
    alpha=(2*np.pi*frequency*guide.h)**2
    lateral=-np.diag(np.ones(ny-1),1)-np.diag(np.ones(ny-1),-1)
    sigma=(modes*phase)@modes.T
    identity=np.eye(ny,dtype=complex)
    far_stack=np.empty((nx,ny,ny),complex)
    block=lateral+np.diag(4-alpha*guide.epsilon[-1])-sigma
    far_stack[-1]=solve(block,identity,assume_a="gen",check_finite=False)
    for j in range(nx-2,-1,-1):
        block=lateral+np.diag(4-alpha*guide.epsilon[j])-far_stack[j+1]
        if j==0:
            block=block-sigma
        far_stack[j]=solve(block,identity,assume_a="gen",check_finite=False)
    u=np.empty((nx,ny,n),complex)
    injection=-1j*modes[:,:n]*np.sqrt(8*np.pi*frequency*velocity[:n])
    u[0]=far_stack[0]@injection
    for j in range(1,nx):
        u[j]=far_stack[j]@u[j-1]
    r,t,flux=boundary_observables(u,modes,velocity,frequency)
    return {"fields":u,"r":r,"t":t,"unitarity_error":flux,"nprop":len(velocity)}
