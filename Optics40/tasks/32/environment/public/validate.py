"""Validate Q33 submission structure without evaluating the physics."""

import argparse
import json
import math
from pathlib import Path


PUBLIC = Path(__file__).resolve().parent
PROTOCOL_PATH = PUBLIC/"protocol.json"
PROTOCOL = json.loads(PROTOCOL_PATH.read_bytes())
FILENAMES = ("field_trace.csv","field_inversion.csv","field_status.txt")
BRANCHES = ("free","drive_a","drive_b")


def vector(x, n=None):
    return (isinstance(x,list) and (n is None or len(x)==n)
            and all(type(v) in (int,float) and math.isfinite(v) for v in x))


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000:
        raise ValueError(f"Absent, oversized or non-regular {path.name}")
    return json.loads(path.read_bytes())


def design(path):
    z=read(path)
    keys=("drive_a","drive_b")
    if not isinstance(z,dict) or set(z)!=set(keys) or not vector([z[key] for key in keys],2):
        raise ValueError("design requires two finite drive amplitudes")
    if z!=PROTOCOL["drive_amplitudes"]:
        raise ValueError("The drive conditions must match protocol.json")
    return z


def branch(z):
    return (isinstance(z,dict)
            and vector(z.get("active_frequencies"))
            and vector(z.get("active_powers"),len(z["active_frequencies"]))
            and isinstance(z.get("dormant_poles"),list) and all(vector(p,2) for p in z["dormant_poles"])
            and vector(z.get("coherent_facet"),2) and vector(z.get("population"),9))


def pairs(z, count=None):
    return (isinstance(z,list) and (count is None or len(z)==count)
            and all(vector(p,2) for p in z))


def observations(z):
    return (
        isinstance(z,dict) and isinstance(z.get("autonomous"),list) and len(z["autonomous"])==2
        and all(pairs(w) for w in z["autonomous"])
        and pairs(z.get("coherent_monitor"),2) and vector(z.get("population"),9)
    )


def two_windows(z):
    return isinstance(z,list) and len(z)==2 and all(pairs(w) for w in z)


def inspect(root):
    errors=[]
    try:
        design(root/"design.json")
        a=read(root/"answer.json")
        if not pairs(a.get("passive_poles"),2) or not pairs(a.get("thresholds"),2):
            errors.append("passive_poles and thresholds must each contain two [Re,Im] or [frequency,pump] pairs")
        if not all(branch(a["stationary"].get(name)) for name in BRANCHES):
            errors.append("stationary needs free, drive_a, drive_b rows with active_frequencies, active_powers, dormant_poles, coherent_facet and nine population values")
        for name in PROTOCOL["cases"]:
            if not observations(a["observations"].get(name)):
                errors.append(f"{name}: observations require autonomous (two arrays of [omega,power]), coherent_monitor (two [Re,Im]), and nine population values")
            if not name.startswith("free_") and not two_windows(a["startup"].get(name)):
                errors.append(f"{name}: startup requires two arrays of [omega,power] before ramp")
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:
        errors.append(str(exc))
    for name in PROTOCOL["cases"]:
        for p in (root/"cases"/name/f for f in FILENAMES):
            if p.is_symlink() or not p.is_file() or not p.stat().st_size:
                errors.append(f"missing cases/{name}/{p.name}")
    report=root/"report.md"
    if not report.is_file() or report.is_symlink() or report.stat().st_size==0:
        errors.append("save a nonempty report.md")
    source=root/"source"
    if source.is_symlink() or not source.is_dir() or not any(p.is_file() and not p.is_symlink() for p in source.iterdir()):
        errors.append("save runnable theory and analysis under source/")
    return errors


def create(root):
    root.mkdir(parents=True,exist_ok=True)
    (root/"source").mkdir(exist_ok=True)
    (root/"report.md").touch()
    row={"active_frequencies":[],"active_powers":[],"dormant_poles":[],"coherent_facet":[],"population":[]}
    template={
        "design.json":PROTOCOL["drive_amplitudes"],
        "answer.json":{
            "passive_poles":[],"thresholds":[],
            "stationary":dict.fromkeys(BRANCHES,row),
            "observations":{name:{"autonomous":[[],[]],"coherent_monitor":[[],[]],"population":[]}
                            for name in PROTOCOL["cases"]},
            "startup":{name:[[],[]] for name in PROTOCOL["cases"] if not name.startswith("free_")},
        },
    }
    for name,value in template.items():
        path=root/name
        if not path.exists():
            path.write_text(json.dumps(value,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path("/app/submission"))
    parser.add_argument("--init",action="store_true")
    args=parser.parse_args()
    if args.init:
        create(args.root)
    errors=inspect(args.root)
    print("\n".join(errors) if errors else "Submission files and schema are complete.")
    raise SystemExit(0 if args.init or not errors else 1)
