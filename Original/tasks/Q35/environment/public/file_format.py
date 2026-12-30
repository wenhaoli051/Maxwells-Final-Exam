"""The public Q35 submission schema and format-only validator."""

import errno
import json
import math
import os
from pathlib import Path
import stat

import numpy as np

from disk_geometry import Disk


class InvalidDesign(ValueError):
    pass


def strict_keys(d, names, label):
    if not isinstance(d,dict) or set(d)!=set(names):
        raise InvalidDesign(label+" fields must be "+", ".join(names))


def strict_json(pairs):
    d={}
    for key,value in pairs:
        if key in d:
            raise InvalidDesign("Duplicate key "+key)
        d[key]=value
    return d


def read_json(path,limit=16384):
    p=Path(path)
    try:
        if not stat.S_ISDIR(p.parent.lstat().st_mode):
            raise InvalidDesign("Submission must be in a real directory")
        flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
        with os.fdopen(os.open(p,flags),"rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise InvalidDesign(p.name+" must be a regular file")
            content=f.read(limit+1)
        if len(content)>limit:
            raise InvalidDesign(p.name+" exceeds its size limit")
        return json.loads(content,object_pairs_hook=strict_json)
    except (FileNotFoundError,PermissionError,IsADirectoryError,UnicodeDecodeError,json.JSONDecodeError) as e:
        raise InvalidDesign("Cannot read regular JSON file "+p.name) from e
    except OSError as e:
        if e.errno in (errno.ELOOP,errno.EINVAL):
            raise InvalidDesign(p.name+" must be a regular file") from e
        raise


def number(value,a,b,label):
    if type(value) not in (float,int) or not math.isfinite(value) or not a<=value<=b:
        raise InvalidDesign(f"{label} must be a finite number in [{a},{b}]")
    return float(value)


def design_record(data):
    strict_keys(data,("schema","shape","resonances"),"design.json")
    if data["schema"]!="directional-disk-v1":
        raise InvalidDesign("Use design schema directional-disk-v1")
    d=data["shape"]
    strict_keys(d,("a1","a2"),"shape")
    disk=Disk(number(d["a1"],.20,.49,"a1"),number(d["a2"],-.035,.035,"a2"))
    try:
        disk.validate()
    except ValueError as e:
        raise InvalidDesign(str(e)) from e
    modes=data["resonances"]
    strict_keys(modes,("te_even","te_odd","tm"),"resonances")
    record={}
    for tag,item in modes.items():
        strict_keys(item,("kr_real","kr_imag"),tag)
        real=number(item["kr_real"],25,27,tag+"/kr_real")
        imag=number(item["kr_imag"],-1,-1e-9,tag+"/kr_imag")
        record[tag]=complex(real,imag)
    return disk, record


WAVE_CLAIMS=("Q","sector_35","leak_fraction","parity")
RAY_CLAIMS=("te_sector_35","tm_sector_35","te_mean_cos","tm_mean_cos")


def diagnostic_record(data):
    strict_keys(data,("schema","ray","waves","orbit"),"diagnostics")
    if data["schema"]!="disk-diagnostics-v1":
        raise InvalidDesign("Use diagnostics schema disk-diagnostics-v1")
    strict_keys(data["ray"],RAY_CLAIMS,"ray")
    for key,value in data["ray"].items():
        number(value,-1 if key.endswith("cos") else 0,1,key)
    strict_keys(data["waves"],("te_even","te_odd","tm"),"waves")
    for tag,row in data["waves"].items():
        strict_keys(row,WAVE_CLAIMS,tag)
        for key,value in row.items():
            if key=="Q":
                number(value,1,1e10,tag+"/Q")
            else:
                number(value,-1 if key=="parity" else 0,1,tag+"/"+key)
    orbit=data["orbit"]
    strict_keys(orbit,("mode","points","growth","localization_ratio","shifted_null90","shifted_tail_fraction","classification"),"orbit")
    if orbit["mode"] not in ("te_even","te_odd"):
        raise InvalidDesign("orbit.mode must be one of the two TE modes")
    points=orbit["points"]
    if (not isinstance(points,list) or not 3<=len(points)<=10
            or any(not isinstance(q,list) or len(q)!=2 for q in points)):
        raise InvalidDesign("Genuine closed orbit requires 3-10 ordered [s/P,p] vertices")
    for s,p in points:
        number(s,0,1,"orbit/s")
        number(p,-.99999,.99999,"orbit/p")
    number(orbit["growth"],1.,1e8,"orbit/growth")
    number(orbit["localization_ratio"],0.,1e5,"orbit/localization_ratio")
    number(orbit["shifted_null90"],0.,1e5,"orbit/shifted_null90")
    number(orbit["shifted_tail_fraction"],0.,1.,"orbit/shifted_tail_fraction")
    if orbit["classification"] not in ("localized","not_resolved"):
        raise InvalidDesign("orbit/classification must be localized or not_resolved")
    return data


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
