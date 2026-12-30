"""Run private preparation and grading inside the trusted optics container."""

import json
from pathlib import Path
import sys

import numpy as np

from verifier_camera56 import grade, preflight


def write(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")


def main(mode):
    parent=Path("/protected")
    challenge,private,results=(parent/name for name in ("challenge","private","results"))
    mask=Path("/candidate/mask.json")
    if mode=="prepare":
        try:
            preflight(mask,challenge,private)
        except ValueError as exc:
            if not str(exc).startswith("fabrication violation "):
                raise
            write(parent/"GRADE.json",{"status":"scored","reward":0,"gates":{"fabrication":False},"reason":str(exc)})
    elif mode=="grade":
        forwarded=results/"psfs.npy"
        if forwarded.is_file():
            try:
                with forwarded.open("rb") as stream:
                    version=np.lib.format.read_magic(stream)
                    if version==(1,0):
                        shape,_,dtype=np.lib.format.read_array_header_1_0(stream)
                    elif version==(2,0):
                        shape,_,dtype=np.lib.format.read_array_header_2_0(stream)
                    else:
                        raise ValueError("unsupported NumPy file encoding")
                    if (shape!=(6,56,56) or dtype.kind not in "fiu" or dtype.itemsize>8 or
                            stream.tell()+np.prod(shape)*dtype.itemsize!=forwarded.stat().st_size):
                        raise ValueError("invalid optical forward array")
            except (ValueError,TypeError,EOFError,RecursionError) as exc:
                write(parent/"GRADE.json",{"status":"scored","reward":0,
                      "gates":{"complete_valid_solver_outputs":False},"reason":str(exc)})
                return
        try:
            result=grade(mask,challenge,private,results)
        except (OverflowError,RecursionError) as exc:
            result={"reward":0,"gates":{"complete_valid_solver_outputs":False},"reason":str(exc)}
        write(parent/"GRADE.json",{"status":"scored",**result})
    else:
        raise ValueError("unexpected trusted entrypoint")


if __name__=="__main__":
    main(sys.argv[1])
