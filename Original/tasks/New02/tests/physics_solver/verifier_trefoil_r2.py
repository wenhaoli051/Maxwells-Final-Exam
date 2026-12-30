"""Independently recompute measured relief transfer and classify the physical zero line."""

import json
from pathlib import Path

import numpy as np

from author_reference import aperture,volume
from knot import analyze
from pixel_meep import CFG
from verifier import calibrate, read_states


ROOT=Path(__file__).resolve().parent


def configure():
    revised=json.loads((ROOT/"task_trefoil_r2/environment/public/hologram.json").read_bytes())
    original=json.loads((ROOT/"task/environment/public/hologram.json").read_bytes())
    assert original["relay_numerical_aperture"]==.180 and revised=={**original,"relay_numerical_aperture":.028}
    CFG.update(revised)


def evaluate(layout,archive=None):
    configure()
    states=read_states(layout)
    x,y,r2,incident=aperture()
    measured,training,refined=calibrate(states,incident)
    ideal=np.exp(2j*np.pi*states/CFG["phase_states"]).mean(axis=-1)
    effective=incident*measured
    observations={"r78":(effective,78,78),"r100":(effective,100,98)}
    for i,settings in enumerate(CFG["perturbation_waves"][1:]):
        wave=(settings["defocus"]*(2*r2/4.85**2-1)
              +settings["astigmatism"]*(x*x-y*y)/(4.85*CFG["coordinate_waist"])**2)
        observations[f"phase_screen_{i}"]=(effective*np.exp(2j*np.pi*wave),78,78)
    analysis,raw={},{}
    for label,(field,nxy,nz) in observations.items():
        array,axes=volume(field,nxy,nz)
        details,trajectory=analyze(array,axes)
        analysis[label]=details
        raw[label+"_electric_field"]=array
        raw[label+"_rayleigh_axis"]=axes[0]
        raw[label+"_normalized_transverse_axis"]=axes[1]
        if trajectory is not None:
            raw[label+"_closed_line"]=trajectory
    power=float(np.sum(abs(effective)**2)/np.sum(abs(incident)**2))
    perturbation=float(np.linalg.norm((measured-ideal)*incident)/max(np.linalg.norm(effective),1e-30))
    gates={"actual_outgoing_pair_refinement":bool(refined),
           "propagating_parasitic_order_measured":bool(training and max(q[3] for q in training)>.02),
           "actual_calibration_alters_working_field":perturbation>.01,
           "finite_order_throughput":power>.038,
           "same_isolated_trefoil_after_refinement_and_perturbations":all(q.get("qualified",False) for q in analysis.values())}
    if archive is not None:
        np.savez_compressed(archive,layout=states,incident=incident,measured_transfer=measured,**raw)
    return {"reward":int(all(gates.values())),"checks":gates,"topology":analysis,"measured_working_power":power,
            "relative_calibration_strength":perturbation,
            "simulated_adjacent_pairs":[[int(a),int(b),float(t.real),float(t.imag),float(p)] for a,b,t,p in training]}
