"""Fresh Q35 ray and Maxwell verification on the submitted geometry."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import tempfile

import numpy as np

from disk_geometry import open_rays
from finite_disk import modes
from file_format import InvalidDesign, design_record, diagnostic_record, read_json
from physical_analysis import (angular_distance, beam_metrics, evaluate_orbit, parity, phase_leakage)


TESTS=Path(__file__).resolve().parent


def load_policy():
    a=json.loads((TESTS/"grading_policy.json").read_bytes())
    if a.get("schema")!="q35-scientific-policy-r1" or a.get("status")!="frozen":
        raise RuntimeError("Policy awaits physics and explicit negative controls")
    for mark in ("resonance_reference_sha256","scientific_controls_sha256","reference_design_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}",a.get(mark,"")):
            raise RuntimeError("Missing measured author provenance")
    if not isinstance(a["required_ngsolve_version"],str) or not a["required_ngsolve_version"]:
        raise RuntimeError("Missing actual required solver version")
    return a


def collect_matched(levels,guess,tag,policy):
    target_parity={"te_even":1,"te_odd":-1,"tm":0}[tag]

    def accepted(mode):
        return not target_parity or parity(mode["signature"])[0]*target_parity>=policy["min_parity"]

    def previous(target,search):
        rows=[]
        for i,c in enumerate(search):
            if not accepted(c):
                continue
            coherence=float(abs(np.vdot(c["signature"],target["signature"])))
            if coherence>=policy["min_field_overlap"]:
                rows.append((coherence,-abs(c["k"]-target["k"]),i))
        return max(rows)[-1] if rows else None

    ranked=[]
    for i,mode in enumerate(levels[-1]["candidates"]):
        if not accepted(mode) or abs(mode["k"]-guess)>policy["max_guess_error"]:
            continue
        chain=[(i,mode)]
        target=mode
        for level in reversed(levels[:-1]):
            j=previous(target,level["candidates"])
            if j is None:
                break
            target=level["candidates"][j]
            chain.insert(0,(j,target))
        if len(chain)==len(levels):
            ranked.append((abs(mode["k"]-guess),i,chain))
    if not ranked:
        return None,{"located":False}
    distance,_,chain=min(ranked,key=lambda r:r[:2])
    rows=[]
    for (i,left),(j,right) in zip(chain[:-1],chain[1:],strict=True):
        rows.append({"from_idx":i,"to_idx":j,
                     "field_overlap":float(abs(np.vdot(left["signature"],right["signature"]))),
                     "real_frequency_change":abs(right["k"].real/left["k"].real-1),
                     "q_log_change":abs(np.log(right["Q"]/left["Q"])),
                     "angle_convergence":angular_distance(right["far"].mean(0),left["far"].mean(0))})
    final=chain[-1][1]
    return final,{"located":True,"tracking":rows,"two_circle_distance":angular_distance(*final["far"]),
                   "near_guess_error":distance}


def compare_claims(provided,actual,policy):
    max_abs=policy["datum_absolute_error"]
    max_rel=policy["datum_relative_error"]
    ok={}
    for key,value in actual.items():
        ok[key]=bool(abs(value-provided[key])<=max_abs+max_rel*abs(value))
    return ok


def stage_wave(disk,policy):
    variants={"TE":[],"TM":[]}
    parents=[
        ("TE", .047,2.03,2.76,1.20,(26.047,26.107,26.172)),
        ("TE", .038,2.03,2.76,1.20,(26.047,26.107,26.172)),
        ("TE", .038,2.15,2.94,1.33,(26.047,26.107,26.172)),
        ("TM", .047,2.03,2.76,1.20,(25.81,)),
        ("TM", .038,2.15,2.94,1.33,(25.81,)),
    ]
    for polar,h,start,outer,alpha,axis in parents:
        form=replace(disk,polar=polar)
        result=modes(form,h=h,order=5,start=start,outer=outer,alpha=alpha,shifts=axis,n_eigen=12,n_threads=6)
        if result["version"]!=policy["required_ngsolve_version"]:
            raise RuntimeError("NGSolve version differs from reviewed image")
        variants[polar].append(result)
    return variants


def examine(disk,guesses,claims,policy):
    waves=stage_wave(disk,policy)
    ray={mode:open_rays(replace(disk,polar=mode),count=16384,bounces=44,burn=11) for mode in ("TE","TM")}
    ray_check=open_rays(disk,seed=9121,count=24576,bounces=46,burn=13)
    angular={mode:beam_metrics(row["far"]) for mode,row in ray.items()}
    stable_ray=angular_distance(ray["TE"]["far"],ray_check["far"])
    pol_distance=angular_distance(ray["TE"]["far"],ray["TM"]["far"])
    ray_actual={pol.lower()+"_"+name:r[key] for pol,r in angular.items()
                for name,key in (("sector_35","fraction_35"),("mean_cos","mean_cos"))}
    prediction={"ray":ray_actual,"ray_sampling_distance":stable_ray,"ray_polarization_distance":pol_distance}
    gates={"ray_repeat":stable_ray<=policy["max_ray_sampling_distance"],
           "ray_polarization_control":pol_distance>=policy["min_ray_polarization_distance"],
           "ray_directionality":angular["TE"]["fraction_35"]>=policy["min_ray_sector"]}
    gates.update({"ray_claim/"+key:val for key,val in compare_claims(claims["ray"],ray_actual,policy).items()})
    transient={}
    selected={}
    for tag,g in guesses.items():
        polar="TM" if tag=="tm" else "TE"
        mode,row=collect_matched(waves[polar],g,tag,policy)
        gates[tag+"/located"]=row["located"]
        transient[tag]=row
        if mode is None:
            continue
        selected[tag]=mode
        f=mode["far"].mean(0)
        info=beam_metrics(f)
        phase=phase_leakage(mode,ray[polar],replace(disk,polar=polar))
        sectors=info["fraction_35"]
        actual={"Q":mode["Q"],"sector_35":sectors,"leak_fraction":phase["wave_leak_fraction"],"parity":parity(mode["signature"])[0]}
        row.update(k=[mode["k"].real,mode["k"].imag],rays_vs_wave=angular_distance(ray[polar]["far"],f),
                   phase=phase,angle=info,claims_recomputed=actual,eigen_residual=mode["eigen_residual"])
        gates.update({tag+"/claim/"+key:val for key,val in compare_claims(claims["waves"][tag],actual,policy).items()})
        gates[tag+"/frequency_convergence"]=max(t["real_frequency_change"] for t in row["tracking"])<=policy["max_rel_freq_change"]
        gates[tag+"/linewidth_convergence"]=max(t["q_log_change"] for t in row["tracking"])<=policy["max_q_log_change"]
        gates[tag+"/angle_convergence"]=max(t["angle_convergence"] for t in row["tracking"])<=policy["max_angle_change"]
        gates[tag+"/two_circles"]=row["two_circle_distance"]<=policy["max_two_circle_distance"]
        gates[tag+"/outgoing"]=mode["Q"]>=policy["min_q"][polar] and mode["eigen_residual"]<=policy["max_eigen_residual"]
        gates[tag+"/rays"]=row["rays_vs_wave"]<=policy["max_ray_wave_distance"][polar]
        if polar=="TE":
            gates[tag+"/directionality"]=sectors>=policy["min_wave_sector"]
            gates[tag+"/leak_fraction"]=phase["wave_leak_fraction"]<=policy["max_husimi_leak"]
            gates[tag+"/leak_region_agreement"]=(phase["fresnel_phase_overlap"]-phase["same_angle_uniform_boundary_overlap"]
                                                  >=policy["min_leak_region_support"])
    prediction["wave"]=transient
    if "te_even" in selected and "te_odd" in selected:
        even,odd=selected["te_even"],selected["te_odd"]
        both=angular_distance(even["far"].mean(0),odd["far"].mean(0))
        orthogonality=float(abs(np.vdot(even["signature"],odd["signature"])))
        gates["two_distinct_parity_resonances"]=orthogonality<=policy["max_opposite_parity_overlap"]
        gates["same_envelope"]=both<=policy["max_pair_angle_distance"]
        prediction["pair"]={"angle_distance":both,"field_overlap":orthogonality}
    if all(tag in selected for tag in ("te_even","te_odd","tm")):
        te=np.mean([selected[t]["far"].mean(0) for t in ("te_even","te_odd")],axis=0)
        wave_pol=angular_distance(te,selected["tm"]["far"].mean(0))
        prediction["wave_polarization_distance"]=wave_pol
        gates["wave_polarization_control"]=wave_pol>=policy["min_wave_polarization_distance"]
    orbit=claims["orbit"]
    if orbit["mode"] in selected:
        evidence=evaluate_orbit(disk,orbit,selected[orbit["mode"]])
        prediction["orbit"]=evidence
        gates["orbit_closure"]=evidence["closure"]<=policy["max_orbit_closure"]
        gates["orbit_is_trapped"]=evidence["min_abs_p"]>1/disk.n
        gates["orbit_hyperbolic"]=bool(evidence["expanding_eigenvalue"]>=policy["min_orbit_growth"] and
                                      abs(evidence["determinant"]-1)<=policy["max_orbit_determinant_error"])
        gates["orbit_growth_claim"]=evidence["claimed_relative_error"]<=policy["max_orbit_growth_claim_error"]
        orbit_actual={key:evidence[key] for key in ("localization_ratio","shifted_tail_fraction")}
        orbit_actual["shifted_null90"]=evidence["localization_null90"]
        gates.update({"orbit_diagnostic/"+key:val for key,val in compare_claims(orbit,orbit_actual,policy).items()})
        inferred=("localized" if evidence["localization_ratio"]>=evidence["localization_null90"]
                  and evidence["shifted_tail_fraction"]<=.05 else "not_resolved")
        prediction["orbit"]["classification"]=inferred
        gates["scar_classification_supported"]=(orbit["classification"]==inferred)
    else:
        gates["orbit_variant"]=False
    return {"gates":gates,"observables":prediction}


def native_json_scalar(value):
    """Emit NumPy real scalars as their lossless native JSON counterparts."""
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    raise TypeError(f"Unsupported JSON value in verifier output: {type(value).__name__}")


def publish(path,content):
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        temporary=Path(f.name)
        f.write(content)
    try:
        temporary.chmod(0o644)
        os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--submission",type=Path,default=Path("/app/submission"))
    p.add_argument("--log-dir",type=Path,default=Path("/logs/verifier"))
    a=p.parse_args()
    a.log_dir.mkdir(parents=True,exist_ok=True)
    rf=a.log_dir/"reward.txt"
    df=a.log_dir/"details.json"
    rf.unlink(missing_ok=True)
    try:
        policy=load_policy()
        disk,guesses=design_record(read_json(a.submission/"design.json"))
        claims=diagnostic_record(read_json(a.submission/"diagnostics.json"))
        details=examine(disk,guesses,claims,policy)
        reward=int(all(details["gates"].values()))
        details.update(status="pass" if reward else "fail",reward=reward)
    except InvalidDesign as e:
        reward=0
        details={"status":"invalid_submission","reason":str(e),"reward":0}
    except Exception as e:
        publish(df,json.dumps({"status":"VerificationFault","reward":None,"reason":str(e)})+chr(10))
        raise
    publish(df,json.dumps(details,indent=2,allow_nan=False,default=native_json_scalar)+chr(10))
    publish(rf,str(reward)+chr(10))


if __name__=="__main__":
    main()
