"""One low-curvature directional coupler with a closed optical flux box."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import meep as mp
import numpy as np

from coupler_ports import CLAD, CORE, COUNT, FC, FS, GAP, SEP, W
from coupler_ports import compact, directional_data, mode_amplitudes, phase_constant, slab_mode, transverse


XMON, YBOX = 10.55, 2.75
XEND, YEND = 13.0, 3.90
SOURCE_X = 11.65
LENGTH, STRAIGHT = 5.20, 2.10
PLANES = ((-XMON, SEP), (-XMON, -SEP), (XMON, SEP), (XMON, -SEP))


def structures(coupled):
    if not coupled:
        return [mp.Block(center=mp.Vector3(0,side*SEP), size=mp.Vector3(mp.inf,W,mp.inf),
                         material=mp.Medium(index=CORE)) for side in (-1,1)]
    front = np.linspace(STRAIGHT,STRAIGHT+LENGTH,27)
    x = np.r_[-XEND,-front[::-1],front,XEND]
    u = np.clip((abs(x)-STRAIGHT)/LENGTH,0.,1.)
    offsets = (W+GAP)/2+(SEP-(W+GAP)/2)*u**3*(10+u*(-15+6*u))
    shapes=[]
    for side in (-1,1):
        low=side*offsets-W/2
        high=side*offsets+W/2
        points=[mp.Vector3(t,q) for t,q in zip(x,low,strict=True)]
        points.extend(mp.Vector3(t,q) for t,q in zip(x[::-1],high[::-1],strict=True))
        shapes.append(mp.Prism(points,height=mp.inf,material=mp.Medium(index=CORE)))
    return shapes


def diagnose(coupled, side):
    x,y=PLANES[side]
    propagation=1 if x<0 else -1
    _,ky,tail=slab_mode(FC)
    src=mp.Source(mp.GaussianSource(FC,fwidth=.056),mp.Ez,
                  center=mp.Vector3(-SOURCE_X*propagation,y),size=mp.Vector3(0,2.06),
                  amp_func=lambda point:complex(transverse(point.y,ky,tail)))
    sim=mp.Simulation(cell_size=mp.Vector3(2*XEND,2*YEND), geometry=structures(coupled),
                      sources=[src],boundary_layers=[mp.PML(.9)],
                      resolution=28,default_material=mp.Medium(index=CLAD))
    faces=(
        mp.FluxRegion(center=mp.Vector3(-XMON,0),size=mp.Vector3(0,2*YBOX),direction=mp.X),
        mp.FluxRegion(center=mp.Vector3(XMON,0),size=mp.Vector3(0,2*YBOX),direction=mp.X),
        mp.FluxRegion(center=mp.Vector3(0,-YBOX),size=mp.Vector3(2*XMON,0),direction=mp.Y),
        mp.FluxRegion(center=mp.Vector3(0,YBOX),size=mp.Vector3(2*XMON,0),direction=mp.Y),
    )
    box=[sim.add_flux(FS.tolist(),region) for region in faces]
    modes=[sim.add_dft_fields([mp.Ez,mp.Hy],FS.tolist(),center=mp.Vector3(a,b),
                              size=mp.Vector3(0,2.06)) for a,b in PLANES]
    cuts=[sim.add_dft_fields([mp.Ez],FS.tolist(),center=mp.Vector3(s*propagation,SEP),size=mp.Vector3())
          for s in (XMON-1.,XMON)]
    sketch=sim.add_dft_fields([mp.Ez],FC,0,1,center=mp.Vector3(),size=mp.Vector3(18,5)) if coupled and side==0 else None
    sim.run(until_after_sources=145)
    a=np.stack([mode_amplitudes(sim,probe,yc) for probe,(_,yc) in zip(modes,PLANES,strict=True)])
    points=np.array([[np.asarray(sim.get_dft_array(point,mp.Ez,k)).ravel()[0] for k in range(COUNT)] for point in cuts])
    flux=np.array([mp.get_fluxes(probe) for probe in box])
    field=np.asarray(sim.get_dft_array(sketch,mp.Ez,0)) if sketch is not None else np.empty((0,0))
    sim.reset_meep()
    if not all(np.isfinite(component).all() for component in (a,points,flux,field)):
        raise ValueError("Nonfinite measured port or enclosure field.")
    return a,points[1]/points[0],flux,field


def readout(parent,directory):
    raw=(parent/"STRAIGHT_AUDIT.json").read_bytes()
    receipt=json.loads((parent/"TERMINAL.json").read_bytes())
    if receipt["exit"]!=0 or receipt["outputs"]["STRAIGHT_AUDIT.json"]["sha256"]!=sha256(raw).hexdigest():
        raise ValueError("The straight-guide normalization receipt is not authentic.")
    audit=json.loads(raw)["matrix_from_exact_audit"]
    for label in ("r28_0","r28_2"):
        profile=audit[label]
        if (max(abs(np.asarray(profile["blank_guide_transmitted"])-1))>1e-3
                or max(profile["blank_input_counterpropagating"])>1e-4
                or max(abs(np.asarray(profile["candidate_input_relative_to_straight"])-1))>1e-3):
            raise ValueError("Original reference normalization did not isolate a stable incident mode.")
    mp.verbosity(0)
    rows={}
    for side in (0,2):
        t0=time.monotonic()
        ref,delay,blank,_=diagnose(False,side)
        device,_,flux,field=diagnose(True,side)
        projection=directional_data(ref,device,side)
        launch_plane=side//2
        source_sign=1.-2*launch_plane
        transient=source_sign*blank[launch_plane]
        if min(transient)<=0:
            raise ValueError("Blank entrance plane does not carry incident positive power.")
        faces=np.array([-1.,1.,-1.,1.])[:,None]
        outgoing=faces*flux/transient
        blank_out=faces*blank/transient
        beta,n=phase_constant(delay)
        members=directory/f"r28_input{side}.npz"
        np.savez_compressed(members,frequency=FS,raw_coefficients=device,straight_coefficients=ref,
                            port_response=projection,raw_flux_box=flux,blank_flux_box=blank,
                            flux_reference=transient,field=field,beta=beta,group_index=n)
        rows[str(side)]={"s":compact(projection),"port_power_sum":np.sum(abs(projection)**2,axis=0).tolist(),
                         "group_index":n.tolist(),"box_outward_each_face":outgoing.tolist(),
                         "blank_box_outward_each_face":blank_out.tolist(),
                         "box_power_closure_error":abs(np.sum(outgoing,axis=0)).tolist(),
                         "blank_transmitted_total":blank_out[1-launch_plane].tolist(),
                         "actual_total_transmission":outgoing[1-launch_plane].tolist(),
                         "total_side_escape":np.sum(outgoing[2:],axis=0).tolist(),
                         "arrays_sha256":sha256(members.read_bytes()).hexdigest(),"wall_s":time.monotonic()-t0}
    s0=np.asarray(rows["0"]["s"])
    s2=np.asarray(rows["2"]["s"])
    doc={"meep_version":mp.__version__,"model_calls":0,"cold_runs":4,
         "original_straight_audit_sha256":sha256(raw).hexdigest(),
         "frequency_cycles_per_um":FS.tolist(),"port_coordinates_um":PLANES,
         "source_method":"ordinary bidirectional current matched to straight guides",
         "geometry":{"bend_length_um":LENGTH,"interaction_length_um":2*STRAIGHT,
                     "taper_function":"quintic zero curvature at both ends",
                     "width_um":W,"gap_um":GAP,"cell_um":[2*XEND,2*YEND]},
         "flux_outward_order":["left","right","lower","upper"],
         "max_upper_through_reciprocity_diff":float(np.max(np.linalg.norm(s0[2]-s2[0],axis=-1))),
         "rows":{"r28":{"columns":rows}}}
    with (directory/"COLD_LONG.json").open("x") as handle:
        json.dump(doc,handle,indent=2,allow_nan=False)
    print(json.dumps({"field_solves":4,"model_calls":0,"rows":["r28-left","r28-right"]}))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    readout(args.parent,args.output)
