"""Weak-guidance glass geometry for a three-core mode-selective photonic lantern; micrometre units."""

from dataclasses import dataclass
import hashlib
import json
from dataclasses import asdict

import numpy as np


N_BG=1.436
N_JACKET=1.444
R_JACKET=17.5
CENTERS=np.array([[-6.,-3.8],[6.4,-3.6],[.7,7.]])
FREQS=(1.31,1.37,1.43)
EPSILON_ANISOTROPY=.045
END=.263


@dataclass(frozen=True)
class Lantern:
    radii: tuple
    indices: tuple
    alpha: float

    def validate(self):
        if len(self.radii)!=3 or len(self.indices)!=3:
            raise ValueError("Three cores are required.")
        p=np.array(self.radii+tuple(self.indices)+(self.alpha,))
        if not np.isfinite(p).all() or any(not 1.5<=r<=2.25 for r in self.radii):
            raise ValueError("Use finite core radii in [1.50,2.25] micrometres.")
        if any(not 1.453<=n<=1.478 for n in self.indices) or not -.24<=self.alpha<=.48:
            raise ValueError("Core index or logarithmic taper curvature exceeds the design limits.")
        if np.max(v_numbers(self, min(FREQS)))>=2.405:
            raise ValueError("At least one isolated input core is multimode at the shortest wavelength.")
        return self

    def identity(self):
        info={**asdict(self),"n_bg":N_BG,"n_jacket":N_JACKET,"r":R_JACKET,
              "end":END,"centers":CENTERS.tolist(),"ellipticity":EPSILON_ANISOTROPY}
        return hashlib.sha256(json.dumps(info,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def v_numbers(lantern,wl):
    return 2*np.pi/wl*np.asarray(lantern.radii)*np.sqrt(np.asarray(lantern.indices)**2-N_JACKET**2)


def taper_ratio(t,alpha):
    """Monotone log-radius taper profile with fixed 1 and END and variable axial slope."""
    t=np.asarray(t)
    if abs(alpha)<1e-12:
        u=t
    else:
        u=np.log1p(2.*alpha*t)/np.log1p(2.*alpha)
    return np.exp(np.log(END)*u)


def refractive_index(lantern, scale, x, y):
    """Exact boundaries used by the transverse FEM and by the independent BPM."""
    major=R_JACKET*(1+EPSILON_ANISOTROPY)*scale
    minor=R_JACKET*(1-EPSILON_ANISOTROPY)*scale
    n=np.where((x/major)**2+(y/minor)**2<=1.,N_JACKET,N_BG)
    for (cx,cy),radius,index in zip(CENTERS,lantern.radii,lantern.indices,strict=True):
        inside=(x-scale*cx)**2+(y-scale*cy)**2<=(scale*radius)**2
        n=np.where(inside,index,n)
    return n


def endpoint_trial_fields(lantern,x,y):
    """Common physical endpoint analyser functions; these pick, not define, the guided subspace."""
    all_in=[]
    for (cx,cy),size in zip(CENTERS,lantern.radii,strict=True):
        all_in.append(np.exp(-.5*((x-cx)**2+(y-cy)**2)/(1.3*size)**2))
    g=np.exp(-.5*((x/2.9)**2+(y/2.75)**2))
    return np.stack(all_in,axis=-1), np.stack((g,x*g,y*g),axis=-1)
