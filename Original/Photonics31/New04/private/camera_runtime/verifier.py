"""Prepare and score blinded single-frame imaging without running student code here."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import physics as p
from scene_criteria import SCENES, metrics, pass_scene


PROBES=np.array([[0,0,-20],[0,0,4],[1.6,-3.1,-5],[-3.25,3.8,15],[4,4,24],[4,2,0]])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preflight(mask_path, challenge, private):
    """A separate sandbox may receive challenge only, never private."""
    blob=mask_path.read_bytes()
    mask=json.loads(blob)
    fabrication,fabrication_checks=p.fabrication(mask)
    if not all(fabrication_checks.values()):
        raise ValueError(f"fabrication violation {fabrication_checks}")
    challenge.mkdir()
    private.mkdir()
    coarse,fine=[p.psfs(mask,PROBES,n) for n in p.CONFIG["pupil_sampling"]]
    np.save(challenge/"points.npy",PROBES)
    np.save(private/"psf_truth.npy",fine)
    rng=np.random.default_rng(901416)
    observed,truth={},{}
    for number,rows in enumerate(SCENES.values()):
        key=f"frame_{number:02d}"
        pts=np.array(rows)
        exposure=p.CONFIG["poisson_background"]+np.einsum("n,nyx->yx",pts[:,3],p.psfs(mask,pts[:,:3],96))
        path=challenge/f"{key}.npy"
        np.save(path,rng.poisson(exposure))
        observed[key]=sha(path)
        truth[key]=rows
    refine=np.sum(abs(coarse-fine),axis=(1,2))/fine.sum(axis=(1,2))
    summary={"mask_sha256":hashlib.sha256(blob).hexdigest(),"observation_sha256":observed,"truth":truth,
             "fabrication":fabrication,"fabrication_checks":fabrication_checks,
             "refinement":refine.tolist(),"candidate_aperture_throughput":fine.sum(axis=(1,2)).tolist()}
    (private/"manifest.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def grade(mask_path, challenge, private, results):
    doc=json.loads((private/"manifest.json").read_bytes())
    if any(sha(challenge/f"{key}.npy")!=checksum for key,checksum in doc["observation_sha256"].items()):
        raise RuntimeError("VerificationFault: challenge bytes changed")
    gates={"mask_matches_stopped_challenge":sha(mask_path)==doc["mask_sha256"],
           "fabrication":all(doc["fabrication_checks"].values()),
           "pupil_sampling_convergence":max(doc["refinement"])<.22,
           "detector_throughput":min(doc["candidate_aperture_throughput"])>.54}
    mask=json.loads(mask_path.read_bytes())
    images=[]
    try:
        submitted=np.load(results/"psfs.npy",allow_pickle=False)
        expected=np.load(private/"psf_truth.npy",allow_pickle=False)
        if submitted.shape!=expected.shape or not np.isfinite(submitted).all() or np.min(submitted)<0:
            raise ValueError("forward API must produce nonnegative finite PSFs of the requested shape")
        l1=np.sum(abs(submitted-expected),axis=(1,2))/np.sum(expected,axis=(1,2))
        gates["independent_off_axis_psf_comparison"]=bool(l1.max()<.18)
        for key,truth in doc["truth"].items():
            answer=json.loads((results/f"{key}.json").read_bytes())
            image=np.load(challenge/f"{key}.npy",allow_pickle=False)
            prediction=np.asarray(answer["prediction"],float)
            points=np.asarray(answer["emitters"],float)
            if (prediction.shape!=image.shape or not np.isfinite(prediction).all() or np.any(prediction<=0)
                or points.ndim!=2 or points.shape[1]!=4 or len(points)>4 or
                not np.isfinite(points).all() or np.any(points[:,3]<=0)):
                raise ValueError(f"malformed reconstruction {key}")
            q=metrics(prediction,points,truth,image)
            model=p.CONFIG["poisson_background"]+np.einsum("n,nyx->yx",points[:,3],p.psfs(mask,points[:,:3],96))
            image_error=float(np.sum(abs(model-prediction))/np.sum(model))
            candidate_is_on_grid=all(np.min(np.linalg.norm(p.grid()-pt[:3],axis=1))<1e-7 for pt in points)
            gates[f"{key}/locate_resolve_and_control_false_positives"]=pass_scene(q) and candidate_is_on_grid
            gates[f"{key}/forward_prediction_consistent"]=image_error<.075
            images.append({"scene":key,"metrics":q,"prediction_relative_l1":image_error})
    except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
        gates["complete_valid_solver_outputs"]=False
        return {"reward":0,"gates":gates,"diagnostic":str(error),"images":images}
    return {"reward":int(all(gates.values())),"gates":gates,"images":images}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("operation",choices=("prepare","grade"))
    cli.add_argument("mask",type=Path)
    cli.add_argument("challenge",type=Path)
    cli.add_argument("private",type=Path)
    cli.add_argument("--results",type=Path)
    a=cli.parse_args()
    if a.operation=="prepare":
        preflight(a.mask,a.challenge,a.private)
    elif a.results is None:
        raise ValueError("no stopped sandbox results")
    else:
        print(json.dumps(grade(a.mask,a.challenge,a.private,a.results),allow_nan=False))
