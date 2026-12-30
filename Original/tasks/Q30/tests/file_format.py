"""Public Q30 JSON schema and format-only checks."""

import errno
import json
import math
import os
from pathlib import Path
import stat

import numpy as np

from lantern_geometry import Lantern


OUTPUTS=("LP01","LP11x","LP11y")
LENGTHS=("long","short")
DIAG_KEYS=("power_matrix","worst_input","min_singular_power","mdl_db")


class InvalidDesign(ValueError):
    pass


def read_json(path,limit=16384):
    p=Path(path)

    def unambiguous_pairs(items):
        d={}
        for k,v in items:
            if k in d:
                raise InvalidDesign("Repeated key: "+k)
            d[k]=v
        return d

    try:
        if not stat.S_ISDIR(p.parent.lstat().st_mode):
            raise InvalidDesign("Submission directory must be an ordinary directory.")
        flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
        with os.fdopen(os.open(p,flags),"rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise InvalidDesign(p.name+" must be a regular file.")
            raw=f.read(limit+1)
        if len(raw)>limit:
            raise InvalidDesign(p.name+" is too large.")
        return json.loads(raw,object_pairs_hook=unambiguous_pairs)
    except (FileNotFoundError,PermissionError,IsADirectoryError,UnicodeDecodeError,json.JSONDecodeError) as e:
        raise InvalidDesign("Cannot read regular JSON file "+p.name) from e
    except OSError as e:
        if e.errno in (errno.ELOOP,errno.EINVAL):
            raise InvalidDesign(p.name+" must be a regular file.") from e
        raise


def keys(obj,available,msg):
    if not isinstance(obj,dict) or set(obj)!=set(available):
        raise InvalidDesign(msg+" must contain exactly "+", ".join(available))


def number(x,bounds,msg):
    if type(x) not in (float,int) or not math.isfinite(x) or not bounds[0]<=x<=bounds[1]:
        raise InvalidDesign(msg+f" must be finite and in {bounds}.")
    return float(x)


def vector(row,n,bounds,msg):
    if not isinstance(row,list) or len(row)!=n:
        raise InvalidDesign(msg+f" needs {n} numeric entries.")
    return tuple(number(v,bounds,msg) for v in row)


def design_record(data):
    keys(data,("schema","cores","alpha","long_length_um","mapping"),"design")
    if data["schema"]!="mode-selective-taper-v1":
        raise InvalidDesign("Use mode-selective-taper-v1.")
    keys(data["cores"],("radii_um","indices"),"cores")
    radii=vector(data["cores"]["radii_um"],3,(1.5,2.25),"Core radii")
    index=vector(data["cores"]["indices"],3,(1.453,1.478),"Core indices")
    alpha=number(data["alpha"],(-.24,.48),"alpha")
    length=number(data["long_length_um"],(5200.,7800.),"Long taper length")
    mapping=data["mapping"]
    if not isinstance(mapping,list) or not all(isinstance(x,str) for x in mapping) or sorted(mapping)!=sorted(OUTPUTS):
        raise InvalidDesign("mapping must be a permutation of "+", ".join(OUTPUTS))
    try:
        shape=Lantern(radii,index,alpha).validate()
    except ValueError as e:
        raise InvalidDesign(str(e)) from e
    return shape,length,tuple(OUTPUTS.index(x) for x in mapping)


def diagnostic_record(data):
    keys(data,("schema","at_1370_nm"),"diagnostics")
    if data["schema"]!="taper-propagation-v1":
        raise InvalidDesign("Use taper-propagation-v1.")
    d=data["at_1370_nm"]
    keys(d,LENGTHS,"at_1370_nm")
    r={}
    for tag,dataset in d.items():
        keys(dataset,DIAG_KEYS,tag)
        raw=dataset["power_matrix"]
        if not isinstance(raw,list) or len(raw)!=3:
            raise InvalidDesign(tag+" power_matrix must have three rows.")
        values=np.array([vector(a,3,(0,1.000001),tag+" power_matrix") for a in raw])
        if np.max(values.sum(0))>1+2e-5:
            raise InvalidDesign(tag+" guided power exceeds the launch power.")
        raw=dataset["worst_input"]
        if not isinstance(raw,list) or len(raw)!=3:
            raise InvalidDesign(tag+" worst_input must have three complex entries.")
        v=np.asarray([vector(a,2,(-1.00001,1.00001),tag+" worst_input") for a in raw])
        v=v[:,0]+1j*v[:,1]
        if abs(float(np.linalg.norm(v))-1)>2e-5:
            raise InvalidDesign(tag+" worst_input must have unit power.")
        r[tag]={"power_matrix":values,"worst_input":v,
                "min_singular_power":number(dataset["min_singular_power"],(0.,1.000001),tag+" min_singular_power"),
                "mdl_db":number(dataset["mdl_db"],(0.,100.),tag+" mdl_db")}
    return r


def check_report(path):
    current=Path(path)
    try:
        if not stat.S_ISREG(current.lstat().st_mode):
            raise InvalidDesign("report.md must be a regular file")
        if current.stat().st_size>2_000_000:
            raise InvalidDesign("report.md exceeds 2 MB; keep field arrays separate")
        if not current.read_text(encoding="utf-8").strip():
            raise InvalidDesign("report.md is empty")
    except (OSError, UnicodeDecodeError) as error:
        raise InvalidDesign("report.md is missing or not readable UTF-8") from error


if __name__=="__main__":
    import argparse

    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path,nargs="?",default=Path("/app/submission"))
    p.add_argument("--checkpoint",action="store_true",help="check design.json only before longer calculations")
    args=p.parse_args()
    try:
        design_record(read_json(args.directory/"design.json"))
        if not args.checkpoint:
            diagnostic_record(read_json(args.directory/"diagnostics.json"))
            check_report(args.directory/"report.md")
    except InvalidDesign as e:
        p.exit(1,str(e)+chr(10))
    if args.checkpoint:
        print("Design is syntactically valid. The diagnostics, report and required solver call are still due.")
    else:
        print("All three files pass the format check. Run the required simulator on the exact final design.")
