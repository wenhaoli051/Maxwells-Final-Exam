"""Harbor 0/1 evaluation of an independently rebuilt optical design."""

import argparse
import json
from pathlib import Path
import stat
import sys
from zipfile import BadZipFile

import numpy as np

TESTS=Path(__file__).resolve().parent
sys.path.insert(0,str(TESTS))
sys.path.insert(0,"/app/public")
from format import InvalidProposal, file_hash, parse, read, validate
from meep_grating import PERIOD,mp,reduce,solve,structure
from physics import incident,propagate,separate,track

PROOF=Path("/run/photonics-required-solver-use.json")
PRIVATE=TESTS/"private/science.json"
SCIENCE_SHA="06dbb0e8a083ca64e2fb1eeeff023a0b4cc05113cc8113e0ceac12a45d3f0299"
CASES=("correlated","deassociated")


def solver_receipt(root, proof_path=PROOF):
    info=proof_path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or stat.S_IMODE(info.st_mode)!=0o600:
        raise RuntimeError("Required tool proof lacks the host-only file permissions")
    proof=read(proof_path)
    candidate=file_hash(root/"design.json")
    attempt=proof.get("attempt",{})
    entries=proof.get("receipts")
    if (proof.get("schema")!="photonics-required-solver-use-v1" or proof.get("candidate_sha256")!=candidate
            or attempt.get("geometry_sha256")!=candidate or not isinstance(entries,list) or len(entries)>128):
        raise RuntimeError("Required tool proof does not bind the stopped design")
    if not entries and attempt["status"] in ("failure","diagnose_nonzero"):
        raise RuntimeError("Registered Meep calculation failed; original tool log retained separately")
    metadata=root/"grating/metadata.json"
    raw={name:file_hash(root/f"grating/{name}.npz") for name in ("vacuum","device")}
    expected={"candidate_sha256":candidate,"solver":"Meep","version":mp.__version__,
              "metadata_sha256":file_hash(metadata),"raw_members_sha256":raw}
    good=sum(isinstance(row,dict) and row.get("origin") in ("codex_cli_mcp","oracle_control") and
             isinstance(row.get("receipt_sha256"),str) and len(row["receipt_sha256"])==64 and
             set(row["receipt_sha256"])<=set("0123456789abcdef") and
             all(row.get(k)==v for k,v in expected.items()) for row in entries)
    return bool(good and attempt.get("status")=="complete"),good


def rebuild(heights):
    mp.verbosity(0)
    vacuum=solve([],36)
    grating=solve(structure(heights),36,incident=vacuum[3])
    return reduce(vacuum,grating)


def raw_match(metadata,response):
    trust=np.asarray(response["t_complex"],dtype=float)+0.
    submitted=np.asarray(metadata["physical_readout"]["t_complex"],dtype=float)
    if trust.shape!=submitted.shape or not np.isfinite(submitted).all():
        return np.inf
    return float(np.linalg.norm(trust-submitted)/np.linalg.norm(trust))


