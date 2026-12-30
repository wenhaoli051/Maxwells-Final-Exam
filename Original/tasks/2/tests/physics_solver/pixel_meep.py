"""Actual two-dimensional periodic relief simulations for representative pixel states."""

import json
from pathlib import Path

import numpy as np


CFG = json.loads((Path(__file__).resolve().parent/"task/environment/public/hologram.json").read_bytes())
P = CFG["pixel_calibration"]


def solve(states, resolution=None):
    import meep as mp
    resolution = resolution or P["resolution"]
    width = CFG["pixel_pitch"]*len(states)
    centers = CFG["pixel_pitch"]*(np.arange(len(states)) + .5-len(states)/2)
    index = CFG["substrate_relative_index"]
    relief = np.array(states)/CFG["phase_states"]/(index-1)
    blocks = [mp.Block(center=mp.Vector3(float(x),float(h)/2),size=mp.Vector3(CFG["pixel_pitch"],float(h),mp.inf),
                       material=mp.Medium(index=index)) for x,h in zip(centers,relief,strict=True) if h>0]
    pulse = mp.GaussianSource(P["frequency"],fwidth=P["pulse_bandwidth"],cutoff=4)
    source = mp.Source(pulse,component=mp.Ez,center=mp.Vector3(0,P["incident_plane_y"]),size=mp.Vector3(width,0))
    sim=mp.Simulation(cell_size=mp.Vector3(width,P["total_y"]), dimensions=2,k_point=mp.Vector3(),
        geometry=blocks,sources=[source],resolution=resolution,force_complex_fields=True,
        boundary_layers=[mp.PML(P["pml_thickness"],direction=mp.Y)])
    monitor=sim.add_dft_fields([mp.Ez,mp.Hx],P["frequency"],0,1,
        center=mp.Vector3(0,P["output_plane_y"]),size=mp.Vector3(width,0))
    sim.run(until_after_sources=P["until_after_sources"])
    x,_,_,quad=sim.get_array_metadata(dft_cell=monitor)
    quad=np.asarray(quad).ravel()
    e=np.asarray(sim.get_dft_array(monitor,mp.Ez,0)).ravel()
    h=np.asarray(sim.get_dft_array(monitor,mp.Hx,0)).ravel()
    if len(x)!=len(e) or len(x)!=len(quad):
        raise RuntimeError("pixel Fourier sampling did not match the aperture coordinates")
    max_order=int(np.ceil(width*P["frequency"]))-1
    orders=np.arange(-max_order,max_order+1)
    angle=np.sqrt(1-(orders/(width*P["frequency"]))**2)
    transform=np.exp(-2j*np.pi*np.outer(orders,x)/width)*quad/quad.sum()
    ef,hf=transform@e,transform@h
    result={"orders":orders,"angles_cos":angle,"transmission_E":(ef+hf/angle)/2,"transverse_x":np.asarray(x),
            "sampled_Ez":e,"sampled_Hx":h,"quadrature":quad,"flat_geometry_heights":relief,
            "physical_time":float(sim.meep_time())}
    sim.reset_meep()
    return result


def transfer(simulation, vacuum):
    origin = np.flatnonzero(simulation["orders"]==0)[0]
    zeroth = np.flatnonzero(vacuum["orders"]==0)[0]
    amplitudes=simulation["transmission_E"]/vacuum["transmission_E"][zeroth]
    power = simulation["angles_cos"]*abs(amplitudes)**2
    return amplitudes[origin], float(power.sum()-power[origin]), power
