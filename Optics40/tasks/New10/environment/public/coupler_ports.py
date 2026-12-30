"""Actual finite directional coupler in Meep with separate complex port calibration."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import meep as mp
import numpy as np
from scipy.optimize import brentq


CORE,CLAD=2.0,1.44
W,GAP=.58,.28
SEP=1.28
FC,DOC_BAND,COUNT=.645,.03,7
FS=np.linspace(FC-DOC_BAND/2,FC+DOC_BAND/2,COUNT)
PLANES=((-5.55,SEP),(-5.55,-SEP),(5.55,SEP),(5.55,-SEP))
TAN_X=4.55


def slab_mode(f):
    k0=2*np.pi*f
    V=.5*W*k0*np.sqrt(CORE**2-CLAD**2)
    u=brentq(lambda u:u*np.tan(u)-np.sqrt(V*V-u*u),
             0.,min(V,np.pi/2)-1e-10,xtol=1e-13)
    ky=2*u/W
    beta=np.sqrt((CORE*k0)**2-ky**2)
    tail=np.sqrt(beta**2-(CLAD*k0)**2)
    return beta,ky,tail


def transverse(y,ky,tail):
    return np.where(abs(y)<=W/2,np.cos(ky*y),
                    np.cos(ky*W/2)*np.exp(-tail*(abs(y)-W/2)))


def mode_amplitudes(sim,monitor,ycenter):
    ys=sim.get_array_metadata(dft_cell=monitor)[1]-ycenter
    columns=[]
    for j,f in enumerate(FS):
        beta,ky,tail=slab_mode(f)
        mode=transverse(ys,ky,tail)
        norm=np.trapz(mode**2,ys)
        e=np.asarray(sim.get_dft_array(monitor,mp.Ez,j)).reshape(-1)
        h=np.asarray(sim.get_dft_array(monitor,mp.Hy,j)).reshape(-1)
        overlap_e=np.trapz(mode*e,ys)/norm
        overlap_h=np.trapz(mode*h,ys)/norm
        # For exp(-i wt), a +x Ez wave has Hy=-(beta/k0) Ez.
        directional=.5*overlap_h/(beta/(2*np.pi*f))
        columns.append([.5*overlap_e-directional,.5*overlap_e+directional])
    return np.asarray(columns)


def centerline(x, coupled):
    if not coupled:
        return np.full_like(x,SEP,dtype=float)
    u=np.clip((np.abs(x)-2.10)/(4.20-2.10),0.,1.)
    bend=u*u*(3-2*u)
    return (W+GAP)/2+(SEP-(W+GAP)/2)*bend


def structures(coupled):
    # The edge-to-edge gap along the interaction section is defined in the mask.
    x=np.linspace(-8.,8.,161)
    y=centerline(x,coupled)
    for side in (1,-1):
        centers=side*y
        polygon=[mp.Vector3(a,b-W/2) for a,b in zip(x,centers,strict=True)]
        polygon.extend(mp.Vector3(a,b+W/2) for a,b in zip(x[::-1],centers[::-1],strict=True))
        yield mp.Prism(polygon,height=mp.inf,material=mp.Medium(index=CORE))


def measure(coupled,resolution,source_port,save_field=False):
    x,y=PLANES[source_port]
    sign=1 if x<0 else -1
    _,ky,tail=slab_mode(FC)
    src=mp.Source(mp.GaussianSource(FC,fwidth=.056),mp.Ez,
                  center=mp.Vector3(-6.65*sign,y),size=mp.Vector3(0,2.06),
                  amp_func=lambda p:complex(transverse(p.y,ky,tail)))
    sim=mp.Simulation(cell_size=mp.Vector3(16,7.1),geometry=list(structures(coupled)),
                      sources=[src],boundary_layers=[mp.PML(.9)],
                      resolution=resolution,default_material=mp.Medium(index=CLAD))
    modal=[sim.add_dft_fields([mp.Ez,mp.Hy],FS.tolist(),center=mp.Vector3(a,b),
                             size=mp.Vector3(0,2.06)) for a,b in PLANES]
    two=sim.add_dft_fields([mp.Ez],FS.tolist(),center=mp.Vector3(TAN_X*sign,SEP),size=mp.Vector3())
    three=sim.add_dft_fields([mp.Ez],FS.tolist(),center=mp.Vector3(5.55*sign,SEP),size=mp.Vector3())
    plot_monitor=sim.add_dft_fields([mp.Ez],FC,0,1,center=mp.Vector3(),size=mp.Vector3(9,4)) if save_field else None
    sim.run(until_after_sources=125)
    amplitudes=np.stack([mode_amplitudes(sim,probe,yc) for probe,(_,yc) in zip(modal,PLANES,strict=True)])
    a,b=(np.array([np.asarray(sim.get_dft_array(m,mp.Ez,k)).ravel()[0] for k in range(COUNT)])
         for m in (two,three))
    field=np.asarray(sim.get_dft_array(plot_monitor,mp.Ez,0)) if plot_monitor is not None else np.empty((0,0))
    if not np.isfinite(amplitudes).all() or not np.isfinite(field).all():
        raise ValueError("nonfinite Meep mode data")
    sim.reset_meep()
    return amplitudes,b/a,field


def directional_data(reference,candidate,inp):
    incoming=np.array([0,0,1,1])
    outgoing=1-incoming
    index=np.arange(4)
    wavein=reference[inp,:,incoming[inp]]
    if min(abs(wavein))<1e-7:
        raise ValueError("reference fundamental guided input not resolved")
    # Subtract source/PML residual only on the incident side. The through reference remains physical.
    out=candidate[index,:,outgoing].copy()
    launch_side=(index<2)==(inp<2)
    out[launch_side]-=reference[index[launch_side],:,outgoing[launch_side]]
    return out/wavein


def phase_constant(propagator):
    phase=np.angle(propagator)
    guess=2*np.pi*FS*(CORE+CLAD)/2
    beta=phase+2*np.pi*np.rint((guess-phase)/(2*np.pi))
    return beta,np.gradient(beta,2*np.pi*FS)


def compact(z):
    return np.stack((np.real(z),np.imag(z)),axis=-1).tolist()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    rows={}
    for res in (20,28):
        start=time.monotonic()
        cols={}
        for inp in (0,2):
            ref,delay,_=measure(False,res,inp)
            raw,_,field=measure(True,res,inp,save_field=inp==0)
            s=directional_data(ref,raw,inp)
            beta,ng=phase_constant(delay)
            outfile=args.out/f"r{res}_input{inp}.npz"
            np.savez_compressed(outfile,frequency=FS,raw_coefficients=raw,straight_coefficients=ref,
                                port_response=s,field=field,beta=beta,group_index=ng)
            cols[str(inp)]={"s":compact(s),"port_power_sum":np.sum(abs(s)**2,axis=0).tolist(),
                            "beta_rad_per_um":beta.tolist(),"group_index":ng.tolist(),
                            "arrays_sha256":hashlib.sha256(outfile.read_bytes()).hexdigest()}
        s0=np.asarray(cols["0"]["s"])
        s2=np.asarray(cols["2"]["s"])
        rows[f"r{res}"]={"columns":cols,"max_upper_through_reciprocity_diff":float(
            np.max(np.linalg.norm(s0[2]-s2[0],axis=-1))),"wall_s":time.monotonic()-start}
    doc={"meep_version":mp.__version__,"model_calls":0,"active_runs":0,"port_coordinates_um":PLANES,
         "frequency_cycles_per_um":FS.tolist(),"width_um":W,"gap_um":GAP,
         "port_measurement":"complex fundamental slab overlaps decomposed by signed Ez/Hy impedance",
         "source_method":"ordinary bidirectional current; downstream incident calibration and reflected subtraction",
         "lead_port_reference_planes_not_deembedded_from_circuit":True,
         "actual_excitations":["upper_left","upper_right"],"lower_launch_is_mirror_not_independent":True,"rows":rows}
    with (args.out/"COLD.json").open("x") as fp:
        json.dump(doc,fp,allow_nan=False,indent=2)
    print(json.dumps({"meshes":list(rows),"source_columns":[0,2],"model_calls":0,"active_runs":0}))
