"""Perform a reproducible outgoing eigenvalue solve on a saved Q35 structure."""

import argparse
from dataclasses import replace
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np

from disk_geometry import Disk
from finite_disk import modes
from file_format import InvalidDesign,design_record, read_json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--design",type=Path)
    p.add_argument("--a1",type=float)
    p.add_argument("--a2",type=float,default=0.)
    p.add_argument("--polar",choices=("TE","TM"),default="TE")
    p.add_argument("--shift",type=float,action="append")
    p.add_argument("--fine",action="store_true")
    p.add_argument("--output",type=Path)
    c=p.parse_args()
    if c.design is None and c.a1 is None and not c.shift:
        c.design=Path("/app/submission/design.json")
    if c.design is not None:
        if c.a1 is not None or c.shift or c.fine:
            p.error("A design-bound solve uses the fixed public mesh, polarization and supplied mode search centres.")
        disk,guesses=design_record(read_json(c.design))
        digest=hashlib.sha256(c.design.read_bytes()).hexdigest()
        centers=tuple(k.real for key,k in guesses.items() if key.startswith("te"))
        shifts=centers if abs(centers[0]-centers[1])>.21 else (sum(centers)/2,)
    else:
        if c.a1 is None or not c.shift or len(c.shift)>3:
            p.error("Without --design set --a1 and between one and three --shift values")
        disk=Disk(c.a1,c.a2,polar=c.polar)
        shifts=tuple(c.shift)
        digest=None
    if any(not 24.7<=k<=27.3 for k in shifts):
        p.error("Search centre outside the stated frequency interval")
    params=({"h":.038,"order":5,"start":2.15,"outer":2.94,"alpha":1.33} if c.fine
            else {"h":.047,"order":5,"start":2.03,"outer":2.76,"alpha":1.20})
    result=modes(disk,shifts=shifts,n_eigen=12,n_threads=6,include_near=bool(c.output),**params)
    reported=[]
    for idx,mode in enumerate(result["candidates"]):
        sig=mode["signature"]
        k=mode["k"]
        reported.append({"idx":idx,"k":[k.real,k.imag],"Q":mode["Q"],
                         "parity":float(np.vdot(sig,sig[(-np.arange(len(sig)))%len(sig)]).real),
                         "equation_residual":mode["eigen_residual"]})
        if c.output:
            keys={key:data for key,data in mode.items() if isinstance(data,np.ndarray)}
            np.savez_compressed(c.output.with_name(c.output.name+f"-{idx:02d}").with_suffix(".npz"),**keys)
    if not reported:
        raise RuntimeError("No finite outgoing cavity resonance was located")
    print(json.dumps({"schema":'q35_ngsolve_deformed_microdisk_v1',"status":"ok","solver":"NGSolve","version":result["version"],"solver_version":result["version"],"candidate_sha256":digest,
                      "geometry":result["structure"],"mesh":result["mesh"],"resonances":reported},allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except InvalidDesign as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
