"""Fresh, independent physical grading of a Q30 photonic lantern."""

import argparse
import json
import os
from pathlib import Path
import re
import tempfile

import numpy as np

from beam_propagation import device
from file_format import InvalidDesign,design_record,diagnostic_record,read_json
from lantern_geometry import FREQS


ROOT=Path(__file__).resolve().parent


def policy_read():
    p=json.loads((ROOT/"grading_policy.json").read_bytes())
    if p.get("schema")!="q30-physical-policy-r1" or p.get("status")!="frozen":
        raise RuntimeError("Pre-release Q30 policy requires actual feasibility and negative controls.")
    for key in ("reference_design_sha256","independent_control_sha256","mandatory_solver_control_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}",p.get(key,"")):
            raise RuntimeError("Binding to measured spectral references and native controls is missing.")
    return p


def rows(result,mapping):
    if result["T"] is None:
        return {"guided":result["ports"]["guided_end"],"located_transfer":False}
    x=result["stats"]
    matrix=x["P"]
    rank=matrix[mapping,np.arange(3)]
    denom=np.maximum(matrix.sum(axis=0),1e-15)
    return {"guided":result["ports"]["guided_end"],"located_transfer":True,
            "port_assignment":rank.tolist(),"mapping_fraction":(rank/denom).tolist(),
            "guided_launch_power":matrix.sum(axis=0).tolist(),
            "minimum_singular_power":x["min_singular_power"],
            "maximum_singular_power":x["max_singular_power"],"mdl_db":x["mdl_db"],
            "input_purity":result["ports"]["input_purity"].tolist(),
            "lp_analyser_singular_overlaps":result["ports"]["output_basis_overlap"].tolist(),
            "unabsorbed":result["unabsorbed"].tolist(),"steps":result["zsteps"]}


def gate_diagnostic(claim,recomputed,q):
    x=recomputed["stats"]
    v=claim["worst_input"]
    T=recomputed["T"]
    power=float(np.vdot(T@v,T@v).real)
    delta=float(np.max(abs(claim["power_matrix"]-x["P"])))
    tests={"matrix":delta<=q["power_matrix_tolerance"],
           "reported_worst_power":abs(x["min_singular_power"]-claim["min_singular_power"])<=q["worst_power_tolerance"],
           "actual_worst_state":power-x["min_singular_power"]<=q["worst_state_tolerance"],
           "mdl":abs(x["mdl_db"]-claim["mdl_db"])<=q["mdl_tolerance"]}
    return {"gates":tests,"coherent_submitted_power":power,"scoring_matrix":x["P"].tolist(),
            "observed_max_abs_matrix_error":delta}


def run_case(design,wl,length,params):
    return device(design,wl,length,box=params["box_um"],count=params["grid"],max_step=params["dz_um"])


