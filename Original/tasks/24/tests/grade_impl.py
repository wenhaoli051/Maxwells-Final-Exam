"""Trusted scorer. This process never imports or executes a submitted receiver."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0,str(Path(__file__).resolve().parent/"task/environment/public"))
from check_submission import result_members


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def wave_metric(got,truth):
    error=float(np.sqrt(np.mean((got-truth)**2)))
    correlation=None
    if np.std(got)>0 and np.std(truth)>0:
        correlation=float(np.corrcoef(got,truth)[0,1])
    return {"rms_ue":error,"relative_rms":error/float(np.linalg.norm(truth)/np.sqrt(len(truth))),
            "correlation":correlation}


def good_wave(metric):
    return (metric["rms_ue"]<=.036 and metric["relative_rms"]<=.39
            and metric["correlation"] is not None and metric["correlation"]>=.86)


def score_case(result,truth_path,case):
    with np.load(truth_path,allow_pickle=False) as data:
        truth=data["strain_ue"]
        z=data["range_m"]
    centre=np.array(case["centres_m"])
    entered=result["source_m"]
    confidence=result["confidence"]
    eps=result["strain_ue"]
    shifts=result["signed_lag_hz"]
    fade=np.abs(z-case["fade_centre_m"])<=2.
    background=(~fade).copy()
    for x in centre:
        background&=abs(z-x)>10
    false_fraction=float(np.mean((abs(eps[:,background])>.085)&confidence[:,background]))
    faded=float(np.mean(~confidence[:,fade]))
    gates={
        "reported_source_count":len(entered)==len(centre),
        "low_confidence_at_deep_fade":faded>=.72,
        "bounded_false_alarm_rate":false_fraction<.04,
        "signed_microstrain_and_lag_consistency":bool(np.max(abs(shifts[confidence]-150e6*eps[confidence]),initial=0.)<=.25e6
                                                       and np.max(abs(shifts[confidence]),initial=0.)<=61e6),
    }
    metrics={"false_alarm_fraction":false_fraction,"fade_flagged_fraction":faded,
             "detected_source_count":int(len(entered)),"source_recovery":[]}
    if not len(centre) or not gates["reported_source_count"]:
        return gates,metrics
    received,expected=linear_sum_assignment(abs(entered[:,None]-centre[None,:]))
    for i,j in zip(received,expected,strict=True):
        location=float(abs(entered[i]-centre[j]))
        idx=int(np.argmin(abs(z-centre[j])))
        dense=wave_metric(eps[:,idx],truth[:,idx])
        announced=wave_metric(result["source_waveforms_ue"][i],truth[:,idx])
        covered=float(np.mean(confidence[:,idx]))
        metrics["source_recovery"].append({"candidate_location_m":float(entered[i]),"position_error_m":location,
                           "dense_waveform":dense,"announced_waveform":announced,"reliable_fraction":covered})
        gates[f"source_{j}/position"]=location<=4.5
        gates[f"source_{j}/signed_strain_field"]=good_wave(dense) and covered>=.80
        gates[f"source_{j}/declared_waveform"]=good_wave(announced)
    if len(centre)==2:
        difference=float(abs(np.diff(entered)[0]-np.diff(centre)[0]))
        metrics["source_separation_error_m"]=difference
        gates["spatially_resolved_adjacent_sources"]=difference<=4.5
    return gates,metrics


def evaluate(private,results):
    book=json.loads((private/"blind_manifest.json").read_bytes())
    if book.get("synthetic_iq_not_published_data") is not True:
        raise RuntimeError("VerificationFault: unexpected challenge definition")
    verdict,details={},{}
    for label,case in book["cases"].items():
        truth=private/f"{label}_truth.npz"
        if digest(truth)!=case["truth_sha256"]:
            raise RuntimeError(f"VerificationFault: changing private truth for {label}")
        try:
            a=result_members(results/f"{label}.npz")
        except (OSError,ValueError,TypeError,OverflowError,KeyError,zipfile.BadZipFile) as error:
            verdict[f"{label}/format"]=False
            details[label]={"result_error":str(error)}
            continue
        checks,metrics=score_case(a,truth,case)
        verdict.update({f"{label}/{k}":v for k,v in checks.items()})
        details[label]=metrics
    last=list(book["cases"])[-1]
    details["matched_budget_control"]={"acquisition":last,
        "completed":bool(last in details and "result_error" not in details[last]),
        "physical_superiority_required":False}
    return {"status":"graded","reward":int(all(verdict.values())),"checks":verdict,"details":details}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("private",type=Path)
    cli.add_argument("results",type=Path)
    args=cli.parse_args()
    print(json.dumps(evaluate(args.private,args.results),allow_nan=False))
