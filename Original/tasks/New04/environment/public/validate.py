"""Check that the stopped submission has the required mask and runnable entries."""

import argparse
import json
import math
from pathlib import Path
import re


FIELDS = {"cx", "cy", "qx", "qy", "qxy", "bx", "by"}


def inspect(root):
    errors=[]
    for name in ("mask.json", "forward.py", "reconstruct.py", "design.py", "report.md"):
        path=root/name
        bound=24_000 if name=="mask.json" else 2_000_000
        if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=bound:
            errors.append(f"missing or invalid file {name}")
    source=[q for q in root.glob("*.py") if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.py",q.name)]
    if len(source)>16 or any(q.is_symlink() or not q.is_file() or not 0<q.stat().st_size<=2_000_000 for q in source):
        errors.append("invalid or too many top-level Python sources")
    if errors:
        return errors
    if sum(q.stat().st_size for q in [*source,root/"mask.json",root/"report.md"])>4_000_000:
        return ["submission sources exceed the total size bound"]
    value=json.loads((root/"mask.json").read_bytes())
    rows=value.get("lenslets") if isinstance(value,dict) else None
    if not isinstance(rows,list) or not 5<=len(rows)<=9 or any(
        not isinstance(row,dict) or set(row)!=FIELDS or
        any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>50 for x in row.values())
        or row["cx"]**2+row["cy"]**2>=1 for row in rows
    ):
        errors.append("mask.json must contain 5 to 9 lenslets, each with seven finite numerical fields")
    return errors


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path,nargs="?",default=Path("/app/submission"))
    options=parser.parse_args()
    try:
        errors=inspect(options.root)
    except (OSError,ValueError,OverflowError,RecursionError) as error:
        errors=[str(error)]
    print("\n".join(errors) if errors else "Submission contents and mask format complete.")
    raise SystemExit(bool(errors))
