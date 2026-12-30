"""Execute exactly one saved runnable and export one bounded camera result."""

import os
from pathlib import Path
import stat
import subprocess
import sys


MAX_BYTES=480_000
ROOT=Path("/candidate")
PYTHON="/opt/em-suite/bin/em-fem-python"


def run(mode):
    if mode=="forward":
        script,input_type,out="forward.py","--points",Path("/tmp/psfs.npy")
    elif mode=="reconstruct":
        script,input_type,out="reconstruct.py","--image",Path("/tmp/answer.json")
    else:
        raise ValueError("invalid replay mode")
    cmd=[PYTHON,"-B",str(ROOT/script),"--mask",str(ROOT/"mask.json"),input_type,"/input/frame.npy","--output",str(out)]
    exit_code=subprocess.run(cmd,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,timeout=50,check=False).returncode
    if exit_code:
        return 42
    with os.fdopen(os.open(out,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or not 1<=info.st_size<=MAX_BYTES:
            return 42
        buf=f.read(MAX_BYTES+1)
    if not 1<=len(buf)<=MAX_BYTES:
        return 42
    sys.stdout.buffer.write(buf)
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(run(sys.argv[1]))
    except (OSError,subprocess.TimeoutExpired,ValueError):
        raise SystemExit(42)
