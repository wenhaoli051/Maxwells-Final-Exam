"""Structure, convex billiard and Fresnel transport for a two-dimensional dielectric microdisk."""

from dataclasses import dataclass
from functools import cached_property

import numpy as np


@dataclass(frozen=True)
class Disk:
    first: float
    second: float = 0.
    n: float = 3.3
    polar: str = "TE"

    def radius(self, phi):
        return 1+self.first*np.cos(phi)+self.second*np.cos(2*phi)

    def derivative(self, phi):
        return -self.first*np.sin(phi)-2*self.second*np.sin(2*phi)

    def contour(self, phi):
        radius=self.radius(phi)
        slope=self.derivative(phi)
        er=np.stack((np.cos(phi),np.sin(phi)),axis=-1)
        et=np.stack((-np.sin(phi),np.cos(phi)),axis=-1)
        point=radius[...,None]*er
        derivative=slope[...,None]*er+radius[...,None]*et
        speed=np.linalg.norm(derivative,axis=-1)
        tangent=derivative/speed[...,None]
        normal=np.stack((tangent[...,1],-tangent[...,0]),axis=-1)
        return point, tangent, normal, speed

    def validate(self):
        phi=np.linspace(0,2*np.pi,2049)
        r=self.radius(phi)
        dr=self.derivative(phi)
        dd=-self.first*np.cos(phi)-4*self.second*np.cos(2*phi)
        if (not all(np.isfinite(v) for v in [self.first,self.second,self.n])
                or self.polar not in {"TE","TM"} or not 2.7<=self.n<=3.9
                or np.min(r)<.35 or np.max(r)>1.7
                or np.min(r*r+2*dr*dr-r*dd)<.025):
            raise ValueError("Use a smooth strictly convex disk and the stated index range")
        return self

    @cached_property
    def arc_mesh(self):
        phi=np.linspace(0,2*np.pi,4097)
        speed=np.hypot(self.radius(phi),self.derivative(phi))
        arc=np.r_[0,np.cumsum((speed[1:]+speed[:-1])/2*np.diff(phi))]
        return phi,arc

    def s_fraction(self,phi):
        angles,s=self.arc_mesh
        return np.interp(np.mod(phi,2*np.pi),angles,s/s[-1])

    def phi_from_s(self,s_relative):
        angle,s=self.arc_mesh
        return np.interp(np.mod(s_relative,1.),s/s[-1],angle)


def fresnel(p,n,polar):
    sin_t=n*p
    total=np.abs(sin_t)>=1
    cos_i=np.sqrt(np.maximum(1-p*p,0))
    cos_t=np.sqrt(np.maximum(1-sin_t*sin_t,0))
    a,b=(cos_i,n*cos_t) if polar=="TE" else (n*cos_i,cos_t)
    r=np.where(total,1.,((a-b)/np.maximum(a+b,1e-15))**2)
    return r,sin_t,cos_t


def advance(disk,phi,p,*,iterations=32):
    """Input and output on incoming SOS, with p measured along the CCW tangent."""
    x,tangent,normal,_=disk.contour(phi)
    v=p[...,None]*tangent-np.sqrt(1-p*p)[...,None]*normal
    lower=np.zeros_like(p)
    upper=np.full_like(p,3.5)
    for _ in range(iterations):
        middle=(lower+upper)/2
        at=x+middle[...,None]*v
        angle=np.arctan2(at[...,1],at[...,0])
        interior=np.hypot(at[...,0],at[...,1])<disk.radius(angle)
        lower=np.where(interior,middle,lower)
        upper=np.where(interior,upper,middle)
    at=x+((lower+upper)/2)[...,None]*v
    phi_next=np.mod(np.arctan2(at[...,1],at[...,0]),2*np.pi)
    _,t_next,_,_=disk.contour(phi_next)
    p_next=np.clip(np.sum(v*t_next,axis=-1),-1+1e-12,1-1e-12)
    return phi_next,p_next