def evaluate(design,long_length,mapping,claims,policy):
    mapping=np.asarray(mapping)
    gates={}
    results={}
    base=policy["base_bpm"]
    fine=policy["fine_bpm"]
    for wl in FREQS:
        label=f"{1000*wl:.0f}nm"
        a=run_case(design,wl,long_length,base)
        row=rows(a,mapping)
        results[label]=row
        gates[label+"/exactly_three_guided"]=row["guided"]==3
        if not row["located_transfer"]:
            continue
        gates[label+"/selective_power"]=min(row["port_assignment"])>=policy["min_assigned_power"]
        gates[label+"/modal_isolation"]=min(row["mapping_fraction"])>=policy["min_mapping_fraction"]
        gates[label+"/worst_coherent_power"]=row["minimum_singular_power"]>=policy["min_long_worst"]
        gates[label+"/mode_dependent_loss"]=row["mdl_db"]<=policy["max_long_mdl_db"]
        gates[label+"/input_ports"]=min(row["input_purity"])>=policy["min_input_mode_anchor_overlap"]
        if wl!=1.37:
            continue
        refined=run_case(design,wl,long_length,fine)
        short_coarse=run_case(design,wl,1600.,base)
        short=run_case(design,wl,1600.,fine)
        if any(r["T"] is None for r in (refined,short_coarse,short)):
            gates["1370nm/refinement_ports"]=False
            continue
        results["1370nm_fine_long"]=rows(refined,mapping)
        results["1370nm_fine_short"]=rows(short,mapping)
        fine_row=results["1370nm_fine_long"]
        gates["1370nm/refinement_ports"]=fine_row["guided"]==3 and results["1370nm_fine_short"]["guided"]==3
        gates["1370nm/refined_selective_power"]=min(fine_row["port_assignment"])>=policy["min_assigned_power"]
        gates["1370nm/refined_modal_isolation"]=min(fine_row["mapping_fraction"])>=policy["min_mapping_fraction"]
        gates["1370nm/refined_worst_coherent_power"]=fine_row["minimum_singular_power"]>=policy["min_long_worst"]
        gates["1370nm/refined_mode_dependent_loss"]=fine_row["mdl_db"]<=policy["max_long_mdl_db"]
        for name,main,coarse in (("long",refined,a),("short",short,short_coarse)):
            claim=gate_diagnostic(claims[name],main,policy)
            main_stat=main["stats"]
            coarse_stat=coarse["stats"]
            change=float(np.max(abs(main_stat["P"]-coarse_stat["P"])))
            min_change=abs(main_stat["min_singular_power"]-coarse_stat["min_singular_power"])
            results[f"1370nm_{name}_claims"]={**claim,"max_refine_power_change":change,"refine_min_singular_power_change":min_change}
            gates[f"1370nm/{name}_resolution"]=(change<=policy["max_resolution_power_error"]
                                                      and min_change<=policy["max_resolution_worst_error"])
            gates.update({f"1370nm/{name}_{key}":passed for key,passed in claim["gates"].items()})
        short_row=results["1370nm_fine_short"]
        long_wrong=1-min(fine_row["mapping_fraction"])
        short_wrong=1-min(short_row["mapping_fraction"])
        improvement=short_wrong-long_wrong
        results["1370nm_two_length_mechanism"]={
            "max_wrong_guided_fraction_long":long_wrong,"max_wrong_guided_fraction_short":short_wrong,
            "wrong_guided_fraction_difference":improvement,
            "worst_coherent_power_long":fine_row["minimum_singular_power"],
            "worst_coherent_power_short":short_row["minimum_singular_power"]}
        gates["1370nm/finite_length_mechanism"]=improvement>=policy["min_nonadiabatic_crosstalk_contrast"]
        gates["1370nm/short_guide_physical_throughput"]=short_row["minimum_singular_power"]>=policy["min_short_worst"]

    return {"gates":gates,"observables":results,"geometry_sha256":design.identity(),
            "reference_method":"Independent full-field split-step scalar propagation and finite-difference ports"}


def save(path,contents):
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as h:
        tmp=Path(h.name)
        h.write(contents)
    try:
        tmp.chmod(0o644)
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("/app/submission"))
    p.add_argument("--log",type=Path,default=Path("/logs/verifier"))
    a=p.parse_args()
    a.log.mkdir(parents=True,exist_ok=True)
    reward=a.log/"reward.txt"
    details=a.log/"details.json"
    reward.unlink(missing_ok=True)
    try:
        settings=policy_read()
        shape,length,mapping=design_record(read_json(a.input/"design.json"))
        claims=diagnostic_record(read_json(a.input/"diagnostics.json"))
        result=evaluate(shape,length,mapping,claims,settings)
        score=int(all(result["gates"].values()))
        result.update(status="pass" if score else "fail",reward=score)
    except InvalidDesign as e:
        score=0
        result={"status":"invalid_submission","reason":str(e),"reward":0}
    except Exception as e:
        save(details,json.dumps({"status":"VerificationFault","reason":str(e),"reward":None})+chr(10))
        raise
    save(details,json.dumps(result,indent=2,allow_nan=False)+chr(10))
    save(reward,str(score)+chr(10))


if __name__=="__main__":
    main()
