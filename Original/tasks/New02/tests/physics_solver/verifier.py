"""Rebuild Meep-local phase calibration and grade the physical finite-aperture knot."""

import argparse
import json
from pathlib import Path

import numpy as np

from author_reference import aperture, volume
from knot import analyze
from pixel_meep import CFG, P, solve, transfer


def read_states(path):
    n=CFG["macro_side"]
    states=np.load(path,allow_pickle=False)
    if (states.shape!=(n,n,2) or states.dtype.kind not in "iu" or
            np.min(states)<0 or np.max(states)>=CFG["phase_states"]):
        raise ValueError("state grid shape, state count or integer type invalid")
    return np.sort(states,axis=-1)


def calibrate(states, incident):
    flat=solve([0])
    uniform={}
    for s in np.unique(states):
        uniform[int(s)]=transfer(flat if s==0 else solve([int(s)]),flat)[0]
    working=np.vectorize(uniform.__getitem__, otypes=[complex])(states).mean(axis=-1)
    pairs, member=np.unique(states.reshape(-1,2),axis=0,return_inverse=True)
    weighting=np.bincount(member,weights=abs(incident).ravel()**2,minlength=len(pairs))
    ordered=sorted(range(len(pairs)),key=lambda i:(-weighting[i], *pairs[i]))
    used=[pairs[i].tolist() for i in ordered if pairs[i,0]!=pairs[i,1]][:P["maximum_measured_pair_classes"]]
    records=[]
    if not used:
        return working,records,False
    vac_pair=solve([0,0])
    for a,b in used:
        q,extra,_=transfer(solve([a,b]),vac_pair)
        working[(states[...,0]==a)&(states[...,1]==b)]=q
        records.append((a,b,q,extra))
    a,b,old,old_extra=records[0]
    fine,fine_extra,_=transfer(solve([a,b],P["fine_resolution"]),solve([0,0],P["fine_resolution"]))
    pass_mesh=abs(fine-old)<.115 and abs(fine_extra-old_extra)<.095
    return working,records,pass_mesh


def evaluate(path):
    states=read_states(path)
    xx,yy,r2,inc=aperture()
    working, training, pass_mesh=calibrate(states,inc)
    clear=np.exp(2j*np.pi*states/CFG["phase_states"]).mean(axis=-1)
    expected=working*inc
    metrics={}
    for nxy,nz in ((77,77),(99,97)):
        array,axis=volume(expected,nxy,nz)
        record,_=analyze(array,axis)
        metrics[f"sample_{nxy}_{nz}"]=record
    for j, perturb in enumerate(CFG["perturbation_waves"][1:]):
        aberration=(perturb["defocus"]*(2*r2/4.85**2-1)
                    +perturb["astigmatism"]*(xx**2-yy**2)/(4.85*CFG["coordinate_waist"])**2)
        array,axis=volume(expected*np.exp(2j*np.pi*aberration),77,77)
        metrics[f"perturbation_{j}"],_=analyze(array,axis)
    throughput=float(np.sum(abs(expected)**2)/np.sum(abs(inc)**2))
    relative=float(np.linalg.norm((working-clear)*inc)/np.linalg.norm(expected))
    checks={"actual_outgoing_pair_refinement":bool(pass_mesh),
            "propagating_parasitic_order_measured":bool(training and max(v[-1] for v in training)>.02),
            "actual_calibration_alters_working_field":relative>.01,
            "finite_order_throughput":throughput>.038,
            "same_isolated_trefoil_after_refinement_and_perturbations":all(m.get("qualified",False) for m in metrics.values())}
    return {"reward":int(all(checks.values())),"checks":checks,"measured_working_power":throughput,
            "relative_calibration_strength":relative,"topology":metrics,
            "simulated_adjacent_pairs":[[int(a),int(b),float(t.real),float(t.imag),float(p)] for a,b,t,p in training]}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("layout",type=Path)
    args=cli.parse_args()
    try:
        result=evaluate(args.layout)
    except (ValueError,IndexError,KeyError,TypeError) as error:
        result={"reward":0,"checks":{"valid_layout":False},"diagnostic":str(error)}
    print(json.dumps(result,allow_nan=False))
