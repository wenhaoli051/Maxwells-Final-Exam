"""Independent scalar-Maxwell scoring. All physical and mechanism gates must pass."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import tempfile

from benchmark import HOLD, MECHANISM, TRAIN, collect, compact_stats, compare_design, ensemble_bank
from file_format import (AREAS,GLOBAL_METRICS,LOCAL_METRICS,InvalidSubmission,parse_diagnostics,
                         parse_drives,read_json)
from waveguide import Guide


HERE=Path(__file__).resolve().parent


def load_policy():
    p=json.loads((HERE/"grading_policy.json").read_bytes())
    if p.get("schema")!="q27-broadband-scipy-alternate-policy-r1" or p.get("status")!="frozen":
        raise RuntimeError("Pre-release policy requires measured positive and negative controls")
    marks=("independent_calibration_sha256","dense_spectral_calibration_sha256",
           "direct_recursive_agreement_sha256","reference_design_sha256")
    if any(not re.fullmatch(r"[0-9a-f]{64}",p.get(key,"")) for key in marks):
        raise RuntimeError("Frozen policy is missing author provenance")
    if set(p["min_gain_hold"])!=set(AREAS) or any(set(keys)!={"mid","wide"} for keys in p["min_gain_hold"].values()):
        raise RuntimeError("All held-out gain floors must be calibrated")
    fractional=("min_training_fraction","min_held_against_reference","quantitative_diagnostic_relative_tolerance",
                "quantitative_diagnostic_abs_tolerance","max_flux_error")
    if any(not 0.<p[key]<1. for key in fractional):
        raise RuntimeError("Invalid fixed scalar policy")
    if any(not math.isfinite(val) or val<=1 for gain in p["min_gain_hold"].values() for val in gain.values()):
        raise RuntimeError("Invalid positive held-out gain floor")
    return p


def compare_mechanism(claimed,actual,settings):
    gates={}
    errors={}
    rel=settings["quantitative_diagnostic_relative_tolerance"]
    absolute=settings["quantitative_diagnostic_abs_tolerance"]
    for key,z in actual.items():
        observed=claimed[key]
        for kind in ("area","spot",None):
            items=LOCAL_METRICS if kind else GLOBAL_METRICS
            for name in items:
                expected=z[kind][name] if kind else z[name]
                val=observed[kind][name] if kind else observed[name]
                limit=absolute+rel*abs(expected)
                identifier="/".join(s for s in (key,kind,name) if s)
                error=abs(val-expected)
                gates[identifier]=bool(error<=limit)
                errors[identifier]={"reported":val,"recomputed":expected,"absolute_error":error,"limit":limit}
    return gates,errors


def measure(candidate,claims,policy):
    guide=Guide()
    train=collect(guide,TRAIN)
    hold=collect(guide,HOLD)
    anchor_indices=[int(round(f*100))-92 for f in MECHANISM]
    mechanism_ref={"frequencies":MECHANISM,"grams":{k:v[anchor_indices] for k,v in train["grams"].items()}}
    ensembles=ensemble_bank(guide,MECHANISM,workers=6)
    closure=max(row["unitarity_error"] for bank in [train,hold,*ensembles] for row in bank["resolution"].values())
    if closure>policy["max_flux_error"]:
        raise RuntimeError("Trusted scattering solve failed all-channel lossless flux closure")
    if guide.case_identity()!=policy["structure_sha256"]:
        raise RuntimeError("Trusted rebuild differs from the frozen dielectric map")
    cases=compare_design(candidate,train,hold)
    mechanism=compact_stats(mechanism_ref,ensembles,orientation="u_dagger_h_u")
    inverse_mechanism=compact_stats(mechanism_ref,ensembles,orientation="u_h_u_dagger")
    gates={}
    for region,bands in cases.items():
        for label,r in bands.items():
            prefix=f"{region}/{label}"
            gates[prefix+"/on_design_grid"]=r["optimal_fraction_train"]>=policy["min_training_fraction"]
            if label!="mono":
                gates[prefix+"/out_of_design_frequencies"]=r["against_training_eigenchannel"]>=policy["min_held_against_reference"]
                gates[prefix+"/held_energy_enhancement"]=r["gain_hold"]>=policy["min_gain_hold"][region][label]
    mgates,errors=compare_mechanism(claims,mechanism,policy)
    inverse_gates,inverse_errors=compare_mechanism(claims,inverse_mechanism,policy)
    # A single convention must fit the complete diagnostics. Never select
    # a different favourable convention for each depth, region or scalar.
    convention="u_dagger_h_u"
    if not all(mgates.values()) and all(inverse_gates.values()):
        mgates,errors=inverse_gates,inverse_errors
        convention="u_h_u_dagger"
    conventions={"u_dagger_h_u":bool(all(compare_mechanism(claims,mechanism,policy)[0].values())),
                 "u_h_u_dagger":bool(all(inverse_gates.values()))}
    gates.update(mgates)
    return {"gates":gates,"drive_performance":cases,"mechanism":errors,"max_trusted_flux_error":closure,
            "accepted_unitary_convention":convention,"complete_convention_checks":conventions,
            "independent_solver":"Block Green recursion with analytic matched leads",
            "resolution":guide.h,"source_structure_sha256":guide.case_identity()}


def publish(path,content):
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as stream:
        tmp=Path(stream.name)
        stream.write(content)
    try:
        tmp.chmod(0o644)
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--submission",type=Path,default=Path("/app/submission"))
    p.add_argument("--log-dir",type=Path,default=Path("/logs/verifier"))
    args=p.parse_args()
    args.log_dir.mkdir(parents=True,exist_ok=True)
    detail=args.log_dir/"details.json"
    reward_path=args.log_dir/"reward.txt"
    reward_path.unlink(missing_ok=True)
    try:
        policy=load_policy()
        drives=parse_drives(read_json(args.submission/"design.json"))
        claims=parse_diagnostics(read_json(args.submission/"diagnostics.json"))
        result=measure(drives,claims,policy)
        reward=int(all(result["gates"].values()))
        result.update(status="pass" if reward else "fail",reward=reward)
    except InvalidSubmission as e:
        reward=0
        result={"status":"invalid_submission","reward":reward,"reason":str(e)}
    except Exception as e:
        result={"status":"VerificationFault","reward":None,"reason":str(e)}
        publish(detail,json.dumps(result,indent=2,allow_nan=False)+chr(10))
        raise
    publish(detail,json.dumps(result,indent=2,allow_nan=False)+chr(10))
    publish(reward_path,str(reward)+chr(10))


if __name__=="__main__":
    main()
