"""Meep time-domain supermode calibration for actual coupled ridge cross sections."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import meep as mp
import numpy as np
from scipy.optimize import brentq
from pole_assignment import assign


N_CLAD,N_CORE=3.15,3.24
KY=2.055
FMIN,FMAX=.625,KY/N_CLAD-1e-5
CELL_X,CELL_Y=10.,.2


def sections(widths,gaps):
    cursor=-.5*(sum(widths)+sum(gaps))
    regions=[]
    for j,w in enumerate(widths):
        regions.append((cursor,cursor+w,N_CORE))
        cursor+=w
        if j<len(gaps):
            regions.append((cursor,cursor+gaps[j],N_CLAD))
            cursor+=gaps[j]
    return regions


def residual(f,regions):
    beta=2*np.pi*KY
    decay=np.sqrt(beta**2-(2*np.pi*N_CLAD*f)**2)
    vector=np.array([1.,decay],complex)
    for lo,hi,n in regions:
        wave=np.sqrt((2*np.pi*n*f)**2-beta**2+0j)
        d=hi-lo
        z=wave*d
        s=d*np.sinc(z/np.pi)
        vector=np.array([[np.cos(z),s],[-wave**2*s,np.cos(z)]])@vector
    return float(np.real(vector[1]+decay*vector[0]))


def guided_roots(regions):
    values=np.linspace(FMIN,FMAX,900)
    signs=[residual(f,regions) for f in values]
    return [float(brentq(residual,a,b,xtol=1e-12,args=(regions,))) for a,b,u,v
            in zip(values[:-1],values[1:],signs[:-1],signs[1:],strict=True) if u*v<0]


def measure(widths,gaps,resolution,out):
    regions=sections(widths,gaps)
    all_roots=guided_roots(regions)
    if len(all_roots)<len(widths):
        raise ValueError(f"insufficient guided roots in the defined frequency band: {len(all_roots)}")
    roots=all_roots[:len(widths)]
    geom=[mp.Block(center=mp.Vector3(x=(lo+hi)/2),size=mp.Vector3(hi-lo,mp.inf,mp.inf),
                   material=mp.Medium(index=n)) for lo,hi,n in regions if n==N_CORE]
    first=[(lo+hi)/2 for lo,hi,n in regions if n==N_CORE][0]
    fc,df=(FMIN+FMAX)/2,(FMAX-FMIN)
    source=mp.Source(mp.GaussianSource(fc,fwidth=1.5*df),mp.Ez,center=mp.Vector3(first,0),
                     size=mp.Vector3(0,CELL_Y),amp_func=lambda pt: np.exp(2j*np.pi*KY*pt.y))
    sim=mp.Simulation(cell_size=mp.Vector3(CELL_X,CELL_Y),resolution=resolution,sources=[source],
                      default_material=mp.Medium(index=N_CLAD),geometry=geom,
                      k_point=mp.Vector3(0,KY),boundary_layers=[mp.PML(1.25,direction=mp.X)])
    h=mp.Harminv(mp.Ez,mp.Vector3(first),fc,df)
    interior=sim.add_dft_fields([mp.Ez],roots,center=mp.Vector3(),size=mp.Vector3(6,0))
    sim.run(mp.after_sources(h),until_after_sources=1600)
    all_observed=sorted([{"f":float(p.freq),"decay":float(p.decay),"err":[float(p.err.real),float(p.err.imag)],
                         "amplitude":float(abs(p.amp))} for p in h.modes
                         if FMIN<=p.freq<=FMAX and np.isfinite(p.err)],key=lambda d:d["f"])
    verified,assignment=assign(roots,all_observed,resolution)
    fields=np.stack([np.asarray(sim.get_dft_array(interior,mp.Ez,j)).reshape(-1) for j in range(len(roots))])
    x=sim.get_array_metadata(dft_cell=interior)[0]
    np.savez_compressed(out,dftexact_frequency=roots,x=x,Ez=fields,material_sections=regions)
    sim.reset_meep()
    return {"transfer_bound_modes":all_roots,"analyzed_low_frequency_family":roots,"dispersive_assignment":assignment,
            "all_meep_poles":all_observed,"matched_meep_poles":verified,
            "max_frequency_error":max(abs(z["f"]-r) for z,r in zip(verified,roots,strict=True))
                                   if len(verified)==len(roots) else None,
            "splitting_meep":verified[1]["f"]-verified[0]["f"] if len(verified)==2 else None,
            "splitting_transfer":roots[1]-roots[0] if len(roots)==2 else None,
            "field_sha256":hashlib.sha256(out.read_bytes()).hexdigest()}

