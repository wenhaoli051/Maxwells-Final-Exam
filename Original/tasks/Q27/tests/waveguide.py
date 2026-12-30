"""Two-dimensional scalar Maxwell waveguide with exact discrete radiation boundaries."""

from dataclasses import dataclass
from functools import cached_property
import hashlib
import json

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu


@dataclass(frozen=True)
class Guide:
    width: float = 9.0
    length: float = 24.0
    h: float = .125
    seed: int = 409
    disorder: float = .78
    feature: float = .245
    controllable: int = 13

    @cached_property
    def coordinates(self):
        nx, ny = round(self.length/self.h), round(self.width/self.h)-1
        if nx<12 or ny<10 or abs(self.width/self.h-round(self.width/self.h))>1e-10:
            raise ValueError('Waveguide width must have a matched Dirichlet lattice')
        return np.arange(nx)*self.h, (1+np.arange(ny))*self.h

    @cached_property
    def epsilon(self):
        x, y = self.coordinates
        # A realization is defined in physical coordinates before either grid is chosen.
        rng=np.random.default_rng(self.seed)
        offset=rng.uniform(.08,.16,2)
        n_cells=(int(np.ceil(48/self.feature))+3,int(np.ceil(self.width/self.feature))+3)
        material=rng.uniform(-1,1,n_cells)
        cell_x=np.floor((x+offset[0])/self.feature).astype(int)
        cell_y=np.floor((y+offset[1])/self.feature).astype(int)
        eps=1+self.disorder*material[np.ix_(cell_x,cell_y)]
        # Feed and exit collars are fixed in physical units for all lengths and resolutions.
        eps[(x<.50)|(x>=self.length-.50),:]=1.
        if np.min(eps)<=0 or not np.isfinite(eps).all():
            raise ValueError('The dielectric map is not passive and positive')
        return eps

    @cached_property
    def sine(self):
        ny=len(self.coordinates[1])
        k=np.arange(1,ny+1)*np.pi/(ny+1)
        return np.sqrt(2/(ny+1))*np.sin(np.arange(1,ny+1)[:,None]*k[None,:]), k

    def case_identity(self):
        params={k:getattr(self,k) for k in ('width','length','h','seed','disorder','feature','controllable')}
        return hashlib.sha256(json.dumps(params,sort_keys=True,separators=(',',':')).encode()+self.epsilon.astype('<f8').tobytes()).hexdigest()


def channels(guide, frequency):
    modes, ky=guide.sine
    kh=2*np.pi*frequency*guide.h
    c=2-np.cos(ky)-kh**2/2
    propagating=np.flatnonzero(np.abs(c)<1-1e-10)
    if len(propagating)<guide.controllable or not np.array_equal(propagating,np.arange(len(propagating))):
        raise ValueError('Not enough consecutive propagating channels at this frequency')
    phase=np.empty(len(c),complex)
    phase[propagating]=c[propagating]+1j*np.sqrt(1-c[propagating]**2)
    cut=np.nonzero(np.abs(c)>=1-1e-10)[0]
    v=c[cut]
    phase[cut]=1/(v+np.sign(v)*np.sqrt(np.maximum(v**2-1,0)))
    velocity=2*phase[propagating].imag
    if min(velocity)<1e-7 or np.max(abs(phase))>1+1e-12:
        raise ValueError('Unresolved lead channel at cutoff')
    return modes,phase,velocity


def boundary_observables(fields, modes, velocity, frequency):
    """Extract all outgoing channels with the same x=0 reference as the incident field."""
    transform=modes[:,:len(velocity)].T
    j_to_power=np.sqrt(velocity/(8*np.pi*frequency))[:,None]
    left=(transform@fields[0])*j_to_power
    right=(transform@fields[-1])*j_to_power
    incident=np.eye(len(velocity),fields.shape[-1])
    reflected=left-incident
    balance=reflected.conj().T@reflected+right.conj().T@right
    return reflected,right,float(np.linalg.norm(balance-np.eye(fields.shape[-1]),2))


def scipy_fields(guide,frequency,*,all_incident=False):
    """Finite differences with SuperLU and analytic outgoing Schur self-energies."""
    modes,phase,velocity=channels(guide,frequency)
    nx,ny=guide.epsilon.shape
    n=len(velocity) if all_incident else guide.controllable
    alpha=(2*np.pi*frequency*guide.h)**2
    def minus_adjacency(k):
        return sparse.diags([-np.ones(k-1),-np.ones(k-1)],(-1,1),shape=(k,k),format='csc')
    mat=sparse.kronsum(minus_adjacency(ny),minus_adjacency(nx),format='csc')
    mat=mat+sparse.diags((4-alpha*guide.epsilon).ravel().astype(complex),format='csc')
    i,j=np.indices((ny,ny))
    outgoing=(modes*phase)@modes.T
    ends=np.r_[np.zeros(ny*ny,dtype=int),np.full(ny*ny,(nx-1)*ny,dtype=int)]
    ii=np.tile(i.ravel(),2)+ends
    jj=np.tile(j.ravel(),2)+ends
    mat=mat-sparse.coo_matrix((np.tile(outgoing.ravel(),2),(ii,jj)),shape=mat.shape).tocsc()
    rhs=np.zeros((nx*ny,n),complex)
    rhs[:ny]=-1j*modes[:,:n]*np.sqrt(8*np.pi*frequency*velocity[:n])
    fields=splu(mat).solve(rhs).reshape(nx,ny,n)
    reflected,right,err=boundary_observables(fields,modes,velocity,frequency)
    return {'fields':fields,'r':reflected,'t':right,'unitarity_error':err,'nprop':len(velocity)}


def targets(guide):
    """Equal-area target strips and one wavelength-scale patch, on fixed physical coordinates."""
    x,y=guide.coordinates
    regions={}
    for fraction in (.30,.60,.82):
        near_x=abs(x-fraction*guide.length)<.56
        near_y=abs(y-.5*guide.width)<.38*guide.width
        regions[f'area-{fraction:.2f}']=near_x[:,None]&near_y[None,:]
        small_x=abs(x-fraction*guide.length)<.22
        small_y=abs(y-.43*guide.width)<.22
        regions[f'spot-{fraction:.2f}']=small_x[:,None]&small_y[None,:]
    if not all(np.sum(mask)>0 for mask in regions.values()):
        raise ValueError('At least one diagnostic region is unresolved on this lattice')
    return regions


def deposition(guide,fields):
    weighted=fields*np.sqrt(guide.epsilon)[:,:,None]*guide.h
    return {key:weighted[region] for key,region in targets(guide).items()}
