"""Shared Meep kernel for real transmission diffraction."""

import argparse

from hashlib import sha256

import json

from pathlib import Path

import time

import meep as mp

import numpy as np

PERIOD=1.50

INDEX=2.02

HEIGHT=6.40

PML=1.25

SOURCE_Y=-1.48

UP=(-.83,-1.02)

DOWN=(1.01,1.24)

FREQUENCIES=np.linspace(.90,1.10,21)

ORDERS=np.arange(-1,2)

def numeric(x):
    a=np.asarray(x)
    return np.stack((a.real,a.imag),axis=-1).tolist()

def structure(heights):
    medium=mp.Medium(index=INDEX)
    result=[mp.Block(center=mp.Vector3(0,-.04),size=mp.Vector3(mp.inf,.08,mp.inf),material=medium)]
    for i,h in enumerate(heights):
        if h>0:
            result.append(mp.Block(center=mp.Vector3(PERIOD*((i+.5)/len(heights)-.5),.5*h),
                                   size=mp.Vector3(PERIOD/len(heights),h,mp.inf),material=medium))
    return result

def solve(geometry,res,incident=None,run_time=130.):
    src=mp.Source(mp.GaussianSource(1.,fwidth=.32),component=mp.Ez,
                  center=mp.Vector3(0,SOURCE_Y),size=mp.Vector3(PERIOD))
    sim=mp.Simulation(cell_size=mp.Vector3(PERIOD,HEIGHT),dimensions=2,resolution=res,
                      geometry=geometry,sources=[src],k_point=mp.Vector3(),
                      force_complex_fields=True,eps_averaging=True,
                      boundary_layers=[mp.PML(PML,direction=mp.Y)])
    dft_kw=(1.,.20,len(FREQUENCIES))
    wall=time.monotonic()
    try:
        monitors=[sim.add_dft_fields([mp.Ez],*dft_kw,center=mp.Vector3(0,y),size=mp.Vector3(PERIOD),
                                     decimation_factor=1) for y in (*UP,*DOWN)]
        net_up=sim.add_flux(*dft_kw,mp.FluxRegion(center=mp.Vector3(0,UP[0]),size=mp.Vector3(PERIOD),
                                                 direction=mp.Y))
        net_down=sim.add_flux(*dft_kw,mp.FluxRegion(center=mp.Vector3(0,DOWN[0]),size=mp.Vector3(PERIOD),
                                                   direction=mp.Y))
        if incident is not None:
            sim.load_minus_flux_data(net_up,incident)
        sim.run(until_after_sources=run_time)
        grid=[]
        for mon in monitors:
            xs,ys,_,ww=sim.get_array_metadata(dft_cell=mon)
            xs=np.asarray(xs).reshape(-1)
            ww=np.asarray(ww).reshape(-1)
            data=np.asarray([sim.get_dft_array(mon,mp.Ez,i) for i in range(len(FREQUENCIES))])
            if data.shape!=(len(FREQUENCIES),len(xs)) or len(ww)!=len(xs):
                raise RuntimeError("DFT plane coordinates do not agree with the Ez array")
            if not np.isfinite(data).all() or not np.allclose(np.asarray(ys),np.asarray(ys).flat[0]):
                raise RuntimeError("Invalid or non-planar DFT monitor data")
            grid.append((xs,ww,float(np.asarray(ys).flat[0]),data))
        projected=np.asarray([cut @ (w[None,:]*np.exp(-2j*np.pi*ORDERS[:,None]*x/PERIOD)).T/w.sum()
                              for x,w,y,cut in grid])
        physical_flux=np.array([mp.get_fluxes(net_up),mp.get_fluxes(net_down)]).astype(float)
        incoming=sim.get_flux_data(net_up) if incident is None else None
        return grid,projected,physical_flux,incoming,time.monotonic()-wall
    finally:
        sim.reset_meep()

def save_bulk(output,tag,run):
    grid,proj,flux,_,_=run
    members={}
    for i,(x,w,y,data) in enumerate(grid):
        members[f"x{i}"]=x
        members[f"weight{i}"]=w
        members[f"plane_y{i}"]=np.array(y)
        members[f"Ez{i}"]=data
    path=output/(tag+".npz")
    np.savez_compressed(path,frequency=FREQUENCIES,orders=ORDERS,projection=proj,flux=flux,**members)
    return {"name":path.name,"sha256":sha256(path.read_bytes()).hexdigest(),"bytes":path.stat().st_size}

def reduce(vacuum,device):
    vg,empty,incident_flux,_,_=vacuum
    dg,total,flux,_,_=device
    if np.any(incident_flux[1]<=0) or np.min(np.abs(empty[:,:,1]))<1e-10:
        raise RuntimeError("Vacuum incident order was not launched into +y.")
    for (vx,vw,vy,_),(dx,dw,dy,_) in zip(vg,dg,strict=True):
        if not np.array_equal(vx,dx) or not np.array_equal(vw,dw) or vy!=dy:
            raise RuntimeError("Inconsistent Floquet reference grid")
    ys=np.array([row[2] for row in vg])
    ky=np.sqrt(FREQUENCIES[:,None]**2-(ORDERS[None,:]/PERIOD)**2)
    k0=FREQUENCIES[None,:,None]
    normalization=empty[:,:,1,None]
    # Free-space analytic fields use exp(i ky*y - i omega*t).
    # Both incoming and outgoing modes are referred to the fixed y=0 plane.
    reflection=(total[:2]-empty[:2])/normalization[:2]*np.exp(
        2j*np.pi*(ky[None,:,:]+k0)*ys[:2,None,None])
    transmission=total[2:]/normalization[2:]*np.exp(
        -2j*np.pi*(ky[None,:,:]-k0)*ys[2:,None,None])
    r,t=reflection.mean(axis=0),transmission.mean(axis=0)
    r_power,t_power=np.abs(r)**2*ky/FREQUENCIES[:,None],np.abs(t)**2*ky/FREQUENCIES[:,None]
    closure=r_power.sum(axis=-1)+t_power.sum(axis=-1)
    t_flux,r_flux=flux[1]/incident_flux[1],-flux[0]/incident_flux[0]
    return {"letters":"exp(+i k_y y - i omega t); amplitudes at fixed y=0",
            "reference_plane_y":0.,"monitor_coordinates_y":ys.tolist(),
            "frequencies":FREQUENCIES.tolist(),"orders":ORDERS.tolist(),
            "signed_angles_deg":np.rad2deg(np.arcsin(ORDERS[None,:]/(PERIOD*FREQUENCIES[:,None]))).tolist(),
            "r_complex":numeric(r),"t_complex":numeric(t),
            "r_power":r_power.tolist(),"t_power":t_power.tolist(),
            "energy_error":float(np.max(np.abs(1-closure))),
            "from_flux_energy_error":float(np.max(np.abs(1-(t_flux+r_flux)))),
            "flux_closure_difference":float(max(np.max(np.abs(t_flux-t_power.sum(-1))),
                                               np.max(np.abs(r_flux-r_power.sum(-1))))),
            "phase_calibration_mismatch":float(max(np.max(np.abs(reflection[0]-reflection[1])),
                                                  np.max(np.abs(transmission[0]-transmission[1])))),
            "vacuum_mode_impurity":float(np.max(np.abs(empty[:,:,(0,2)])/np.abs(empty[:,:,1,None]))),
            "lower_working_order_power_0.93_to_1.07":float(np.min(t_power[3:18,2]))}
