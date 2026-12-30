"""Registered proof for five prescribed Maxwell–Bloch runs on one saved design."""

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate import FILENAMES, PROTOCOL, PROTOCOL_PATH, design


VERSION="ee0f5cc0082b139f8b199e584757985c9bbf5a190b42af49aad084aeeb3b2114"
SOLVER=Path("/usr/local/bin/maxwell-bloch")


def sha(path):
    out=hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            out.update(block)
    return out.hexdigest()


def manifest(folder):
    result={}
    for case in PROTOCOL["cases"]:
        actual=folder/case
        if actual.is_symlink() or not actual.is_dir():
            raise ValueError(f"missing case {case}")
        for name in FILENAMES:
            p=actual/name
            if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=100_000_000:
                raise ValueError(f"invalid file {case}/{name}")
            result[f"{case}/{name}"]=sha(p)
    blob=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    return result,hashlib.sha256(blob).hexdigest()


def spec(choice,name):
    row=PROTOCOL["cases"][name]
    return {**{k:PROTOCOL[k] for k in ("device","pump","w_atom","injected_w","gamma_perp","gamma_parallel",
                                       "dt_fraction","seed")},
            "start":PROTOCOL["drive_start"],"ramp":PROTOCOL["drive_ramp"],"stop":row["stop"],
            "cells":row["cells"],"stride":row["cells"]//10,"drive":choice.get(row["amplitude"],0.)}


def simulate(root):
    choice=design(root/"design.json")
    candidate=sha(root/"design.json")
    stages=root/"cases"
    stages.mkdir(exist_ok=True)
    if stages.is_symlink():
        raise ValueError("submission cases must be a real directory")
    temporary=root/f".solve_{uuid4().hex}"
    temporary.mkdir(mode=0o700)

    def integrate(name):
        cfg=spec(choice,name)
        pending=temporary/name
        pending.mkdir(mode=0o700)
        args=[str(SOLVER),"--out",str(pending/"field")]
        for key,value in cfg.items():
            args.extend(("--"+key.replace("_","-"),str(value)))
        tick=time.monotonic()
        with (pending/"solver.log").open("xb") as log:
            child=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=1360)
        millis=round((time.monotonic()-tick)*1000)
        if child.returncode:
            raise RuntimeError(f"Maxwell-Bloch case {name} returned {child.returncode}")
        (pending/"receipt.json").write_text(json.dumps({"case":name,"parameters":cfg,"wall_ms":millis})+"\n")
        previous=stages/name
        if previous.exists():
            previous.rename(temporary/f"previous_{name}")
        pending.rename(previous)
        return name,millis

    names=sorted(PROTOCOL["cases"],key=lambda n:(
        PROTOCOL["cases"][n]["cells"]**2*PROTOCOL["cases"][n]["stop"]),reverse=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        timings=dict(pool.map(integrate,names))
    if sha(root/"design.json")!=candidate:
        raise ValueError("drive amplitudes changed during the solver call")
    evidence,sha_manifest=manifest(stages)
    shutil.rmtree(temporary)
    return {"solver":"Maxwell-Bloch","solver_version":VERSION,"schema":"q33-maxwell-bloch-attractors-v2",
            "candidate_sha256":candidate,"contract_sha256":sha(PROTOCOL_PATH),"binary_sha256":sha(SOLVER),
            "raw_manifest_sha256":sha_manifest,"files":evidence,"completed_case_wall_ms":timings}


if __name__=="__main__":
    try:
        receipt=simulate(Path("/app/submission"))
    except ValueError as exc:
        print(str(exc),file=sys.stderr)
        raise SystemExit(42)
    print(json.dumps(receipt,allow_nan=False,separators=(",",":")))
