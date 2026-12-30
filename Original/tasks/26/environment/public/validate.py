"""Validate the compact Q31 numerical submission without divulging the answer."""

import argparse
import json
import math
from pathlib import Path


FOLDER = Path(__file__).resolve().parent
SPEC = json.loads((FOLDER/"link_spec.json").read_text())


def finite_shape(value,dims):
    if not dims:
        return type(value) in (int,float) and math.isfinite(value)
    return isinstance(value,list) and len(value)==dims[0] and all(finite_shape(row,dims[1:]) for row in value)


def check(record):
    if not isinstance(record,dict):
        return ["answer.json must be an object"]
    failures = []
    f = record.get("ab_fraction")
    if not finite_shape(f,()) or f not in SPEC["fraction_choices"]:
        failures.append("ab_fraction must be one listed length fraction")
    permutation = record.get("self_permutation")
    if not (isinstance(permutation,list) and all(type(k) is int for k in permutation) and
            sorted(permutation)==list(range(sum(SPEC["group_degeneracies"])))):
        failures.append("self_permutation must map 12 input indices bijectively to 12 output indices")
    analytic = record.get("analytical_ps2")
    challenge = record.get("challenges")
    if not isinstance(analytic,dict) or not isinstance(challenge,dict):
        return [*failures,"analytical_ps2 and challenges must each be objects"]
    for method in ("ab","self"):
        if not finite_shape(analytic.get(method),(2,3,3,3)):
            failures.append(f"analytical_ps2.{method} must be a 2×3×3×3 numeric array")
        cases = challenge.get(method)
        if not isinstance(cases,list) or len(cases)!=2:
            failures.append(f"challenges.{method} must have two records")
            continue
        keys = {"variance_ps2":(),"q95_width_ps":(),"first_delays_ps":(12,),"relative_derivative_error":()}
        for i,case in enumerate(cases):
            if not isinstance(case,dict):
                failures.append(f"challenges.{method}.{i} must be an object")
                continue
            failures.extend(f"invalid {method} challenge {i} field {k}" for k,shape in keys.items()
                            if not finite_shape(case.get(k),shape))
    return failures


def load(submission):
    record_path = submission/"answer.json"
    failures = []
    try:
        if record_path.stat().st_size>200_000:
            raise ValueError("answer.json exceeds 200 kB")
        answer = json.loads(record_path.read_text())
        failures = check(answer)
    except (OSError,ValueError) as exc:
        failures.append(str(exc))
        answer = None
    if not (submission/"report.md").is_file():
        failures.append("missing report.md")
    source = submission/"source"
    if not source.is_dir() or not any(k.is_file() for k in source.iterdir()):
        failures.append("missing source files")
    return answer,failures


def initialize(path):
    (path/"source").mkdir(parents=True,exist_ok=True)
    answer = path/"answer.json"
    if not answer.exists():
        answer.write_text(json.dumps({"ab_fraction":None,"self_permutation":[],
                         "analytical_ps2":{},"challenges":{}},indent=2)+"\n",encoding="utf-8")
    (path/"report.md").touch()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--submission",type=Path,default=Path("/app/submission"))
    parser.add_argument("--init",action="store_true")
    args = parser.parse_args()
    if args.init:
        initialize(args.submission)
    _,errors = load(args.submission)
    print("\n".join(errors) if errors else "Submission schema and files complete.")
    raise SystemExit(0 if args.init or not errors else 1)
