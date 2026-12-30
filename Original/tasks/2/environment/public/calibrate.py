"""Registered physical calibration of the saved relief layout."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import meep as mp
from meep import _meep
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pixel_geometry import CFG, P, solve, transfer


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(root):
    layout=root/"layout.npy"
    if layout.is_symlink() or layout.stat().st_size>1_000_000:
        raise ValueError("invalid stopped relief layout")
    candidate=digest(layout)
    states=np.load(layout,allow_pickle=False)
    n=CFG["macro_side"]
    if states.shape!=(n,n,2) or states.dtype.kind not in "ui" or states.min()<0 or states.max()>=CFG["phase_states"]:
        raise ValueError("layout is not an allowed relief state grid")
    states=np.sort(states,axis=2)
    axis=(np.arange(n)-(n-1)/2)*2*CFG["pixel_pitch"]
    xx,yy=np.meshgrid(axis,axis)
    inc=np.exp(-(xx**2+yy**2)/CFG["illumination_waist"]**2)
    inc*=((xx**2+yy**2)<(4.85*CFG["coordinate_waist"])**2)
    flat=solve([0])
    raw={}
    uniform={}
    for state in np.unique(states):
        sample=flat if int(state)==0 else solve([int(state)])
        uniform[int(state)]=[float(x) for x in (transfer(sample,flat)[0].real,transfer(sample,flat)[0].imag)]
        raw.update({f"state{state}_{k}":v for k,v in sample.items()})
    pairs,locations=np.unique(states.reshape(-1,2),axis=0,return_inverse=True)
    weighting=np.bincount(locations,weights=abs(inc).ravel()**2)
    selected=[i for i in sorted(range(len(pairs)),key=lambda i:(-weighting[i],*pairs[i]))
              if pairs[i,0]!=pairs[i,1]][:P["maximum_measured_pair_classes"]]
    measured=[]
    if selected:
        pair_flat=solve([0,0])
        for i in selected:
            a,b=map(int,pairs[i])
            sample=solve([a,b])
            t,parasites,_=transfer(sample,pair_flat)
            measured.append({"states":[a,b],"working_coefficient":[t.real,t.imag],
                             "parasitic_propagating_power":parasites})
            raw.update({f"pair{a}_{b}_{k}":v for k,v in sample.items()})
    if digest(layout)!=candidate:
        raise ValueError("layout changed during calibration")
    results=root/"meep_calibration.npz"
    temporary=root/"meep_calibration.partial.npz"
    np.savez_compressed(temporary,**raw)
    temporary.replace(results)
    meta=root/"calibration_manifest.json"
    meta.write_text(json.dumps({"states":uniform,"pairs":measured,"layout_sha256":candidate},
                               indent=2,allow_nan=False)+"\n",encoding="utf-8")
    checksum=digest(results)
    return {"solver":"Meep","solver_version":str(mp.__version__),"schema":"finite-optical-relief-calibration-v1",
            "candidate_sha256":candidate,"contract_sha256":digest(Path(__file__).with_name("hologram.json")),
            "binary_sha256":digest(Path(_meep.__file__)),"raw_manifest_sha256":checksum,
            "files":{"meep_calibration.npz":checksum,"calibration_manifest.json":digest(meta)}}


if __name__=="__main__":
    mp.verbosity(0)
    try:
        print(json.dumps(run(Path("/app/submission")),allow_nan=False))
    except (OSError,ValueError,TypeError) as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
