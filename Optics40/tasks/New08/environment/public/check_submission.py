"""Validate the stopped files or one receiver result using the declared public schema."""

import argparse
import json
from pathlib import Path
import zipfile

import numpy as np


FILES={"recover.py":200_000,"design.json":24_000,"report.md":200_000}
RESULT_KEYS={"strain_ue","signed_lag_hz","confidence","source_m","source_waveforms_ue"}


def bounded_file(path,limit):
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=limit:
        raise ValueError(f"missing or invalid regular file {path.name}")
    return path


def candidate(root):
    for name,limit in FILES.items():
        bounded_file(root/name,limit)
    doc=json.loads((root/"design.json").read_bytes())
    if not isinstance(doc,dict):
        raise ValueError("design.json is a JSON object describing the chosen readout")
    for k in ("demultiplexing","signed_lag","confidence_rule","matched_budget_control"):
        if not isinstance(doc.get(k),str) or not doc[k].strip():
            raise ValueError(f"design.json requires a short {k} description")
    return doc


def result_members(path):
    bounded_file(path,480_000)
    with zipfile.ZipFile(path) as z:
        info=z.infolist()
        if len(info)!=len(RESULT_KEYS) or {q.filename for q in info}!={k+".npy" for k in RESULT_KEYS}:
            raise ValueError("NPZ must contain exactly the five result members")
        if any(q.file_size>85_000 for q in info):
            raise ValueError("one uncompressed member exceeds the result bound")
    with np.load(path,allow_pickle=False) as z:
        result={key:z[key] for key in RESULT_KEYS}
    sources=result["source_m"]
    count=len(sources) if sources.ndim==1 else -1
    target=(48,148)
    if count not in (0,1,2) or result["source_waveforms_ue"].shape!=(count,48):
        raise ValueError("source array shapes must be (count,) and (count,48), count=0,1,2")
    if any(result[k].shape!=target for k in ("strain_ue","signed_lag_hz","confidence")):
        raise ValueError("dense arrays need shape (48,148)")
    if result["confidence"].dtype.kind!="b":
        raise ValueError("confidence requires boolean dtype")
    for k,v in result.items():
        if k!="confidence" and (v.dtype.kind not in "fiu" or not np.isfinite(v).all()):
            raise ValueError(f"{k} must be a finite real array")
    if count and (np.any(np.diff(sources)<=0) or np.min(sources)<0 or np.max(sources)>130):
        raise ValueError("reported locations must be increasing on the fibre")
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,default=Path("/app/submission"))
    ap.add_argument("--result",type=Path)
    opt=ap.parse_args()
    try:
        candidate(opt.root)
        if opt.result:
            result_members(opt.result)
    except (OSError,ValueError,TypeError,OverflowError,KeyError,zipfile.BadZipFile) as exc:
        raise SystemExit(str(exc))
    print("Submission and optional receiver result have the expected format.")