def physics(root,book):
    details={}
    gates={}
    try:
        reported=validate(root)
        heights,curve=parse(root/"design.json")
        metadata=read(root/"grating/metadata.json")
    except (InvalidProposal,OSError,KeyError,IndexError,TypeError,ValueError,EOFError,BadZipFile) as exc:
        return {"submission_protocol":False},{"protocol_error":str(exc)}
    gates["submission_protocol"]=True
    diff=rebuild(heights)
    gates["radiative_power_conservation"]=diff["energy_error"]<=book["closure_max"]
    gates["phase_reference_at_two_planes"]=diff["phase_calibration_mismatch"]<=book["phase_mismatch_max"]
    gates["working_first_order"]=diff["lower_working_order_power_0.93_to_1.07"]>=book["order_min"]
    details["grating"]={k:diff[k] for k in ("energy_error","phase_calibration_mismatch","lower_working_order_power_0.93_to_1.07")}
    try:
        mismatch=raw_match(metadata,diff)
    except (ValueError,TypeError,KeyError):
        mismatch=np.inf
    details["registered_grating_vs_fresh_complex_error"]=float(mismatch) if np.isfinite(mismatch) else None
    gates["registered_grating_matches"]=mismatch<=book["grating_design_relmax"]
    q,u,phase,pulse,_=incident({"period":PERIOD,"refined":diff},curve,direct=True)
    ctl,control_err=separate(u,phase)
    try:
        data={name:propagate(q,s,pulse) for name,s in zip(CASES,(u,ctl),strict=True)}
    except ValueError as exc:
        return {**gates,"resolved_wave_packet":False},{**details,"physical_readout_error":str(exc)}
    gates["resolved_wave_packet"]=True
    records={n:track(data[n][0]) for n in CASES}
    design,control=[records[n] for n in CASES]
    d1,d2=design["slab1_peak_delay"],design["slab2_peak_delay"]
    gates["opposite_signed_slab_delays"]=d1*d2<0 and min(abs(d1),abs(d2))>=book["min_opposite_each"]
    gates["exit_time_compensation"]=abs(design["total_peak_delay"])<=book["exit_abs_max"]
    gates["retained_wave_packet_width"]=design["FWHM_ratio"]<=book["width_ratio_max"]
    gates["sufficient_exit_power"]=design["throughput_relative_before_grating"]>=book["energy_min"]
    gates["correlation_changes_propagation"]=abs(control["total_peak_delay"])-abs(design["total_peak_delay"])>=book["control_delay_contrast_min"]
    details["trusted_wave_packet"]=records
    details["equal_marginals"]=control_err
    details["comparison"]={}
    with np.load(root/"waveforms.npz",allow_pickle=False) as submitted:
        for key in CASES:
            measurements,u=data[key]
            observed=np.asarray(submitted[key])
            error=np.linalg.norm(observed-u,axis=-1)/np.maximum(np.linalg.norm(u,axis=-1),1e-30)
            summary=max(max(abs(actual["peak"]-claimed["peak"])/book["time_tol"],
                            abs(actual["FWHM"]-claimed["FWHM"])/book["fwhm_abs_tol"],
                            abs(actual["incident_input_energy_fraction"]-claimed["energy"])/book["energy_abs_tol"])
                        for actual,claimed in zip(measurements,reported[key],strict=True))
            gates[key+"/complex_trace_matches"]=float(error.max())<=book["trace_relmax"]
            gates[key+"/reported_readouts_match"]=float(summary)<=1.
            details["comparison"][key]={"complex_trace_relative_errors":error.tolist(),"worst_readout_over_tolerance":float(summary)}
    return {k:bool(v) for k,v in gates.items()},details


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--submission",type=Path,default=Path("/app/submission"))
    p.add_argument("--logs",type=Path,default=Path("/logs/verifier"))
    p.add_argument("--proof",type=Path,default=PROOF)
    args=p.parse_args()
    args.logs.mkdir(parents=True,exist_ok=True)
    code=0
    try:
        if not PRIVATE.is_file() or file_hash(PRIVATE)!=SCIENCE_SHA:
            raise RuntimeError("Private scientific gate calibration is awaiting physically verified controls")
        book=read(PRIVATE)
        gates,details=physics(args.submission,book)
        proof,n=solver_receipt(args.submission,args.proof) if gates.get("submission_protocol") else (False,0)
        score=int(all(gates.values()) and proof)
        report={"status":"graded","reward":score,"gates":{**gates,"required_meep":proof},
                "physics_reward":int(all(gates.values())) if gates.get("submission_protocol") else None,
                "required_solver_pass":proof,"required_solver_receipts":n,"details":details}
    except (ValueError,TypeError,RuntimeError,OSError,KeyError,IndexError,AssertionError) as e:
        code=2
        report={"status":"VerificationFault","reward":None,"reason":str(e)}
    out=args.logs/"reward.txt"
    if report["reward"] is None:
        out.unlink(missing_ok=True)
    else:
        out.write_text(str(report["reward"])+"\n",encoding="utf-8")
    (args.logs/"diagnostics.json").write_text(json.dumps(report,allow_nan=False,indent=2)+"\n",encoding="utf-8")
    return code


if __name__=="__main__":
    raise SystemExit(main())
