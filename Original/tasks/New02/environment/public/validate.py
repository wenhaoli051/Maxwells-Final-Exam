import argparse
import json
from pathlib import Path

import numpy as np


def validate(root):
    settings=json.loads(Path(__file__).with_name("hologram.json").read_bytes())
    required=("layout.npy","encode.py","propagate.py","zero_line.json","report.md")
    errors=[f"missing or invalid {name}" for name in required if
            not (root/name).is_file() or (root/name).is_symlink() or not 0<(root/name).stat().st_size<=1_000_000]
    if errors:
        return errors
    n=settings["macro_side"]
    with (root/"layout.npy").open("rb") as handle:
        marker=handle.read(6)
        if marker!=b"\x93NUMPY":
            return ["layout.npy must be a plain NumPy array file"]
        handle.seek(0)
        x=np.load(handle,allow_pickle=False)
    if x.shape!=(n,n,2) or x.dtype.kind not in "ui" or np.min(x)<0 or np.max(x)>=settings["phase_states"]:
        errors.append("layout is outside the declared integer state grid")
    r=json.loads((root/"zero_line.json").read_bytes())
    coordinates=np.array(r.get("coordinates"),float)
    if (coordinates.ndim!=2 or coordinates.shape[1]!=3 or not 12<=len(coordinates)<=10_000
            or not np.isfinite(coordinates).all() or np.amax(np.abs(coordinates))>10
            or type(r.get("closed")) is not bool):
        errors.append("zero_line.json needs coordinates [N,3] and boolean closed")
    return errors


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",nargs="?",type=Path,default=Path("/app/submission"))
    try:
        errors=validate(p.parse_args().root)
    except (OSError,ValueError,AttributeError,TypeError,OverflowError,RecursionError) as error:
        errors=[str(error)]
    print("\n".join(errors) if errors else "Submission schema and files complete.")
    raise SystemExit(bool(errors))
