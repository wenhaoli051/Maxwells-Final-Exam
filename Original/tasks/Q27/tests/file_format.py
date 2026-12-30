"""Public Q27 file checks and fixed problem identifiers. No scoring or author data."""

import errno
import json
import math
import os
from pathlib import Path
import stat

import numpy as np


SCHEMA="coherent-drive-v1"
DIAGNOSTIC_SCHEMA="deposition-diagnostics-v1"
AREAS=("area-0.30","area-0.60","area-0.82")
BANDS=("mono","mid","wide")
LOCAL_METRICS=("effective_count","variance_ratio","correlated_gain","spectral_null_gain")
GLOBAL_METRICS=("same_spot_field_correlation","distant_areas_intensity_correlation")
NSTATES=13


class InvalidSubmission(ValueError):
    pass


def strict_object(pairs):
    decoded={}
    for key,value in pairs:
        if key in decoded:
            raise InvalidSubmission("Duplicate JSON key: "+key)
        decoded[key]=value
    return decoded


def read_json(path,limit=32768):
    file=Path(path)
    try:
        if not stat.S_ISDIR(file.parent.lstat().st_mode):
            raise InvalidSubmission("Submission directory must be a real directory")
        flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
        with os.fdopen(os.open(file,flags),"rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise InvalidSubmission(file.name+" must be a regular file")
            content=handle.read(limit+1)
        if len(content)>limit:
            raise InvalidSubmission(file.name+" exceeds the allowed JSON size")
        return json.loads(content,object_pairs_hook=strict_object)
    except (FileNotFoundError,PermissionError,IsADirectoryError) as e:
        raise InvalidSubmission("Cannot read "+file.name) from e
    except OSError as e:
        if e.errno in (errno.ELOOP,errno.EINVAL):
            raise InvalidSubmission(file.name+" must be a regular file") from e
        raise
    except (UnicodeDecodeError,json.JSONDecodeError) as e:
        raise InvalidSubmission(file.name+" is not valid UTF-8 JSON") from e


def object_keys(value,keys,label):
    if not isinstance(value,dict) or set(value)!=set(keys):
        raise InvalidSubmission(label+" keys must be "+", ".join(keys))
    return value


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def parse_drives(data):
    object_keys(data,("schema","drives"),"design.json")
    if data["schema"]!=SCHEMA:
        raise InvalidSubmission("Use schema "+SCHEMA)
    areas=object_keys(data["drives"],AREAS,"drives")
    out={}
    for region,design in areas.items():
        named=object_keys(design,BANDS,region)
        out[region]={}
        for band,pairs in named.items():
            if (not isinstance(pairs,list) or len(pairs)!=NSTATES
                    or any(not isinstance(q,list) or len(q)!=2 or not all(map(finite,q)) for q in pairs)):
                raise InvalidSubmission(f"{region}/{band} requires {NSTATES} finite [real,imag] pairs")
            matrix=np.asarray(pairs,float)
            v=matrix[:,0]+1j*matrix[:,1]
            total=float(np.linalg.norm(v))
            if not math.isfinite(total) or abs(total-1)>2e-6:
                raise InvalidSubmission(f"{region}/{band} must have unit power (sum abs^2 = 1)")
            out[region][band]=v
    return out


def parse_diagnostics(data):
    object_keys(data,("schema","depths"),"diagnostics.json")
    if data["schema"]!=DIAGNOSTIC_SCHEMA:
        raise InvalidSubmission("Use schema "+DIAGNOSTIC_SCHEMA)
    d=object_keys(data["depths"],(a[5:] for a in AREAS),"depths")
    for depth,row in d.items():
        object_keys(row,("area","spot",*GLOBAL_METRICS),depth)
        for region in ("area","spot"):
            object_keys(row[region],LOCAL_METRICS,depth+"/"+region)
            for name,val in row[region].items():
                if not finite(val):
                    raise InvalidSubmission(depth+"/"+region+"/"+name+" must be finite")
        for name in GLOBAL_METRICS:
            if not finite(row[name]):
                raise InvalidSubmission(depth+"/"+name+" must be finite")
    return d


def check_report(path):
    current=Path(path)
    try:
        if not stat.S_ISREG(current.lstat().st_mode):
            raise InvalidSubmission("report.md must be a regular file")
        if current.stat().st_size>2_000_000:
            raise InvalidSubmission("report.md exceeds 2 MB; keep field arrays separate")
        if not current.read_text(encoding="utf-8").strip():
            raise InvalidSubmission("report.md is empty")
    except (OSError, UnicodeDecodeError) as error:
        raise InvalidSubmission("report.md is missing or not readable UTF-8") from error


if __name__=="__main__":
    import argparse

    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path,nargs="?",default=Path("/app/submission"))
    p.add_argument("--checkpoint",action="store_true",help="check design.json only before longer calculations")
    args=p.parse_args()
    try:
        parse_drives(read_json(args.directory/"design.json"))
        if not args.checkpoint:
            parse_diagnostics(read_json(args.directory/"diagnostics.json"))
            check_report(args.directory/"report.md")
    except InvalidSubmission as e:
        p.exit(1,str(e)+chr(10))
    if args.checkpoint:
        print("Design is syntactically valid. The diagnostics, report and required solver call are still due.")
    else:
        print("All three files pass the format check. Run the required simulator on the exact final design.")
