"""Same blind optical assay, with the actually specified 56-pixel detector."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import verifier as independent


HERE=Path(__file__).resolve().parent
OPTICS=HERE/"task_camera56_r3/environment/public/optics.json"


def configure():
    raw=OPTICS.read_bytes()
    camera=json.loads(raw)
    original=json.loads((HERE/"task/environment/public/optics.json").read_bytes())
    assert original["detector_pixels"]==48 and camera=={**original,"detector_pixels":56}
    independent.p.CONFIG=camera
    return sha256(raw).hexdigest()


def preflight(mask_file,challenge,private):
    config_sha=configure()
    independent.preflight(mask_file,challenge,private)
    mask=json.loads(mask_file.read_bytes())
    config=independent.p.CONFIG
    low,high=config["field_um"]
    sample=[(x,y,z) for y in (low,0,high) for x in (low,0,high) for z in config["axial_um"]]
    fine_n=config["pupil_sampling"][1]
    flux=independent.p.psfs(mask,sample,fine_n).sum(axis=(1,2))
    location=int(np.argmin(flux))
    (private/"camera_contract.json").write_text(json.dumps({
        "public_optics_sha256":config_sha,"mask_sha256":independent.sha(mask_file),
        "detector_pixels":56,"fine_pupil_sampling":fine_n,"n_field_and_depth_points":len(sample),
        "min_absolute_throughput":float(flux[location]),"worst_point_um":sample[location],
        "absolute_throughput":flux.tolist()
    },allow_nan=False,indent=2)+"\n",encoding="utf-8")


def grade(mask_file,challenge,private,results):
    config_sha=configure()
    contract=json.loads((private/"camera_contract.json").read_bytes())
    if (contract["public_optics_sha256"]!=config_sha or contract["mask_sha256"]!=independent.sha(mask_file)
            or contract["detector_pixels"]!=56 or contract["n_field_and_depth_points"]!=63):
        raise RuntimeError("VerificationFault: camera or mask differs from the trusted preparation")
    result=independent.grade(mask_file,challenge,private,results)
    result["gates"]["full_field_all_depth_absolute_throughput"]=contract["min_absolute_throughput"]>.54
    result["reward"]=int(all(result["gates"].values()))
    result["camera_diagnostics"]={key:contract[key] for key in
                                  ("detector_pixels","n_field_and_depth_points","min_absolute_throughput","worst_point_um")}
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("prepare","grade"))
    cli.add_argument("mask",type=Path)
    cli.add_argument("challenge",type=Path)
    cli.add_argument("private",type=Path)
    cli.add_argument("--results",type=Path)
    args=cli.parse_args()
    if args.action=="prepare":
        preflight(args.mask,args.challenge,args.private)
    else:
        if args.results is None:
            cli.error("--results is required for grading")
        print(json.dumps(grade(args.mask,args.challenge,args.private,args.results),allow_nan=False))
