"""Public format and independent physical domain checks for the optical proposal."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import numpy as np


DESIGN_SCHEMA="new01-stwp-proposal-v1"
PUBLIC_SPECTRAL=np.linspace(.94,1.06,161)
COLUMNS=len(PUBLIC_SPECTRAL)
PIXELS=512
DX=.25
TIMES=np.linspace(-70.,150.,2751)
PLANES=np.array([0.,12.,24.,36.,48.])


class InvalidProposal(ValueError):
    pass


def read(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_size>1_000_000:
        raise InvalidProposal(f"{p.name} must be a small regular JSON file.")
    try:
        return json.loads(p.read_bytes())
    except (UnicodeDecodeError,json.JSONDecodeError) as e:
        raise InvalidProposal(f"Invalid JSON data in {p.name}") from e


def finite(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi


def parse(p):
    data=read(p)
    want={"schema","relief_heights","spatial_frequency"}
    if not isinstance(data,dict) or set(data)!=want or data["schema"]!=DESIGN_SCHEMA:
        raise InvalidProposal(f"design.json requires {', '.join(sorted(want))}.")
    h,q=data["relief_heights"],data["spatial_frequency"]
    if not isinstance(h,list) or len(h)!=4 or not all(finite(z,0.,.88) for z in h):
        raise InvalidProposal("Use four real geometrical relief heights in [0,.88].")
    if not isinstance(q,list) or len(q)!=COLUMNS or not all(finite(z,.08,.929) for z in q):
        raise InvalidProposal(f"Use {COLUMNS} real transverse cycles/length in [.08,.929].")
    return tuple(h),np.asarray(q,dtype=float)


def mask(values):
    x=(np.arange(PIXELS)-PIXELS//2)*DX
    return (np.rint(256*((values[:,None]*x[None,:]) % 1.)).astype(int)%256).astype(np.uint8)


def file_hash(p):
    digest=sha256()
    with p.open("rb") as f:
        for data in iter(lambda:f.read(1048576),b""):
            digest.update(data)
    return digest.hexdigest()


def validate(path):
    _,q=parse(path/"design.json")
    arr=path/"slm_codes.npy"
    if arr.is_symlink() or not arr.is_file() or arr.stat().st_size>110_000:
        raise InvalidProposal("Generate slm_codes.npy from the provided phase-mask converter.")
    saved=np.load(arr,allow_pickle=False)
    if saved.dtype!=np.uint8 or not np.array_equal(saved,mask(q)):
        raise InvalidProposal("Saved pixel pattern does not match design.json.")
    result=read(path/"observations.json")
    rules={"correlated","deassociated"}
    if not isinstance(result,dict) or set(result)!=rules:
        raise InvalidProposal("observations.json must contain correlated and deassociated.")
    for key,rows in result.items():
        if not isinstance(rows,list) or len(rows)!=len(PLANES):
            raise InvalidProposal(f"{key} requires five plane readouts.")
        for z,row in zip(PLANES,rows,strict=True):
            if (not isinstance(row,dict) or set(row)!={"plane","peak","FWHM","energy"}
                    or row["plane"]!=z or not finite(row["peak"],-70.,150.)
                    or not finite(row["FWHM"],.01,220.) or not finite(row["energy"],0.,1.1)):
                raise InvalidProposal(f"Invalid plane readout at {z} in {key}.")
    wave=path/"waveforms.npz"
    if wave.is_symlink() or not wave.is_file() or wave.stat().st_size>4_000_000:
        raise InvalidProposal("Missing or oversized waveform archive.")
    with ZipFile(wave) as zipfile:
        if sum(m.file_size for m in zipfile.infolist())>1_000_000:
            raise InvalidProposal("Waveforms are unreasonably large after decompression.")
    with np.load(wave,allow_pickle=False) as w:
        if set(w.files)!={"time","planes","correlated","deassociated"}:
            raise InvalidProposal("waveforms.npz must contain time, planes and both complex waveforms.")
        if not np.array_equal(w["time"],TIMES) or not np.array_equal(w["planes"],PLANES):
            raise InvalidProposal("Use the public time and observation plane grids.")
        for key in rules:
            value=w[key]
            if value.shape!=(len(PLANES),len(TIMES)) or not np.iscomplexobj(value) or not np.isfinite(value).all():
                raise InvalidProposal(f"Expected finite complex analytic waveforms for {key}.")
    if (path/"grating").is_symlink():
        raise InvalidProposal("grating must be a local directory.")
    for k in ("report.md","analysis.py","grating/metadata.json","grating/vacuum.npz","grating/device.npz"):
        p=path/k
        if not p.is_file() or p.is_symlink() or p.stat().st_size==0:
            raise InvalidProposal("Required submission file is missing: "+k)
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=Path("/app/submission"))
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--init",action="store_true")
    mode.add_argument("--render-mask",action="store_true")
    a=cli.parse_args()
    p=a.root/"design.json"
    if a.init:
        a.root.mkdir(parents=True,exist_ok=True)
        with p.open("x",encoding="utf-8") as f:
            json.dump({"schema":DESIGN_SCHEMA,"relief_heights":[0.,0.,0.,0.],"spatial_frequency":[.5]*COLUMNS},f,indent=2)
        print("Created an editable geometric baseline, before physical design.")
    elif a.render_mask:
        _,q=parse(p)
        np.save(a.root/"slm_codes.npy",mask(q),allow_pickle=False)
        print("Saved the loadable 8-bit phase array.")
    else:
        validate(a.root)
        print("Format passes. Physics and required solver use are checked independently.")


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,EOFError,BadZipFile) as e:
        raise SystemExit(str(e))