def open_rays(disk,*,seed=308,count=16384,bounces=52,burn=12,angle_bins=144,s_bins=96,p_bins=96):
    """Fresnel-weighted late surviving density and its refractive flux."""
    disk.validate()
    rng=np.random.default_rng(seed)
    phi=disk.phi_from_s(rng.uniform(0,1,count))
    p=rng.uniform(-.99,.99,count)
    w=np.ones(count)/count
    density=np.zeros((s_bins,p_bins))
    escape_phase=np.zeros_like(density)
    angular=np.zeros(angle_bins)
    decay=[]
    flux=[]
    for bounce in range(bounces):
        if bounce:
            phi,p=advance(disk,phi,p)
        _,t,normal,_=disk.contour(phi)
        r,st,ct=fresnel(p,disk.n,disk.polar)
        q=w*(1-r)
        decay.append(float(np.sum(w)))
        flux.append(float(np.sum(q)))
        if bounce>=burn:
            # Normalize the incoming surviving ensemble separately at each bounce.
            # The transmitted contribution is then the probability current across the leak.
            q=q/decay[-1]
            s=disk.s_fraction(phi)
            i=np.minimum((s*s_bins).astype(int),s_bins-1)
            j=np.minimum(((p+1)*p_bins/2).astype(int),p_bins-1)
            np.add.at(density,(i,j),w/decay[-1])
            np.add.at(escape_phase,(i,j),q)
            out=st[...,None]*t+ct[...,None]*normal
            angle=np.mod(np.arctan2(out[:,1],out[:,0]),2*np.pi)
            angular+=np.histogram(angle,np.linspace(0,2*np.pi,angle_bins+1),weights=q)[0]
        w=w*r
    if angular.sum()<=0:
        raise RuntimeError("There is no resolved refractive escape")
    return {
        "density":density/density.sum(),
        "escape_phase":escape_phase/escape_phase.sum(),
        "far":angular/angular.sum(),
        "theta":(np.arange(angle_bins)+.5)*(2*np.pi/angle_bins),
        "decay":np.asarray(decay),
        "flux":np.asarray(flux),
    }


def periodic_orbits(disk,*,periods=(3,4,5,6,7,8),grid=(15,8),max_orbits=30):
    """Locate hyperbolic, consistently totally reflected orbits of the closed map."""
    from scipy.optimize import root
    from scipy.spatial.distance import cdist

    def delta(a,b):
        return (a-b+np.pi)%(2*np.pi)-np.pi

    def orbit(x,k):
        a,b=map(float,x)
        path=np.empty((k+1,2))
        path[0]=[a%(2*np.pi),b]
        for step in range(k):
            if abs(b)>=.99999:
                return None
            a,b=advance(disk,np.asarray(a),np.asarray(b))
            path[step+1]=[a,b]
        return path

    def fperiod(x,k):
        if abs(x[1])>=.999:
            return np.array([1.+x[0]/20.,np.sign(x[1])*(1.+abs(x[1]))])
        path=orbit(x,k)
        if path is None:
            return np.array([1.,2.])
        return np.array([delta(path[-1,0],path[0,0]),path[-1,1]-path[0,1]])

    orbits=[]
    for k in periods:
        seen=[]
        for a in np.linspace(0,2*np.pi,grid[0],endpoint=False):
            for p in np.linspace(1/disk.n+.04,.94,grid[1]):
                sol=root(fperiod,[a,p],args=(k,),tol=1e-8)
                err=np.linalg.norm(fperiod(sol.x,k))
                if err>2e-7:
                    continue
                path=orbit(sol.x,k)
                if path is None or np.min(np.abs(path[:-1,1]))<1/disk.n+.015:
                    continue
                start=path[0]
                displacement=path[1:-1]-start
                phi_dist=delta(path[1:-1,0],start[0])
                if np.min(np.hypot(phi_dist,displacement[:,1]))<1e-5:
                    continue
                coordinates=np.column_stack([np.cos(path[:-1,0]),np.sin(path[:-1,0]),path[:-1,1]])
                if any(cdist(coordinates,old).min()<1e-5 for old in seen):
                    continue
                m=np.empty((2,2))
                for j in range(2):
                    d=np.eye(2)[j]*1e-5
                    m[:,j]=(fperiod(start+d,k)-fperiod(start-d,k))/(2e-5)+np.eye(2)[:,j]
                lam=np.linalg.eigvals(m)
                unstable=np.max(np.abs(lam))
                if abs(np.linalg.det(m)-1)>.02 or unstable<1.04 or np.max(np.abs(lam.imag))>1e-4:
                    continue
                seen.append(coordinates)
                orbits.append({"period":k,"points":path[:-1],"growth":float(unstable),"closure":float(err)})
                if len(orbits)>=max_orbits:
                    return orbits
    return orbits
